# eval_selector.py
import os
import csv
import math

import cv2
import torch
from selector_net import SelectorNet


# 路径按你实际改
SELECTOR_ROOT = "/home/ntu/g1ros2_ws/grasp/selector_dataset"
CKPT_PATH     = "/home/ntu/g1ros2_ws/grasp/selector_ckpt/selector_net_best.pth"

PATCH_SIZE    = 160


def crop_patch_around_point(img, cx, cy, patch_size):
    h, w = img.shape[:2]
    cx = int(round(cx))
    cy = int(round(cy))
    half = patch_size // 2

    x1 = max(0, cx - half)
    y1 = max(0, cy - half)
    x2 = min(w, cx + half)
    y2 = min(h, cy + half)

    patch = img[y1:y2, x1:x2, :]
    patch = cv2.resize(patch, (patch_size, patch_size), interpolation=cv2.INTER_LINEAR)
    return patch


def main():
    label_path = os.path.join(SELECTOR_ROOT, "labels.csv")
    img_dir    = os.path.join(SELECTOR_ROOT, "images")

    # 1. 读 labels.csv
    with open(label_path, "r", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        print("labels.csv 为空")
        return

    # 收集类别
    classes = sorted(list({r["class_id"] for r in rows}))
    print("classes:", classes)

    # 2. 加载模型 + ckpt
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(CKPT_PATH, map_location=device)
    class_to_idx = ckpt["class_to_idx"]
    num_classes  = len(class_to_idx)

    model = SelectorNet(num_classes=num_classes)
    model.load_state_dict(ckpt["model_state"])
    model.to(device)
    model.eval()

    # 3. 统计误差：全局 + 按类别
    stats = {}
    for c in classes:
        stats[c] = {"n": 0, "eC": 0.0, "eG": 0.0, "eF": 0.0}

    total = {"n": 0, "eC": 0.0, "eG": 0.0, "eF": 0.0}

    for r in rows:
        patch_name = r["patch_name"]
        class_id   = r["class_id"]

        Cx = float(r["Cx"]); Cy = float(r["Cy"])
        Gx = float(r["Gx"]); Gy = float(r["Gy"])
        Hx = float(r["Hx"]); Hy = float(r["Hy"])

        # 读 patch
        patch_path = os.path.join(img_dir, patch_name)
        img = cv2.imread(patch_path)
        if img is None:
            print("读不到 patch:", patch_path)
            continue

        # 组 patch tensor
        patch_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        patch_tensor = torch.from_numpy(patch_rgb).permute(2, 0, 1).float() / 255.0
        patch_tensor = patch_tensor.unsqueeze(0).to(device)

        # class_idx
        if class_id not in class_to_idx:
            print("类不在 ckpt 映射里:", class_id)
            continue
        class_idx = torch.tensor([class_to_idx[class_id]], dtype=torch.long, device=device)

        with torch.no_grad():
            t = model(patch_tensor, class_idx)  # [1,1]
            t = float(t.item())

        # 计算 C、G、F 到 H 的误差（像素 L2）
        eC = math.dist((Cx, Cy), (Hx, Hy))
        eG = math.dist((Gx, Gy), (Hx, Hy))
        Fx = (1 - t) * Cx + t * Gx
        Fy = (1 - t) * Cy + t * Gy
        eF = math.dist((Fx, Fy), (Hx, Hy))

        stats[class_id]["n"]  += 1
        stats[class_id]["eC"] += eC
        stats[class_id]["eG"] += eG
        stats[class_id]["eF"] += eF

        total["n"]  += 1
        total["eC"] += eC
        total["eG"] += eG
        total["eF"] += eF

    # 打印结果
    print("\n=== 按类别统计（平均像素误差） ===")
    for c in classes:
        n = stats[c]["n"]
        if n == 0:
            continue
        print(f"Class {c:10s} | n={n:3d} | "
              f"eC={stats[c]['eC']/n:6.2f} | "
              f"eG={stats[c]['eG']/n:6.2f} | "
              f"eF={stats[c]['eF']/n:6.2f}")

    n = total["n"]
    if n > 0:
        print("\n=== 全部样本 ===")
        print(f"n={n} | "
              f"eC={total['eC']/n:6.2f} | "
              f"eG={total['eG']/n:6.2f} | "
              f"eF={total['eF']/n:6.2f}")
    else:
        print("无有效样本")


if __name__ == "__main__":
    main()
