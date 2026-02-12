import os, math
import numpy as np
import cv2
from ultralytics import YOLO

# 【RealSense 库】
import pyrealsense2 as rs

try:
    from scipy.spatial.transform import Rotation as R
    SCIPY_OK = True
except Exception:
    SCIPY_OK = False

# ================== 配置 ==================
MODEL_PATH = '/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt'

FRAME_WIDTH, FRAME_HEIGHT = 640, 480
YOLO_PROCESS_SKIP_FRAMES = 3
CONF_THR, IOU_THR = 0.5, 0.7

# 相机内参（动态覆盖）
FX, FY = 610.0, 610.0
CX, CY = 320.0, 240.0
DEFAULT_DEPTH_Zc = 0.60

# ======================================================
# 相机外参
# ======================================================
theta_deg = 42.0
theta_rad = math.radians(theta_deg)

x_cam_in_base = np.array([0.0, -1.0, 0.0], dtype=float)
z_cam_in_base = np.array(
    [math.sin(theta_rad), 0.0, -math.cos(theta_rad)],
    dtype=float
)
y_cam_in_base = np.cross(z_cam_in_base, x_cam_in_base)
y_cam_in_base /= (np.linalg.norm(y_cam_in_base) + 1e-9)

R_cam_to_robot = np.stack([x_cam_in_base, y_cam_in_base, z_cam_in_base], axis=1)
T_CAMERA_TO_ROBOT = np.eye(4, dtype=float)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam_to_robot
T_CAMERA_TO_ROBOT[:3,  3] = np.array([0.0476, 0.0, 0.486], dtype=float)

# —— 稳态/可视化参数 —— 
STABLE_FRAMES    = 3
HANG_FRAMES      = 12
IOU_SAME         = 0.30
CONF_ON          = 0.35
CONF_OFF         = 0.20
SWITCH_RATIO     = 1.25
EMA_ALPHA        = 0.6
USE_WEIGHTED_PCA = True
ERODE_CORE_ITERS = 1


# =============== 核心算法函数 ===============

def mask_iou(a_bool, b_bool):
    inter = np.logical_and(a_bool, b_bool).sum()
    union = np.logical_or(a_bool,  b_bool).sum()
    return float(inter) / (float(union) + 1e-6)

def smooth_point(prev, new, alpha=EMA_ALPHA):
    if prev is None: return new
    return (int(alpha*new[0] + (1-alpha)*prev[0]),
            int(alpha*new[1] + (1-alpha)*prev[1]))

def smooth_angle_180(prev_deg, new_deg, alpha=EMA_ALPHA):
    if prev_deg is None: return new_deg % 180.0
    pr = math.radians(prev_deg * 2.0)
    nr = math.radians(new_deg * 2.0)
    sx = (1-alpha)*math.cos(pr) + alpha*math.cos(nr)
    sy = (1-alpha)*math.sin(pr) + alpha*math.sin(nr)
    ang2 = math.degrees(math.atan2(sy, sx)) % 360.0
    return (ang2 / 2.0) % 180.0

def pca_major_axis_angle(mask_bool):
    """ 计算 Mask 的主轴角度 """
    ys, xs = np.where(mask_bool)
    if xs.size < 5: return None
    pts = np.column_stack([xs.astype(np.float32), ys.astype(np.float32)])
    
    # 简单的权重计算，稍微腐蚀中心让轴更稳定
    if USE_WEIGHTED_PCA:
        m = mask_bool.astype(np.uint8)
        dt = cv2.distanceTransform(m, cv2.DIST_L2, 3).astype(np.float32)
        w = dt[ys, xs]
        w = (w / (w.max() + 1e-6))**2 + 1e-3
    else:
        w = np.ones_like(xs, dtype=np.float32)
        
    ws = float(w.sum())
    mean = (pts * w[:, None]).sum(axis=0) / max(ws, 1e-6)
    ctr  = pts - mean
    cov  = (ctr.T * w) @ ctr / max(ws, 1e-6)
    evals, evecs = np.linalg.eigh(cov)
    v = evecs[:, -1]
    ang = (math.degrees(math.atan2(v[1], v[0])) + 180.0) % 180.0
    return ang

def get_axis_constrained_grasp_point(mask_bool, angle_deg):
    """
    【新约束算法】
    1. 约束抓取点必须落在经过质心的主轴（Long Axis）上。
    2. 抓取点取该轴线在物体内部线段的【中点】。
    """
    m = mask_bool.astype(np.uint8) * 255
    h, w = m.shape[:2]

    # 1. 计算质心 (作为轴线的锚点)
    M = cv2.moments(m)
    if M["m00"] == 0:
        return None
    cx = int(M["m10"] / M["m00"])
    cy = int(M["m01"] / M["m00"])

    # 2. 构建主轴直线的 Mask
    # 我们画一条贯穿图像的直线，经过 (cx, cy)，角度为 angle_deg
    line_mask = np.zeros_like(m)
    
    # 计算直线端点 (延伸到图像外以确保覆盖物体)
    length = max(h, w) * 1.5
    rad = math.radians(angle_deg)
    
    # 直线方程参数
    dx = math.cos(rad)
    dy = math.sin(rad)
    
    p1 = (int(cx - length * dx), int(cy - length * dy))
    p2 = (int(cx + length * dx), int(cy + length * dy))
    
    cv2.line(line_mask, p1, p2, 255, 1) # 线宽1像素

    # 3. 求交集：轴线 AND 物体掩码
    # 得到的是物体内部的那一段轴线
    intersection = cv2.bitwise_and(m, line_mask)
    
    # 4. 提取交集上的点
    ys, xs = np.where(intersection > 0)
    
    if len(xs) == 0:
        # 如果交集为空（极少情况，除非角度算错），回退到质心
        return cx, cy

    # 5. 计算中点 (Geometric Midpoint of the Axis Segment)
    # 取最左和最右（或最上最下）的点的平均值
    # 这就是"轴的中点"
    min_x, max_x = np.min(xs), np.max(xs)
    min_y, max_y = np.min(ys), np.max(ys)
    
    mid_x = int((min_x + max_x) / 2)
    mid_y = int((min_y + max_y) / 2)
    
    # 6. 安全检查：确保中点在 Mask 内（防止剪刀只有两头，中间是空的）
    # 如果中点在空洞里（mask为0），则搜索离中点最近的有效轴线点
    if mask_bool[mid_y, mid_x] == False:
        # 计算所有交点到中点的距离
        dists = (xs - mid_x)**2 + (ys - mid_y)**2
        nearest_idx = np.argmin(dists)
        return int(xs[nearest_idx]), int(ys[nearest_idx])

    return mid_x, mid_y

def rotmat_to_quat(Rm):
    # (同前，省略以节省空间，功能不变)
    tr = np.trace(Rm)
    if tr > 0:
        S = math.sqrt(tr + 1.0) * 2
        qw = 0.25 * S
        qx = (Rm[2, 1] - Rm[1, 2]) / S
        qy = (Rm[0, 2] - Rm[2, 0]) / S
        qz = (Rm[1, 0] - Rm[0, 1]) / S
    else:
        if Rm[0, 0] > Rm[1, 1] and Rm[0, 0] > Rm[2, 2]:
            S = math.sqrt(1.0 + Rm[0, 0] - Rm[1, 1] - Rm[2, 2]) * 2
            qw = (Rm[2, 1] - Rm[1, 2]) / S
            qx = 0.25 * S
            qy = (Rm[0, 1] + Rm[1, 0]) / S
            qz = (Rm[0, 2] + Rm[2, 0]) / S
        elif Rm[1, 1] > Rm[2, 2]:
            S = math.sqrt(1.0 + Rm[1, 1] - Rm[0, 0] - Rm[2, 2]) * 2
            qw = (Rm[0, 2] - Rm[2, 0]) / S
            qx = (Rm[0, 1] + Rm[1, 0]) / S
            qy = 0.25 * S
            qz = (Rm[1, 2] + Rm[2, 1]) / S
        else:
            S = math.sqrt(1.0 + Rm[2, 2] - Rm[0, 0] - Rm[1, 1]) * 2
            qw = (Rm[1, 0] - Rm[0, 1]) / S
            qx = (Rm[0, 2] + Rm[2, 0]) / S
            qy = (Rm[1, 2] + Rm[2, 1]) / S
            qz = 0.25 * S
    return np.array([qx, qy, qz, qw], dtype=float)

def compute_grasp_pose_in_robot(u, v, angle_deg, depth_val, T_cam_to_robot):
    # 像素 -> 相机系
    Xc = (u - CX) * depth_val / FX
    Yc = (v - CY) * depth_val / FY
    Zc = depth_val
    P_c_homo = np.array([Xc, Yc, Zc, 1.0], dtype=float)

    # 相机系 -> 机器人基座系
    P_r_homo = T_CAMERA_TO_ROBOT @ P_c_homo
    Xr, Yr, Zr = P_r_homo[:3]
    position_robot = (Xr, Yr, Zr)

    # 姿态计算
    z_grasp_robot = np.array([0.0, 0.0, -1.0], dtype=float)

    dir_cam = np.array([
        math.cos(math.radians(angle_deg)),
        math.sin(math.radians(angle_deg)),
        0.0
    ], dtype=float)
    dir_cam /= (np.linalg.norm(dir_cam) + 1e-9)

    R_cam_to_robot_local = T_CAMERA_TO_ROBOT[:3, :3]
    dir_robot = R_cam_to_robot_local @ dir_cam 

    dir_xy = np.array([dir_robot[0], dir_robot[1], 0.0], dtype=float)
    if np.linalg.norm(dir_xy) < 1e-6:
        dir_xy = np.array([1.0, 0.0, 0.0], dtype=float)
    x_grasp_robot = dir_xy / np.linalg.norm(dir_xy)

    y_grasp_robot = np.cross(z_grasp_robot, x_grasp_robot)
    y_grasp_robot /= (np.linalg.norm(y_grasp_robot) + 1e-9)
    x_grasp_robot = np.cross(y_grasp_robot, z_grasp_robot)
    x_grasp_robot /= (np.linalg.norm(x_grasp_robot) + 1e-9)

    R_grasp_robot = np.stack([x_grasp_robot, y_grasp_robot, z_grasp_robot], axis=1)

    if SCIPY_OK:
        quat_robot = R.from_matrix(R_grasp_robot).as_quat()
    else:
        quat_robot = rotmat_to_quat(R_grasp_robot)

    return position_robot, quat_robot


# =============== 稳定器 (StablePicker) ===============
class StablePicker:
    def __init__(self):
        self.display = None
        self.pending = None
        self.pending_count = 0
        self.miss_count = 0

    def update(self, candidate):
        if candidate is None:
            self.miss_count += 1
            if self.display and self.miss_count <= HANG_FRAMES:
                return self.display, False
            self.display = None
            self.pending = None
            self.pending_count = 0
            return None, False

        self.miss_count = 0

        # 平滑更新逻辑
        if self.display is None:
            if self.pending is None or mask_iou(self.pending['mask'], candidate['mask']) < IOU_SAME:
                self.pending = candidate
                self.pending_count = 1
            else:
                self.pending_count += 1
                self.pending['pt']    = smooth_point(self.pending.get('pt'), candidate['pt'])
                self.pending['angle'] = smooth_angle_180(self.pending.get('angle'), candidate['angle'])
                self.pending['conf']  = candidate['conf']
                self.pending['cls']   = candidate['cls']
                self.pending['name']  = candidate['name']

            if self.pending_count >= STABLE_FRAMES and candidate['conf'] >= CONF_ON:
                self.display = dict(self.pending)
                return self.display, True
            return None, False

        if mask_iou(self.display['mask'], candidate['mask']) > IOU_SAME or \
           candidate['conf'] >= max(CONF_ON, self.display['conf'] * SWITCH_RATIO):
            self.display['mask']   = candidate['mask']
            self.display['conf']   = candidate['conf']
            self.display['rect']   = candidate['rect']
            self.display['w_rect'] = candidate['w_rect']
            self.display['h_rect'] = candidate['h_rect']
            self.display['pt']     = smooth_point(self.display.get('pt'), candidate['pt'])
            self.display['angle']  = smooth_angle_180(self.display.get('angle'), candidate['angle'])
            self.display['cls']    = candidate['cls']
            self.display['name']   = candidate['name']
            return self.display, False

        # Reset pending if conflict
        if self.pending is None or mask_iou(self.pending['mask'], candidate['mask']) < IOU_SAME:
            self.pending = candidate
            self.pending_count = 1
        else:
            self.pending_count += 1
            self.pending['pt']    = smooth_point(self.pending.get('pt'), candidate['pt'])
            self.pending['angle'] = smooth_angle_180(self.pending.get('angle'), candidate['angle'])
            self.pending['conf']  = candidate['conf']
            self.pending['cls']   = candidate['cls']
            self.pending['name']  = candidate['name']

        if (self.pending_count >= STABLE_FRAMES and candidate['conf'] >= CONF_ON) or \
           (candidate['conf'] >= self.display['conf'] * SWITCH_RATIO):
            self.display = dict(self.pending)
            return self.display, True

        if self.display['conf'] >= CONF_OFF:
            return self.display, False

        return None, False


# =============== 主流程 ===============
def main():
    if not os.path.exists(MODEL_PATH):
        print(f"错误：找不到模型：{MODEL_PATH}")
        return

    try:
        model = YOLO(MODEL_PATH).to("cpu")
    except Exception as e:
        print("错误：YOLO 模型加载失败：", e)
        return

    print("正在初始化 RealSense 相机...")
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, 30)

    try:
        profile = pipeline.start(config)
    except Exception as e:
        print(f"错误：无法启动 RealSense 相机: {e}")
        return

    align = rs.align(rs.stream.color)

    try:
        intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
        global FX, FY, CX, CY
        FX, FY = intr.fx, intr.fy
        CX, CY = intr.ppx, intr.ppy
        print(f"相机内参: FX={FX:.1f}, FY={FY:.1f}, CX={CX:.1f}, CY={CY:.1f}")
    except Exception:
        pass

    print("✅ 实时检测开始（按 q 退出）")
    picker = StablePicker()
    frame_idx = 0

    try:
        while True:
            frames = pipeline.wait_for_frames()
            aligned_frames = align.process(frames)
            aligned_depth_frame = aligned_frames.get_depth_frame()
            color_frame = aligned_frames.get_color_frame()
            if not aligned_depth_frame or not color_frame:
                continue

            frame = np.asanyarray(color_frame.get_data())
            frame_idx += 1
            canvas = frame.copy()

            # ========= 渲染逻辑 (非检测帧) =========
            if frame_idx % YOLO_PROCESS_SKIP_FRAMES != 0:
                disp = picker.display
                if disp is not None:
                    m = disp['mask']
                    if m.shape != canvas.shape[:2]:
                        m = cv2.resize(m.astype(np.uint8)*255, (canvas.shape[1], canvas.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
                    
                    # 绘制 Mask
                    overlay = canvas.copy()
                    overlay[m > 0] = [0, 255, 0]
                    canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)
                    
                    # 绘制外接矩形
                    if disp['rect'] is not None:
                        box = cv2.boxPoints(disp['rect'])
                        box = np.int32(np.rint(box))
                        cv2.drawContours(canvas, [box], 0, (0, 255, 255), 1)

                    # 绘制抓取点和坐标轴
                    u, v = disp['pt']
                    cv2.circle(canvas, (u, v), 6, (255, 255, 255), -1) # 白底
                    cv2.circle(canvas, (u, v), 4, (0, 0, 255), -1)     # 红心
                    
                    # 绘制主轴线（长轴）
                    L = int(max(disp['w_rect'], disp['h_rect']) / 1.5)
                    y_rad = math.radians(disp['angle'])
                    x_rad = y_rad + math.pi / 2
                    
                    # 绿色 Y 轴（沿着工具长轴）
                    cv2.arrowedLine(canvas, (u, v), 
                                    (int(u + L * math.cos(y_rad)), int(v + L * math.sin(y_rad))),
                                    (0, 255, 0), 2, cv2.LINE_AA, 0, 0.3)
                    # 红色 X 轴（垂直于长轴，抓取方向）
                    cv2.arrowedLine(canvas, (u, v),
                                    (int(u + (L/2) * math.cos(x_rad)), int(v + (L/2) * math.sin(x_rad))),
                                    (0, 0, 255), 2, cv2.LINE_AA, 0, 0.3)

                    cv2.putText(canvas, f"{disp['name']}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                else:
                    cv2.putText(canvas, "Stabilizing...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
                
                cv2.imshow("Live Grasp", canvas)
                if cv2.waitKey(1) & 0xFF == ord('q'): break
                continue

            # ========= YOLO 推理 =========
            res = model(frame, verbose=False, conf=CONF_THR, iou=IOU_THR)

            if len(res) == 0 or res[0].masks is None or res[0].boxes is None \
               or len(res[0].masks) == 0:
                disp, _ = picker.update(None)
                if disp is not None:
                     # 丢失目标时的渲染 (保持最后一帧)
                     u, v = disp['pt']
                     cv2.circle(canvas, (u, v), 5, (0, 255, 255), -1)
                     cv2.putText(canvas, "HOLD", (u+10, v), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                else:
                    cv2.putText(canvas, "No object", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                
                cv2.imshow("Live Grasp", canvas)
                if cv2.waitKey(1) & 0xFF == ord('q'): break
                continue

            # 处理检测结果
            masks = res[0].masks.data.cpu().numpy()
            boxes = res[0].boxes
            confs = boxes.conf.cpu().numpy()
            clses = boxes.cls.cpu().numpy().astype(int)

            k = int(np.argmax(confs))
            mask = masks[k].astype(bool)
            conf = float(confs[k])
            cls_idx = int(clses[k])
            name = model.names.get(cls_idx, str(cls_idx)) if hasattr(model, 'names') else str(cls_idx)

            # ======== 核心：先算角度，再算约束点 ========
            
            # 1. 计算角度
            # 我们需要平滑这个角度，因为它决定了直线的斜率
            # 如果之前有稳定角度，可以用来辅助，但为了严格约束，我们这里主要依赖当前帧 PCA
            raw_angle = pca_major_axis_angle(mask)
            
            if raw_angle is None:
                grasp_uv = None
                angle_deg = None
                rect_vis = None
            else:
                # 2. 根据角度，计算【轴线几何中点】
                grasp_uv = get_axis_constrained_grasp_point(mask, raw_angle)
                
                # 3. 后处理角度和平滑
                prev_ang = picker.display['angle'] if picker.display else None
                angle_deg = smooth_angle_180(prev_ang, raw_angle, EMA_ALPHA)
                
                # 计算外接矩形用于显示
                mask_u8 = (mask.astype(np.uint8)) * 255
                cnts, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                if cnts:
                    rect_vis = cv2.minAreaRect(max(cnts, key=cv2.contourArea))
                    (_, _), (w_rect, h_rect), _ = rect_vis
                else:
                    rect_vis = None
                    w_rect, h_rect = 10.0, 10.0

            # 更新稳定器
            candidate = None
            if grasp_uv is not None:
                candidate = {
                    'mask': mask, 'conf': conf, 'pt': grasp_uv, 'angle': angle_deg,
                    'rect': rect_vis, 'w_rect': float(w_rect), 'h_rect': float(h_rect),
                    'cls': cls_idx, 'name': name
                }
            
            disp, changed = picker.update(candidate)

            # ========= 渲染 + 输出位姿 =========
            if disp is not None:
                # (渲染代码同上，略微重复以保证逻辑完整)
                m = disp['mask']
                if m.shape != canvas.shape[:2]:
                    m = cv2.resize(m.astype(np.uint8)*255, (canvas.shape[1], canvas.shape[0]), interpolation=cv2.INTER_NEAREST).astype(bool)
                
                overlay = canvas.copy()
                overlay[m > 0] = [0, 255, 0]
                canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)

                u, v = disp['pt']
                # 画出强制约束的中心点
                cv2.circle(canvas, (u, v), 6, (255, 255, 255), -1)
                cv2.circle(canvas, (u, v), 4, (0, 0, 255), -1)

                L = int(max(disp['w_rect'], disp['h_rect']) / 1.5)
                y_rad = math.radians(disp['angle'])
                x_rad = y_rad + math.pi / 2
                
                cv2.arrowedLine(canvas, (u, v), 
                                (int(u + L * math.cos(y_rad)), int(v + L * math.sin(y_rad))),
                                (0, 255, 0), 2, cv2.LINE_AA, 0, 0.3)
                cv2.putText(canvas, f"{disp['name']}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

                # 计算位姿
                pt_u, pt_v = disp['pt']
                real_depth = aligned_depth_frame.get_distance(pt_u, pt_v)
                final_depth = DEFAULT_DEPTH_Zc if (real_depth <= 0 or real_depth > 3.0) else real_depth

                position_robot, quat_robot = compute_grasp_pose_in_robot(
                    pt_u, pt_v, disp['angle'], final_depth, T_CAMERA_TO_ROBOT
                )
                Xr, Yr, Zr = position_robot

                if changed:
                    print(f"Target: {disp['name']}")
                    print("pose: {")
                    print(f"  position: {{x: {Xr:.3f}, y: {Yr:.3f}, z: {Zr:.3f}}},")
                    print(f"  orientation: {{x: {quat_robot[0]:.3f}, y: {quat_robot[1]:.3f}, z: {quat_robot[2]:.3f}, w: {quat_robot[3]:.3f}}}")
                    print("}")

            else:
                cv2.putText(canvas, "Stabilizing...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            cv2.imshow("Live Grasp", canvas)
            if cv2.waitKey(1) & 0xFF == ord('q'): break

    finally:
        pipeline.stop()
        cv2.destroyAllWindows()

if __name__ == '__main__':
    main()
