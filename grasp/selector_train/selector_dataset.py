# selector_dataset.py
import os
import csv
from typing import List, Dict

import torch
from torch.utils.data import Dataset
from PIL import Image
import torchvision.transforms as T


class SelectorDataset(Dataset):
    def __init__(self, root_dir: str):
        """
        root_dir: selector_dataset 根目录，里面有：
          - images/
          - labels.csv
        """
        self.root_dir = root_dir
        self.img_dir = os.path.join(root_dir, "images")
        self.label_path = os.path.join(root_dir, "labels.csv")

        assert os.path.exists(self.label_path), f"labels.csv 不存在: {self.label_path}"

        # 读取所有行
        self.items = []
        with open(self.label_path, "r", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                self.items.append(row)

        if len(self.items) == 0:
            raise RuntimeError("labels.csv 中没有任何样本")

        # 构建 class_id 映射：字符串 -> 整数 index
        class_set = sorted(list({row["class_id"] for row in self.items}))
        self.class_to_idx: Dict[str, int] = {c: i for i, c in enumerate(class_set)}
        self.idx_to_class: List[str] = class_set

        print(f"[SelectorDataset] 样本数: {len(self.items)}, 类别数: {len(self.class_to_idx)}")
        print(f"[SelectorDataset] 类别映射: {self.class_to_idx}")

        # 图像预处理（可以按需改）
        self.transform = T.Compose([
            T.ToTensor(),  # HWC [0,255] -> CHW [0,1]
            # T.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])

    def __len__(self):
        return len(self.items)

    def __getitem__(self, idx):
        row = self.items[idx]
        patch_name = row["patch_name"]
        class_id_str = row["class_id"]

        img_path = os.path.join(self.img_dir, patch_name)
        if not os.path.exists(img_path):
            raise FileNotFoundError(f"找不到 patch 图像: {img_path}")

        # 读图（PIL，确保是 RGB）
        img = Image.open(img_path).convert("RGB")
        img_tensor = self.transform(img)  # [3,H,W]

        # 类别 index
        cls_idx = self.class_to_idx[class_id_str]

        # 读 C/G/H 坐标
        Cx = float(row["Cx"]); Cy = float(row["Cy"])
        Gx = float(row["Gx"]); Gy = float(row["Gy"])
        Hx = float(row["Hx"]); Hy = float(row["Hy"])

        C = torch.tensor([Cx, Cy], dtype=torch.float32)
        G = torch.tensor([Gx, Gy], dtype=torch.float32)
        H = torch.tensor([Hx, Hy], dtype=torch.float32)

        return {
            "image": img_tensor,
            "class_idx": torch.tensor(cls_idx, dtype=torch.long),
            "C": C,
            "G": G,
            "H": H
        }
