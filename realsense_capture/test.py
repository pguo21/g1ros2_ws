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

# RealSense 输出分辨率（与 realsense-viewer 保持一致）
FRAME_WIDTH, FRAME_HEIGHT = 640, 480

YOLO_PROCESS_SKIP_FRAMES = 3
CONF_THR, IOU_THR = 0.5, 0.7

# 相机内参（程序启动后会从 RealSense 动态覆盖）
FX, FY = 610.0, 610.0
CX, CY = 320.0, 240.0

# 默认深度，当深度图在抓取点处无效时（单位：米）
DEFAULT_DEPTH_Zc = 0.60

# ======================================================
# 相机外参：相机坐标系 → 腰部基座坐标系（Robot Base）
# ------------------------------------------------------
# 真实基准坐标：
#   Robot Base:
#       X_base: 朝前
#       Y_base: 向左
#       Z_base: 垂直向上
#
#   Camera:
#       X_cam: 水平向右（在 base 中是 -Y_base）
#       Z_cam: 与向下的 -Z_base 夹角 42°，方向朝前下方（在 XZ 平面内，前 + 下）
#
#   相机物理位置（以腰部基座为原点）：
#       P_cam_in_base = (0.0476, 0.0, 0.486)  [m]
# ======================================================

theta_deg = 42.0
theta_rad = math.radians(theta_deg)

# 在腰部基座坐标系下表示相机坐标轴
# X_cam：右 = -Y_base
x_cam_in_base = np.array([0.0, -1.0, 0.0], dtype=float)

# Z_cam：在 XZ 平面、前下方，距 “向下的 -Z_base” 为 42°
# 即：Z_cam = (sinθ, 0, -cosθ)
z_cam_in_base = np.array(
    [math.sin(theta_rad), 0.0, -math.cos(theta_rad)],
    dtype=float
)

# 用右手系确定 Y_cam，使 X_cam × Y_cam = Z_cam
y_cam_in_base = np.cross(z_cam_in_base, x_cam_in_base)
y_cam_in_base /= (np.linalg.norm(y_cam_in_base) + 1e-9)

# 旋转矩阵：列向量分别是相机坐标系 x,y,z 在 base 中的表示
R_cam_to_robot = np.stack(
    [x_cam_in_base,
     y_cam_in_base,
     z_cam_in_base],
    axis=1
)

# 齐次变换矩阵：Camera → Robot Base
T_CAMERA_TO_ROBOT = np.eye(4, dtype=float)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam_to_robot
T_CAMERA_TO_ROBOT[:3,  3] = np.array([0.0476, 0.0, 0.486], dtype=float)

# —— 稳态/可视化参数 —— 
STABLE_FRAMES   = 3
HANG_FRAMES     = 12
IOU_SAME        = 0.30
CONF_ON         = 0.35
CONF_OFF        = 0.20
SWITCH_RATIO    = 1.25
EMA_ALPHA       = 0.6
USE_WEIGHTED_PCA = True
ERODE_CORE_ITERS = 1
FPS_EMA_ALPHA    = 0.20


# =============== 工具函数 ===============
def mask_iou(a_bool, b_bool):
    inter = np.logical_and(a_bool, b_bool).sum()
    union = np.logical_or(a_bool,  b_bool).sum()
    return float(inter) / (float(union) + 1e-6)


def smooth_point(prev, new, alpha=EMA_ALPHA):
    if prev is None:
        return new
    return (int(alpha*new[0] + (1-alpha)*prev[0]),
            int(alpha*new[1] + (1-alpha)*prev[1]))


def smooth_angle_180(prev_deg, new_deg, alpha=EMA_ALPHA):
    if prev_deg is None:
        return new_deg % 180.0
    pr = math.radians(prev_deg * 2.0)
    nr = math.radians(new_deg * 2.0)
    sx = (1-alpha)*math.cos(pr) + alpha*math.cos(nr)
    sy = (1-alpha)*math.sin(pr) + alpha*math.sin(nr)
    ang2 = math.degrees(math.atan2(sy, sx)) % 360.0
    return (ang2 / 2.0) % 180.0


def medial_point(mask_bool):
    m = mask_bool.astype(np.uint8)
    if ERODE_CORE_ITERS > 0:
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        core = cv2.erode(m, k, iterations=ERODE_CORE_ITERS)
        src = core if core.any() else m
    else:
        src = m
    if src.sum() == 0:
        return None
    dist = cv2.distanceTransform(src, cv2.DIST_L2, 3)
    py, px = np.unravel_index(np.argmax(dist), dist.shape)
    return int(px), int(py)


def pca_major_axis_angle(mask_bool):
    ys, xs = np.where(mask_bool)
    if xs.size < 5:
        return None
    pts = np.column_stack([xs.astype(np.float32), ys.astype(np.float32)])
    if USE_WEIGHTED_PCA:
        m = mask_bool.astype(np.uint8)
        if ERODE_CORE_ITERS > 0 and m.any():
            k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
            m = cv2.erode(m, k, iterations=ERODE_CORE_ITERS)
        dt = cv2.distanceTransform(m, cv2.DIST_L2, 3).astype(np.float32)
        w = dt[ys, xs]
        if w.max() > 0:
            w = (w / (w.max() + 1e-6))**2 + 1e-3
        else:
            w = np.ones_like(xs, dtype=np.float32)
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


def orientation_from_mask(mask_bool, prev_angle=None):
    ang = pca_major_axis_angle(mask_bool)
    if ang is None:
        return None, None
    ang = smooth_angle_180(prev_angle, ang, EMA_ALPHA) if prev_angle is not None else ang
    rect = None
    mask_u8 = (mask_bool.astype(np.uint8)) * 255
    cnts, _ = cv2.findContours(mask_u8, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if cnts:
        rect = cv2.minAreaRect(max(cnts, key=cv2.contourArea))
    return ang, rect


def rotmat_to_quat(Rm):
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


# =============== 抓取姿态（z 轴对齐 Robot Z）的计算 ===============
def compute_grasp_pose_in_robot(u, v, angle_deg, depth_val, T_cam_to_robot):
    """
    输入：
        u, v        : 抓取点像素坐标
        angle_deg   : 在图像中的主轴角度（0~180°）
        depth_val   : 抓取点深度（米）
        T_cam_to_robot : 4x4 外参矩阵（相机 → 腰部基座）

    输出：
        position_robot : (Xr, Yr, Zr)
        quat_robot     : (qx, qy, qz, qw)
                         —— 其中抓取坐标系的 z 轴严格对齐 Robot Z = [0,0,1]
    """

    # -------- 1. 像素 → 相机坐标系中的 3D 点 --------
    Xc = (u - CX) * depth_val / FX
    Yc = (v - CY) * depth_val / FY
    Zc = depth_val

    # 相机系下的点（齐次）
    P_c_homo = np.array([Xc, Yc, Zc, 1.0], dtype=float)

    # -------- 2. 相机系 → 腰部基座坐标系（位置变换）--------
    P_r_homo = T_cam_to_robot @ P_c_homo
    Xr, Yr, Zr = P_r_homo[:3]
    position_robot = (Xr, Yr, Zr)

    # -------- 3. 在“机器人系”里构造抓取姿态 --------
    # 目标要求：z_grasp_robot = [0, 0, 1] （垂直地面、与机器人 Z 同向）
    z_grasp_robot = np.array([0.0, 0.0, -1.0], dtype=float)

    # (1) 在“相机坐标系”里，根据 angle_deg 构造一个平面内方向向量
    #     与之前 compute_pose_camera 里 y_cam 的方向一致：在图像平面中的主轴方向
    dir_cam = np.array([
        math.cos(math.radians(angle_deg)),
        math.sin(math.radians(angle_deg)),
        0.0
    ], dtype=float)
    dir_cam /= (np.linalg.norm(dir_cam) + 1e-9)

    # (2) 把这个方向从“相机系”旋转到“机器人腰部系”
    R_cam_to_robot_local = T_cam_to_robot[:3, :3]
    dir_robot = R_cam_to_robot_local @ dir_cam  # 现在是 Robot Base 下的方向（可能有一点 z 分量）

    # (3) 只取水平面的分量（投影到 X-Y 平面），作为抓取坐标系的 x 轴方向
    dir_xy = np.array([dir_robot[0], dir_robot[1], 0.0], dtype=float)
    if np.linalg.norm(dir_xy) < 1e-6:
        # 极端情况兜底：如果几乎没有水平分量，就强制指向 X 轴正方向
        dir_xy = np.array([1.0, 0.0, 0.0], dtype=float)
    x_grasp_robot = dir_xy / np.linalg.norm(dir_xy)

    # (4) 用右手系求 y 轴：保证 x × y = z
    y_grasp_robot = np.cross(z_grasp_robot, x_grasp_robot)
    y_grasp_robot /= (np.linalg.norm(y_grasp_robot) + 1e-9)

    # 再重新正交一下（稳一手）
    x_grasp_robot = np.cross(y_grasp_robot, z_grasp_robot)
    x_grasp_robot /= (np.linalg.norm(x_grasp_robot) + 1e-9)

    # -------- 4. 组合成旋转矩阵，并转为四元数 --------
    R_grasp_robot = np.stack(
        [x_grasp_robot, y_grasp_robot, z_grasp_robot],
        axis=1  # 每一列是一根坐标轴
    )

    if SCIPY_OK:
        quat_robot = R.from_matrix(R_grasp_robot).as_quat()  # [qx, qy, qz, qw]
    else:
        quat_robot = rotmat_to_quat(R_grasp_robot)

    return position_robot, quat_robot


# =============== 稳定目标选择器 ===============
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

        # 当前没有已经稳定的 display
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

        # 已有 display 时，检查是否继续跟踪 / 切换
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

        # 作为 pending 候选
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

    # ================= RealSense 初始化 =================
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

    # 动态获取内参
    try:
        intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
        global FX, FY, CX, CY
        FX, FY = intr.fx, intr.fy
        CX, CY = intr.ppx, intr.ppy
        print(f"相机内参已获取: FX={FX:.1f}, FY={FY:.1f}, CX={CX:.1f}, CY={CY:.1f}")
    except Exception:
        print("警告：无法获取内参，将使用默认值。")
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

            # ========= 非推理帧：只做渲染 =========
            if frame_idx % YOLO_PROCESS_SKIP_FRAMES != 0:
                disp = picker.display
                if disp is not None:
                    m = disp['mask']
                    # 确保掩码尺寸与当前帧一致
                    if m.shape != canvas.shape[:2]:
                        m = cv2.resize(
                            m.astype(np.uint8) * 255,
                            (canvas.shape[1], canvas.shape[0]),
                            interpolation=cv2.INTER_NEAREST
                        ).astype(bool)

                    overlay = canvas.copy()
                    overlay[m > 0] = [0, 255, 0]
                    canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)

                    if disp['rect'] is not None:
                        box = cv2.boxPoints(disp['rect'])
                        box = np.int32(np.rint(box))
                        cv2.drawContours(canvas, [box], 0, (0, 255, 255), 2)

                    u, v = disp['pt']
                    cv2.circle(canvas, (u, v), 5, (0, 0, 255), -1)
                    L = int(min(disp['w_rect'], disp['h_rect']) / 2) + 10
                    y_rad = math.radians(disp['angle'])
                    x_rad = y_rad + math.pi / 2
                    cv2.arrowedLine(
                        canvas, (u, v),
                        (int(u + L * math.cos(x_rad)), int(v + L * math.sin(x_rad))),
                        (0, 0, 255), 2, cv2.LINE_AA, 0, 0.3
                    )
                    cv2.arrowedLine(
                        canvas, (u, v),
                        (int(u + L * math.cos(y_rad)), int(v + L * math.sin(y_rad))),
                        (0, 255, 0), 2, cv2.LINE_AA, 0, 0.3
                    )
                    cv2.putText(canvas, f"{disp['name']}  {disp['conf']:.2f}", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                else:
                    cv2.putText(canvas, "Stabilizing...", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

                cv2.imshow("Live Grasp", canvas)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            # ========= YOLO 推理帧 =========
            res = model(frame, verbose=False, conf=CONF_THR, iou=IOU_THR)

            if len(res) == 0 or res[0].masks is None or res[0].boxes is None \
               or len(res[0].masks) == 0 or len(res[0].boxes) == 0:

                disp, _ = picker.update(None)
                if disp is not None:
                    m = disp['mask']
                    if m.shape != canvas.shape[:2]:
                        m = cv2.resize(
                            m.astype(np.uint8) * 255,
                            (canvas.shape[1], canvas.shape[0]),
                            interpolation=cv2.INTER_NEAREST
                        ).astype(bool)

                    overlay = canvas.copy()
                    overlay[m > 0] = [0, 255, 0]
                    canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)

                    if disp['rect'] is not None:
                        box = cv2.boxPoints(disp['rect'])
                        box = np.int32(np.rint(box))
                        cv2.drawContours(canvas, [box], 0, (0, 255, 255), 2)

                    u, v = disp['pt']
                    cv2.circle(canvas, (u, v), 5, (0, 0, 255), -1)
                    cv2.putText(canvas, "HOLD", (u + 8, v - 8),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                else:
                    cv2.putText(canvas, "No object", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

                cv2.imshow("Live Grasp", canvas)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
                continue

            masks = res[0].masks.data.cpu().numpy()
            boxes = res[0].boxes
            confs = boxes.conf.cpu().numpy()
            clses = boxes.cls.cpu().numpy().astype(int)

            # 只选择置信度最高的实例
            k = int(np.argmax(confs))
            mask = masks[k].astype(bool)
            conf = float(confs[k])
            cls_idx = int(clses[k])
            name = model.names.get(cls_idx, str(cls_idx)) if hasattr(model, 'names') else str(cls_idx)

            # ========= 计算质心与抓取点 =========
            m_u8 = mask.astype(np.uint8) * 255
            M = cv2.moments(m_u8)
            obj_uv = None
            if M["m00"] != 0:
                obj_uv = (int(M["m10"] / M["m00"]), int(M["m01"] / M["m00"]))

            grasp_uv = medial_point(mask)
            if grasp_uv is None:
                grasp_uv = obj_uv

            angle_deg, rect_vis = orientation_from_mask(
                mask,
                prev_angle=(picker.display['angle'] if picker.display else None)
            ) if grasp_uv is not None else (None, None)

            if grasp_uv is None or angle_deg is None:
                disp, changed = picker.update(None)
            else:
                if rect_vis is not None:
                    (_, _), (w_rect, h_rect), _ = rect_vis
                else:
                    ys, xs = np.where(mask)
                    w_rect = max(1.0, xs.max() - xs.min())
                    h_rect = max(1.0, ys.max() - ys.min())
                candidate = {
                    'mask': mask, 'conf': conf, 'pt': grasp_uv, 'angle': float(angle_deg),
                    'rect': rect_vis, 'w_rect': float(w_rect), 'h_rect': float(h_rect),
                    'cls': cls_idx, 'name': name
                }
                disp, changed = picker.update(candidate)

            # ========= 渲染 + 坐标变换 =========
            if disp is not None:
                m = disp['mask']
                if m.shape != canvas.shape[:2]:
                    m = cv2.resize(
                        m.astype(np.uint8) * 255,
                        (canvas.shape[1], canvas.shape[0]),
                        interpolation=cv2.INTER_NEAREST
                    ).astype(bool)

                overlay = canvas.copy()
                overlay[m > 0] = [0, 255, 0]
                canvas = cv2.addWeighted(canvas, 0.7, overlay, 0.3, 0)

                if disp['rect'] is not None:
                    box = cv2.boxPoints(disp['rect'])
                    box = np.int32(np.rint(box))
                    cv2.drawContours(canvas, [box], 0, (0, 255, 255), 2)

                u, v = disp['pt']
                cv2.circle(canvas, (u, v), 5, (0, 0, 255), -1)
                L = int(min(disp['w_rect'], disp['h_rect']) / 2) + 10
                y_rad = math.radians(disp['angle'])
                x_rad = y_rad + math.pi / 2
                cv2.arrowedLine(
                    canvas, (u, v),
                    (int(u + L * math.cos(x_rad)), int(v + L * math.sin(x_rad))),
                    (0, 0, 255), 2, cv2.LINE_AA, 0, 0.3
                )
                cv2.arrowedLine(
                    canvas, (u, v),
                    (int(u + L * math.cos(y_rad)), int(v + L * math.sin(y_rad))),
                    (0, 255, 0), 2, cv2.LINE_AA, 0, 0.3
                )
                cv2.putText(canvas, f"{disp['name']}  {disp['conf']:.2f}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

                # ====== 深度 + 位姿计算（z 轴对齐 Robot Z） ======
                pt_u, pt_v = disp['pt']
                real_depth = aligned_depth_frame.get_distance(pt_u, pt_v)
                if real_depth <= 0 or real_depth > 3.0:
                    final_depth = DEFAULT_DEPTH_Zc
                else:
                    final_depth = real_depth

                position_robot, quat_robot = compute_grasp_pose_in_robot(
                    pt_u, pt_v, disp['angle'], final_depth, T_CAMERA_TO_ROBOT
                )
                Xr, Yr, Zr = position_robot

                if changed:
                    print(f"Target: {disp['name']}")
                    print("pose: {")
                    print(f"  position: {{x: {Xr:.3f}, y: {Yr:.3f}, z: {Zr:.3f}}},")
                    print(f"  orientation: {{x: {quat_robot[0]:.3f}, y: {quat_robot[1]:.3f}, "
                          f"z: {quat_robot[2]:.3f}, w: {quat_robot[3]:.3f}}}")
                    print("}")

            else:
                cv2.putText(canvas, "Stabilizing...", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            cv2.imshow("Live Grasp", canvas)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        pipeline.stop()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    main()

