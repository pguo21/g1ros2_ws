import os
import cv2
import numpy as np
from ultralytics import YOLO

# ================== 配置区域 ==================
# 1. 你的 YOLO 分割模型路径（记得改成自己的 best.pt）
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"

# 2. 图片所在文件夹（之后所有要检测的图片都放这里）
#   建议：把这个脚本和 images 文件夹放在同一层
IMG_DIR = "/home/ntu/g1ros2_ws/grasp/images"

# 3. 结果输出文件夹（带 bbox + 质心的可视化）
OUT_DIR = "/home/ntu/g1ros2_ws/grasp/results"

# YOLO 推理阈值
CONF_THRES = 0.4
IOU_THRES = 0.5

# 支持的图片后缀
IMG_EXTS = [".jpg", ".jpeg", ".png", ".bmp"]
# =============================================


def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)


def compute_centroid(mask_uint8: np.ndarray):
    """
    几何质心：基于二值 mask (0/255)
    返回 (cx, cy) 或 None
    """
    M = cv2.moments(mask_uint8)
    if M["m00"] == 0:
        return None
    cx = M["m10"] / M["m00"]
    cy = M["m01"] / M["m00"]
    return float(cx), float(cy)


def main():
    # 检查输入输出目录
    ensure_dir(OUT_DIR)
    if not os.path.exists(IMG_DIR):
        print(f"❌ 找不到图片目录: {IMG_DIR}")
        print("   请创建 images 文件夹，并把要检测的图片放进去。")
        return

    # 收集所有图片
    img_files = []
    for name in sorted(os.listdir(IMG_DIR)):
        _, ext = os.path.splitext(name)
        if ext.lower() in IMG_EXTS:
            img_files.append(name)

    if not img_files:
        print(f"⚠️ 在 {IMG_DIR} 里没有找到任何图片（支持: {IMG_EXTS}）")
        return

    # 加载 YOLO 模型
    print(f"▶ 加载 YOLO 模型: {MODEL_PATH}")
    model = YOLO(MODEL_PATH)
    names = model.model.names  # 类别 id -> name（dict 或 list）

    print(f"▶ 开始处理图片，总数: {len(img_files)}")
    for idx, img_name in enumerate(img_files):
        img_path = os.path.join(IMG_DIR, img_name)
        print(f"\n===== [{idx+1}/{len(img_files)}] 处理 {img_name} =====")

        img = cv2.imread(img_path)
        if img is None:
            print(f"⚠️ 无法读取图片: {img_path}，跳过")
            continue

        h, w = img.shape[:2]
        vis = img.copy()

        # YOLO 推理
        results = model(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
        res = results[0]

        if res.boxes is None or len(res.boxes) == 0:
            print("  ⚠️ 没有检测到任何器械")
            out_path = os.path.join(OUT_DIR, img_name)
            cv2.imwrite(out_path, vis)
            continue

        boxes = res.boxes.xyxy.cpu().numpy()  # (N,4)
        clss = res.boxes.cls.cpu().numpy()    # (N,)
        confs = res.boxes.conf.cpu().numpy()  # (N,)

        # 处理 mask（resize 到原图大小）
        if res.masks is None:
            print("  ⚠️ 模型没有输出 mask（可能不是 seg 模型？）")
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

        # 遍历每个实例，画 bbox + 质心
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

            # 取当前实例 mask
            mask_uint8 = resized_masks[i]

            # 计算几何质心
            centroid = compute_centroid(mask_uint8)
            if centroid is None:
                print(f"  实例 {i} ({cls_name}): 质心无效，跳过")
                continue

            Cx, Cy = centroid

            # 在图上画蓝点（质心）
            cv2.circle(vis, (int(Cx), int(Cy)), 4, (255, 0, 0), -1)
            cv2.putText(vis, f"C{i}",
                        (int(Cx) + 4, int(Cy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (255, 0, 0), 1)

            # 打印坐标（后面你可以把这个点发给机器人）
            print(f"  实例 {i}: class={cls_name}, conf={conf:.3f}, "
                  f"C=({Cx:.1f}, {Cy:.1f})")

        # 保存可视化结果
        out_path = os.path.join(OUT_DIR, img_name)
        cv2.imwrite(out_path, vis)
        print(f"  ✅ 已保存到: {out_path}")

    print("\n🎉 全部图片处理完成。质心抓取点已经生成在 results/ 图像中。")


if __name__ == "__main__":
    main()

