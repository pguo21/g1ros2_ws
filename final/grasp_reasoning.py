import cv2
import numpy as np
import yaml
import math
from sklearn.linear_model import RANSACRegressor

class GraspReasoner:
    def __init__(self, config_path="config_templates.yaml", camera_intrinsics=None):
        """
        初始化抓取推理核心
        :param config_path: 记录抓取点坐标的 yaml 文件路径
        :param camera_intrinsics: (fx, fy, cx, cy)
        """
        self.intrinsics = camera_intrinsics
        self.templates = {}
        self.plane_model = None  # [A, B, C, D]
        self.homography = None   # IPM 变换矩阵
        self.ipm_shape = (640, 640) # 俯视图的大小
        self.load_templates(config_path)
        
    def load_templates(self, config_path):
        """加载标准模板库和配置"""
        print(f"[Reasoner] Loading templates from {config_path}...")
        try:
            with open(config_path, 'r') as f:
                data = yaml.safe_load(f)
            
            for tool_name, info in data.items():
                img = cv2.imread(info['path'], cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    # 确保是二值图
                    _, mask = cv2.threshold(img, 127, 255, cv2.THRESH_BINARY)
                    self.templates[tool_name] = {
                        'mask': mask,
                        'grasp_center': np.array(info['grasp_center']), # [u, v]
                        'physical_width': info.get('physical_width_mm', 0)
                    }
            print(f"[Reasoner] Loaded {len(self.templates)} templates.")
        except Exception as e:
            print(f"[Error] Failed to load templates: {e}")

    # ================= 创新点 1: 动态平面拟合与透视矫正 =================
    
    def fit_plane_ransac(self, depth_frame, bg_mask, downsample=4):
        """
        利用背景深度拟合平面 Ax + By + Cz + D = 0
        """
        if self.intrinsics is None: return False

        fx, fy, cx, cy = self.intrinsics
        h, w = depth_frame.shape
        
        # 1. 降采样提取点云
        # 只取 mask 为 True (背景) 且深度有效的点
        small_depth = depth_frame[::downsample, ::downsample]
        small_mask = bg_mask[::downsample, ::downsample]
        
        y_idxs, x_idxs = np.indices(small_depth.shape)
        # 还原回原图坐标
        u = x_idxs * downsample
        v = y_idxs * downsample
        
        # 过滤无效点 (黑色泡沫板可能有很多0值，必须滤除)
        valid = small_mask & (small_depth > 0) & (small_depth < 1500) # 1.5m以内
        
        if np.sum(valid) < 500:
            print("[Reasoner] Not enough background points for plane fitting!")
            return False
            
        z = small_depth[valid]
        u_valid = u[valid]
        v_valid = v[valid]
        
        # 反投影到 3D (X, Y, Z)
        x = (u_valid - cx) * z / fx
        y = (v_valid - cy) * z / fy
        
        # RANSAC 拟合 Z = aX + bY + c
        X_in = np.stack([x, y], axis=1)
        Y_in = z
        
        ransac = RANSACRegressor(residual_threshold=5.0) # 允许5mm误差
        try:
            ransac.fit(X_in, Y_in)
        except Exception:
            return False
            
        a, b = ransac.estimator_.coef_
        c = ransac.estimator_.intercept_
        
        # 转换为一般式 Ax + By + Cz + D = 0
        # aX + bY - Z + c = 0
        # 法向量 n = (a, b, -1)
        normal = np.array([a, b, -1.0])
        norm_len = np.linalg.norm(normal)
        self.plane_model = np.array([a/norm_len, b/norm_len, -1.0/norm_len, c/norm_len])
        
        return True

    def compute_homography(self, img_w, img_h):
        """
        计算单应性矩阵 H，将相机视角变换为正俯视图
        核心思路：构造一个虚拟的“正对平面”的相机，计算原图到新图的变换
        """
        if self.plane_model is None or self.intrinsics is None:
            return

        fx, fy, cx, cy = self.intrinsics
        A, B, C, D = self.plane_model
        
        # 1. 取原图的四个角点 (Source Points)
        src_pts = np.float32([[0, 0], [img_w, 0], [img_w, img_h], [0, img_h]])
        
        # 2. 计算这四个角点在 3D 平面上的物理坐标
        # 射线投射: P = origin + t * ray
        # 平面: n·P + D = 0  => t = -D / (n·ray)
        dst_pts_3d = []
        normal = np.array([A, B, C])
        
        for pt in src_pts:
            u, v = pt
            # 归一化射线向量 (z=1)
            ray = np.array([(u - cx)/fx, (v - cy)/fy, 1.0])
            denom = np.dot(normal, ray)
            if abs(denom) < 1e-6: continue
            t = -D / denom
            P_3d = t * ray
            dst_pts_3d.append(P_3d)
            
        dst_pts_3d = np.array(dst_pts_3d)
        if len(dst_pts_3d) < 4: return

        # 3. 构建目标 2D 坐标 (Destination Points)
        # 我们希望在俯视图中，X轴对应物理X，Y轴对应物理Y
        # 为了让图像居中，我们需要平移一下
        # 假设 1 pixel = 1 mm (或者你可以设置缩放比例)
        scale_top_view = 1.0 # 1像素=1毫米
        
        # 以图像中心对应的3D点为基准，平移到新图像中心
        center_3d = np.mean(dst_pts_3d, axis=0)
        
        # 简单的正交投影：丢弃 Z 轴 (因为已经旋转到平面是水平的了？不，现在平面是斜的)
        # 正确做法：构造一个旋转矩阵 R，把法向量 n 旋转到 [0,0,1]
        
        # 这里使用一种简化的工程方法：
        # 直接把 3D 点的 X, Y 当作目标坐标 (假设平面比较平)
        # 或者更严谨：构建一个新的坐标系
        z_axis = normal
        x_axis = np.array([1, 0, 0]) # 假设X轴大致水平
        x_axis = x_axis - np.dot(x_axis, z_axis) * z_axis # 格拉姆-施密特正交化
        x_axis /= np.linalg.norm(x_axis)
        y_axis = np.cross(z_axis, x_axis)
        
        # 投影点到新坐标系 (Planar Coordinates)
        dst_pts_2d = []
        for P in dst_pts_3d:
            # P_local = [P . x_axis, P . y_axis]
            x_new = np.dot(P - center_3d, x_axis) * scale_top_view + self.ipm_shape[0]/2
            y_new = np.dot(P - center_3d, y_axis) * scale_top_view + self.ipm_shape[1]/2
            dst_pts_2d.append([x_new, y_new])
            
        dst_pts_2d = np.float32(dst_pts_2d)
        
        # 4. 计算 H
        self.homography = cv2.getPerspectiveTransform(src_pts, dst_pts_2d)

    def warp_to_top_down(self, img):
        """应用 IPM 变换"""
        if self.homography is None: return img
        return cv2.warpPerspective(img, self.homography, self.ipm_shape)

    # ================= 创新点 2: 模态补全 (Matching) =================

    def solve_grasp_pose(self, observed_mask_roi, tool_name):
        """
        在透视矫正后的图像上进行模板匹配
        :param observed_mask_roi: 已经经过 IPM 矫正的局部 Mask
        """
        if tool_name not in self.templates:
            return None, 0.0

        tmpl = self.templates[tool_name]
        template_mask = tmpl['mask']
        
        # 确保尺寸匹配 (根据物理宽度缩放模板)
        # 这里简化处理：假设我们已经归一化了
        # 实际上你可能需要根据 observed_mask 的面积微调模板大小
        
        best_val = -1
        best_angle = 0
        best_loc = (0, 0) # 左上角
        
        # 旋转匹配 (粗搜索)
        h, w = template_mask.shape
        center = (w//2, h//2)
        
        # 优化：只搜索 -90 到 90 度，步长 10度
        for angle in range(0, 360, 15):
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated_tmpl = cv2.warpAffine(template_mask, M, (w, h))
            
            # 匹配
            # 只有当 ROI 比模板大时才能用 matchTemplate
            # 如果 ROI 很小（遮挡严重），我们需要反过来，或者用 matchShapes
            
            # 这里演示 matchShapes (基于轮廓矩，不受尺寸限制，速度快)
            try:
                # 获取轮廓
                cnt_obs = self._get_largest_contour(observed_mask_roi)
                cnt_tpl = self._get_largest_contour(rotated_tmpl)
                
                if cnt_obs is not None and cnt_tpl is not None:
                    # ret 越小越相似
                    ret = cv2.matchShapes(cnt_obs, cnt_tpl, 1, 0.0)
                    score = 1.0 / (ret + 1e-5) # 转换为分数
                    
                    if score > best_val:
                        best_val = score
                        best_angle = angle
            except:
                pass

        # 返回最佳角度 (物理平面上的角度)
        return best_angle

    def _get_largest_contour(self, mask):
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            return max(contours, key=cv2.contourArea)
        return None

