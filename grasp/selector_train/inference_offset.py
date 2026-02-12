# inference_offset.py
import os
import cv2
import numpy as np
import torch
from ultralytics import YOLO

from selector_offset_net import SelectorOffsetNet


# ==================== 配置区域 ====================
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"
OFFSET_CKPT = "/home/ntu/g1ros2_ws/grasp/selector_offset_ckpt/selector_offset_best.pth"

IMG_DIR = "/home/ntu/g1ros2_ws/grasp/images"
OUT_DIR = "/home/ntu/g1ros2_ws/grasp/offset_results"

PATCH_SIZE = 160
CONF_THRES = 0.4
IOU_THRES  = 0.5

IMG_EXTS = [".jpg", ".jpeg", ".png", ".bmp"]

# Δ 的最大允许长度（像素），超出就截断一下，防止飞太远
MAX_DELTA_RADIUS = 40.0
# ==================================================


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def compute_centroid(mask_uint8: np.ndarray):
    M = cv2.moments(mask_uint8)
    if M["m00"] == 0:
        return None
    cx = M["m10"] / M["m00"]
    cy = M["m01"] / M["m00"]
    return float(cx), float(cy)


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("使用设备:", device)

    ensure_dir(OUT_DIR)
    if not os.path.exists(IMG_DIR):
        print(f"❌ 找不到图片目录: {IMG_DIR}")
        return

    img_files = []
    for name in sorted(os.listdir(IMG_DIR)):
        _, ext = os.path.splitext(name)
        if ext.lower() in IMG_EXTS:
            img_files.append(name)

    if not img_files:
        print(f"⚠️ 在 {IMG_DIR} 里没有找到图片")
        return

    # 1. 加载 YOLO
    yolo_model = YOLO(MODEL_PATH)
    names = yolo_model.model.names

    # 2. 加载 Offset 模型
    ckpt = torch.load(OFFSET_CKPT, map_location=device)
    class_to_idx = ckpt["class_to_idx"]
    num_classes = len(class_to_idx)
    print("class_to_idx:", class_to_idx)

    model = SelectorOffsetNet(num_classes=num_classes)
    model.load_state_dict(ckpt["model_state"])
    model.to(device)
    model.eval()

    print(f"▶ 开始处理图片，总数: {len(img_files)}")

    for idx, img_name in enumerate(img_files):
        print(f"\n===== [{idx+1}/{len(img_files)}] 处理 {img_name} =====")
        img_path = os.path.join(IMG_DIR, img_name)
        img = cv2.imread(img_path)
        if img is None:
            print(f"⚠️ 无法读取图片: {img_path}，跳过")
            continue

        h, w = img.shape[:2]
        vis = img.copy()

        results = yolo_model(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
        res = results[0]

        if res.boxes is None or len(res.boxes) == 0 or res.masks is None:
            print("  ⚠️ 无检测结果或无 mask")
            cv2.imwrite(os.path.join(OUT_DIR, img_name), vis)
            continue

        boxes = res.boxes.xyxy.cpu().numpy()
        clss  = res.boxes.cls.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()

        masks = res.masks.data.cpu().numpy()
        resized_masks = []
        for i in range(masks.shape[0]):
            mask_i = masks[i]
            mask_resized = cv2.resize(mask_i, (w, h), interpolation=cv2.INTER_NEAREST)
            mask_uint8 = (mask_resized > 0.5).astype(np.uint8) * 255
            resized_masks.append(mask_uint8)
        resized_masks = np.stack(resized_masks, axis=0)

        for i in range(len(boxes)):
            x1, y1, x2, y2 = boxes[i]
            cls_id = int(clss[i])
            conf   = confs[i]

            # 类别名
            if isinstance(names, dict):
                cls_name = names.get(cls_id, str(cls_id))
            else:
                try:
                    cls_name = names[cls_id]
                except Exception:
                    cls_name = str(cls_id)

            # 画 bbox
            cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)),
                          (0, 255, 0), 2)
            cv2.putText(vis, f"id:{i} {cls_name} {conf:.2f}",
                        (int(x1), int(y1) - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 0), 1)

            mask_uint8 = resized_masks[i]

            # 质心 C
            C = compute_centroid(mask_uint8)
            if C is None:
                print(f"  实例 {i} ({cls_name}): 质心无效，跳过")
                continue
            Cx, Cy = C

            # 画 C（蓝色，仅调试用，你觉得多可以注释掉）
            #cv2.circle(vis, (int(Cx), int(Cy)), 4, (255, 0, 0), -1)
            #cv2.putText(vis, f"C{i}", (int(Cx) + 4, int(Cy)),
             #           cv2.FONT_HERSHEY_SIMPLEX, 0.5,
              #          (255, 0, 0), 1)

            # 如果该类不在 class_to_idx（没训练过），直接用 C
            if cls_name not in class_to_idx:
                ux, uy = Cx, Cy
                print(f"  实例 {i}: {cls_name} 不在 offset 训练类里，u=C=({ux:.1f},{uy:.1f})")
            else:
                # 裁 patch（以 C 为中心）
                half = PATCH_SIZE // 2
                cx_i = int(round(Cx))
                cy_i = int(round(Cy))
                x1p = max(0, cx_i - half)
                y1p = max(0, cy_i - half)
                x2p = min(w, cx_i + half)
                y2p = min(h, cy_i + half)
                patch = img[y1p:y2p, x1p:x2p, :]
                patch = cv2.resize(patch, (PATCH_SIZE, PATCH_SIZE), interpolation=cv2.INTER_LINEAR)

                patch_rgb = cv2.cvtColor(patch, cv2.COLOR_BGR2RGB)
                patch_tensor = torch.from_numpy(patch_rgb).permute(2, 0, 1).float() / 255.0
                patch_tensor = patch_tensor.unsqueeze(0).to(device)

                cls_idx = torch.tensor([class_to_idx[cls_name]], dtype=torch.long, device=device)

                with torch.no_grad():
                    delta = model(patch_tensor, cls_idx)    # [1,2]
                    dx, dy = float(delta[0, 0]), float(delta[0, 1])

                # 限制 Δ 不要太大
                norm = (dx ** 2 + dy ** 2) ** 0.5
                if norm > MAX_DELTA_RADIUS and norm > 1e-6:
                    scale = MAX_DELTA_RADIUS / norm
                    dx *= scale
                    dy *= scale

                ux = Cx + dx
                uy = Cy + dy

                # 如果 u 落在器械 mask 外，退回 C
                ui = int(round(uy))
                uj = int(round(ux))
                if ui < 0 or ui >= h or uj < 0 or uj >= w or mask_uint8[ui, uj] == 0:
                    print(f"  实例 {i}: u=({ux:.1f},{uy:.1f}) 出界/不在 mask，回退 C")
                    ux, uy = Cx, Cy
                else:
                    bin_mask = (mask_uint8 > 0).astype(np.uint8)
                    dist = cv2.distanceTransform(bin_mask, cv2.DIST_L2, 5)

    # 注意索引顺序 dist[row, col] = dist[y, x]
                    dC = dist[int(round(Cy)), int(round(Cx))]
                    dU = dist[ui, uj]

    # 如果 u 比 C 更靠边（比如少于 C 1个像素以上），就退回 C
                    margin = 1.0  # 可以调小/调大
                    if dU + margin < dC:
                        print(f"  实例 {i}: dU={dU:.2f} < dC={dC:.2f}，u更靠边，回退 C")
                        ux, uy = Cx, Cy
                    else:
                        print(f"  实例 {i}: C=({Cx:.1f},{Cy:.1f}), Δ=({dx:.1f},{dy:.1f}), "
              f"u=({ux:.1f},{uy:.1f}), dC={dC:.2f}, dU={dU:.2f}")

            # 画最终抓取点 u（黄）
            # 画最终抓取点 u（黄）
            cv2.circle(vis, (int(ux), int(uy)), 5, (0, 255, 255), -1)
            cv2.putText(vis, f"u{i}", (int(ux) + 4, int(uy)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5,
            (0, 255, 255), 1)

        out_path = os.path.join(OUT_DIR, img_name)
        cv2.imwrite(out_path, vis)
        print(f"  ✅ 已保存到: {out_path}")

    print("\n🎉 全部图片处理完成，u 点结果已保存在:", OUT_DIR)


if __name__ == "__main__":
    main()
