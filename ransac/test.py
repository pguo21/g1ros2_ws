import cv2
import numpy as np
from sklearn.linear_model import RANSACRegressor
import glob
import os
import sys

# ================= 配置区域 =================
# 如果设为 None，则自动查找最新的 PNG 图片
TARGET_IMAGE = None 
# 平面绘制参数
PLANE_THICKNESS = 40       # 半透明光带的宽度 (像素)
PLANE_COLOR = (0, 255, 0)  # 亮绿色 (BGR)
PLANE_ALPHA = 0.3          # 透明度 (0.0 - 1.0)
ARROW_LEN = 60             # 法向量箭头长度
ARROW_COLOR = (0, 255, 255)# 黄色
# ===========================================

def get_target_image():
    # 优先使用脚本开头配置的文件名
    if TARGET_IMAGE and os.path.exists(TARGET_IMAGE):
        return TARGET_IMAGE
    
    # 其次检查命令行参数
    if len(sys.argv) > 1:
        return sys.argv[1]

    # 最后自动查找最新的 png
    png_files = glob.glob("*.png")
    # 排除掉结果图
    png_files = [f for f in png_files if "_schematic.png" not in f]
    
    if not png_files:
        print("错误：当前目录下没有找到 PNG 图片。")
        return None

    return max(png_files, key=os.path.getctime)

def draw_tilted_plane(image_path):
    print(f"正在处理图片: {image_path}...")
    
    # 1. 读取图片
    img = cv2.imread(image_path)
    if img is None:
        print("读取失败")
        return

    overlay = img.copy() # 用于画半透明层
    output = img.copy()  # 用于画实线和箭头
    
    # 2. 提取点云 (白色像素)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # 阈值设为 50，提取较亮的点
    _, mask = cv2.threshold(gray, 50, 255, cv2.THRESH_BINARY)
    points = cv2.findNonZero(mask)
    
    if points is None:
        print("未找到点云数据")
        return
        
    points = points.squeeze()
    # 数据格式转换
    X = points[:, 0].reshape(-1, 1) # x 坐标 (列)
    y = points[:, 1]                # y 坐标 (行)

    # 3. 核心算法：RANSAC 自动拟合倾斜线
    # 这一步会自动计算出斜率 k 和 截距 b
    ransac = RANSACRegressor(random_state=42, residual_threshold=5.0)
    ransac.fit(X, y)
    
    # 计算贯穿整张图的拟合线坐标
    # 取 min 和 max x，保证线画满整个点云区域
    x_min, x_max = int(X.min()), int(X.max())
    
    # 用模型预测对应的 y 值 (这一步就体现了倾斜)
    line_x = np.array([[x_min], [x_max]])
    line_y = ransac.predict(line_x)
    
    # 获得直线的两个端点
    pt1 = (int(line_x[0][0]), int(line_y[0]))
    pt2 = (int(line_x[1][0]), int(line_y[1]))
    
    # 计算斜率和角度 (用于画垂直箭头)
    dx = pt2[0] - pt1[0]
    dy = pt2[1] - pt1[1]
    angle_rad = np.arctan2(dy, dx) # 直线的角度
    normal_angle = angle_rad - np.pi / 2 # 法线的角度 (垂直于直线)

    # ================= 绘制视觉效果 =================

    # 效果 A: 绘制“半透明光带” (The Tilted Slab)
    # 这条宽线会沿着拟合出的斜率画
    cv2.line(overlay, pt1, pt2, PLANE_COLOR, PLANE_THICKNESS)
    # 混合图片实现透明效果
    cv2.addWeighted(overlay, PLANE_ALPHA, output, 1 - PLANE_ALPHA, 0, output)

    # 效果 B: 绘制“核心实线” (Core Line)
    # 在光带中间画一条细线，表示精确的数学平面
    cv2.line(output, pt1, pt2, (150, 255, 150), 2, cv2.LINE_AA)

    # 效果 C: 绘制“法向量箭头” (Normal Vectors)
    # 箭头会垂直于倾斜的平面指向外侧
    num_arrows = 3
    for i in range(1, num_arrows + 1):
        # 线性插值找到箭头起点的坐标
        t = i / (num_arrows + 1)
        cx = int(pt1[0] * (1 - t) + pt2[0] * t)
        cy = int(pt1[1] * (1 - t) + pt2[1] * t)
        
        # 计算箭头终点坐标 (利用法线角度)
        tip_x = int(cx + ARROW_LEN * np.cos(normal_angle))
        tip_y = int(cy + ARROW_LEN * np.sin(normal_angle))
        
        # 画箭头
        cv2.arrowedLine(output, (cx, cy), (tip_x, tip_y), ARROW_COLOR, 2, tipLength=0.3)
        
        # 在箭头旁边标个 n
        if i == num_arrows // 2 + 1: # 只在中间箭头标
             cv2.putText(output, "n", (tip_x + 5, tip_y - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, ARROW_COLOR, 1, cv2.LINE_AA)

    # 效果 D: 文字标注
    label = "RANSAC Fitted Plane"
    text_pos = (pt1[0], pt1[1] - 50)
    # 文字描边
    cv2.putText(output, label, text_pos, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 4, cv2.LINE_AA)
    # 文字填充
    cv2.putText(output, label, text_pos, cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2, cv2.LINE_AA)

    # 4. 保存结果
    output_filename = image_path.replace(".png", "_schematic.png")
    cv2.imwrite(output_filename, output)
    print(f"√ 成功！已生成倾斜拟合示意图: {output_filename}")

if __name__ == "__main__":
    target = get_target_image()
    if target:
        draw_tilted_plane(target)
