import pyrealsense2 as rs
import numpy as np
import cv2
import os
import re

save_dir = "./images-test"
os.makedirs(save_dir, exist_ok=True)

# 检查目录已有图片，确定从哪个编号开始
def get_start_count(save_dir):
    max_count = -1
    for fname in os.listdir(save_dir):
        match = re.match(r'image_(\d+)\.jpg', fname)
        if match:
            num = int(match.group(1))
            if num > max_count:
                max_count = num
    return max_count + 1

count = get_start_count(save_dir)

pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
pipeline.start(config)

print("RealSense 启动成功！按 's' 拍照，按 'q' 退出。")

try:
    while True:
        frames = pipeline.wait_for_frames()
        color_frame = frames.get_color_frame()
        if not color_frame:
            continue

        color_image = np.asanyarray(color_frame.get_data())
        cv2.imshow("RealSense Color", color_image)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('s'):
            filename = os.path.join(save_dir, f"image_{count:04d}.jpg")
            cv2.imwrite(filename, color_image)
            print(f"已保存：{filename}")
            count += 1
        elif key == ord('q'):
            break

finally:
    pipeline.stop()
    cv2.destroyAllWindows()

