import pyrealsense2 as rs
import numpy as np
import cv2
from ultralytics import YOLO

model = YOLO('runs/segment/train2/weights/best.pt')

pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.color, 1280, 720, rs.format.bgr8, 30)
pipeline.start(config)

print("RealSense 实时分割检测开始，按 'q' 退出。")

try:
    while True:
        frames = pipeline.wait_for_frames()
        color_frame = frames.get_color_frame()
        if not color_frame:
            continue
        color_image = np.asanyarray(color_frame.get_data())
        results = model.predict(source=color_image, show=False, conf=0.5, verbose=False)
        result_image = results[0].plot()
        cv2.imshow('YOLOv8 RealSense Segmentation', result_image)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
finally:
    pipeline.stop()
    cv2.destroyAllWindows()
