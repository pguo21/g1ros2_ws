import cv2
import os

# 配置：你的模板文件夹路径
TEMPLATE_DIR = "templates_lib"

def mouse_callback(event, x, y, flags, param):
    """
    鼠标点击回调函数：点击图片，打印坐标
    """
    img_display = param[0]  # 获取图像引用
    img_clean = param[1]    # 获取原始干净图像用于重绘

    if event == cv2.EVENT_LBUTTONDOWN:
        # 1. 打印坐标，格式直接可以直接复制到yaml
        print(f"  ✅ 选中坐标 (grasp_center): [{x}, {y}]")
        
        # 2. 视觉反馈：在图上画个圈，让你知道点哪了
        # 恢复干净图像，避免画满圈圈
        img_display[:] = img_clean[:] 
        # 画十字准星
        cv2.drawMarker(img_display, (x, y), (127, 127, 127), cv2.MARKER_CROSS, 20, 2)
        cv2.circle(img_display, (x, y), 3, (255, 255, 255), -1)
        
        cv2.imshow("Template Annotator", img_display)

def main():
    if not os.path.exists(TEMPLATE_DIR):
        print(f"❌ 错误: 找不到文件夹 '{TEMPLATE_DIR}'，请先运行生成脚本！")
        return

    # 获取所有png文件
    files = [f for f in os.listdir(TEMPLATE_DIR) if f.lower().endswith(".png")]
    files.sort()

    if not files:
        print(f"⚠️  文件夹 '{TEMPLATE_DIR}' 是空的。")
        return

    print("="*50)
    print(" 🖐️  标准模板抓取点标注工具 (Grasp Point Annotator)")
    print("="*50)
    print(" 操作说明:")
    print(" 1. 鼠标左键点击图片中你认为【最适合抓取】的位置（如手柄重心）。")
    print(" 2. 控制台会显示坐标 [x, y]，请复制到 yaml 文件中。")
    print(" 3. 按任意键 (如 Space) 切换下一张图片。")
    print(" 4. 按 'q' 退出。")
    print("="*50)

    for i, f in enumerate(files):
        path = os.path.join(TEMPLATE_DIR, f)
        img = cv2.imread(path)
        
        if img is None:
            print(f"无法读取 {f}")
            continue

        # 这里的 img 会被修改用于显示，img_clean 保持原样用于重置
        img_display = img.copy()
        img_clean = img.copy()

        print(f"\n[{i+1}/{len(files)}] 正在标注: {f}")
        print(f"  - 图片尺寸: {img.shape[1]}x{img.shape[0]}")
        
        cv2.namedWindow("Template Annotator")
        # 传递列表作为参数，实现引用传递
        cv2.setMouseCallback("Template Annotator", mouse_callback, [img_display, img_clean])
        
        cv2.imshow("Template Annotator", img_display)
        
        key = cv2.waitKey(0)
        if key & 0xFF == ord('q'):
            print("退出标注。")
            break

    cv2.destroyAllWindows()
    print("\n✅ 所有图片浏览完毕。")

if __name__ == "__main__":
    main()
