from ultralytics import YOLO

def train():
    # 1. 加载模型
    # yolov8n-seg.pt 是纳米级模型，速度最快，适合实时抓取
    # 如果你的显卡显存够大(>6G)且觉得精度不够，可以换成 yolov8s-seg.pt
    model = YOLO('yolov8m-seg.pt') 

    # 2. 开始训练
    results = model.train(
        # 【重要】这里填你下载的数据集中 data.yaml 的绝对路径
        data='/home/ntu/g1ros2_ws/yolo/data.yaml', 
        
        epochs=150,           # 训练 150 轮通常够了，看 Loss 收敛情况
        imgsz=640,            # 图像大小，与你推理时保持一致
        batch=16,             # 显存如果爆了就改小，比如 8 或 4
        device='cpu',             # 使用 GPU 0，如果没有 GPU 就填 'cpu'
        
        # === 数据增强策略 (针对金属反光物体优化) ===
        augment=True,
        hsv_h=0.015,          # 色调微调
        hsv_s=0.7,            # 饱和度大幅变动 (应对反光造成的色彩丢失)
        hsv_v=0.4,            # 亮度大幅变动 (应对反光高光)
        degrees=180,          # 允许 +/- 180 度旋转 (非常重要！器械是乱摆的)
        translate=0.1,        # 允许小幅度平移
        scale=0.5,            # 允许缩放 (模拟器械远近)
        flipud=0.5,           # 上下翻转
        fliplr=0.5,           # 左右翻转
        mosaic=1.0,           # 马赛克增强 (拼接图片，利于小物体检测)
        
        # === 其他设置 ===
        workers=4,            # 数据加载线程数
        project='runs/segment', # 结果保存路径
        name='surgical_tool',   # 训练任务名称
        exist_ok=True           # 覆盖同名结果
    )

if __name__ == '__main__':
    train()
