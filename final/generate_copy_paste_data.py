import cv2
import numpy as np
import os
import random
import glob
from tqdm import tqdm

# ================= 配置区域 =================
INPUT_IMG_DIR = "datasets/data/images"   # 原图路径
INPUT_LABEL_DIR = "datasets/data/labels" # 原标签路径 (如果没有会自动尝试自动分割)
OUTPUT_IMG_DIR = "datasets/data_aug/images"
OUTPUT_LABEL_DIR = "datasets/data_aug/labels"

# 增强参数
GENERATE_COUNT = 2000  # 想要生成多少张合成图
MAX_OBJECTS_PER_IMG = 20 # 每张图最多贴多少个物体 (制造高密度)
MIN_OBJECTS_PER_IMG = 5
SCALE_RANGE = (0.8, 1.2) # 缩放范围
ROTATION_RANGE = (-180, 180) # 旋转范围

# [重要] 类别映射 (请确保你的文件名包含这些字符串，以便自动识别)
CLASS_NAMES = ['daobing', 'jiandao', 'lagou', 'niezi', 'qianzi', 'small niezi', 'wangoujian'] 

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def read_yolo_polygon(txt_path, img_w, img_h):
    """读取 YOLO 格式的 Polygon 标签"""
    objects = []
    if not os.path.exists(txt_path):
        return objects
    
    with open(txt_path, 'r') as f:
        lines = f.readlines()
        
    for line in lines:
        parts = list(map(float, line.strip().split()))
        cls_id = int(parts[0])
        coords = parts[1:]
        
        # 还原坐标到像素
        points = []
        for i in range(0, len(coords), 2):
            x = coords[i] * img_w
            y = coords[i+1] * img_h
            points.append([x, y])
        
        objects.append({
            'class': cls_id,
            'points': np.array(points, dtype=np.int32)
        })
    return objects

def auto_segment_polygon(img, cls_id):
    """
    [新增功能] 如果没有标签，尝试利用 OpenCV 自动分割物体
    假设：背景较暗，物体较亮 (或反之)，且背景单一
    """
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # 1. 二值化 (如果背景是黑色的，用 THRESH_BINARY；如果是白底，用 THRESH_BINARY_INV)
    # 这里使用 OTSU 自动寻找阈值，适应性更强
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    
    # 2. 寻找轮廓
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    objects = []
    if not contours:
        return objects
        
    # 3. 筛选最大的轮廓作为物体 (过滤噪点)
    cnt = max(contours, key=cv2.contourArea)
    
    # 如果轮廓太小，可能是噪点
    if cv2.contourArea(cnt) < 1000:
        return objects
        
    # 4. 格式化为与 read_yolo_polygon 一致的格式
    # reshape (-1, 2) 是因为 contour 原始形状是 (N, 1, 2)
    objects.append({
        'class': cls_id,
        'points': cnt.reshape(-1, 2).astype(np.int32)
    })
    
    return objects

def extract_object_masks(img, objects):
    """从原图中抠出物体"""
    extracted = []
    for obj in objects:
        points = obj['points']
        # 1. 计算包围盒
        x, y, w, h = cv2.boundingRect(points)
        if w <= 0 or h <= 0: continue
        
        # 2. 截取 ROI
        roi = img[y:y+h, x:x+w]
        
        # 3. 创建 Mask
        mask = np.zeros((h, w), dtype=np.uint8)
        # 将点平移到 ROI 坐标系
        shifted_points = points - np.array([x, y])
        cv2.fillPoly(mask, [shifted_points], 255)
        
        # 4. 抠图 (RGBA)
        obj_img = cv2.cvtColor(roi, cv2.COLOR_BGR2BGRA)
        obj_img[:, :, 3] = mask # Alpha 通道
        
        extracted.append({
            'img': obj_img,
            'class': obj['class'],
            'mask': mask
        })
    return extracted

def random_transform(obj_dict):
    """随机旋转和缩放物体"""
    img = obj_dict['img']
    h, w = img.shape[:2]
    
    # 随机参数
    scale = random.uniform(*SCALE_RANGE)
    angle = random.uniform(*ROTATION_RANGE)
    
    # 计算变换矩阵
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, scale)
    
    # 计算新画布大小 (避免旋转后被裁切)
    cos = np.abs(M[0, 0])
    sin = np.abs(M[0, 1])
    new_w = int((h * sin) + (w * cos))
    new_h = int((h * cos) + (w * sin))
    
    M[0, 2] += (new_w / 2) - center[0]
    M[1, 2] += (new_h / 2) - center[1]
    
    # 执行变换
    transformed_img = cv2.warpAffine(img, M, (new_w, new_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0,0,0,0))
    
    return transformed_img

def paste_object(bg_img, obj_img, labels_list, cls_id):
    """将物体粘贴到背景上，并记录新的 Polygon"""
    bg_h, bg_w = bg_img.shape[:2]
    obj_h, obj_w = obj_img.shape[:2]
    
    if obj_w >= bg_w or obj_h >= bg_h:
        return # 物体比背景还大，跳过
    
    # 随机位置
    x_offset = random.randint(0, bg_w - obj_w)
    y_offset = random.randint(0, bg_h - obj_h)
    
    # Alpha Blending 粘贴
    roi = bg_img[y_offset:y_offset+obj_h, x_offset:x_offset+obj_w]
    
    # 提取 Alpha
    mask = obj_img[:, :, 3] / 255.0
    inv_mask = 1.0 - mask
    
    for c in range(3):
        roi[:, :, c] = (mask * obj_img[:, :, c] + inv_mask * roi[:, :, c])
        
    bg_img[y_offset:y_offset+obj_h, x_offset:x_offset+obj_w] = roi
    
    # 获取新的轮廓用于标签
    # 提取变换后物体的 Mask
    alpha_mask = obj_img[:, :, 3]
    contours, _ = cv2.findContours(alpha_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        cnt = max(contours, key=cv2.contourArea)
        # 平移轮廓到背景坐标
        cnt = cnt.reshape(-1, 2)
        cnt += np.array([x_offset, y_offset])
        
        # 归一化并添加到标签列表
        poly_norm = []
        for pt in cnt:
            poly_norm.append(pt[0] / bg_w)
            poly_norm.append(pt[1] / bg_h)
            
        labels_list.append((cls_id, poly_norm))

def main():
    ensure_dir(OUTPUT_IMG_DIR)
    ensure_dir(OUTPUT_LABEL_DIR)
    
    print(">>> 1. Loading Source Data...")
    img_paths = glob.glob(os.path.join(INPUT_IMG_DIR, "*.jpg")) + glob.glob(os.path.join(INPUT_IMG_DIR, "*.png"))
    
    if not img_paths:
        print(f"No images found in {INPUT_IMG_DIR}!")
        return

    # 建立素材库
    object_library = []
    
    for p in tqdm(img_paths, desc="Extracting Objects"):
        img = cv2.imread(p)
        if img is None: continue
        
        h, w = img.shape[:2]
        base_name = os.path.splitext(os.path.basename(p))[0]
        txt_path = os.path.join(INPUT_LABEL_DIR, base_name + ".txt")
        
        # 优先读取 TXT，如果没有则尝试自动分割
        objs = read_yolo_polygon(txt_path, w, h)
        
        if not objs:
            # 尝试通过文件名推断类别
            inferred_cls = -1
            for idx, name in enumerate(CLASS_NAMES):
                if name.lower() in base_name.lower():
                    inferred_cls = idx
                    break
            
            if inferred_cls != -1:
                # 只有当背景干净（黑/白）时有效
                objs = auto_segment_polygon(img, inferred_cls)
            else:
                pass 
                # print(f"Skipping {base_name}: No label file and filename matches no class.")

        extracted = extract_object_masks(img, objs)
        object_library.extend(extracted)
        
    print(f">>> Extracted {len(object_library)} object instances.")
    if len(object_library) == 0:
        print("No objects found! Please ensure images exist and either have labels or filenames containing class names (forceps, etc.).")
        return

    print(">>> 2. Generating Synthetic Scenes...")
    
    for i in tqdm(range(GENERATE_COUNT), desc="Generating"):
        # 方案A: 纯黑背景 (默认)
        bg_h, bg_w = 640, 640
        canvas = np.zeros((bg_h, bg_w, 3), dtype=np.uint8)
        
        num_objs = random.randint(MIN_OBJECTS_PER_IMG, MAX_OBJECTS_PER_IMG)
        new_labels = []
        
        # 随机抽取物体粘贴
        for _ in range(num_objs):
            obj_data = random.choice(object_library)
            transformed_obj = random_transform(obj_data)
            paste_object(canvas, transformed_obj, new_labels, obj_data['class'])
            
        # 保存图片
        out_name = f"aug_copy_paste_{i:04d}"
        cv2.imwrite(os.path.join(OUTPUT_IMG_DIR, out_name + ".jpg"), canvas)
        
        # 保存标签
        with open(os.path.join(OUTPUT_LABEL_DIR, out_name + ".txt"), 'w') as f:
            for lbl in new_labels:
                cls_id = lbl[0]
                coords = lbl[1]
                coords_str = " ".join([f"{x:.6f}" for x in coords])
                f.write(f"{cls_id} {coords_str}\n")
                
    print(f">>> Done! Saved to {OUTPUT_IMG_DIR}")

if __name__ == "__main__":
    main()
