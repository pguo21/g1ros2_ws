import cv2
import numpy as np
import os
import glob
from ultralytics import YOLO
import json
from tqdm import tqdm # 推荐使用 tqdm 显示进度

# ======== 配置区域 ========
# 📢 注意: 调整这三个路径
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"
IMAGE_DIR = "/home/ntu/g1ros2_ws/grasp/images/" # 🚨 改为你的图片文件夹路径
OUTPUT_DIR = "/home/ntu/g1ros2_ws/grasp/results/" # 🚨 结果保存文件夹
CONF_THRES = 0.4
IOU_THRES = 0.5
# =========================


def compute_centroid_from_mask(mask: np.ndarray):
    """
    mask: 单通道 0/255 的二值图 (H, W)
    返回 (cx, cy)，注意 (x, y)
    """
    if mask.dtype != np.uint8:
        mask = (mask > 0.5).astype(np.uint8) * 255

    M = cv2.moments(mask) # 注意是 moments 不是 momments
    if M["m00"] == 0:
        return None
    cx = M["m10"] / M["m00"]
    cy = M["m01"] / M["m00"]
    return int(cx), int(cy)


def process_single_image(model: YOLO, image_path: str, output_dir: str):
    """
    处理单张图片，进行检测和可视化，并保存结果。
    """
    # 读图
    img = cv2.imread(image_path)
    if img is None:
        print(f"❌ 无法读取图片: {image_path}")
        return

    h, w = img.shape[:2]
    # print(f"输入图像尺寸: {w}x{h}")
    image_name = os.path.basename(image_path)
    base_name, _ = os.path.splitext(image_name)

    # 推理
    # 使用 model.predict() 会返回一个 Results 对象列表
    results = model.predict(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
    res = results[0]
    vis = img.copy()
    
    # 用于存储检测结果的列表
    detection_data = []

    # 取检测框和 mask
    boxes = res.boxes.xyxy.cpu().numpy() if res.boxes is not None else []
    clss = res.boxes.cls.cpu().numpy() if res.boxes is not None else []
    confs = res.boxes.conf.cpu().numpy() if res.boxes is not None else []
    masks = res.masks.data.cpu().numpy() if res.masks is not None else None # (N, Hm, Wm)

    num_instances = len(boxes)
    # print(f"检测到目标数: {num_instances}")

    for i in range(num_instances):
        x1, y1, x2, y2 = boxes[i]
        cls_id = int(clss[i])
        conf = confs[i]

        # 初始化当前实例的数据
        instance_data = {
            "instance_id": i,
            "class_id": cls_id,
            "confidence": float(conf),
            "bbox": [float(x1), float(y1), float(x2), float(y2)],
            "centroid": None
        }

        # 画 bbox
        cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
        text = f"id:{i} cls:{cls_id} conf:{conf:.2f}"
        cv2.putText(vis, text, (int(x1), int(y1) - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

        if masks is not None:
            # 1) 取出第 i 个 mask（模型内部分辨率）
            mask_i = masks[i] # (Hm, Wm), 0~1

            # 2) resize 到原图大小 (w, h)
            mask_resized = cv2.resize(
                mask_i,
                (w, h), # (width, height)
                interpolation=cv2.INTER_NEAREST
            )

            # 3) 二值化
            mask_uint8 = (mask_resized > 0.5).astype(np.uint8) * 255

            # 4) 叠加彩色 mask
            color = np.array([0, 0, 255], dtype=np.uint8) # BGR 红色
            colored_mask = np.zeros_like(vis, dtype=np.uint8)
            # 使用 np.where 代替布尔索引，速度更快
            # 找到 mask 为 255 的坐标
            mask_coords = np.where(mask_uint8 == 255)
            colored_mask[mask_coords] = color
            vis = cv2.addWeighted(vis, 1.0, colored_mask, 0.4, 0)
            
            # 5) 计算几何质心
            centroid = compute_centroid_from_mask(mask_uint8)
            if centroid is not None:
                cx, cy = centroid
                cv2.circle(vis, (cx, cy), 4, (255, 0, 0), -1)
                cv2.putText(vis, f"C{i}", (cx + 5, cy),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (255, 0, 0), 1)
                
                # 记录质心
                instance_data["centroid"] = [cx, cy]
            # else:
            #     print(f"Instance {i}: mask 无有效质心（可能为空）")
        
        detection_data.append(instance_data)

    # 6. 保存结果
    
    # 6.1 保存可视化图片
    vis_output_path = os.path.join(output_dir, f"{base_name}_vis.jpg")
    cv2.imwrite(vis_output_path, vis)
    
    # 6.2 保存质心和检测数据（JSON格式）
    json_output_path = os.path.join(output_dir, f"{base_name}_data.json")
    with open(json_output_path, 'w') as f:
        json.dump(detection_data, f, indent=4)
        
    # print(f"✅ 处理完成，结果已保存到 {output_dir}")


def main_loop():
    # 0. 准备输出目录
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 1. 加载模型
    model = YOLO(MODEL_PATH)
    
    # 2. 获取所有图片路径
    # 搜索 IMAGE_DIR 下所有以 "image_" 开头，以 ".jpg" 结尾的文件，并按名称排序
    # (例如: image_0000.jpg, image_0001.jpg, ...)
    search_pattern = os.path.join(IMAGE_DIR, "image_*.jpg")
    image_files = sorted(glob.glob(search_pattern))
    
    if not image_files:
        print(f"❌ 在目录 {IMAGE_DIR} 中没有找到符合 '{search_pattern}' 模式的图片。")
        return

    print(f"🔍 找到 {len(image_files)} 张图片，开始批处理...")

    # 3. 循环处理每张图片
    # 使用 tqdm 包装，可以在控制台显示进度条
    for image_path in tqdm(image_files, desc="处理图片进度"):
        process_single_image(model, image_path, OUTPUT_DIR)
        
    print("\n🎉 所有图片处理完成！")


if __name__ == "__main__":
    main_loop()
