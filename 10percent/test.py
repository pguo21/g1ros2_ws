import numpy as np
import matplotlib.pyplot as plt
import cv2
import pyrealsense2 as rs
from sklearn import linear_model

# ================= 配置区域 =================
REAL_THICKNESS = 0.005  # 真实厚度 5mm
# 设置为 True 如果你想连接相机重新拍，设置为 False 读取刚才保存的 depth_data_backup.npy
CONNECT_CAMERA = False 
FILE_PATH = "depth_data_backup.npy"
# ===========================================

def get_depth_data():
    if CONNECT_CAMERA:
        print("正在连接 RealSense 相机...")
        pipeline = rs.pipeline()
        config = rs.config()
        config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
        pipeline.start(config)
        for _ in range(30): pipeline.wait_for_frames() # 预热
        frames = pipeline.wait_for_frames()
        depth_frame = frames.get_depth_frame()
        depth_image = np.asanyarray(depth_frame.get_data()) * 0.001 
        np.save("depth_data_backup.npy", depth_image)
        pipeline.stop()
        return depth_image
    else:
        try:
            print(f"正在加载文件: {FILE_PATH}")
            return np.load(FILE_PATH)
        except FileNotFoundError:
            print("错误：找不到文件，请将 CONNECT_CAMERA 设置为 True 先采集一次数据")
            exit()

def fit_plane_and_calc_height(depth_img):
    # 1. 自动截取图像中心 (假设物体在中间)
    H, W = depth_img.shape
    # 截取中心 200x200 的区域，避免边缘干扰
    crop_size = 200
    start_y, start_x = (H - crop_size)//2, (W - crop_size)//2
    roi = depth_img[start_y:start_y+crop_size, start_x:start_x+crop_size]
    
    # 2. 简单的背景/物体分离
    # 假设场景中大部分是桌子，我们用 RANSAC 拟合桌子
    # 构建点云 (u, v, z)
    y_coords, x_coords = np.indices(roi.shape)
    # 展平
    X = np.stack((x_coords.flatten(), y_coords.flatten()), axis=1)
    Z = roi.flatten()
    
    # 过滤掉无效值 (0) 和太远的背景 (>1米)
    valid_mask = (Z > 0.1) & (Z < 1.0)
    X_valid = X[valid_mask]
    Z_valid = Z[valid_mask]
    
    if len(Z_valid) < 100:
        print("有效点太少，无法拟合！")
        return None

    # 3. RANSAC 平面拟合
    # 拟合方程: z = a*x + b*y + c
    ransac = linear_model.RANSACRegressor(residual_threshold=0.002) # 2mm 容差
    ransac.fit(X_valid, Z_valid)
    
    # 预测整个平面的 Z 值
    Z_plane = ransac.predict(X_valid)
    
    # 4. 计算相对高度 (Height = Table_Z - Real_Z)
    # 因为深度越小越高，所以是用 平面深度 - 测量深度
    heights = Z_plane - Z_valid
    
    # 5. 再次清洗高度数据
    # 我们只关心物体，过滤掉桌面(高度接近0的点)和悬浮噪点(高度异常大的点)
    # 假设物体高度在 1mm 到 20mm 之间
    object_heights = heights[(heights > 0.002) & (heights < 0.02)]
    
    if len(object_heights) == 0:
        print("未检测到有效物体高度，可能是 RANSAC 把物体当成桌面拟合了，或者物体太薄。")
        # 备选方案：显示所有正高度
        object_heights = heights[heights > 0.001]
    
    return object_heights

def analyze_and_plot(heights):
    if heights is None or len(heights) == 0: return

    # === 策略核心 ===
    mean_height = np.mean(heights)
    # 注意：如果 heights 是纯净的物体点，P10 应该是较大的值(靠近相机的表面)还是较小的值？
    # 在这里 height = 凸起高度。
    # 物理表面是最高的地方，也就是 height 最大的地方。
    # 但是 P10 策略原文是 "Sorted depth (ascending)", i.e. small depth first.
    # Small depth = Big Height.
    # 所以在 Height 数组中，我们应该找 90% 分位数 (对应 Depth 的 10%)
    p90_height = np.percentile(heights, 90) # 这对应原本策略里的 P10 (Smallest Depth)
    
    error_mean = abs(mean_height - REAL_THICKNESS)
    error_p10 = abs(p90_height - REAL_THICKNESS)
    
    print("-" * 30)
    print(f"真实厚度: {REAL_THICKNESS*1000:.2f} mm")
    print(f"均值估计 (Mean): {mean_height*1000:.2f} mm")
    print(f"P10 策略 (即高度的P90): {p90_height*1000:.2f} mm")
    print("-" * 30)
    
    # === 绘图并保存 ===
    plt.figure(figsize=(10, 6))
    
    # 画直方图
    counts, bins, _ = plt.hist(heights * 1000, bins=50, color='skyblue', alpha=0.7, label='Height Distribution')
    
    # 画线
    plt.axvline(REAL_THICKNESS * 1000, color='green', linestyle='-', linewidth=3, label='Ground Truth')
    plt.axvline(p90_height * 1000, color='red', linestyle='--', linewidth=2, label='P10 Strategy')
    plt.axvline(mean_height * 1000, color='orange', linestyle='--', linewidth=2, label='Mean Estimate')
    
    plt.title("Height Distribution Analysis (Plane Fitted)", fontsize=14)
    plt.xlabel("Height above Table (mm)", fontsize=12)
    plt.ylabel("Pixel Count", fontsize=12)
    plt.legend()
    plt.grid(alpha=0.3)
    
    # 保存图片
    filename = "figure_4_analysis_v2.png"
    plt.savefig(filename, dpi=300)
    print(f"✅ 图表已保存为: {filename}")
    print("请打开这张图片查看分布情况！")

# 执行
data = get_depth_data()
heights = fit_plane_and_calc_height(data)
analyze_and_plot(heights)
