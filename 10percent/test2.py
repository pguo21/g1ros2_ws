import numpy as np
import matplotlib
# 强制使用非交互式后端，解决 Qt 崩溃问题
matplotlib.use('Agg') 
import matplotlib.pyplot as plt
from sklearn import linear_model

# ================= 配置 =================
REAL_THICKNESS = 0.006  # 6mm
FILE_PATH = "depth_data_backup.npy"
# =======================================

def generate_paper_figure():
    try:
        print(f"正在读取数据: {FILE_PATH}")
        depth_img = np.load(FILE_PATH)
    except FileNotFoundError:
        print("错误：找不到 .npy 文件")
        return

    # 1. 自动截取中心 (200x200)
    H, W = depth_img.shape
    crop = 200
    start_y, start_x = (H - crop)//2, (W - crop)//2
    roi = depth_img[start_y:start_y+crop, start_x:start_x+crop]

    # 2. RANSAC 平面拟合 (拉平桌面)
    y_idx, x_idx = np.indices(roi.shape)
    X_grid = np.stack((x_idx.flatten(), y_idx.flatten()), axis=1)
    Z_val = roi.flatten()
    
    # 过滤无效点
    mask = (Z_val > 0.1) & (Z_val < 1.0)
    if np.sum(mask) < 100:
        print("有效点太少")
        return
        
    ransac = linear_model.RANSACRegressor(residual_threshold=0.002)
    ransac.fit(X_grid[mask], Z_val[mask])
    
    # 计算相对高度
    Z_plane = ransac.predict(X_grid[mask])
    heights = Z_plane - Z_val[mask]
    
    # 提取物体高度 (滤除桌面背景)
    # 这里的阈值设宽松一点，展示出分布的全貌
    obj_heights = heights[(heights > 0.001) & (heights < 0.015)]

    if len(obj_heights) == 0:
        print("未检测到物体高度")
        return

    # 3. 计算统计量
    val_mean = np.mean(obj_heights)
    val_p10 = np.percentile(obj_heights, 90) # Height的90% = Depth的10%

    print(f"统计完成: Mean={val_mean*1000:.2f}mm, P10={val_p10*1000:.2f}mm")

    # 4. 绘制论文级图表
    plt.figure(figsize=(8, 5), dpi=300)
    
    # 绘制直方图
    n, bins, patches = plt.hist(obj_heights * 1000, bins=40, 
                                color='#1f77b4', alpha=0.6, edgecolor='white', 
                                label='Height Distribution')
    
    # 绘制参考线
    plt.axvline(REAL_THICKNESS * 1000, color='green', linestyle='-', linewidth=2.5, 
                label='Ground Truth (6.0mm)')
    plt.axvline(val_mean * 1000, color='orange', linestyle='--', linewidth=2, 
                label=f'Mean ({val_mean*1000:.1f}mm) - Underestimated')
    plt.axvline(val_p10 * 1000, color='red', linestyle='--', linewidth=2, 
                label=f'P10 Strategy ({val_p10*1000:.1f}mm) - Robust Top')
    
    # 标注区域
    plt.text(val_mean*1000 - 0.5, max(n)*0.8, 'Edge Drop-off\nPulling Mean Left', 
             color='orange', ha='right', fontsize=9)

    plt.xlabel('Estimated Height relative to Table (mm)', fontsize=12)
    plt.ylabel('Pixel Count', fontsize=12)
    plt.title('Fig. 4: Robustness of Percentile Estimation vs. Mean', fontsize=13)
    plt.legend()
    plt.grid(alpha=0.2, linestyle=':')
    
    plt.tight_layout()
    plt.savefig('Figure_4_Result.png')
    print("✅ 图片已生成: Figure_4_Result.png (请下载查看)")

if __name__ == "__main__":
    generate_paper_figure()
