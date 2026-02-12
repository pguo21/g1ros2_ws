import os
import cv2
import csv
import numpy as np
from ultralytics import YOLO

# ================== 配置区域 ==================
# 1. YOLO 模型（你的分割模型）
MODEL_PATH = "/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt"

# 2. 需要标注的图片所在文件夹
IMG_DIR = "/home/ntu/g1ros2_ws/grasp/images"

# 3. 输出的 CSV 文件路径（如果存在则追加，不存在则新建）
CSV_PATH = "/home/ntu/g1ros2_ws/grasp/selector_labels.csv"

# 4. 支持的图片扩展名
IMG_EXTS = [".jpg", ".jpeg", ".png", ".bmp"]
# =============================================


# 全局状态，用于 mouse callback 访问
state = {
    "current_image_name": None,
    "current_img": None,
    "current_res": None,
    "model_names": None,
    "csv_writer": None,
    "csv_file": None,
    "window_name": "selector_labeler",
    "marks": []  # 当前图片上所有已标注的点 [(x,y,inst_id,class_name), ...]
}



def find_instance_by_click(res, x, y, img_shape):
    """
    根据鼠标点击的 (x, y)，判断属于哪个 instance_id

    优先级：
    1) mask 中包含该点的 instance（可能有多个） -> 选面积最小的那个
    2) 没有 mask（或点不在任何 mask 中）：
       - 若 bbox 包含点 -> 选面积最小的
       - 否则 -> 选 bbox 中心距离该点最近的
    """
    h, w = img_shape[:2]

    if res.boxes is None or len(res.boxes) == 0:
        return None

    boxes = res.boxes.xyxy.cpu().numpy()
    clss = res.boxes.cls.cpu().numpy()

    # 先看是否有 mask
    if res.masks is not None:
        masks = res.masks.data.cpu().numpy()  # (N, Hm, Wm)
        # resize 到原图大小
        resized_masks = []
        for i in range(masks.shape[0]):
            mask_i = masks[i]
            mask_resized = cv2.resize(mask_i, (w, h), interpolation=cv2.INTER_NEAREST)
            mask_bin = (mask_resized > 0.5).astype(np.uint8)
            resized_masks.append(mask_bin)
        resized_masks = np.stack(resized_masks, axis=0)  # (N, H, W)

        inside_ids = []
        for i in range(resized_masks.shape[0]):
            # 注意 (y, x) 顺序
            if resized_masks[i, y, x] > 0:
                inside_ids.append(i)

        if inside_ids:
            # 多个都包含，选 bbox 面积最小的
            areas = []
            for i in inside_ids:
                x1, y1, x2, y2 = boxes[i]
                area = (x2 - x1) * (y2 - y1)
                areas.append((i, area))
            areas.sort(key=lambda x: x[1])
            return areas[0][0]

    # 如果没有 mask 或不在任何 mask 中，退化到 bbox 判断
    candidate_ids = []
    for i, (x1, y1, x2, y2) in enumerate(boxes):
        if (x >= x1) and (x <= x2) and (y >= y1) and (y <= y2):
            candidate_ids.append(i)

    if candidate_ids:
        # 同样选面积最小的
        areas = []
        for i in candidate_ids:
            x1, y1, x2, y2 = boxes[i]
            area = (x2 - x1) * (y2 - y1)
            areas.append((i, area))
        areas.sort(key=lambda x: x[1])
        return areas[0][0]

    # 如果 bbox 也不包含，则选 bbox 中心最近的
    min_dist = 1e9
    best_id = None
    for i, (x1, y1, x2, y2) in enumerate(boxes):
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        dist = (cx - x) ** 2 + (cy - y) ** 2
        if dist < min_dist:
            min_dist = dist
            best_id = i

    return best_id


def mouse_callback(event, x, y, flags, param):
    if event != cv2.EVENT_LBUTTONDOWN:
        return

    if state["current_res"] is None or state["current_img"] is None:
        return

    img = state["current_img"]
    res = state["current_res"]
    names = state["model_names"]
    writer = state["csv_writer"]
    image_name = state["current_image_name"]

    h, w = img.shape[:2]

    inst_id = find_instance_by_click(res, x, y, img.shape)
    if inst_id is None:
        print(f"[click] ({x}, {y}) -> 未找到对应的检测实例，忽略。")
        return

    boxes = res.boxes.xyxy.cpu().numpy()
    clss = res.boxes.cls.cpu().numpy()

    cls_id = int(clss[inst_id])
    # names 可能是 dict / list，这里做一个稳妥处理
    if isinstance(names, dict):
        cls_name = names.get(cls_id, str(cls_id))
    else:
        try:
            cls_name = names[cls_id]
        except Exception:
            cls_name = str(cls_id)

    # 写入 CSV
    writer.writerow({
        "image_name": image_name,
        "instance_id": inst_id,
        "class_id": cls_name,
        "x_h": x,
        "y_h": y
    })
    state["csv_file"].flush()

    # 把这个标注点放进 marks，供主循环统一画出来
    state["marks"].append((x, y, inst_id, cls_name))

    print(f"[click] image={image_name}, instance_id={inst_id}, "
          f"class={cls_name}, x_h={x}, y_h={y}  -> 已写入 CSV")


    # 在图上画一个黄点做反馈
    disp = img.copy()
    # 画所有 bbox + id + class
    boxes = res.boxes.xyxy.cpu().numpy()
    clss = res.boxes.cls.cpu().numpy()
    confs = res.boxes.conf.cpu().numpy()
    for i in range(len(boxes)):
        x1, y1, x2, y2 = boxes[i]
        cid = int(clss[i])
        cname = names[cid] if names is not None and cid in names else str(cid)
        conf = confs[i]
        cv2.rectangle(disp, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
        cv2.putText(disp, f"id:{i} {cname} {conf:.2f}",
                    (int(x1), int(y1) - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    cv2.circle(disp, (x, y), 5, (0, 255, 255), -1)
    cv2.imshow(state["window_name"], disp)


def main():
    # 1. 准备图片列表
    img_files = []
    for name in sorted(os.listdir(IMG_DIR)):
        _, ext = os.path.splitext(name)
        if ext.lower() in IMG_EXTS:
            img_files.append(name)

    if not img_files:
        print(f"⚠️ 在 {IMG_DIR} 下没有找到任何图片")
        return

    # 2. 准备 CSV 文件
    file_exists = os.path.exists(CSV_PATH)
    csv_file = open(CSV_PATH, "a", newline="")
    fieldnames = ["image_name", "instance_id", "class_id", "x_h", "y_h"]
    writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
    if not file_exists:
        writer.writeheader()

    # 3. 加载模型
    model = YOLO(MODEL_PATH)
    names = model.model.names  # dict: id -> name

    state["csv_writer"] = writer
    state["csv_file"] = csv_file
    state["model_names"] = names

    win_name = state["window_name"]
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.setMouseCallback(win_name, mouse_callback)

    print("使用说明：")
    print("  - 左键点击：标注一个理想抓取点（自动匹配 instance 和 class）")
    print("  - 每点一次，自动写一行到 CSV")
    print("  - 键盘 'n'：切换到下一张图片")
    print("  - 键盘 'q' 或 ESC：退出程序\n")

    # 4. 遍历图片
    for idx, image_name in enumerate(img_files):
        img_path = os.path.join(IMG_DIR, image_name)
        img = cv2.imread(img_path)
        if img is None:
            print(f"⚠️ 无法读取图片: {img_path}，跳过")
            continue

        print(f"\n===== [{idx+1}/{len(img_files)}] 标注图片: {image_name} =====")

        # YOLO 推理
        results = model(img)
        res = results[0]

        state["current_image_name"] = image_name
        state["current_img"] = img
        state["current_res"] = res
        state["marks"] = []

        # 画检测结果
        disp = img.copy()
        if res.boxes is not None and len(res.boxes) > 0:
            boxes = res.boxes.xyxy.cpu().numpy()
            clss = res.boxes.cls.cpu().numpy()
            confs = res.boxes.conf.cpu().numpy()

            for i in range(len(boxes)):
                x1, y1, x2, y2 = boxes[i]
                cid = int(clss[i])
                if isinstance(names, dict):
                    cname = names.get(cid, str(cid))
                else:
                    try:
                        cname = names[cid]
                    except Exception:
                        cname = str(cid)
                conf = confs[i]
                print(f"  Instance {i}: cls_id={cid} ({cname}), "
                      f"box=({x1:.1f},{y1:.1f},{x2:.1f},{y2:.1f}), conf={conf:.3f}")
        else:
            print("  ⚠️ 此图片没有检测到任何器械")

        # 进入当前图片的交互循环：可以点多次，然后按 n / q
        while True:
            disp = img.copy()

            # 画所有 bbox
            if res.boxes is not None and len(res.boxes) > 0:
                boxes = res.boxes.xyxy.cpu().numpy()
                clss = res.boxes.cls.cpu().numpy()
                confs = res.boxes.conf.cpu().numpy()
                for i in range(len(boxes)):
                    x1, y1, x2, y2 = boxes[i]
                    cid = int(clss[i])
                    if isinstance(names, dict):
                        cname = names.get(cid, str(cid))
                    else:
                        try:
                            cname = names[cid]
                        except Exception:
                            cname = str(cid)
                    conf = confs[i]
                    cv2.rectangle(disp, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 0), 2)
                    cv2.putText(disp, f"id:{i} {cname} {conf:.2f}",
                                (int(x1), int(y1) - 5),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            # 画当前图片上所有已点击的点（黄色）
            for (mx, my, mid, mcls) in state["marks"]:
                cv2.circle(disp, (mx, my), 5, (0, 255, 255), -1)
                cv2.putText(disp, f"{mid}",
                            (mx + 4, my),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (0, 255, 255), 1)

            cv2.imshow(win_name, disp)
            key = cv2.waitKey(50)
            if key in (ord('n'), ord('N')):
                print("→ 切换到下一张图片")
                break
            if key in (ord('q'), ord('Q'), 27):
                print("→ 退出标注")
                csv_file.close()
                cv2.destroyAllWindows()
                return
        

    csv_file.close()
    cv2.destroyAllWindows()
    print("\n🎉 所有图片标注结束，CSV 已保存：", CSV_PATH)


if __name__ == "__main__":
    main()
