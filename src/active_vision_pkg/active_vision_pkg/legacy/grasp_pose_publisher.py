#!/usr/bin/env python3
import os
import math
import numpy as np
import cv2
import torch

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import Bool

from ultralytics import YOLO
import pyrealsense2 as rs

try:
    from scipy.spatial.transform import Rotation as R
    SCIPY_OK = True
except Exception:
    SCIPY_OK = False

# ================== 配置 ==================
MODEL_PATH = '/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt'
FRAME_WIDTH, FRAME_HEIGHT = 640, 480
FPS = 30
CONF_THR, IOU_THR = 0.5, 0.6

DEFAULT_DEPTH_Zc = 0.60

# 由 RealSense 读取实际内参 —— 不提前定义
FX = FY = CX = CY = None


# ================== 准确的抓取点算法（来自 test11.25.py） ==================
def get_fast_grasp_pose(mask_full, bbox):
    x1, y1, x2, y2 = bbox
    h, w = mask_full.shape

    pad = 10
    x1, y1 = max(0, x1-pad), max(0, y1-pad)
    x2, y2 = min(w, x2+pad), min(h, y2+pad)

    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)

    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None, None, None
    cnt = max(contours, key=cv2.contourArea)

    if len(cnt) < 5:
        return None, None, None

    # 主轴方向 (vx,vy)
    [vx, vy, x0, y0] = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
    angle_rad = math.atan2(vy, vx)
    angle_deg = (math.degrees(angle_rad) + 180.0) % 180.0

    # 投影点
    pts = cnt.reshape(-1, 2)
    dx = pts[:, 0] - x0
    dy = pts[:, 1] - y0
    proj = dx * vx + dy * vy

    mid_proj = (np.min(proj) + np.max(proj)) / 2.0
    mid_x = x0 + mid_proj * vx
    mid_y = y0 + mid_proj * vy

    # 转为全局坐标
    gx = int(mid_x + x1)
    gy = int(mid_y + y1)

    # 如果在 mask 外，则找到最近点
    if 0 <= gy < h and 0 <= gx < w:
        if not mask_full[gy, gx]:
            ys, xs = np.where(mask_roi > 0)
            if len(xs) > 0:
                xs += x1
                ys += y1
                d = (xs - gx)**2 + (ys - gy)**2
                idx = np.argmin(d)
                gx, gy = xs[idx], ys[idx]

    # 轮廓全局坐标（用于可视化）
    cnt_global = cnt.copy()
    cnt_global[:, 0, 0] += x1
    cnt_global[:, 0, 1] += y1

    return (gx, gy), angle_deg, cnt_global


# ================== 用准确公式计算相机→机器人位姿 ==================
def compute_robot_pose(u, v, angle_deg, depth, T_ext):
    global FX, FY, CX, CY

    xc = (u - CX) * depth / FX
    yc = (v - CY) * depth / FY
    zc = depth
    P_cam = np.array([xc, yc, zc, 1.0])

    P_base = T_ext @ P_cam
    pos = P_base[:3]

    # 构造抓取姿态
    rad = math.radians(angle_deg)
    v_cam = np.array([math.cos(rad), math.sin(rad), 0.0])
    v_base = T_ext[:3, :3] @ v_cam

    z_axis = np.array([0.0, 0.0, -1.0])
    x_axis = np.array([v_base[0], v_base[1], 0.0])

    if np.linalg.norm(x_axis) < 1e-6:
        x_axis = np.array([1.0, 0.0, 0.0])
    x_axis /= np.linalg.norm(x_axis)

    y_axis = np.cross(z_axis, x_axis)
    y_axis /= np.linalg.norm(y_axis)
    x_axis = np.cross(y_axis, z_axis)

    Rmat = np.stack([x_axis, y_axis, z_axis], axis=1)

    if SCIPY_OK:
        quat = R.from_matrix(Rmat).as_quat()
    else:
        quat = np.array([0,0,0,1])

    return pos, quat


# ================== 外参（保持不变） ==================
theta = math.radians(42.0)
x_cam = np.array([0.0, -1.0, 0.0])
z_cam = np.array([math.sin(theta), 0.0, -math.cos(theta)])
y_cam = np.cross(z_cam, x_cam)
y_cam = y_cam / np.linalg.norm(y_cam)

R_cam2base = np.stack([x_cam, y_cam, z_cam], axis=1)
T_CAMERA_TO_ROBOT = np.eye(4)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam2base
T_CAMERA_TO_ROBOT[:3, 3] = np.array([0.0476, 0.0, 0.486])


# ================== ROS2 Node ==================
class GraspPosePublisher(Node):
    def __init__(self):
        super().__init__("grasp_pose_publisher")

        # 载入模型
        self.model = YOLO(MODEL_PATH)

        # RealSense
        self.pipeline = rs.pipeline()
        config = rs.config()
        config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, FPS)
        config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, FPS)

        profile = self.pipeline.start(config)

        # 关键：从相机读取真实内参（最重要校准）
        intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
        global FX, FY, CX, CY
        FX, FY, CX, CY = intr.fx, intr.fy, intr.ppx, intr.ppy
        self.get_logger().info(f"[Intrinsics] fx={FX:.1f}, fy={FY:.1f}, cx={CX:.1f}, cy={CY:.1f}")

        self.align = rs.align(rs.stream.color)

        # 状态变量
        self.stable_pt = None
        self.stable_ang = None
        self.detection_enabled = True
        self.target_name = ""

        # ROS 通信
        self.pose_pub = self.create_publisher(PoseStamped, "/yolo_grasp_pose", 10)
        self.create_subscription(Bool, "/yolo/trigger", self.trigger_callback, 10)

        # UI
        cv2.namedWindow("GraspView", cv2.WINDOW_NORMAL)
        self.get_logger().info("ROS node ready.")

        self.create_timer(1.0 / FPS, self.process_loop)

    def trigger_callback(self, msg: Bool):
        if msg.data:
            self.detection_enabled = True
            self.get_logger().info("Trigger received.")

    def process_loop(self):
        if not self.detection_enabled:
            return

        frames = self.pipeline.wait_for_frames()
        aligned = self.align.process(frames)
        depth_frame = aligned.get_depth_frame()
        color_frame = aligned.get_color_frame()

        img = np.asanyarray(color_frame.get_data())
        depth_img = np.asanyarray(depth_frame.get_data())

        # 推理
        r = self.model(img, conf=CONF_THR, iou=IOU_THR, verbose=False, retina_masks=True)[0]

        if r.masks is None:
            cv2.imshow("GraspView", img)
            cv2.waitKey(1)
            return

        boxes = r.boxes.xyxy.cpu().numpy().astype(int)
        masks = r.masks.data.cpu().numpy()
        cls_ids = r.boxes.cls.cpu().numpy().astype(int)
        confs = r.boxes.conf.cpu().numpy()

        # 选第一个（你之前的 Stack 场景就是抓 top1）
        idx = 0
        box = boxes[idx]
        cls_name = self.model.names[cls_ids[idx]]
        mask = (masks[idx] > 0.5).astype(np.uint8)

        # 准确抓取点（来自 test11.25.py）
        pt, ang, cnt = get_fast_grasp_pose(mask, box)
        if pt is None:
            return

        u, v = pt

        # 抓取方向 = 主轴 + 90°
        grasp_ang = ang 

        # 深度（完全复刻 test11.25.py）
        d = depth_frame.get_distance(u, v)
        if d <= 0.0 or d > 2.0:
            d = DEFAULT_DEPTH_Zc

        # 相机 → 腰部
        pos, quat = compute_robot_pose(u, v, grasp_ang, d, T_CAMERA_TO_ROBOT)

        # 发布
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = "torso_link"
        msg.pose.position.x = float(pos[0])
        msg.pose.position.y = float(pos[1])
        msg.pose.position.z = float(pos[2])
        msg.pose.orientation.x = float(quat[0])
        msg.pose.orientation.y = float(quat[1])
        msg.pose.orientation.z = float(quat[2])
        msg.pose.orientation.w = float(quat[3])
        self.pose_pub.publish(msg)

        # 控制台输出（严格格式）
        print(f"Target: {cls_name} | Status: PICK (Z={d:.3f})")
        print("pose: {")
        print(f"  position: {{x: {pos[0]:.3f}, y: {pos[1]:.3f}, z: {pos[2]:.3f}}},")
        print(f"  orientation: {{x: {quat[0]:.3f}, y: {quat[1]:.3f}, z: {quat[2]:.3f}, w: {quat[3]:.3f}}}")
        print("}")

        # UI
        canvas = img.copy()
        cv2.circle(canvas, (u, v), 6, (0,0,255), -1)
        cv2.putText(canvas, f"{cls_name} (ang={ang:.1f})", (u+10, v),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,255), 2)

        cv2.imshow("GraspView", canvas)
        cv2.waitKey(1)

        self.detection_enabled = False


def main(args=None):
    rclpy.init(args=args)
    node = GraspPosePublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.pipeline.stop()
        cv2.destroyAllWindows()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()

