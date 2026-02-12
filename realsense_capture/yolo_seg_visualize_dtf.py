import argparse
from pathlib import Path
import os

import cv2
import numpy as np
from ultralytics import YOLO

# ========== 全局，用于多帧平滑 ==========
# key 可以简单用 (cls_id, idx) 表示同一帧中的第 idx 个实例
prev_centers = {}


def random_color(idx):
    np.random.seed(idx + 42)
    return tuple(int(x) for x in np.random.randint(0, 255, size=3))


def compute_visibility(mask, box_xyxy):
    x1, y1, x2, y2 = map(int, box_xyxy)
    h, w = mask.shape

    x1 = max(0, min(x1, w - 1))
    x2 = max(0, min(x2, w - 1))
    y1 = max(0, min(y1, h - 1))
    y2 = max(0, min(y2, h - 1))

    box_w = max(1, x2 - x1)
    box_h = max(1, y2 - y1)

    bbox_area = box_w * box_h
    mask_area = int((mask > 0).sum())

    return mask_area / float(bbox_area)


def compute_raw_centroid(mask):
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return -1, -1
    cx = float(xs.mean())
    cy = float(ys.mean())
    return cx, cy


def compute_dtf_center(mask):
    """
    返回: (ux, uy, dist_map, dU)
    """
    # mask 需为 uint8，前景 >0
    mask_uint8 = (mask > 0).astype(np.uint8)
    if mask_uint8.sum() == 0:
        return -1, -1, None, 0.0

    dist = cv2.distanceTransform(mask_uint8, cv2.DIST_L2, 5)
    # 找到 distance 最大的点
    idx = np.unravel_index(dist.argmax(), dist.shape)
    uy, ux = float(idx[0]), float(idx[1])  # 注意 (row, col) -> (y, x)
    dU = float(dist[int(round(uy)), int(round(ux))])
    return ux, uy, dist, dU


def choose_center_with_dtf(mask, raw_center, margin=1.0):
    """
    根据 DTF 与原始质心比较，选择更稳定的点
    返回: chosen_center(x, y), dC, dU, dist_map
    """
    cx, cy = raw_center
    if cx < 0 or cy < 0:
        # 没有原始质心，直接用 DTF
        ux, uy, dist, dU = compute_dtf_center(mask)
        return (ux, uy), 0.0, dU, dist

    mask_uint8 = (mask > 0).astype(np.uint8)
    if mask_uint8.sum() == 0:
        return raw_center, 0.0, 0.0, None

    dist = cv2.distanceTransform(mask_uint8, cv2.DIST_L2, 5)

    h, w = dist.shape
    iy = int(round(cy))
    ix = int(round(cx))
    iy = max(0, min(iy, h - 1))
    ix = max(0, min(ix, w - 1))
    dC = float(dist[iy, ix])

    ux, uy, _, dU = compute_dtf_center(mask)

    # 选择逻辑：如果 DTF 点比质心更“居中”(远离边界 margin 像素以上)，就用 DTF 点
    if dU > dC + margin:
        chosen = (ux, uy)
    else:
        chosen = (cx, cy)

    return chosen, dC, dU, dist


def smooth_center(key, current_center, alpha=0.7):
    """
    key: (cls_id, inst_idx)
    current_center: (x, y)
    alpha: 平滑系数，越大越“粘”过去帧
    """
    global prev_centers
    cx, cy = current_center
    if cx < 0 or cy < 0:
        return current_center

    if key in prev_centers:
        px, py = prev_centers[key]
        sx = alpha * px + (1 - alpha) * cx
        sy = alpha * py + (1 - alpha) * cy
    else:
        sx, sy = cx, cy

    prev_centers[key] = (sx, sy)
    return (sx, sy)


def draw_instance_overlay(img, masks, boxes, classes, confs, names,
                          alpha_smooth=0.7, save_dtf=False, dtf_dir=None, img_name="frame"):
    overlay = img.copy()
    h, w = img.shape[:2]

    if masks is None or len(masks) == 0:
        return img, []

    if hasattr(masks, "cpu"):
        masks_np = masks.cpu().numpy()
    else:
        masks_np = np.asarray(masks)

    if masks_np.dtype != np.uint8:
        masks_np = (masks_np > 0.5).astype(np.uint8)

    instance_infos = []

    for i in range(masks_np.shape[0]):
        mask = masks_np[i]
        box = boxes[i]
        cls_id = int(classes[i]) if classes is not None else -1
        conf = float(confs[i]) if confs is not None else 0.0

        color = random_color(i)
        colored_mask = np.zeros_like(img, dtype=np.uint8)
        for c in range(3):
            colored_mask[:, :, c] = mask * color[c]

        overlay = cv2.addWeighted(overlay, 1.0, colored_mask, 0.4, 0)

        x1, y1, x2, y2 = map(int, box)
        cv2.rectangle(overlay, (x1, y1), (x2, y2), color, 2)

        # ====== 1. 原始质心 ======
        raw_cx, raw_cy = compute_raw_centroid(mask)

        # ====== 2. DTF 选择中心 ======
        chosen_center, dC, dU, dist = choose_center_with_dtf(mask, (raw_cx, raw_cy), margin=1.0)

        # ====== 3. 多帧平滑 ======
        key = (cls_id, i)  # 简单用 (类别, 在当前帧中的序号)
        stable_center = smooth_center(key, chosen_center, alpha=alpha_smooth)
        sx, sy = stable_center

        # ====== 4. 可见度 ======
        visible_ratio = compute_visibility(mask, box)

        # ====== 5. 可视化 ======
        # 原始质心: 黄点
        if raw_cx >= 0 and raw_cy >= 0:
            cv2.circle(overlay, (int(raw_cx), int(raw_cy)), 3, (0, 255, 255), -1)

        # 稳定中心: 青色点
        if sx >= 0 and sy >= 0:
            cv2.circle(overlay, (int(sx), int(sy)), 4, (255, 255, 0), -1)

        # 文本标签
        if names is not None and cls_id >= 0 and cls_id < len(names):
            cls_name = names[cls_id]
        else:
            cls_name = f"id_{cls_id}"

        label = f"{cls_name} {conf:.2f} vis={visible_ratio:.2f}"
        cv2.putText(
            overlay,
            label,
            (x1, max(y1 - 8, 0)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

        instance_infos.append(
            {
                "id": i,
                "cls": cls_name,
                "conf": conf,
                "raw_center": (raw_cx, raw_cy),
                "dtf_chosen_center": chosen_center,
                "stable_center": stable_center,
                "dC": dC,
                "dU": dU,
                "visible_ratio": visible_ratio,
                "bbox": [x1, y1, x2, y2],
            }
        )

        # 可选：保存一张 DTF 热力图（每图保存前几个实例即可）
        if save_dtf and dist is not None and dtf_dir is not None and i == 0:
            norm = cv2.normalize(dist, None, 0, 255, cv2.NORM_MINMAX)
            norm = norm.astype(np.uint8)
            dtf_color = cv2.applyColorMap(norm, cv2.COLORMAP_JET)
            cv2.imwrite(str(Path(dtf_dir) / f"{img_name}_inst{i}_dtf.jpg"), dtf_color)

    return overlay, instance_infos


def process_image(model, img_path, out_dir, imgsz=640, device="cuda",
                  alpha_smooth=0.7, save_dtf=False, dtf_dir=None):
    img = cv2.imread(str(img_path))
    if img is None:
        print(f"[WARN] Failed to read image: {img_path}")
        return

    results = model(img, imgsz=imgsz, device=device, verbose=False)[0]

    img_name = Path(img_path).stem
    cv2.imwrite(str(out_dir / f"{img_name}_orig.jpg"), img)

    if results.masks is None:
        print(f"[INFO] No masks detected in {img_path}")
        return

    masks = results.masks.data
    boxes = results.boxes.xyxy.cpu().numpy()
    classes = results.boxes.cls.cpu().numpy()
    confs = results.boxes.conf.cpu().numpy()
    names = results.names

    overlay, infos = draw_instance_overlay(
        img,
        masks,
        boxes,
        classes,
        confs,
        names,
        alpha_smooth=alpha_smooth,
        save_dtf=save_dtf,
        dtf_dir=dtf_dir,
        img_name=img_name,
    )

    cv2.imwrite(str(out_dir / f"{img_name}_overlay_dtf.jpg"), overlay)

    print(f"\n[RESULT] {img_path}")
    for info in infos:
        print(
            f"  id={info['id']}, cls={info['cls']}, conf={info['conf']:.2f}, "
            f"raw={info['raw_center']}, dtf={info['dtf_chosen_center']}, "
            f"stable={info['stable_center']}, dC={info['dC']:.2f}, dU={info['dU']:.2f}, "
            f"vis={info['visible_ratio']:.3f}"
        )


def process_source(model, source, out_dir, imgsz=640, device="cuda",
                   alpha_smooth=0.7, save_dtf=False):
    out_dir.mkdir(parents=True, exist_ok=True)
    dtf_dir = out_dir / "dtf_maps"
    if save_dtf:
        dtf_dir.mkdir(parents=True, exist_ok=True)

    # 摄像头
    if source.isdigit():
        cap = cv2.VideoCapture(int(source))
        if not cap.isOpened():
            print("[ERROR] Cannot open camera")
            return

        idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            results = model(frame, imgsz=imgsz, device=device, verbose=False)[0]

            img_name = f"cam_{idx:05d}"

            if results.masks is not None:
                masks = results.masks.data
                boxes = results.boxes.xyxy.cpu().numpy()
                classes = results.boxes.cls.cpu().numpy()
                confs = results.boxes.conf.cpu().numpy()
                names = results.names

                overlay, infos = draw_instance_overlay(
                    frame,
                    masks,
                    boxes,
                    classes,
                    confs,
                    names,
                    alpha_smooth=alpha_smooth,
                    save_dtf=save_dtf,
                    dtf_dir=dtf_dir,
                    img_name=img_name,
                )
            else:
                overlay = frame
                infos = []

            cv2.imshow("YOLO-Seg DTF Visualization", overlay)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("s"):
                cv2.imwrite(str(out_dir / f"{img_name}_overlay_dtf.jpg"), overlay)
                print(f"[SAVE] {img_name}_overlay_dtf.jpg")
            elif key == 27 or key == ord("q"):
                break

            idx += 1

        cap.release()
        cv2.destroyAllWindows()

    else:
        p = Path(source)
        if p.is_dir():
            imgs = []
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp"):
                imgs.extend(sorted(p.glob(ext)))
        else:
            imgs = [p]

        for img_path in imgs:
            process_image(
                model,
                img_path,
                out_dir,
                imgsz=imgsz,
                device=device,
                alpha_smooth=alpha_smooth,
                save_dtf=save_dtf,
                dtf_dir=dtf_dir,
            )


def parse_args():
    parser = argparse.ArgumentParser(description="YOLO Seg + DTF Stable Center Visualization")
    parser.add_argument("--model", type=str, required=True,
                        help="Path to YOLO segmentation model (.pt)")
    parser.add_argument("--source", type=str, required=True,
                        help="Image/dir path or camera id (e.g. 0, 1)")
    parser.add_argument("--output", type=str, default="runs_seg_dtf",
                        help="Output directory")
    parser.add_argument("--imgsz", type=int, default=640, help="Inference image size")
    parser.add_argument("--device", type=str, default="cuda", help="cuda or cpu")
    parser.add_argument("--alpha", type=float, default=0.7,
                        help="EMA smoothing factor for stable center (0~1)")
    parser.add_argument("--save-dtf", action="store_true",
                        help="Save DTF heatmaps for first instance")
    return parser.parse_args()


def main():
    args = parse_args()

    model = YOLO(args.model)

    out_dir = Path(args.output)
    process_source(
        model,
        args.source,
        out_dir,
        imgsz=args.imgsz,
        device=args.device,
        alpha_smooth=args.alpha,
        save_dtf=args.save_dtf,
    )


if __name__ == "__main__":
    main()
