#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
capture-for-grasping-stable-randomlock.py
改进版：YOLOv8-Seg 稳定抓取点生成（置信度接近时随机锁定一个目标）
"""

import pyrealsense2 as rs
import numpy as np
import cv2
import torch
from ultralytics import YOLO
import time
import random

# ============ 参数配置 ============
YOLO_WEIGHT = "/home/ntu/g1ros2_ws/realsense_capture/dataset/runs/segment/train2/weights/best.pt"
CONF_THRES = 0.0           # YOLO检测置信度阈值
AREA_MIN = 200             # mask最小面积
ALPHA_SMOOTH = 0.3         # 平滑系数
DEPTH_SCALE = 0.001        # D435i深度单位 -> 米
CONF_DIFF_LOCK = 0.05      # 两目标置信度差小于此值 → 随机锁定目标
LOCK_DURATION = 3.0        # 锁定时间 (秒)

# ============ 初始化 YOLO 模型 ============
device = 'cuda' if torch.cuda.is_available() else 'cpu'
model = YOLO(YOLO_WEIGHT)

# ============ RealSense 初始化 ============
pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
profile = pipeline.start(config)
depth_sensor = profile.get_device().first_depth_sensor()
depth_scale = depth_sensor.get_depth_scale()
align_to = rs.stream.color
align = rs.align(align_to)

# ============ 平滑参数 ============
prev_point = None
prev_depth = None
locked_idx = None
lock_start_time = 0

print("✅ YOLOv8 稳定抓取点系统已启动（随机锁定相似置信度目标）")

try:
    while True:
        frames = pipeline.wait_for_frames()
        aligned_frames = align.process(frames)
        color_frame = aligned_frames.get_color_frame()
        depth_frame = aligned_frames.get_depth_frame()
        if not color_frame or not depth_frame:
            continue

        color_image = np.asanyarray(color_frame.get_data())
        depth_image = np.asanyarray(depth_frame.get_data())

        # YOLO 推理
        results = model.predict(color_image, conf=CONF_THRES, verbose=False)
        masks = results[0].masks
        boxes = results[0].boxes

        if masks is None or len(masks.data) == 0:
            cv2.imshow("Stable Grasp", color_image)
            if cv2.waitKey(1) == ord('q'):
                break
            continue

        confs = boxes.conf.cpu().numpy()
        cls_ids = boxes.cls.cpu().numpy().astype(int)

        # ---- Step 1: 选出两个置信度最高的目标 ----
        sorted_idx = np.argsort(confs)[::-1]  # 从高到低
        best_idx = sorted_idx[0]
        second_idx = sorted_idx[1] if len(sorted_idx) > 1 else None

        # ---- Step 2: 若两者置信度相似，则随机锁定一个 ----
        current_time = time.time()
        if second_idx is not None and abs(confs[best_idx] - confs[second_idx]) < CONF_DIFF_LOCK:
            if locked_idx is None or (current_time - lock_start_time > LOCK_DURATION):
                locked_idx = random.choice([best_idx, second_idx])
                lock_start_time = current_time
        else:
            locked_idx = best_idx

        best_conf = confs[locked_idx]
        best_mask = masks.data[locked_idx].cpu().numpy()
        best_cls = model.names[cls_ids[locked_idx]]

        area = best_mask.sum()
        if area < AREA_MIN:
            continue

        # 获取mask质心
        ys, xs = np.where(best_mask > 0)
        if len(xs) == 0 or len(ys) == 0:
            continue
        u, v = int(xs.mean()), int(ys.mean())
        depth = depth_image[v, u] * depth_scale

        # 平滑深度
        if prev_depth is None:
            smooth_depth = depth
        else:
            smooth_depth = prev_depth * (1 - ALPHA_SMOOTH) + depth * ALPHA_SMOOTH
        prev_depth = smooth_depth

        # 像素转相机坐标
        fx, fy = 615.0, 615.0
        cx, cy = 320.0, 240.0
        X = (u - cx) * smooth_depth / fx
        Y = (v - cy) * smooth_depth / fy
        Z = smooth_depth

        current_point = np.array([X, Y, Z])
        if prev_point is None:
            smooth_point = current_point
        else:
            smooth_point = prev_point * (1 - ALPHA_SMOOTH) + current_point * ALPHA_SMOOTH
        prev_point = smooth_point
        Xr, Yr, Zr = smooth_point

        # 可视化
        mask_vis = (best_mask * 255).astype(np.uint8)
        color_mask = cv2.applyColorMap(mask_vis, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(color_image, 0.6, color_mask, 0.4, 0)
        cv2.circle(overlay, (u, v), 5, (0, 255, 0), -1)
        cv2.putText(overlay, f"{best_cls} ({best_conf:.2f})", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.putText(overlay, f"X={Xr:.3f} Y={Yr:.3f} Z={Zr:.3f}", (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

        cv2.imshow("Stable Grasp", overlay)
        print(f"🎯 当前抓取目标: {best_cls}, 置信度={best_conf:.2f}, 坐标=({Xr:.3f}, {Yr:.3f}, {Zr:.3f})")

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

finally:
    pipeline.stop()
    cv2.destroyAllWindows()
    print("🛑 已安全退出程序。")

