#!/usr/bin/env python3
import os
import math
import numpy as np
import cv2
import torch

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Pose
from std_msgs.msg import Bool, Header
from active_vision_interfaces.msg import YoloGraspPose, YoloGraspPoseArray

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

FX = FY = CX = CY = None

# ================== 工具函数 ==================
def get_fast_grasp_pose(mask_full, bbox):
    x1, y1, x2, y2 = bbox
    h, w = mask_full.shape
    pad = 10
    x1, y1 = max(0, x1-pad), max(0, y1-pad)
    x2, y2 = min(w, x2+pad), min(h, y2+pad)
    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)
    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours: return None, None
    cnt = max(contours, key=cv2.contourArea)
    if len(cnt) < 5: return None, None
    [vx, vy, x0, y0] = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)
    angle_rad = math.atan2(vy, vx)
    angle_deg = (math.degrees(angle_rad) + 180.0) % 180.0
    pts = cnt.reshape(-1, 2)
    dx, dy = pts[:, 0] - x0, pts[:, 1] - y0
    proj = dx * vx + dy * vy
    mid_proj = (np.min(proj) + np.max(proj)) / 2.0
    gx, gy = int(x0 + mid_proj * vx + x1), int(y0 + mid_proj * vy + y1)
    if 0 <= gy < h and 0 <= gx < w:
        if not mask_full[gy, gx]:
            ys, xs = np.where(mask_roi > 0)
            if len(xs) > 0:
                xs += x1; ys += y1
                d = (xs - gx)**2 + (ys - gy)**2
                idx = np.argmin(d)
                gx, gy = xs[idx], ys[idx]
    return (gx, gy), angle_deg

def compute_robot_pose(u, v, angle_deg, depth, T_ext):
    global FX, FY, CX, CY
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
    Rmat = np.stack([x_axis, y_axis, z_axis], axis=1)
    quat = R.from_matrix(Rmat).as_quat() if SCIPY_OK else np.array([0,0,0,1])
    return pos, quat

# 外参定义
theta = math.radians(42.0)
x_cam = np.array([0.0, -1.0, 0.0])
z_cam = np.array([math.sin(theta), 0.0, -math.cos(theta)])
y_cam = np.cross(z_cam, x_cam); y_cam /= np.linalg.norm(y_cam)
R_cam2base = np.stack([x_cam, y_cam, z_cam], axis=1)
T_CAMERA_TO_ROBOT = np.eye(4)
T_CAMERA_TO_ROBOT[:3, :3] = R_cam2base
T_CAMERA_TO_ROBOT[:3, 3] = np.array([0.0476, 0.0, 0.486])

# ================== ROS2 Node ==================
class GraspPosePublisher(Node):
    def __init__(self):
        super().__init__("grasp_pose_publisher")
        self.model = YOLO(MODEL_PATH)
        
        self.pipeline = rs.pipeline()
        config = rs.config()
        config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, FPS)
        config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, FPS)
        profile = self.pipeline.start(config)
        
        intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()
        global FX, FY, CX, CY
        FX, FY, CX, CY = intr.fx, intr.fy, intr.ppx, intr.ppy
        self.align = rs.align(rs.stream.color)

        self.detection_enabled = True 
        
        self.pose_pub = self.create_publisher(YoloGraspPoseArray, "/yolo_grasp_poses", 10)
        self.create_subscription(Bool, "/yolo/trigger", self.trigger_callback, 10)

        cv2.namedWindow("GraspView", cv2.WINDOW_NORMAL)
        self.get_logger().info("ROS node with Multi-Object support ready.")
        self.create_timer(1.0 / FPS, self.process_loop)

    def trigger_callback(self, msg: Bool):
        if msg.data:
            self.get_logger().info("Trigger received, starting detection...")
            self.detection_enabled = True

    def process_loop(self):
        # 保持窗口响应
        cv2.waitKey(1)
        
        if not self.detection_enabled:
            return

        frames = self.pipeline.wait_for_frames()
        aligned = self.align.process(frames)
        depth_frame = aligned.get_depth_frame()
        color_frame = aligned.get_color_frame()
        if not depth_frame or not color_frame: return

        img = np.asanyarray(color_frame.get_data())
        canvas = img.copy() 
        
        results = self.model(img, conf=CONF_THR, iou=IOU_THR, verbose=False, retina_masks=True)[0]
        
        array_msg = YoloGraspPoseArray()
        array_msg.header.stamp = self.get_clock().now().to_msg()
        array_msg.header.frame_id = "torso_link"

        if results.masks is not None:
            boxes = results.boxes.xyxy.cpu().numpy().astype(int)
            cls_ids = results.boxes.cls.cpu().numpy().astype(int)
            confs = results.boxes.conf.cpu().numpy()
            masks = results.masks.data.cpu().numpy()

            for i in range(len(boxes)):
                cls_name = self.model.names[cls_ids[i]]
                mask = (masks[i] > 0.5).astype(np.uint8)

                # 1. 计算抓取点
                pt, ang = get_fast_grasp_pose(mask, boxes[i])
                if pt is None: continue
                
                d = depth_frame.get_distance(pt[0], pt[1])
                if d <= 0.0 or d > 2.0: d = DEFAULT_DEPTH_Zc

                # 2. 计算位姿
                pos, quat = compute_robot_pose(pt[0], pt[1], ang, d, T_CAMERA_TO_ROBOT)

                # 3. 构造单体消息并填充数据
                obj_pose = YoloGraspPose()
                obj_pose.object_id = int(cls_ids[i])
                obj_pose.object_name = cls_name
                obj_pose.confidence = float(confs[i])
                obj_pose.header = array_msg.header
                
                # 4. 根据分类动态定义 object_type
                if cls_name == "daobing":
                    obj_pose.object_type = "nonring"
                elif cls_name == "niezi":
                    obj_pose.object_type = "nonring"
                elif cls_name == "wanggoujian":
                    obj_pose.object_type = "ring"
                elif cls_name == "qianzi":
                    obj_pose.object_type = "nonring"
                elif cls_name == "jiandao":
                    obj_pose.object_type = "ring"
                elif cls_name == "smallniezi":
                    obj_pose.object_type = "nonring"
                elif cls_name == "lagou":
                    obj_pose.object_type = "nonring"
                elif cls_name == "wangoujian":
                    obj_pose.object_type = "ring"
                else:
                    obj_pose.object_type = "unknown"

                obj_pose.pose.position.x = float(pos[0])
                obj_pose.pose.position.y = float(pos[1])
                obj_pose.pose.position.z = float(pos[2])
                obj_pose.pose.orientation.x = float(quat[0])
                obj_pose.pose.orientation.y = float(quat[1])
                obj_pose.pose.orientation.z = float(quat[2])
                obj_pose.pose.orientation.w = float(quat[3])

                array_msg.detections.append(obj_pose)

                cv2.circle(canvas, (pt[0], pt[1]), 5, (0, 255, 0), -1)
                cv2.putText(canvas, f"{cls_name}", (pt[0], pt[1]-10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            self.pose_pub.publish(array_msg)
            self.get_logger().info(f"Published {len(array_msg.detections)} objects.")

        cv2.imshow("GraspView", canvas)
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
