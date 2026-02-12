import cv2
import numpy as np
import os

# ================= 配置 =================
INPUT_DIR = "raw_phone_photos"    # 存放你扣好图的文件夹
OUTPUT_DIR = "templates_lib"      # 输出文件夹

def ensure_dir(directory):
    if not os.path.exists(directory):
        os.makedirs(directory)

def process_simple_binary(image_path, save_name):
    print(f"处理: {save_name} ...")
    
    # 1. 读取图片 (关键：使用 IMREAD_UNCHANGED 读取透明通道)
    img = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)
    
    if img is None:
        print(f"  [Error] 无法读取 {save_name}")
        return

    # 2. 判断是否有透明通道 (Alpha Channel)
    # 绝大多数“扣图”后的 PNG 都有 4 个通道 (B, G, R, Alpha)
    if len(img.shape) == 3 and img.shape[2] == 4:
        # 取出第4个通道（透明度通道）
        alpha_channel = img[:, :, 3]
        
        # 只要有一点点不透明，就认为是物体 -> 变白 (255)
        # 完全透明的地方 -> 变黑 (0)
        _, binary = cv2.threshold(alpha_channel, 0, 255, cv2.THRESH_BINARY)
        
    else:
        # 3. 如果没有透明通道 (比如 JPG，或者是纯色背景的 PNG)
        # 先转灰度
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img # 已经是灰度图

        # 这里假设你的扣图背景是 黑色的 或者是很暗的
        # 如果有像素值 > 0，就认为是物体 -> 变白
        _, binary = cv2.threshold(gray, 1, 255, cv2.THRESH_BINARY)
        
        # 【注意】如果你的扣图背景是白色的 (JPG常见)，上面的代码会把背景变成白色。
        # 如果发现结果是反的（背景白，物体黑），请把上面的代码改成：
        # _, binary = cv2.threshold(gray, 250, 255, cv2.THRESH_BINARY_INV)

    # 4. 保存
    save_path = os.path.join(OUTPUT_DIR, os.path.splitext(save_name)[0] + ".png")
    cv2.imwrite(save_path, binary)
    print(f"  - ✅ 完成: {save_path}")

def main():
    ensure_dir(INPUT_DIR)
    ensure_dir(OUTPUT_DIR)
    
    files = [f for f in os.listdir(INPUT_DIR) if f.lower().endswith(('.jpg', '.png', '.jpeg', '.heic', '.bmp'))]
    
    if not files:
        print(f"文件夹 {INPUT_DIR} 是空的！")
        return
        
    for f in files:
        process_simple_binary(os.path.join(INPUT_DIR, f), f)

if __name__ == "__main__":
    main()
