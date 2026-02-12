import os
import math
import numpy as np
import cv2
import torch
from ultralytics import YOLO
import pyrealsense2 as rs

try:
    from scipy.spatial.transform import Rotation as R
    SCIPY_OK = True
except Exception:
    SCIPY_OK = False
    print("Warning: scipy not found, orientation will be fixed.")

# ================== 配置区域 ==================
# 模型路径 (Copy-Paste 增强版)
MODEL_PATH = '/home/ntu/g1ros2_ws/final/runs/segment/train_with_copypaste2/weights/best.pt'

TEMPLATE_PATH = 'grasp_templates.npy'
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
# 相机参数
FRAME_WIDTH, FRAME_HEIGHT = 640, 480
FPS = 30
DEFAULT_DEPTH_Zc = 0.60

# 抓取参数 (参考 test1.25.py)
CONF_THR, IOU_THR = 0.6, 0.6
SMOOTH_ALPHA_POS = 0.3  
SMOOTH_ALPHA_ANG = 0.15 
SMOOTH_ALPHA_Z = 0.2
JUMP_THRESHOLD = 50.0 

# ================== 坐标转换 (严格参考 test1.25.py) ==================
theta_rad = math.radians(42.4)

# 1. 定义相机坐标系基向量在基座坐标系下的表示
x_cam_in_base = np.array([0.0, -1.0, 0.0])
z_cam_in_base = np.array([math.sin(theta_rad), 0.0, -math.cos(theta_rad)])
y_cam_in_base = np.cross(z_cam_in_base, x_cam_in_base)
y_cam_in_base /= np.linalg.norm(y_cam_in_base)

# 2. 构建旋转矩阵 R (3x3)
R_cam_to_robot = np.stack([x_cam_in_base, y_cam_in_base, z_cam_in_base], axis=1)

# 3. 构建齐次变换矩阵 T (4x4)
T_CAMERA_TO_ROBOT = np.eye(4)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam_to_robot
# 平移向量 [x, y, z] (单位: 米, 参考 test1.25.py 的 0.0476)
T_CAMERA_TO_ROBOT[:3, 3] = np.array([0.0476, 0, 0.486])

# ================== 辅助类 ==================

class SmoothValue:
    def __init__(self, alpha=0.2):
        self.val = None
        self.alpha = alpha
    def update(self, new_val):
        if self.val is None: self.val = new_val
        else: self.val = self.val * (1 - self.alpha) + new_val * self.alpha
        return self.val

class ShapeMatcher:
    def __init__(self, library_path):
        self.library = None
        self.loaded = False
        if os.path.exists(library_path):
            try:
                self.library = np.load(library_path, allow_pickle=True)
                self.loaded = True
                print(f"[Matcher] Loaded {len(self.library)} templates.")
            except Exception as e:
                print(f"[Matcher] Error: {e}")
        else:
            print("[Matcher] Warning: Template file not found.")

    def match(self, input_contour):
        if not self.loaded or input_contour is None:
            return None, 100.0 
        best_score = 100.0
        best_angle = 0.0
        for item in self.library:
            template_cnt = item['contour']
            angle = item['angle']
            score = cv2.matchShapes(input_contour, template_cnt, cv2.CONTOURS_MATCH_I1, 0)
            if score < best_score:
                best_score = score
                best_angle = angle
        return best_angle, best_score

# ================== 核心算法 ==================

def smooth_point_adaptive_float(prev, new, distance_threshold=JUMP_THRESHOLD):
    if prev is None: return (float(new[0]), float(new[1])), True
    dist = math.sqrt((prev[0]-new[0])**2 + (prev[1]-new[1])**2)
    if dist > distance_threshold: return (float(new[0]), float(new[1])), True 
    else:
        new_x = prev[0] * (1 - SMOOTH_ALPHA_POS) + new[0] * SMOOTH_ALPHA_POS
        new_y = prev[1] * (1 - SMOOTH_ALPHA_POS) + new[1] * SMOOTH_ALPHA_POS
        return (new_x, new_y), False

def smooth_angle_deadband(prev, new, reset_flag):
    if prev is None or reset_flag: return new % 180.0
    diff = new - prev
    if diff > 90: diff -= 180
    elif diff < -90: diff += 180
    if abs(diff) < 2.0: return prev
    ang = prev + SMOOTH_ALPHA_ANG * diff
    return ang % 180.0

def get_depth_via_histogram(mask, depth_img, bbox):
    """
    使用直方图众数法计算深度，抵抗遮挡干扰。
    """
    x1, y1, x2, y2 = bbox
    roi_depth = depth_img[y1:y2, x1:x2]
    roi_mask = mask[y1:y2, x1:x2]
    
    kernel_erode = np.ones((5, 5), np.uint8) 
    if np.count_nonzero(roi_mask) > 200:
        roi_mask = cv2.erode(roi_mask.astype(np.uint8), kernel_erode, iterations=2)
    
    valid_depths = roi_depth[(roi_mask > 0) & (roi_depth > 200) & (roi_depth < 1500)]
    
    if len(valid_depths) < 10:
        return DEFAULT_DEPTH_Zc * 1000, -1.0 

    hist, bin_edges = np.histogram(valid_depths, bins=range(200, 1000, 10))
    max_idx = np.argmax(hist)
    z_mode = (bin_edges[max_idx] + bin_edges[max_idx+1]) / 2.0
    score = 1.0 - (z_mode - 300) / 500.0
    
    return z_mode, score
def get_fast_grasp_pose(mask_full, bbox):
    """
    快速稳定的抓取点/主轴角度估计
    """
    x1, y1, x2, y2 = bbox
    h, w = mask_full.shape

    pad = 10
    x1, y1 = max(0, x1 - pad), max(0, y1 - pad)
    x2, y2 = min(w, x2 + pad), min(h, y2 + pad)

    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)
    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None, None, None
    cnt = max(contours, key=cv2.contourArea)
    if len(cnt) < 5:
        return None, None, None

    # 主轴方向
    vx, vy, x0, y0 = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
    angle_rad = math.atan2(float(vy), float(vx))
    axis_angle_deg = (math.degrees(angle_rad) + 180.0) % 180.0

    # 轮廓点投影到主轴，取投影区间的中点
    pts = cnt.reshape(-1, 2).astype(np.float32)
    dx = pts[:, 0] - float(x0)
    dy = pts[:, 1] - float(y0)
    proj = dx * float(vx) + dy * float(vy)

    mid_proj = (float(np.min(proj)) + float(np.max(proj))) / 2.0
    mid_x = float(x0) + mid_proj * float(vx)
    mid_y = float(y0) + mid_proj * float(vy)

    gx = int(round(mid_x + x1))
    gy = int(round(mid_y + y1))

    # 若抓取点不在 mask 内：回退到最近 mask 像素
    if 0 <= gy < h and 0 <= gx < w and (not mask_full[gy, gx]):
        ys, xs = np.where(mask_roi > 0)
        if len(xs) > 0:
            xs = xs + x1
            ys = ys + y1
            d = (xs - gx) ** 2 + (ys - gy) ** 2
            k = int(np.argmin(d))
            gx, gy = int(xs[k]), int(ys[k])

    cnt_global = cnt.copy()
    cnt_global[:, 0, 0] += x1
    cnt_global[:, 0, 1] += y1

    return (gx, gy), axis_angle_deg, cnt_global

def get_pose_hybrid(mask_full, bbox, matcher):
    """
    兼容旧接口：调用 fast_grasp_pose 计算抓取点和角度
    """
    return get_fast_grasp_pose(mask_full, bbox)    

def get_fast_grasp_pose(mask_full, bbox):
    """快速稳定的抓取点/主轴角度估计（来自 test11.25.py / grasp_pose_publisher.py）

    - 主轴：cv2.fitLine
    - 抓取点：将轮廓点投影到主轴，取投影区间的中点
    - 保障：若点不在 mask 内，回退到最近的 mask 像素
    """
    x1, y1, x2, y2 = bbox
    h, w = mask_full.shape

    pad = 10
    x1, y1 = max(0, x1 - pad), max(0, y1 - pad)
    x2, y2 = min(w, x2 + pad), min(h, y2 + pad)

    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)
    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None, None, None
    cnt = max(contours, key=cv2.contourArea)
    if len(cnt) < 5:
        return None, None, None

    # 主轴方向
    vx, vy, x0, y0 = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
    angle_rad = math.atan2(float(vy), float(vx))
    axis_angle_deg = (math.degrees(angle_rad) + 180.0) % 180.0  # [0,180)

    # 轮廓点投影到主轴，取投影区间的中点
    pts = cnt.reshape(-1, 2).astype(np.float32)
    dx = pts[:, 0] - float(x0)
    dy = pts[:, 1] - float(y0)
    proj = dx * float(vx) + dy * float(vy)

    mid_proj = (float(np.min(proj)) + float(np.max(proj))) / 2.0
    mid_x = float(x0) + mid_proj * float(vx)
    mid_y = float(y0) + mid_proj * float(vy)

    gx = int(round(mid_x + x1))
    gy = int(round(mid_y + y1))

    # 若抓取点不在 mask 内：回退到最近 mask 像素
    if 0 <= gy < h and 0 <= gx < w and (not mask_full[gy, gx]):
        ys, xs = np.where(mask_roi > 0)
        if len(xs) > 0:
            xs = xs + x1
            ys = ys + y1
            d = (xs - gx) ** 2 + (ys - gy) ** 2
            k = int(np.argmin(d))
            gx, gy = int(xs[k]), int(ys[k])

    cnt_global = cnt.copy()
    cnt_global[:, 0, 0] += x1
    cnt_global[:, 0, 1] += y1

    return (gx, gy), axis_angle_deg, cnt_global



def get_roi_depth(depth_frame, u, v, roi_size=5):
    """
    获取指定像素坐标周围区域的中值深度（单位：米）。
    比单点 get_distance 更稳定。
    """
    width = depth_frame.get_width()
    height = depth_frame.get_height()
    
    # 边界检查
    u, v = int(u), int(v)
    if u < 0 or u >= width or v < 0 or v >= height:
        return 0.0
        
    u_min = max(0, u - roi_size // 2)
    u_max = min(width, u + roi_size // 2 + 1)
    v_min = max(0, v - roi_size // 2)
    v_max = min(height, v + roi_size // 2 + 1)
    
    # 获取区域深度数据 (numpy array)
    # 注意：get_data() 返回的是 buffer，需要转为 numpy
    depth_image = np.asanyarray(depth_frame.get_data())
    roi = depth_image[v_min:v_max, u_min:u_max]
    
    # 过滤无效值 (0)
    valid_depths = roi[roi > 0]
    
    if len(valid_depths) == 0:
        return 0.0
        
    # 计算中值并转换为米
    z_median = np.median(valid_depths) * depth_frame.get_units()
    return z_median
def compute_robot_pose_matrix(u, v, angle_deg, depth, fx, fy, cx, cy):
    # 1. Pixel -> Camera (构造齐次坐标)
    xc = (u - cx) * depth / fx
    yc = (v - cy) * depth / fy
    zc = depth
    P_cam = np.array([xc, yc, zc, 1.0])

    # 2. Camera -> Base (直接使用全局矩阵相乘)
    P_base = T_CAMERA_TO_ROBOT @ P_cam
    pos = P_base[:3] # 取前三位 [x, y, z]

    # 3. Orientation (计算四元数)
    # 注意：angle_deg 是物体主轴角度，我们需要构建一个旋转矩阵
    rad = math.radians(angle_deg)
    
    # 在相机坐标系下构建一个向量，假设它沿着物体主轴
    v_cam = np.array([math.cos(rad), math.sin(rad), 0.0])
    
    # 将向量旋转到基座坐标系 (只乘旋转部分)
    v_base = T_CAMERA_TO_ROBOT[:3, :3] @ v_cam 
    
    # 构造末端执行器坐标系
    # z_axis: 夹爪向下 (-Z)
    # x_axis: 抓取方向 (即旋转后的物体主轴方向投影到水平面)
    z_axis = np.array([0.0, 0.0, -1.0]) 
    x_axis = np.array([v_base[0], v_base[1], 0.0])
    
    if np.linalg.norm(x_axis) < 1e-6: x_axis = np.array([1.0, 0.0, 0.0])
    x_axis /= np.linalg.norm(x_axis)
    
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    # 重新校准 X 轴以保证正交
    x_axis = np.cross(y_axis, z_axis)
    
    # 组合旋转矩阵 [x, y, z]
    R_mat = np.stack([x_axis, y_axis, z_axis], axis=1)
    
    quat = np.array([0.0, 0.0, 0.0, 1.0])
    if SCIPY_OK:
        quat = R.from_matrix(R_mat).as_quat()
        
    return pos, quat
OFFSET_X = 0   # 前后方向修正 (Robot X)
OFFSET_Y = 0.0   # 左右方向修正 (Robot Y)
OFFSET_Z = 0.00   # 上下方向修正 (Robot Z)
# ================== 主循环 ==================

def main():
    if not os.path.exists(MODEL_PATH):
        print(f"Error: Model not found at {MODEL_PATH}")
        return

    print(">>> Initializing...")
    matcher = ShapeMatcher(TEMPLATE_PATH)
    model = YOLO(MODEL_PATH).to("cuda" if torch.cuda.is_available() else "cpu")

    # RealSense Setup
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, FPS)
    config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, FPS)

    
    try:
        profile = pipeline.start(config)
    except Exception as e:
        print(f"Camera Error: {e}")
        return

    # Get Intrinsics
    intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
    fx, fy, cx, cy = intr.fx, intr.fy, intr.ppx, intr.ppy
    print(f">>> Intrinsics: fx={fx:.1f}, fy={fy:.1f}, cx={cx:.1f}, cy={cy:.1f}")

    align = rs.align(rs.stream.color)
    
    # Filters
    spatial = rs.spatial_filter()
    spatial.set_option(rs.option.holes_fill, 2)
    temporal = rs.temporal_filter()

    # Loop Vars
    stable_pt = None
    stable_ang = None
    z_smoother = SmoothValue(alpha=SMOOTH_ALPHA_Z)
    final_z_m_disp = DEFAULT_DEPTH_Zc
    target_name = ""
    detecting = True 
    
    print(">>> Loop Started.")
    print(">>> Press 'n' to trigger detection/next step.")
    print(">>> Press 'q' to quit.")

    try:
        while True:
            # 键盘交互
            key = cv2.waitKey(1)
            if key & 0xFF == ord('q'): 
                break
            elif key & 0xFF == ord('n'):
                if not detecting:
                    print("\n[CMD] Trigger received! Resuming detection...")
                    detecting = True
                    stable_pt = None 
                    z_smoother = SmoothValue(alpha=SMOOTH_ALPHA_Z)

            frames = pipeline.wait_for_frames()
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            color_frame = aligned_frames.get_color_frame()
            if not depth_frame or not color_frame: continue
            
            img_color = np.asanyarray(color_frame.get_data())
            canvas = img_color.copy()

            if detecting:
                depth_frame_filt = spatial.process(depth_frame)
                depth_frame_filt = temporal.process(depth_frame_filt)
                img_depth = np.asanyarray(depth_frame_filt.get_data())
                if img_depth.shape[:2] != img_color.shape[:2]:
                    continue  # 深度未对齐到 color，直接跳过这一帧



                results = model(img_color, verbose=False, conf=CONF_THR, iou=IOU_THR, retina_masks=True)
                
                candidates = []
                if results and results[0].masks and len(results[0].boxes) > 0:
                    r = results[0]
                    boxes = r.boxes.xyxy.cpu().numpy().astype(int)
                    confs = r.boxes.conf.cpu().numpy()
                    cls_ids = r.boxes.cls.cpu().numpy().astype(int)
                    masks_data = r.masks.data 

                    for i, box in enumerate(boxes):
                        mask_tensor = masks_data[i]
                        mask_bool = mask_tensor.cpu().numpy() > 0.5
                        mask_uint8 = mask_bool.astype(np.uint8) * 255
                        
                        kernel = np.ones((5, 5), np.uint8)
                        mask_refined = cv2.morphologyEx(mask_uint8, cv2.MORPH_CLOSE, kernel)
                        mask_final = mask_refined > 128
                        
                        # 直方图深度计算
                        z_mm, depth_score = get_depth_via_histogram(mask_final, img_depth, box)
                        
                        cx_box = (box[0] + box[2]) / 2
                        cy_box = (box[1] + box[3]) / 2
                        dist = math.sqrt((cx_box - cx)**2 + (cy_box - cy)**2)
                        
                        candidates.append({
                            "idx": i, "box": box, "mask": mask_final, "conf": confs[i],
                            "cls": model.names[cls_ids[i]], "z_mm": z_mm, 
                            "score": depth_score, "dist": dist
                        })

                    # 堆叠排序：分数高(Top)优先
                    candidates.sort(key=lambda c: (c['score'] if c['score']>0 else -1, c['score'], -c['dist']), reverse=True)

                best_candidate = None
                if len(candidates) > 0:
                    best_candidate = candidates[0]

                # 绘制所有框
                for rank, cand in enumerate(candidates):
                    bx = cand['box']
                    color = (0, 255, 0) if rank == 0 else (0, 255, 255)
                    thickness = 2 if rank == 0 else 1
                    cv2.rectangle(canvas, (bx[0], bx[1]), (bx[2], bx[3]), color, thickness, cv2.LINE_AA)
                    cv2.putText(canvas, f"#{rank+1}", (bx[0], bx[1]-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

                # 处理最佳目标
                # ... (前面的代码保持不变) ...

                # 处理最佳目标
                if best_candidate:
                    target_name = best_candidate['cls']
                    # 获取由Mask计算出的鲁棒深度 (单位转为米)
                    z_histogram_m = best_candidate['z_mm'] / 1000.0
                    
                    pt, ang, cnt = get_pose_hybrid(best_candidate['mask'], best_candidate['box'], matcher)
                    
                    if pt:
                        stable_pt, jumped = smooth_point_adaptive_float(stable_pt, pt)
                        stable_ang = smooth_angle_deadband(stable_ang, ang, jumped)
                        
                        # === [修改点 1] 深度计算逻辑重构 ===
                        # 策略A: 使用 ROI 区域中值深度 (针对抓取点周围)
                        z_roi_m = get_roi_depth(depth_frame, stable_pt[0], stable_pt[1])
                        
                        # 策略B: 深度融合
                        # 如果 ROI 深度有效且不离谱，优先用 ROI (因为它代表具体的抓取点)
                        # 如果 ROI 无效 (比如反光)，回退到整个 Mask 的直方图深度
                        if z_roi_m > 0.1 and abs(z_roi_m - z_histogram_m) < 0.15: 
                            current_z = z_roi_m
                        else:
                            # 抓取点可能在反光区测不出深度，使用整体Mask的深度代替
                            current_z = z_histogram_m 
                            
                        # === [修改点 2] 深度平滑 ===
                        # 只有当深度值有效时才更新
                        if current_z > 0.1:
                            final_z_m = z_smoother.update(current_z)
                            final_z_m_disp = final_z_m # 用于UI显示
                        else:
                            final_z_m = z_smoother.val if z_smoother.val else DEFAULT_DEPTH_Zc
                        
                        # [视觉修正] 抓取角度 = 主轴角度 + 90度 (垂直抓取)
                        grasp_ang_robot = (stable_ang ) % 180.0 
                        
                        # 计算 Robot 坐标
                        pos, quat = compute_robot_pose_matrix(
                            stable_pt[0], stable_pt[1], 
                            angle_deg=grasp_ang_robot, 
                            depth=final_z_m, # 使用优化后的深度
                            fx=fx, fy=fy, cx=cx, cy=cy
                        )
                        pos[0] += OFFSET_X
                        pos[1] += OFFSET_Y
                        pos[2] += OFFSET_Z
                        # 输出并暂停 (保持不变)
                        print(f"header: {{frame_id: 'torso_link'}},")
                        print(f"  pose: {{")
                        print(f"    position: {{x: {pos[0]:.3f}, y: {pos[1]:.3f}, z: {pos[2]:.3f}}},")
                        # ... (后续代码保持不变)
                        print(f"    orientation: {{x: {quat[0]:.3f}, y: {quat[1]:.3f}, z: {quat[2]:.3f}, w: {quat[3]:.3f}}}")
                        print(f"  }}")
                        print(f"}}")
                        
                        print("[INFO] Output sent. Waiting for next step (Press 'n')...")
                        detecting = False 

            # 绘制UI
            if stable_pt is not None:
                u, v = int(stable_pt[0]), int(stable_pt[1])
                
                # 1. 主轴 (黄色): 顺着物体长轴 (stable_ang)
                axis_len = 40
                rad_axis = math.radians(stable_ang)
                x1 = int(u + axis_len * math.cos(rad_axis))
                y1 = int(v + axis_len * math.sin(rad_axis))
                x2 = int(u - axis_len * math.cos(rad_axis))
                y2 = int(v - axis_len * math.sin(rad_axis))
                cv2.line(canvas, (x1, y1), (x2, y2), (0, 0, 0), 3, cv2.LINE_AA)
                cv2.line(canvas, (x1, y1), (x2, y2), (0, 255, 255), 2, cv2.LINE_AA)

                # 2. 抓取方向 (红色): 垂直切入 (stable_ang + 90)
                arrow_len = 50
                rad_grasp = math.radians((stable_ang + 90.0) % 180.0)
                x_arrow = int(u + arrow_len * math.cos(rad_grasp))
                y_arrow = int(v + arrow_len * math.sin(rad_grasp))
                cv2.arrowedLine(canvas, (u, v), (x_arrow, y_arrow), (0, 0, 255), 3, cv2.LINE_AA, tipLength=0.3)

                # 3. 中心点
                cv2.circle(canvas, (u, v), 6, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(canvas, (u, v), 4, (0, 0, 255), -1, cv2.LINE_AA)

                # 4. 文字
                tx, ty = u + 15, v
                def draw_shadow_text(img, text, pos, color=(255,255,255), scale=0.5):
                    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_DUPLEX, scale, (0,0,0), 3, cv2.LINE_AA)
                    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_DUPLEX, scale, color, 1, cv2.LINE_AA)

                status_text = "PICK" if detecting else "SENT"
                status_color = (0, 255, 0) if detecting else (0, 165, 255) 
                
                draw_shadow_text(canvas, f"{target_name.upper()}", (tx, ty - 15), (255,255,255), 0.6)
                draw_shadow_text(canvas, status_text, (tx, ty + 10), status_color, 0.5)
                draw_shadow_text(canvas, f"Z:{final_z_m_disp:.3f}m", (tx, ty + 30), (200,200,200), 0.5)

            if not detecting:
                cv2.putText(canvas, "WAITING FOR NEXT STEP (Press 'n')", (20, 30), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            cv2.imshow("Optimized Pipeline", canvas)

    finally:
        pipeline.stop()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
