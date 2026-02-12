import cv2
import numpy as np
from ultralytics import YOLO

# ========== 配置区域 ==========
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"

# 替换成你自己的图片路径，例如 image_0070.jpg
IMAGE_PATH = "/home/ntu/g1ros2_ws/grasp/images/image_0097.jpg"

CONF_THRES = 0.4
IOU_THRES = 0.5

# ============================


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


def compute_dt_and_center(mask_uint8: np.ndarray):
    """
    计算距离变换 dist 和其最大值点 G
    返回 dist, (gx, gy) 或 (None, None)
    """
    bin_mask = (mask_uint8 > 0).astype(np.uint8)
    if bin_mask.sum() == 0:
        return None, (None, None)

    dist = cv2.distanceTransform(bin_mask, distanceType=cv2.DIST_L2, maskSize=5)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(dist)
    gx, gy = max_loc
    return dist, (float(gx), float(gy))


def main():
    # 1. 加载模型
    model = YOLO(MODEL_PATH)

    # 2. 读图
    img = cv2.imread(IMAGE_PATH)
    if img is None:
        print(f"❌ 无法读取图片: {IMAGE_PATH}")
        return

    h, w = img.shape[:2]
    print(f"输入图像尺寸: {w}x{h}")

    # 3. 推理
    results = model(img, conf=CONF_THRES, iou=IOU_THRES, verbose=False)
    res = results[0]
    vis = img.copy()

    # boxes
    if res.boxes is not None:
        boxes = res.boxes.xyxy.cpu().numpy()
        clss = res.boxes.cls.cpu().numpy()
        confs = res.boxes.conf.cpu().numpy()
    else:
        boxes, clss, confs = [], [], []

    # masks
    if res.masks is not None:
        masks = res.masks.data.cpu().numpy()   # (N, Hm, Wm)
        print(f"原始 mask 尺寸: {masks.shape[2]}x{masks.shape[1]}")
    else:
        masks = None

    num_instances = len(boxes)
    print(f"检测到目标数: {num_instances}")

    for i in range(num_instances):
        x1, y1, x2, y2 = boxes[i]
        cls_id = int(clss[i])
        conf = confs[i]

        # 画 bbox
        cv2.rectangle(vis, (int(x1), int(y1)), (int(x2), int(y2)),
                      (0, 255, 0), 2)
        cv2.putText(vis, f"id:{i} cls:{cls_id} conf:{conf:.2f}",
                    (int(x1), int(y1) - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (0, 255, 0), 1)

        if masks is None:
            continue

        # 取第 i 个 mask 并 resize 到原图大小
        mask_i = masks[i]  # (Hm, Wm)，0~1
        mask_resized = cv2.resize(
            mask_i,
            (w, h),  # (width, height)
            interpolation=cv2.INTER_NEAREST
        )
        mask_uint8 = (mask_resized > 0.5).astype(np.uint8) * 255

        # 叠加半透明红色 mask，方便看区域
        color = np.array([0, 0, 255], dtype=np.uint8)  # BGR 红
        colored_mask = np.zeros_like(vis, dtype=np.uint8)
        colored_mask[mask_uint8 == 255] = color
        vis = cv2.addWeighted(vis, 1.0, colored_mask, 0.4, 0)

# 1）几何质心（蓝点）
        centroid = compute_centroid(mask_uint8)
        if centroid is not None:
            cx, cy = centroid
            cv2.circle(vis, (int(cx), int(cy)), 4, (255, 0, 0), -1)
            cv2.putText(vis, f"C{i}", (int(cx) + 4, int(cy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)
        else:
            cx, cy = None, None

        # 2）距离变换 + DT 中心（红点）
        # ⚠️ 注意: 这里的 compute_dt_and_center 函数需要你补充实现，它应该返回 距离图 和 DT中心 (gx, gy)
        # 为了让代码可以运行，我先假设 compute_dt_and_center 的实现
        # ⚠️ 假设 compute_dt_and_center(mask) 返回 (dist_map, (gx, gy))
        
        # ------------------- 补充 DT 函数的简单实现 -------------------
        def compute_dt_and_center(mask: np.ndarray):
            # 距离变换只对白色区域（255）内部进行计算
            # 需要对 mask 取反，对背景（0）进行距离变换，得到内部距离
            # cv2.distanceTransform 需要输入 8位 0/1 图，这里是 0/255，需要除以 255
            mask_binary = (mask > 0).astype(np.uint8) 
            # D = cv2.distanceTransform(mask_binary, cv2.DIST_L2, 5) # 距离边界的距离
            # ⚠️ 错误的实现：距离变换应该在前景（物体）上操作，但实际上我们想知道前景内点到前景边界的距离
            # 正确的做法是：对 mask 取反，得到边界，然后计算距离。或者直接对 mask 进行计算，cv2.DIST_L2 会计算 0 到 1 的距离。
            
            # 使用前景 mask (255/0)，计算到 0 (背景/边界) 的距离
            dist = cv2.distanceTransform(mask_binary, cv2.DIST_L2, 5)
            
            # 找到距离最大的点作为 DT 中心
            _, max_val, _, max_loc = cv2.minMaxLoc(dist)
            gx, gy = max_loc
            
            # 如果 mask 没有任何前景点，dist 全为 0，max_val=0，此时返回 None
            if max_val == 0:
                return None, (None, None)
            
            return dist, (gx, gy)
        # -------------------------------------------------------------

        dist, (gx, gy) = compute_dt_and_center(mask_uint8)
        if gx is not None and gy is not None:
            cv2.circle(vis, (int(gx), int(gy)), 4, (0, 0, 255), -1)
            cv2.putText(vis, f"G{i}", (int(gx) + 4, int(gy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        
        # 3）融合策略：决定“最终抓取点 F”（黄色点）
        Fx, Fy = None, None
        
        # 确保质心和距离图都存在，且质心在图内
        if (cx is not None) and (cy is not None) and (dist is not None):
            # 确保质心在距离图的有效索引内
            h_dist, w_dist = dist.shape
            if 0 <= int(cy) < h_dist and 0 <= int(cx) < w_dist:
                dC = dist[int(cy), int(cx)]  # 质心离边界的距离（像素）
                
                # 阈值可以自己调：单位大概是像素
                SAFE_DIST = 5.0      # 认为 >= 5px 就不危险
                DANGER_DIST = 3.0    # < 3px 认为很危险

                if dC >= SAFE_DIST:
                    # 质心本身就够“内部”，直接用质心
                    Fx, Fy = cx, cy
                elif dC < DANGER_DIST and gx is not None and gy is not None:
                    # 很贴边 → 大力矫正，直接用 DT 点
                    Fx, Fy = gx, gy
                elif gx is not None and gy is not None:
                    # 中间区域 → 取 C 和 G 的加权平均，稍微往内部拉一点
                    alpha = 0.5  # 0~1，可自己调；越大越靠近 G
                    Fx = (1 - alpha) * cx + alpha * gx
                    Fy = (1 - alpha) * cy + alpha * gy
                # else:
                    # 如果 dC < SAFE_DIST 且 DT 中心不存在，则 Fx, Fy 仍为 None
            # else:
                # print("警告: 质心在图像边界之外，无法计算距离 dC")

        if Fx is not None and Fy is not None:
            # 画最终抓取点（黄点）
            cv2.circle(vis, (int(Fx), int(Fy)), 5, (0, 255, 255), -1)
            cv2.putText(vis, f"F{i}",
                        (int(Fx) + 4, int(Fy)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                        (0, 255, 255), 1)

        else:
            gx, gy = None, None

        # 打印信息到终端
        print(f"\nInstance {i}: cls={cls_id}, conf={conf:.3f}")
        if (cx is not None) and (cy is not None):
            print(f"  几何质心 C  : ({cx:.1f}, {cy:.1f})")
        else:
            print("  几何质心 C  : 无")

        if (gx is not None) and (gy is not None):
            print(f"  DT 中心 G   : ({gx:.1f}, {gy:.1f})")
        else:
            print("  DT 中心 G   : 无")

        if (cx is not None) and (cy is not None) and (gx is not None) and (gy is not None):
            dist = ((cx - gx) ** 2 + (cy - gy) ** 2) ** 0.5
            print(f"  C 与 G 像素距离: {dist:.2f}")

    cv2.imshow("YOLOv8-Seg + DT Grasp Debug", vis)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
