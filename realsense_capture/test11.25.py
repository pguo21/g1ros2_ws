import os, math

import numpy as np

import cv2

from ultralytics import YOLO

import pyrealsense2 as rs



try:

    from scipy.spatial.transform import Rotation as R

    SCIPY_OK = True

except Exception:

    SCIPY_OK = False



# ================== 配置区域 ==================

MODEL_PATH = '/home/ntu/g1ros2_ws/realsense_capture/runs/segment/train2/weights/best.pt'



FRAME_WIDTH, FRAME_HEIGHT = 640, 480

YOLO_PROCESS_SKIP_FRAMES = 0 # 每一帧都检测，保证跟踪流畅

CONF_THR, IOU_THR = 0.6, 0.6



# 瞬移阈值 (仅在搜索模式下生效)

JUMP_THRESHOLD = 50.0  

SMOOTH_ALPHA = 0.3 



# 跟踪阈值：如果新旧框的 IoU 大于此值，认为是同一个物体

TRACKING_IOU_THRESH = 0.3



# 相机内参

FX, FY = 610.0, 610.0

CX, CY = 320.0, 240.0

DEFAULT_DEPTH_Zc = 0.60



# ================== 坐标转换 ==================

theta_rad = math.radians(42.0)

x_cam_in_base = np.array([0.0, -1.0, 0.0])

z_cam_in_base = np.array([math.sin(theta_rad), 0.0, -math.cos(theta_rad)])

y_cam_in_base = np.cross(z_cam_in_base, x_cam_in_base)

y_cam_in_base /= np.linalg.norm(y_cam_in_base)



R_cam_to_robot = np.stack([x_cam_in_base, y_cam_in_base, z_cam_in_base], axis=1)

T_CAMERA_TO_ROBOT = np.eye(4)

T_CAMERA_TO_ROBOT[:3, :3] = R_cam_to_robot

T_CAMERA_TO_ROBOT[:3,  3] = np.array([0.0476, 0.0, 0.486])





# ================== 辅助函数 ==================



def calculate_iou(box1, box2):

    """计算两个矩形框的交并比 (IoU) 用于跟踪"""

    # box: [x1, y1, x2, y2]

    xA = max(box1[0], box2[0])

    yA = max(box1[1], box2[1])

    xB = min(box1[2], box2[2])

    yB = min(box1[3], box2[3])



    interArea = max(0, xB - xA) * max(0, yB - yA)

    box1Area = (box1[2] - box1[0]) * (box1[3] - box1[1])

    box2Area = (box2[2] - box2[0]) * (box2[3] - box2[1])



    iou = interArea / float(box1Area + box2Area - interArea + 1e-6)

    return iou



def smooth_point_adaptive(prev, new, distance_threshold=JUMP_THRESHOLD):

    if prev is None: return new, True

    dist = math.sqrt((prev[0]-new[0])**2 + (prev[1]-new[1])**2)

    if dist > distance_threshold:

        return new, True 

    else:

        alpha = SMOOTH_ALPHA

        return (int(prev[0]*(1-alpha) + new[0]*alpha), 

                int(prev[1]*(1-alpha) + new[1]*alpha)), False



def smooth_angle_adaptive(prev, new, reset_flag):

    if prev is None or reset_flag: return new % 180.0

    alpha = 0.1 

    rad_prev = math.radians(prev * 2) 

    rad_new  = math.radians(new * 2)

    x = (1 - alpha) * math.cos(rad_prev) + alpha * math.cos(rad_new)

    y = (1 - alpha) * math.sin(rad_prev) + alpha * math.sin(rad_new)

    ang = math.degrees(math.atan2(y, x)) / 2.0

    return ang % 180.0



def get_fast_grasp_pose(mask_full, bbox):

    x1, y1, x2, y2 = bbox

    h, w = mask_full.shape

    pad = 10

    x1, y1 = max(0, x1-pad), max(0, y1-pad)

    x2, y2 = min(w, x2+pad), min(h, y2+pad)

    

    mask_roi = mask_full[y1:y2, x1:x2].astype(np.uint8)

    contours, _ = cv2.findContours(mask_roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    

    if not contours: return None, None, None

    cnt = max(contours, key=cv2.contourArea)

    if len(cnt) < 5: return None, None, None



    [vx, vy, x0, y0] = cv2.fitLine(cnt, cv2.DIST_L2, 0, 0.01, 0.01)

    angle_rad = math.atan2(vy, vx)

    angle_deg = (math.degrees(angle_rad) + 180) % 180.0



    pts = cnt.reshape(-1, 2)

    dx = pts[:, 0] - x0

    dy = pts[:, 1] - y0

    projections = dx * vx + dy * vy

    

    mid_proj = (np.min(projections) + np.max(projections)) / 2.0

    mid_x_roi = x0 + mid_proj * vx

    mid_y_roi = y0 + mid_proj * vy

    

    global_cx = int(mid_x_roi + x1)

    global_cy = int(mid_y_roi + y1)



    safe_cx, safe_cy = global_cx, global_cy

    if 0 <= safe_cy < h and 0 <= safe_cx < w:

        if not mask_full[safe_cy, safe_cx]:

            y_valid, x_valid = np.where(mask_roi > 0)

            if len(x_valid) > 0:

                x_valid += x1

                y_valid += y1

                dists = (x_valid - global_cx)**2 + (y_valid - global_cy)**2

                nearest_idx = np.argmin(dists)

                safe_cx = x_valid[nearest_idx]

                safe_cy = y_valid[nearest_idx]



    cnt_global = cnt.copy()

    cnt_global[:, 0, 0] += x1

    cnt_global[:, 0, 1] += y1



    return (int(safe_cx), int(safe_cy)), float(angle_deg), cnt_global



def compute_robot_pose(u, v, angle_deg, depth, T_ext):

    xc = (u - CX) * depth / FX

    yc = (v - CY) * depth / FY

    zc = depth

    P_cam = np.array([xc, yc, zc, 1.0])

    P_base = T_ext @ P_cam

    pos = P_base[:3]

    

    rad = math.radians(angle_deg)

    v_cam = np.array([math.cos(rad), math.sin(rad), 0.0])

    v_base = T_ext[:3, :3] @ v_cam 

    

    z_axis = np.array([0.0, 0.0, -1.0]) 

    x_axis = np.array([v_base[0], v_base[1], 0.0])

    if np.linalg.norm(x_axis) < 1e-6: x_axis = np.array([1.0, 0.0, 0.0])

    x_axis /= np.linalg.norm(x_axis)

    y_axis = np.cross(z_axis, x_axis)

    y_axis /= np.linalg.norm(y_axis)

    x_axis = np.cross(y_axis, z_axis)

    

    R_mat = np.stack([x_axis, y_axis, z_axis], axis=1)

    if SCIPY_OK:

        quat = R.from_matrix(R_mat).as_quat() 

    else:

        quat = np.array([0.0, 0.0, 0.0, 1.0])

    return pos, quat





# ================== 主程序 ==================



def main():

    if not os.path.exists(MODEL_PATH):

        print(f"Error: Model not found at {MODEL_PATH}")

        return



    print("Initializing RealSense...")

    pipeline = rs.pipeline()

    config = rs.config()

    config.enable_stream(rs.stream.depth, FRAME_WIDTH, FRAME_HEIGHT, rs.format.z16, 30)

    config.enable_stream(rs.stream.color, FRAME_WIDTH, FRAME_HEIGHT, rs.format.bgr8, 30)

    

    try:

        profile = pipeline.start(config)

    except RuntimeError as e:

        print(f"Camera Error: {e}")

        return



    align = rs.align(rs.stream.color)

    intr = profile.get_stream(rs.stream.color).as_video_stream_profile().get_intrinsics()

    global FX, FY, CX, CY

    FX, FY, CX, CY = intr.fx, intr.fy, intr.ppx, intr.ppy



    print("Loading YOLO...")

    model = YOLO(MODEL_PATH).to("cpu") 

    

    # === 状态机变量 ===

    STATE_SEARCHING = 0

    STATE_LOCKED = 1

    current_state = STATE_SEARCHING

    

    # 锁定目标的属性

    locked_box = None     # 锁定时的 bounding box

    

    # 渲染平滑变量

    stable_pt = None   

    stable_ang = None  

    stable_rect = None 

    target_name = ""

    frame_count = 0

    

    print("✅ System Ready.")

    print("   [SEARCHING]: Auto-lock nearest object.")

    print("   [LOCKED]   : Track object. Press 'n' to detect next.")



    try:

        while True:

            # 模拟 ROS 信号输入

            key = cv2.waitKey(1)

            if key & 0xFF == ord('q'):

                break

            elif key & 0xFF == ord('n'):

                # 收到 'n' 信号：强制重置为搜索模式

                print(">> Signal: NEXT TARGET (Unlocking)")

                current_state = STATE_SEARCHING

                locked_box = None

                stable_pt = None # 视觉上也清空一下，防止瞬移拖影



            frames = pipeline.wait_for_frames()

            aligned_frames = align.process(frames)

            depth_frame = aligned_frames.get_depth_frame()

            color_frame = aligned_frames.get_color_frame()

            

            if not depth_frame or not color_frame: continue

            

            img_color = np.asanyarray(color_frame.get_data())

            canvas = img_color.copy()

            frame_count += 1



            # === YOLO 推理 ===

            results = model(img_color, verbose=False, conf=CONF_THR, iou=IOU_THR)

            

            found_target_this_frame = False

            best_idx = -1

            

            if results and results[0].masks and len(results[0].boxes) > 0:

                r = results[0]

                boxes = r.boxes.xyxy.cpu().numpy()

                

                # --- 状态机逻辑 ---

                

                if current_state == STATE_SEARCHING:

                    # 【搜索模式】：找离中心最近的

                    box_centers_x = (boxes[:, 0] + boxes[:, 2]) / 2

                    box_centers_y = (boxes[:, 1] + boxes[:, 3]) / 2

                    dists = np.sqrt((box_centers_x - CX)**2 + (box_centers_y - CY)**2)

                    best_idx = int(np.argmin(dists))

                    

                    # 切换状态 -> 锁定

                    current_state = STATE_LOCKED

                    locked_box = boxes[best_idx]

                    # print(">> Locked on target")



                elif current_state == STATE_LOCKED:

                    # 【锁定模式】：找跟 locked_box 重叠度 (IoU) 最高的

                    max_iou = -1.0

                    for i, box in enumerate(boxes):

                        iou = calculate_iou(locked_box, box)

                        if iou > max_iou:

                            max_iou = iou

                            best_idx = i

                    

                    # 检查是否跟丢了

                    if max_iou > TRACKING_IOU_THRESH:

                        # 还在，更新锁定框

                        locked_box = boxes[best_idx]

                    else:

                        # 目标丢失（被拿走了，或者移动太快出画了）

                        # print(">> Target Lost (Removed), switching to SEARCHING")

                        current_state = STATE_SEARCHING

                        best_idx = -1 # 本帧不显示



                # --- 如果确定了本帧的目标 ---

                if best_idx != -1:

                    # 绘制其他忽略的框（灰色）

                    for i, box in enumerate(boxes):

                        if i == best_idx: continue

                        cv2.rectangle(canvas, (int(box[0]), int(box[1])), (int(box[2]), int(box[3])), (80, 80, 80), 1)



                    # 提取目标数据

                    mask = r.masks.data[best_idx].cpu().numpy().astype(bool)

                    box = boxes[best_idx].astype(int)

                    cls_id = int(r.boxes.cls[best_idx])

                    target_name = model.names[cls_id]

                    

                    pt, ang, cnt = get_fast_grasp_pose(mask, box)

                    

                    if pt is not None:

                        found_target_this_frame = True

                        

                        # 在锁定模式下，使用强平滑；在搜索模式刚切换时，重置

                        # 这里简单处理：如果状态刚切过来，distance 肯定大，smooth_point_adaptive 会自动瞬移

                        stable_pt, is_reset = smooth_point_adaptive(stable_pt, pt)

                        stable_ang = smooth_angle_adaptive(stable_ang, ang, is_reset)

                        stable_rect = cnt



            # 如果本帧没找到目标（或者在锁定模式下目标丢失切回了搜索）

            if not found_target_this_frame:

                if current_state == STATE_LOCKED:

                    # 这是一个特殊情况：YOLO检测到了物体，但IoU不够，已经在上面切回 SEARCHING 了

                    # 这里只需要清空渲染

                    pass

                else:

                    # 搜索模式下也没找到物体 -> 清空

                    stable_pt = None

                    stable_ang = None

                    stable_rect = None



            # === 渲染 ===

            # 状态指示灯

            state_text = "LOCKED" if current_state == STATE_LOCKED else "SEARCHING"

            state_color = (0, 255, 0) if current_state == STATE_LOCKED else (0, 255, 255)

            cv2.putText(canvas, f"Mode: {state_text}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, state_color, 2)



            if stable_pt is not None:

                u, v = stable_pt

                

                # 画轮廓 (锁定时绿色，搜索时黄色 - 尽管搜索时几乎瞬间变锁定)

                color = (0, 255, 0) if current_state == STATE_LOCKED else (0, 255, 255)

                if stable_rect is not None:

                    cv2.drawContours(canvas, [stable_rect], -1, color, 2)

                

                # 抓取点

                cv2.circle(canvas, (u, v), 6, (255, 255, 255), -1)

                cv2.circle(canvas, (u, v), 4, (0, 0, 255), -1)

                

                # 轴线

                if stable_ang is not None:

                    length = 60

                    rad = math.radians(stable_ang)

                    x_end = int(u + length * math.cos(rad))

                    y_end = int(v + length * math.sin(rad))

                    cv2.line(canvas, (u, v), (x_end, y_end), (0, 255, 0), 2, cv2.LINE_AA)

                    cv2.arrowedLine(canvas, (u, v), 

                                    (int(u + 40 * math.cos(rad + math.pi/2)), int(v + 40 * math.sin(rad + math.pi/2))),

                                    (0, 0, 255), 2, cv2.LINE_AA)



                # 输出位姿 (每15帧)

                if frame_count % 15 == 0:

                    d = depth_frame.get_distance(u, v)

                    if d <= 0 or d > 2.0: d = DEFAULT_DEPTH_Zc

                    pos, quat = compute_robot_pose(u, v, stable_ang if stable_ang else 0, d, T_CAMERA_TO_ROBOT)

                    print(f"Target: {target_name} | State: {state_text}")

                    print("pose: {")

                    print(f"  position: {{x: {pos[0]:.3f}, y: {pos[1]:.3f}, z: {pos[2]:.3f}}},")

                    print(f"  orientation: {{x: {quat[0]:.3f}, y: {quat[1]:.3f}, z: {quat[2]:.3f}, w: {quat[3]:.3f}}}")

                    print("}")

                

                cv2.putText(canvas, target_name, (u+10, v-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

                cv2.drawMarker(canvas, (int(CX), int(CY)), (200, 200, 200), cv2.MARKER_CROSS, 20, 1)



            else:

                # No Objects

                h, w = canvas.shape[:2]

                text = "No objects / Target Lost"

                font = cv2.FONT_HERSHEY_SIMPLEX

                tsize = cv2.getTextSize(text, font, 1.0, 2)[0]

                cv2.putText(canvas, text, ((w - tsize[0]) // 2, (h + tsize[1]) // 2), font, 1.0, (0, 0, 255), 2)

                cv2.drawMarker(canvas, (int(CX), int(CY)), (100, 100, 100), cv2.MARKER_CROSS, 20, 1)



            cv2.imshow("Fast Grasp", canvas)



    finally:

        pipeline.stop()

        cv2.destroyAllWindows()



if __name__ == "__main__":

    main()
