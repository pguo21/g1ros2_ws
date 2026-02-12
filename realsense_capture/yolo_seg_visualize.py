import argparse
import os
import sys  # 新增
from pathlib import Path
import math

import cv2
import numpy as np
from ultralytics import YOLO

# --- 工具函数保持不变 ---
def random_color(idx):
    np.random.seed(idx + 42)
    return tuple(int(x) for x in np.random.randint(0, 255, size=3))

def compute_visibility(mask, box_xyxy):
    x1, y1, x2, y2 = map(int, box_xyxy)
    h, w = mask.shape
    x1 = max(0, min(x1, w - 1)); x2 = max(0, min(x2, w - 1))
    y1 = max(0, min(y1, h - 1)); y2 = max(0, min(y2, h - 1))
    box_w = max(1, x2 - x1); box_h = max(1, y2 - y1)
    bbox_area = box_w * box_h
    mask_in_box = mask[y1:y2, x1:x2]
    return np.count_nonzero(mask_in_box) / float(bbox_area)

def get_orientation_pca(mask_roi):
    y_idxs, x_idxs = np.nonzero(mask_roi)
    if len(x_idxs) < 10: return 0, (0, 0), None, None
    pts = np.array([x_idxs, y_idxs], dtype=np.float64).T
    mean, eigenvectors, eigenvalues = cv2.PCACompute2(pts, mean=None)
    cntr = (int(mean[0, 0]), int(mean[0, 1]))
    angle = math.atan2(eigenvectors[0, 1], eigenvectors[0, 0])
    return math.degrees(angle), cntr, eigenvectors, eigenvalues

def draw_grasp_info(img, mask, box, color, label_text):
    overlay = img.copy()
    x1, y1, x2, y2 = map(int, box)
    h_img, w_img = img.shape[:2]
    
    # 确保坐标在图像范围内
    x1_c = max(0, x1); y1_c = max(0, y1)
    x2_c = min(w_img, x2); y2_c = min(h_img, y2)
    
    mask_crop = mask[y1_c:y2_c, x1_c:x2_c]
    angle, center_local, eig_vecs, _ = get_orientation_pca(mask_crop)
    
    cx_global = x1_c + center_local[0]
    cy_global = y1_c + center_local[1]
    
    colored_mask = np.zeros_like(img, dtype=np.uint8)
    colored_mask[mask == 1] = color
    mask_bool = mask == 1
    overlay[mask_bool] = cv2.addWeighted(img[mask_bool], 0.6, colored_mask[mask_bool], 0.4, 0)
    
    cv2.rectangle(overlay, (x1, y1), (x2, y2), color, 2)
    
    if eig_vecs is not None:
        axis_len = 50
        p1 = (cx_global, cy_global)
        p2 = (int(cx_global + eig_vecs[0, 0] * axis_len), int(cy_global + eig_vecs[0, 1] * axis_len))
        cv2.circle(overlay, p1, 5, (0, 0, 255), -1)
        cv2.line(overlay, p1, p2, (0, 0, 255), 3, cv2.LINE_AA)
    
    (w_text, h_text), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
    cv2.rectangle(overlay, (x1, max(y1 - 25, 0)), (x1 + w_text, max(y1, 25)), color, -1)
    cv2.putText(overlay, label_text, (x1, max(y1 - 6, 0)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    return overlay, (cx_global, cy_global, angle)

def process_image_file(model, img_path, out_dir, imgsz, device):
    print(f"--> Processing: {img_path.name}") # 打印当前处理的文件
    img = cv2.imread(str(img_path))
    if img is None:
        print(f"    [ERROR] Could not read image file!")
        return

    h, w = img.shape[:2]
    # verbose=False 仍然保留，但外部已经开启了 YOLO 的日志
    results = model(img, imgsz=imgsz, device=device, verbose=False, retina_masks=True)[0]

    img_name = img_path.stem
    
    # 保存原图以作对比
    cv2.imwrite(str(out_dir / f"{img_name}_orig.jpg"), img)

    if results.masks is None:
        print(f"    [INFO] No detection.")
        return

    masks = results.masks.data
    boxes = results.boxes.xyxy.cpu().numpy()
    classes = results.boxes.cls.cpu().numpy()
    confs = results.boxes.conf.cpu().numpy()
    names = results.names
    if hasattr(masks, "cpu"): masks = masks.cpu().numpy()

    best_candidate = None
    max_vis_ratio = -1

    for i in range(len(masks)):
        mask_raw = masks[i]
        if mask_raw.shape[:2] != (h, w):
            mask = cv2.resize(mask_raw, (w, h), interpolation=cv2.INTER_NEAREST)
        else:
            mask = mask_raw
        mask = (mask > 0.5).astype(np.uint8)
        
        vis_ratio = compute_visibility(mask, boxes[i])
        if vis_ratio > max_vis_ratio:
            max_vis_ratio = vis_ratio
            best_candidate = {"index": i, "mask": mask, "box": boxes[i], 
                              "cls": names[int(classes[i])], "vis_ratio": vis_ratio}

    if best_candidate:
        color = random_color(best_candidate["index"])
        label = f"BEST: {best_candidate['cls']} ({best_candidate['vis_ratio']:.2f})"
        overlay, grasp_data = draw_grasp_info(img, best_candidate["mask"], best_candidate["box"], color, label)
        
        out_path = out_dir / f"{img_name}_result.jpg"
        cv2.imwrite(str(out_path), overlay)
        print(f"    [SAVE] Saved to {out_path}")
    else:
        print("    [INFO] No valid candidates found.")

def process_source(model, source, out_dir, imgsz=640, device="cpu"):
    out_dir.mkdir(parents=True, exist_ok=True)

    # 摄像头模式
    if source.isdigit():
        print(f"[INFO] Opening Camera {source}...")
        cap = cv2.VideoCapture(int(source))
        if not cap.isOpened():
            print("[ERROR] Cannot open camera.")
            return
        while True:
            ret, frame = cap.read()
            if not ret: break
            # 这里省略摄像头实时处理代码，重点在下面图片处理
            cv2.imshow("Camera", frame)
            if cv2.waitKey(1) == ord('q'): break
        cap.release()
        cv2.destroyAllWindows()
        
    # 图片/文件夹模式
    else:
        p = Path(source)
        if not p.exists():
            print(f"[ERROR] Source path does not exist: {p}")
            return

        imgs = []
        if p.is_dir():
            print(f"[INFO] Searching for images in: {p}")
            # 增加对不同大小写后缀的支持
            extensions = ["*.jpg", "*.jpeg", "*.png", "*.bmp", "*.JPG", "*.PNG"]
            for ext in extensions:
                found = list(p.glob(ext))
                imgs.extend(found)
            print(f"[INFO] Found {len(imgs)} images.")
        else:
            imgs = [p]

        if len(imgs) == 0:
            print("[WARNING] No images found! Check directory or file extensions.")
            return

        # 逐张处理
        for img_path in sorted(imgs):
            process_image_file(model, img_path, out_dir, imgsz, device)

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, required=True)
    parser.add_argument("--source", type=str, required=True)
    parser.add_argument("--output", type=str, default="runs_seg_vis")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", type=str, default="cpu")
    return parser.parse_args()

def main():
    print("-" * 30)
    print("Program Started...")
    args = parse_args()
    
    # 1. 强制开启打印，防止看起来像卡死
    # os.environ["YOLO_VERBOSE"] = "False"  <-- 注释掉这一行
    
    print(f"Loading Model from: {args.model}")
    print(f"Using Device: {args.device}")
    
    try:
        model = YOLO(args.model)
        print("Model Loaded Successfully.")
    except Exception as e:
        print(f"[FATAL ERROR] Failed to load model: {e}")
        return

    out_dir = Path(args.output)
    print(f"Output Directory: {out_dir.resolve()}")

    process_source(model, args.source, out_dir, imgsz=args.imgsz, device=args.device)
    print("-" * 30)
    print("Done.")

if __name__ == "__main__":
    main()
