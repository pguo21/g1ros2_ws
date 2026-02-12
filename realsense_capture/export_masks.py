#!/usr/bin/env python3
import os
import cv2
import glob
import numpy as np
from ultralytics import YOLO

# ============ 配置 ============
YOLO_WEIGHT = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"
IMAGE_DIR   = "/home/ntu/g1ros2_ws/images"      # 存放原始图片
OUT_DIR     = "/home/ntu/g1ros2_ws/templates"   # 模板保存目录
CONF_THRES  = 0.5

# 你可以设置前缀 (如 "scissors_")，若不需要就设为 "" 表示处理所有
PREFIX = ""

os.makedirs(OUT_DIR, exist_ok=True)

# 初始化模型
model = YOLO(YOLO_WEIGHT)

# 遍历文件夹 (支持前缀筛选)
pattern = os.path.join(IMAGE_DIR, f"{PREFIX}*.jpg") if PREFIX else os.path.join(IMAGE_DIR, "*.jpg")
image_files = glob.glob(pattern)

print(f"📂 共找到 {len(image_files)} 张图片 (前缀='{PREFIX}')")

for idx, path in enumerate(sorted(image_files)):
    fname = os.path.basename(path)
    results = model(path, conf=CONF_THRES, verbose=False)
    result = results[0]

    if result.masks is None:
        print(f"⚠️ {fname}: 没有检测到器械")
        continue

    masks = result.masks.data.cpu().numpy()
    classes = result.boxes.cls.cpu().numpy()

    for i, mask in enumerate(masks):
        cls_id = int(classes[i])
        tool_name = model.names[cls_id]  # 类别名

        # 转成黑白 mask
        binary = (mask > 0.5).astype(np.uint8) * 255

        # ========== 改动：输出文件名用 类别名 + 类别编码 + 序号 ==========
        out_name = f"{tool_name}_{cls_id}_{i+1}.png"
        out_path = os.path.join(OUT_DIR, out_name)

        cv2.imwrite(out_path, binary)
        print(f"✅ 保存模板: {out_path}")

