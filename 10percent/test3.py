import numpy as np
import matplotlib
matplotlib.use('Agg') # 无头模式，防止 Qt 崩溃
import matplotlib.pyplot as plt
from sklearn import linear_model

# ================= 配置 =================
FILE_PATH = "depth_data_backup.npy"
REAL_THICKNESS = 0.006 # 5mm
# =======================================

def plot_cross_section():
    try:
        depth_img = np.load(FILE_PATH)
    except FileNotFoundError:
        print("错误：找不到 depth_data_backup.npy 文件")
        return

    # 1. 截取中心 (200x200)
    H, W = depth_img.shape
    crop = 200
    start_y, start_x = (H - crop)//2, (W - crop)//2
    roi = depth_img[start_y:start_y+crop, start_x:start_x+crop]

    # 2. 准备数据进行拟合
    y_idx, x_idx = np.indices(roi.shape)
    # X_grid 是所有像素的坐标 (40000, 2)
    X_grid = np.stack((x_idx.flatten(), y_idx.flatten()), axis=1)
    # Z_val 是所有像素的深度 (40000,)
    Z_val = roi.flatten()
    
    # 创建掩膜只用于拟合 (过滤掉无效点)
    mask = (Z_val > 0.1) & (Z_val < 1.0)
    
    print(f"拟合使用的有效点数: {np.sum(mask)}")
    
    # RANSAC 拟合
    ransac = linear_model.RANSACRegressor(residual_threshold=0.002)
    ransac.fit(X_grid[mask], Z_val[mask])
    
    # === 关键修正步骤 ===
    # 使用拟合好的模型，预测【所有点】的桌面深度，而不仅仅是 mask 内的点
    Z_plane_full = ransac.predict(X_grid)
    
    # 计算全图的高度差 (Height = Table - Depth)
    heights_flat_full = Z_plane_full - Z_val
    
    # 现在大小是 40000 -> 200x200，可以 reshape 了
    heights_2d = heights_flat_full.reshape(roi.shape)

    # 3. 寻找最佳切片位置
    # 为了避免切到空的地方，我们取高度最大的那一行的位置作为参考
    # 先把极端噪点过滤一下再找最大值，防止找错
    clean_heights = np.where(heights_2d > 0.02, 0, heights_2d) # 忽略大于2cm的噪点
    mid_row = np.argmax(np.max(clean_heights, axis=1)) 
    
    # 提取这一行的数据
    profile = heights_2d[mid_row, :] * 1000 # 转 mm

    # 简单的平滑处理（为了图表好看一点，去掉极端的单点噪声，可选）
    # profile = np.convolve(profile, np.ones(3)/3, mode='same')

    # 4. 绘图
    plt.figure(figsize=(10, 5), dpi=300)
    
    x_axis = np.arange(len(profile))
    
    # 绘制原始波形
    # 将小于 -2mm 的背景噪点设为 NaN 以便绘图断开，或者直接画
    plt.plot(x_axis, profile, color='#1f77b4', linewidth=1.5, label='Measured Depth Profile')
    plt.fill_between(x_axis, profile, 0, where=(profile > 0), color='#1f77b4', alpha=0.1)

    # 绘制参考线
    GLOBAL_MEAN = 3.2 # 来自上一张图的结果
    GLOBAL_P10 = 6.1  # 来自上一张图的结果

    plt.axhline(REAL_THICKNESS * 1000, color='green', linewidth=2.5, label='Ground Truth (5.0mm)')
    plt.axhline(GLOBAL_MEAN, color='orange', linestyle='--', linewidth=2, label=f'Mean ({GLOBAL_MEAN}mm)')
    plt.axhline(GLOBAL_P10, color='red', linestyle='--', linewidth=2, label=f'P10 Strategy ({GLOBAL_P10}mm)')

    plt.title(f'Fig. 5: Cross-Sectional Profile (Row {mid_row})', fontsize=14)
    plt.xlabel('Pixel Position (Lateral)', fontsize=12)
    plt.ylabel('Height relative to Table (mm)', fontsize=12)
    plt.ylim(-2, 12) 
    plt.legend(loc='upper right')
    plt.grid(alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('Figure_5_Profile.png')
    print("✅ 成功！截面图已生成: Figure_5_Profile.png")

if __name__ == "__main__":
    plot_cross_section()
