import os
import cv2
import numpy as np
import torch
from ultralytics import YOLO

from selector_net import SelectorNet  # 第三步训练用的网络结构


# ==================== 配置区域 ====================
# YOLO 模型路径
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"

# selector 网络 checkpoint（第三步训练生成）
SELECTOR_CKPT = "/home/ntu/g1ros2_ws/grasp/selector_ckpt/selector_net_best.pth"

# 要检测的图片文件夹（之后你所有要测的图都放这里）
IMG_DIR = "/home/ntu/g1ros2_ws/grasp/images"

# 可视化结果输出文件夹
OUT_DIR = "/home/ntu/g1ros2_ws/grasp/selector_results"

# patch 大小，要和第二步构建数据时一致
PATCH_SIZE = 160

CONF_THRES = 0.4
IOU_THRES = 0.5

IMG_EXTS = [".jpg", ".jpeg", ".png", ".bmp"]

# 针对不同器械的抓取策略：
#   "C" -> 用几何质心
#   "G" -> 用 DT 中心
#   "F" -> 用 selector 网络输出 F = (1-t)*C + t*G
CLASS_STRATEGY = {
    "daobing":        "C",
    "niezi":          "C",
    "small niezi":    "C",

    "jiandao":        "G",

    "lagou":          "F",
    "qianzi":         "F",
    "wangoujian":     "F",
}

# 没在表里的类别默认用 C（质心）
DEFAULT_STRATEGY = "C"
# ==================================================


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def compute_centroid(mask_uint8: np.ndarray):
    """几何质心 C（蓝点）"""
    M = cv2.moments(mask_uint8)
    if M["m00"] == 0:
        return None
    cx = M["m10"] / M["m00"]
    cy = M["m01"] / M["m00"]
    return float(cx), float(cy)


def compute_dt_center(mask_uint8: np.ndarray):
    """DT 中心 G（红点）"""
    bin_mask = (mask_uint8 > 0).astype(np.uint8)
    if bin_mask.sum() == 0:
        return None
    dist = cv2.distanceTransform(bin_mask, distanceType=cv2.DIST_L2, maskSize=5)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(dist)
    gx, gy = max_loc  # (x, y)
    return float(gx), float(gy)


def main():
    # 设备
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("使用设备:", device)

    ensure_dir(OUT_DIR)
    if not os.path.exists(IMG_DIR):
        print(f"❌ 找不到图片目录: {IMG_DIR}")
        return

    # 收集所有图片文件
    img_files = []
    for name in sorted(os.listdir(IMG_DIR)):
        _, ext = os.path.splitext(name)
        if ext.lower() in IMG_EXTS:
            img_files.append(name)

    if not img_files:
        print(f"⚠️ 在 {IMG_DIR} 里没有找到任何图片（支持: {IMG_EXTS}）")
        return

    # 加载 YOLO
    print(f"▶ 加载 YOLO 模型: {MODEL_PATH}")
    yolo_model = YOLO(MODEL_PATH)
    names = yolo_model.model.names  # id -> name（dict 或 list）

    # 加载 selector 网络 checkpoint
    print(f"▶ 加载 selector checkpoint: {SELECTOR_CKPT}")
    ckpt = torch.load(SELECTOR_CKPT, map_location=device)
    class_to_idx = ckpt["class_to_idx"]
    num_classes = len(class_to_idx)
    print("class_to_idx:", class_to_idx)

    selector_net = SelectorNet(num_classes=num_classes)
    selector_net.load_state_dict(ckpt["model_state"])
    selector_net.to(device)
    selector_net.eval()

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

        # YOLO 推理
        results = yolo_model(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
        res = results[0]

        if res.boxes is None or len(res.boxes) == 0:
            print("  ⚠️ 没有检测到任何器械")
            out_path = os.path.join(OUT_DIR, img_name)
            cv2.imwrite(out_path, vis)
            continue

        boxes = res.boxes.xyxy.cpu().numpy()
        clss = res.boxes.cls.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()

        if res.masks is None:
            print("  ⚠️ 模型没有输出 mask（不是 seg 模型？）")
            out_path = os.path.join(OUT_DIR, img_name)
            cv2.imwrite(out_path, vis)
            continue

        masks = res.masks.data.cpu().numpy()  # (N, Hm, Wm)
        resized_masks = []
        for i in range(masks.shape[0]):
            mask_i = masks[i]
            mask_resized = cv2.resize(mask_i, (w, h), interpolation=cv2.INTER_NEAREST)
            mask_uint8 = (mask_resized > 0.5).astype(np.uint8) * 255
            resized_masks.append(mask_uint8)
        resized_masks = np.stack(resized_masks, axis=0)

        # 遍历每个实例
        for i in range(len(boxes)):
            x1, y1, x2, y2 = boxes[i]
            cls_id = int(clss[i])
            conf = confs[i]

            # 取类别名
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

            # DT 中心 G
            G = compute_dt_center(mask_uint8)
            if G is None:
                print(f"  实例 {i} ({cls_name}): DT 中心无效，跳过")
                continue
            Gx, Gy = G

            # 画 C（蓝）
            cv2.circle(vis, (int(Cx), int(Cy)), 4, (255, 0, 0), -1)
            cv2.putText(vis, f"C{i}",
                        (int(Cx) + 4, int(Cy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 0, 0), 1)

            # 画 G（红）
            cv2.circle(vis, (int(Gx), int(Gy)), 4, (0, 0, 255), -1)
            cv2.putText(vis, f"G{i}",
                        (int(Gx) + 4, int(Gy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 0, 255), 1)

            # 计算网络候选 F_net（只在需要策略为 F 时用）
            F_net_x, F_net_y = None, None
            if cls_name in class_to_idx:
                # 裁 patch，以 C 为中心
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
                    t_tensor = selector_net(patch_tensor, cls_idx)  # [1,1]
                    t = float(t_tensor.item())
                F_net_x = (1.0 - t) * Cx + t * Gx
                F_net_y = (1.0 - t) * Cy + t * Gy
            else:
                t = 0.5  # 没训练过的类，t 就当 0.5

            # 根据策略选最终抓取点
            strategy = CLASS_STRATEGY.get(cls_name, DEFAULT_STRATEGY)
            if strategy == "C":
                Fx, Fy = Cx, Cy
                use_mode = "C"
            elif strategy == "G":
                Fx, Fy = Gx, Gy
                use_mode = "G"
            else:  # strategy == "F"
                if F_net_x is None:
                    # 该类没有在 selector 训练过，退回 C
                    Fx, Fy = Cx, Cy
                    use_mode = "C_fallback"
                else:
                    Fx, Fy = F_net_x, F_net_y
                    use_mode = "F"

            # 画最终抓取点 F（黄）
            cv2.circle(vis, (int(Fx), int(Fy)), 5, (0, 255, 255), -1)
            cv2.putText(vis, f"{use_mode}{i}",
                        (int(Fx) + 4, int(Fy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 255), 1)

            print(f"\n  实例 {i}: class={cls_name}, conf={conf:.3f}")
            print(f"    strategy = {strategy}, use_mode = {use_mode}")
            print(f"    C = ({Cx:.1f}, {Cy:.1f})")
            print(f"    G = ({Gx:.1f}, {Gy:.1f})")
            if F_net_x is not None:
                print(f"    F_net = ({F_net_x:.1f}, {F_net_y:.1f})")
            print(f"    F_final = ({Fx:.1f}, {Fy:.1f})")

        # 保存结果图
        out_path = os.path.join(OUT_DIR, img_name)
        cv2.imwrite(out_path, vis)
        print(f"  ✅ 已保存到: {out_path}")

    print("\n🎉 所有图片处理完成，结果已保存在:", OUT_DIR)


if __name__ == "__main__":
    main()

