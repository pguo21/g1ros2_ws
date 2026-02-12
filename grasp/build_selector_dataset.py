import os
import csv
import cv2
import numpy as np
from ultralytics import YOLO

# ================== 配置区域 ==================
# YOLO 分割模型
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"

# 原始图片所在目录（和你标注时用的 IMG_DIR 一致）
IMG_DIR = "/home/ntu/g1ros2_ws/grasp/images"

# 你刚刚生成好的 selector CSV
SELECTOR_CSV = "/home/ntu/g1ros2_ws/grasp/selector_labels.csv"

# 输出的数据集目录
OUT_ROOT = "/home/ntu/g1ros2_ws/grasp/selector_dataset"
OUT_IMG_DIR = os.path.join(OUT_ROOT, "images")
OUT_LABEL_CSV = os.path.join(OUT_ROOT, "labels.csv")

# patch 大小（训练 selector 网络的输入）
PATCH_SIZE = 160

# YOLO 推理参数
CONF_THRES = 0.4
IOU_THRES = 0.5
# =============================================


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def compute_centroid(mask_uint8: np.ndarray):
    """几何质心（蓝点）"""
    M = cv2.moments(mask_uint8)
    if M["m00"] == 0:
        return None
    cx = M["m10"] / M["m00"]
    cy = M["m01"] / M["m00"]
    return float(cx), float(cy)


def compute_dt_center(mask_uint8: np.ndarray):
    """DT 中心（红点）"""
    bin_mask = (mask_uint8 > 0).astype(np.uint8)
    if bin_mask.sum() == 0:
        return None
    dist = cv2.distanceTransform(bin_mask, distanceType=cv2.DIST_L2, maskSize=5)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(dist)
    gx, gy = max_loc  # (x, y)
    return float(gx), float(gy)


def crop_patch_around_point(img, cx, cy, patch_size):
    """以 (cx, cy) 为中心裁一个正方形 patch，边缘做截断 + resize"""
    h, w = img.shape[:2]
    cx = int(round(cx))
    cy = int(round(cy))
    half = patch_size // 2

    x1 = cx - half
    x2 = cx + half
    y1 = cy - half
    y2 = cy + half

    x1 = max(0, x1)
    y1 = max(0, y1)
    x2 = min(w, x2)
    y2 = min(h, y2)

    patch = img[y1:y2, x1:x2, :]
    patch = cv2.resize(patch, (patch_size, patch_size), interpolation=cv2.INTER_LINEAR)
    return patch


def main():
    ensure_dir(OUT_ROOT)
    ensure_dir(OUT_IMG_DIR)

    # 1. 读 selector_labels.csv
    with open(SELECTOR_CSV, "r", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("⚠️ selector_labels.csv 为空，先去标一点数据再来跑。")
        return

    # 2. 按 image_name 分组（同一张图只跑一次 YOLO）
    from collections import defaultdict
    img_to_rows = defaultdict(list)
    for r in rows:
        img_to_rows[r["image_name"]].append(r)

    # 3. 准备 YOLO 模型
    model = YOLO(MODEL_PATH)

    # 4. 准备输出 CSV
    out_fields = [
        "patch_name",
        "image_name",
        "instance_id",
        "class_id",
        "Cx", "Cy",   # 几何质心
        "Gx", "Gy",   # DT 中心
        "Hx", "Hy"    # 人类标注点
    ]
    out_file_exists = os.path.exists(OUT_LABEL_CSV)
    out_f = open(OUT_LABEL_CSV, "a", newline="")
    writer = csv.DictWriter(out_f, fieldnames=out_fields)
    if not out_file_exists:
        writer.writeheader()

    sample_idx = 0

    # 5. 遍历每张图
    for img_name, row_list in img_to_rows.items():
        img_path = os.path.join(IMG_DIR, img_name)
        if not os.path.exists(img_path):
            print(f"⚠️ 图片不存在: {img_path}，整张图相关标注跳过。")
            continue

        img = cv2.imread(img_path)
        if img is None:
            print(f"⚠️ 无法读取图片: {img_path}，整张图相关标注跳过。")
            continue

        h, w = img.shape[:2]
        print(f"\n>>> 处理图片: {img_name} ({w}x{h}), 有 {len(row_list)} 个标注实例")

        # YOLO 推理一次
        results = model(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
        res = results[0]

        if res.boxes is None or len(res.boxes) == 0:
            print(f"⚠️ 此图 YOLO 无检测结果，整张图相关标注跳过。")
            continue

        boxes = res.boxes.xyxy.cpu().numpy()
        clss = res.boxes.cls.cpu().numpy()

        if res.masks is None:
            print(f"⚠️ 此模型没有输出 mask（不是 seg 模型？），整张图跳过。")
            continue

        masks = res.masks.data.cpu().numpy()  # (N, Hm, Wm)

        # 把 mask resize 到原图大小，方便后面重复用
        resized_masks = []
        for i in range(masks.shape[0]):
            mask_i = masks[i]
            mask_resized = cv2.resize(mask_i, (w, h), interpolation=cv2.INTER_NEAREST)
            mask_uint8 = (mask_resized > 0.5).astype(np.uint8) * 255
            resized_masks.append(mask_uint8)
        resized_masks = np.stack(resized_masks, axis=0)  # (N, H, W)

        # 6. 遍历这一张图里你标注过的所有实例
        for r in row_list:
            inst_id = int(r["instance_id"])
            class_id = r["class_id"]
            Hx = float(r["x_h"])
            Hy = float(r["y_h"])

            if inst_id < 0 or inst_id >= len(boxes):
                print(f"  ⚠️ instance_id={inst_id} 超出 YOLO 检测数量，跳过这个标注。")
                continue

            mask_uint8 = resized_masks[inst_id]

            # 几何质心 C
            centroid = compute_centroid(mask_uint8)
            if centroid is None:
                print(f"  ⚠️ 实例 {inst_id} 无有效几何质心，跳过这个标注。")
                continue
            Cx, Cy = centroid

            # DT 中心 G
            dt_center = compute_dt_center(mask_uint8)
            if dt_center is None:
                print(f"  ⚠️ 实例 {inst_id} 无有效 DT 中心，跳过这个标注。")
                continue
            Gx, Gy = dt_center

            # 裁 patch（这里以 C 为中心，你也可以改成以 H 或 (C,G) 的中点）
            patch = crop_patch_around_point(img, Cx, Cy, PATCH_SIZE)
            patch_name = f"patch_{sample_idx:05d}.png"
            patch_path = os.path.join(OUT_IMG_DIR, patch_name)
            cv2.imwrite(patch_path, patch)

            # 写入一行标签
            writer.writerow({
                "patch_name": patch_name,
                "image_name": img_name,
                "instance_id": inst_id,
                "class_id": class_id,
                "Cx": Cx, "Cy": Cy,
                "Gx": Gx, "Gy": Gy,
                "Hx": Hx, "Hy": Hy
            })
            sample_idx += 1

            print(f"  ✅ 样本 {sample_idx}: {patch_name}, inst={inst_id}, "
                  f"class={class_id}, C=({Cx:.1f},{Cy:.1f}), "
                  f"G=({Gx:.1f},{Gy:.1f}), H=({Hx:.1f},{Hy:.1f})")

    out_f.close()
    print("\n🎉 selector_dataset 构建完成!")
    print(f"  patch 数量: {sample_idx}")
    print(f"  patch 目录: {OUT_IMG_DIR}")
    print(f"  标签 CSV:   {OUT_LABEL_CSV}")


if __name__ == "__main__":
    main()
