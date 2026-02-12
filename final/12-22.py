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

# ================== 配置区域 ==================
MODEL_PATH = '/home/ntu/g1ros2_ws/final/runs/segment/train_with_copypaste/weights/best.pt'

FRAME_WIDTH, FRAME_HEIGHT = 640, 480
CONF_THR, IOU_THR = 0.5, 0.6  
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'

# [配置] 输出频率控制
PRINT_INTERVAL = 30 # 每30帧输出一次结果(约1秒)，避免刷屏太快

# [优化] 平滑参数调整
# 降低 Alpha 值让移动更稳 (0.1 ~ 0.3 为佳)，这里选 0.25 兼顾速度和稳定性
SMOOTH_ALPHA_POS = 0.25  
SMOOTH_ALPHA_ANG = 0.15 
SMOOTH_ALPHA_Z = 0.2
JUMP_THRESHOLD = 80.0 # 允许突变的阈值（例如换目标时）

# 跟踪阈值
TRACKING_IOU_THRESH = 0.4

# 相机内参
FX, FY = 610.0, 610.0
CX, CY = 320.0, 240.0
DEFAULT_DEPTH_Zc = 0.60

# ================== 坐标转换 (保持不变) ==================
theta_rad = math.radians(42.0)
x_cam_in_base = np.array([0.0, -1.0, 0.0])
z_cam_in_base = np.array([math.sin(theta_rad), 0.0, -math.cos(theta_rad)])
y_cam_in_base = np.cross(z_cam_in_base, x_cam_in_base)
y_cam_in_base /= np.linalg.norm(y_cam_in_base)

R_cam_to_robot = np.stack([x_cam_in_base, y_cam_in_base, z_cam_in_base], axis=1)
T_CAMERA_TO_ROBOT = np.eye(4)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam_to_robot
T_CAMERA_TO_ROBOT[:3,  3] = np.array([0.0476, 0.0, 0.486])

# ================== 核心算法函数 ==================

class SmoothValue:
    """[新增] 用于平滑标量值(如深度Z)的类"""
    def __init__(self, alpha=0.2):
        self.val = None
        self.alpha = alpha

    def update(self, new_val):
        if self.val is None:
            self.val = new_val
        else:
            self.val = self.val * (1 - self.alpha) + new_val * self.alpha
        return self.val

def calculate_iou(box1, box2):
    xA = max(box1[0], box2[0])
    yA = max(box1[1], box2[1])
    xB = min(box1[2], box2[2])
    yB = min(box1[3], box2[3])
    interArea = max(0, xB - xA) * max(0, yB - yA)
    box1Area = (box1[2] - box1[0]) * (box1[3] - box1[1])
    box2Area = (box2[2] - box2[0]) * (box2[3] - box2[1])
    iou = interArea / float(box1Area + box2Area - interArea + 1e-6)
    return iou

def smooth_point_adaptive_float(prev, new, distance_threshold=JUMP_THRESHOLD):
    """
    [优化] 使用浮点数存储坐标，避免像素取整带来的 1px 抖动
    """
    if prev is None: return (float(new[0]), float(new[1])), True
    
    # 计算欧式距离
    dist = math.sqrt((prev[0]-new[0])**2 + (prev[1]-new[1])**2)
    
    if dist > distance_threshold:
        # 距离变化过大，直接跳变（认为是切换目标）
        return (float(new[0]), float(new[1])), True 
    else:
        # 平滑过渡
        alpha = SMOOTH_ALPHA_POS
        new_x = prev[0] * (1 - alpha) + new[0] * alpha
        new_y = prev[1] * (1 - alpha) + new[1] * alpha
        return (new_x, new_y), False

def smooth_angle_deadband(prev, new, reset_flag):
    """
    [优化] 带死区的角度平滑，微小抖动不更新
    """
    if prev is None or reset_flag: return new % 180.0
    
    diff = new - prev
    if diff > 90: diff -= 180
    elif diff < -90: diff += 180
    
    # 死区控制：如果角度变化小于 2.0 度，则忽略（消除静止时的微颤）
    if abs(diff) < 2.0:
        return prev

    alpha = SMOOTH_ALPHA_ANG
    ang = prev + alpha * diff
    return ang % 180.0

def get_fast_grasp_pose(mask_full, bbox):
    x1, y1, x2, y2 = bbox
    h, w = mask_full.shape
    
    pad = 5
    x1, y1 = max(0, x1-pad), max(0, y1-pad)
    x2, y2 = min(w, x2+pad), min(h, y2+pad)
    
    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)
    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours: return None, None, None
    cnt = max(contours, key=cv2.contourArea)
    if len(cnt) < 10: return None, None, None 

    angle_deg = 0.0
    use_angle = True
    
    # 离心率判断
    if len(cnt) >= 5:
        (cx_e, cy_e), (w_e, h_e), ang_e = cv2.fitEllipse(cnt)
        major = max(w_e, h_e)
        minor = min(w_e, h_e)
        if minor > 0 and (major / minor) < 1.2:
            use_angle = False
            angle_deg = 0.0
    
    if use_angle:
        [vx, vy, x0, y0] = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
        angle_rad = math.atan2(vy, vx)
        angle_deg = (math.degrees(angle_rad) + 180) % 180.0

    M = cv2.moments(cnt)
    if M["m00"] != 0:
        cx_roi = int(M["m10"] / M["m00"])
        cy_roi = int(M["m01"] / M["m00"])
    else:
        x, y, w_r, h_r = cv2.boundingRect(cnt)
        cx_roi = x + w_r // 2
        cy_roi = y + h_r // 2

    global_cx = cx_roi + x1
    global_cy = cy_roi + y1
    
    cnt_global = cnt.copy()
    cnt_global[:, 0, 0] += x1
    cnt_global[:, 0, 1] += y1

    return (global_cx, global_cy), float(angle_deg), cnt_global

def get_stacking_score(mask, depth_img, bbox):
    x1, y1, x2, y2 = bbox
    roi_depth = depth_img[y1:y2, x1:x2]
    roi_mask = mask[y1:y2, x1:x2]
    
    valid_depths = roi_depth[(roi_mask > 0) & (roi_depth > 0) & (roi_depth < 1500)]
    
    if len(valid_depths) > 20:
        z_metric = np.percentile(valid_depths, 10) 
        score = 1.0 - (z_metric - 300) / 500.0
    else:
        z_metric = DEFAULT_DEPTH_Zc * 1000
        score = -1.0 
        
    return z_metric, score

def compute_robot_pose(u, v, angle_deg, depth, T_ext):
    xc = (u - CX) * depth / FX
    yc = (v - CY) * depth / FY
    zc = depth
    P_cam = np.array([xc, yc, zc, 1.0])
    P_base = T_ext @ P_cam
    pos = P_base[:3]
    
    rad = math.radians(angle_deg)
    v_cam = np.array([math.cos(rad), math.sin(rad), 0.0])
    v_base = T_ext[:3, :3] @ v_cam 
    
    z_axis = np.array([0.0, 0.0, -1.0]) 
    x_axis = np.array([v_base[0], v_base[1], 0.0])
    if np.linalg.norm(x_axis) < 1e-6: x_axis = np.array([1.0, 0.0, 0.0])
    x_axis /= np.linalg.norm(x_axis)
    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    x_axis = np.cross(y_axis, z_axis)
    
    R_mat = np.stack([x_axis, y_axis, z_axis], axis=1)
    if SCIPY_OK:
        quat = R.from_matrix(R_mat).as_quat() 
    else:
        quat = np.array([0.0, 0.0, 0.0, 1.0])
    return pos, quat

# ================== 主循环 ==================

def main():
    if not os.path.exists(MODEL_PATH):
        print(f"Error: Model not found at {MODEL_PATH}")
        return

    print(f"Initializing on Device: {DEVICE}")
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, 30)
    
    try:
        profile = pipeline.start(config)
    except Exception as e:
        print(f"Camera Error: {e}")
        return

    # [优化] 加强 RealSense 滤波，数值更稳
    spatial_filter = rs.spatial_filter()
    spatial_filter.set_option(rs.option.holes_fill, 2)
    spatial_filter.set_option(rs.option.filter_magnitude, 2)
    spatial_filter.set_option(rs.option.filter_smooth_alpha, 0.5)
    spatial_filter.set_option(rs.option.filter_smooth_delta, 20)
    
    temporal_filter = rs.temporal_filter()
    temporal_filter.set_option(rs.option.filter_smooth_alpha, 0.2) # 降低 alpha，加强时间平滑
    temporal_filter.set_option(rs.option.filter_smooth_delta, 20)

    align = rs.align(rs.stream.color)
    
    print(f"Loading YOLO model to {DEVICE}...")
    model = YOLO(MODEL_PATH).to(DEVICE)
    
    # 状态机
    STATE_SEARCHING = 0
    STATE_LOCKED = 1
    current_state = STATE_SEARCHING
    
    locked_box = None
    stable_pt = None   # 现在存储 (float, float)
    stable_ang = None
    stable_rect = None
    target_name = ""
    frame_count = 0
    
    # 深度平滑器
    z_smoother = SmoothValue(alpha=SMOOTH_ALPHA_Z)
    final_z_m_disp = DEFAULT_DEPTH_Zc 
    
    print(">>> Loop Started. Press 'q' to quit, 'n' to pick next.")

    try:
        while True:
            key = cv2.waitKey(1)
            if key & 0xFF == ord('q'): break
            elif key & 0xFF == ord('n'):
                current_state = STATE_SEARCHING
                locked_box = None
                stable_pt = None 
                z_smoother = SmoothValue(alpha=SMOOTH_ALPHA_Z) # 重置滤波器
                print("[CMD] Search Next Target")

            frames = pipeline.wait_for_frames()
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            color_frame = aligned_frames.get_color_frame()
            
            if not depth_frame or not color_frame: continue
            
            depth_frame = spatial_filter.process(depth_frame)
            depth_frame = temporal_filter.process(depth_frame)
            
            img_color = np.asanyarray(color_frame.get_data())
            img_depth = np.asanyarray(depth_frame.get_data())
            
            canvas = img_color.copy()
            frame_count += 1

            results = model(img_color, verbose=False, conf=CONF_THR, iou=IOU_THR, retina_masks=True)
            
            found_target = False
            candidates = []

            if results and results[0].masks and len(results[0].boxes) > 0:
                r = results[0]
                boxes = r.boxes.xyxy.cpu().numpy().astype(int)
                confs = r.boxes.conf.cpu().numpy()
                cls_ids = r.boxes.cls.cpu().numpy().astype(int)
                masks_data = r.masks.data 
                
                kernel = np.ones((5, 5), np.uint8)

                for i, box in enumerate(boxes):
                    mask_tensor = masks_data[i]
                    # [优化] 将数据搬运与计算分离，虽然逻辑一样，但心理上感觉清晰点
                    mask_bool = mask_tensor.cpu().numpy() > 0.5
                    
                    mask_uint8 = mask_bool.astype(np.uint8) * 255
                    mask_refined = cv2.morphologyEx(mask_uint8, cv2.MORPH_CLOSE, kernel)
                    mask_refined = cv2.morphologyEx(mask_refined, cv2.MORPH_OPEN, kernel)
                    mask_final = mask_refined > 128
                    
                    z_mm, depth_score = get_stacking_score(mask_final, img_depth, box)
                    
                    cx_box = (box[0] + box[2]) / 2
                    cy_box = (box[1] + box[3]) / 2
                    dist_to_center = math.sqrt((cx_box - CX)**2 + (cy_box - CY)**2)
                    
                    candidates.append({
                        "idx": i,
                        "box": box,
                        "mask": mask_final,
                        "conf": confs[i],
                        "cls": model.names[cls_ids[i]],
                        "z_mm": z_mm,
                        "score": depth_score,
                        "dist": dist_to_center
                    })

                def sort_key(c):
                    if c['score'] > 0:
                        return 10 + c['score'] - c['dist'] * 0.001 
                    else:
                        return c['conf'] - c['dist'] * 0.001

                candidates.sort(key=sort_key, reverse=True)

                best_candidate = None
                
                if current_state == STATE_SEARCHING:
                    if len(candidates) > 0:
                        best_candidate = candidates[0]
                        current_state = STATE_LOCKED
                        locked_box = best_candidate['box']
                
                elif current_state == STATE_LOCKED:
                    max_iou = -1
                    matched_cand = None
                    for cand in candidates:
                        iou = calculate_iou(locked_box, cand['box'])
                        if iou > max_iou:
                            max_iou = iou
                            matched_cand = cand
                    
                    if max_iou > TRACKING_IOU_THRESH:
                        best_candidate = matched_cand
                        locked_box = best_candidate['box']
                    else:
                        current_state = STATE_SEARCHING

                # 5. 可视化绘制
                overlay = canvas.copy()
                
                for rank, cand in enumerate(candidates):
                    bx = cand['box']
                    color = (0, 255, 255) 
                    thickness = 1
                    
                    if best_candidate and cand['idx'] == best_candidate['idx']:
                        color = (0, 255, 0) 
                        thickness = 2
                        
                        # 绘制半透明 Mask
                        mask_display = cand['mask'].astype(np.uint8)
                        contours_disp, _ = cv2.findContours(mask_display, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                        cv2.drawContours(overlay, contours_disp, -1, color, -1) 
                    
                    cv2.rectangle(canvas, (bx[0], bx[1]), (bx[2], bx[3]), color, thickness, cv2.LINE_AA)
                    
                    # 简化标签，只保留序号
                    label = f"#{rank+1}"
                    cv2.putText(canvas, label, (bx[0]+5, bx[1]-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)

                cv2.addWeighted(overlay, 0.25, canvas, 0.75, 0, canvas)

                if best_candidate:
                    found_target = True
                    mask_full = best_candidate['mask']
                    box = best_candidate['box']
                    target_name = best_candidate['cls']
                    
                    pt, ang, cnt = get_fast_grasp_pose(mask_full, box)
                    
                    if pt:
                        # [重要] 使用新的浮点平滑和死区控制
                        stable_pt, jumped = smooth_point_adaptive_float(stable_pt, pt)
                        stable_ang = smooth_angle_deadband(stable_ang, ang, jumped)
                        stable_rect = cnt
                        
                        raw_z_m = DEFAULT_DEPTH_Zc
                        if best_candidate['z_mm'] < 2000:
                            raw_z_m = best_candidate['z_mm'] / 1000.0
                        
                        # [重要] 深度值平滑
                        final_z_m = z_smoother.update(raw_z_m)
                        final_z_m_disp = final_z_m
                            
                        # [修改] 使用 PRINT_INTERVAL 控制频率
                        if frame_count % PRINT_INTERVAL == 0:
                            # 机器人抓取姿态：必须垂直于长轴，所以角度 + 90度
                            grasp_angle_deg = stable_ang + 90.0
                            pos, quat = compute_robot_pose(stable_pt[0], stable_pt[1], grasp_angle_deg, final_z_m, T_CAMERA_TO_ROBOT)
                            
                            # [修改] 使用新的输出格式
                            print(f"Target: {target_name}")
                            print("pose: {")
                            print(f"  position: {{x: {pos[0]:.3f}, y: {pos[1]:.3f}, z: {pos[2]:.3f}}},")
                            print(f"  orientation: {{x: {quat[0]:.3f}, y: {quat[1]:.3f}, z: {quat[2]:.3f}, w: {quat[3]:.3f}}}")
                            print("}")

            if not found_target:
                stable_pt = None
                z_smoother = SmoothValue(alpha=SMOOTH_ALPHA_Z)
            
            if stable_pt is not None:
                # 坐标转整数用于绘图
                u, v = int(stable_pt[0]), int(stable_pt[1])
                
                # --- [新增] 绘制主轴和垂直抓取方向 ---
                
                # 1. 黄线：表示物体主轴 (stable_ang)
                axis_len = 40
                rad_axis = math.radians(stable_ang)
                x_ax = int(u + axis_len * math.cos(rad_axis))
                y_ax = int(v + axis_len * math.sin(rad_axis))
                x_ax2 = int(u - axis_len * math.cos(rad_axis))
                y_ax2 = int(v - axis_len * math.sin(rad_axis))
                
                cv2.line(canvas, (x_ax, y_ax), (x_ax2, y_ax2), (0, 0, 0), 3, cv2.LINE_AA) # 黑色描边
                cv2.line(canvas, (x_ax, y_ax), (x_ax2, y_ax2), (0, 255, 255), 1, cv2.LINE_AA) # 黄色芯线
                
                # 2. 红色箭头：表示抓取方向 (stable_ang + 90度)
                # 垂直于主轴
                arrow_len = 50
                rad_grasp = math.radians(stable_ang + 90.0)
                x_arrow = int(u + arrow_len * math.cos(rad_grasp))
                y_arrow = int(v + arrow_len * math.sin(rad_grasp))
                
                # 画箭头
                cv2.arrowedLine(canvas, (u, v), (x_arrow, y_arrow), (0, 0, 255), 3, cv2.LINE_AA, tipLength=0.3)

                # 中心点
                cv2.circle(canvas, (u, v), 6, (255, 255, 255), -1, cv2.LINE_AA)
                cv2.circle(canvas, (u, v), 4, (0, 0, 255), -1, cv2.LINE_AA)
                
                # 构造信息字符串
                info_line1 = f"{target_name.upper()}"
                info_line2 = f"Z:{final_z_m_disp:.3f}m"
                info_line3 = f"A:{stable_ang:.0f}"
                
                # 定义文字位置 (在中心点右侧)
                tx, ty = u + 15, v
                
                # 绘制阴影效果 (黑色底，白色字，保证高对比度)
                def draw_shadow_text(img, text, pos, scale=0.5):
                    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_DUPLEX, scale, (0,0,0), 3, cv2.LINE_AA) # 粗黑描边
                    cv2.putText(img, text, pos, cv2.FONT_HERSHEY_DUPLEX, scale, (255,255,255), 1, cv2.LINE_AA) # 白色内芯

                draw_shadow_text(canvas, info_line1, (tx, ty - 10), 0.6)
                draw_shadow_text(canvas, info_line2, (tx, ty + 10), 0.5)
                draw_shadow_text(canvas, info_line3, (tx, ty + 28), 0.5)

            cv2.imshow("Stacking Grasp (Smooth & Stable)", canvas)

    finally:
        pipeline.stop()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()   
