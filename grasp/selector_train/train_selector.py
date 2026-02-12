# train_selector.py
import os
import math
import random

import torch
from torch import nn
from torch.utils.data import DataLoader, random_split

from selector_dataset import SelectorDataset
from selector_net import SelectorNet


# ============ 配置区域 ============
SELECTOR_ROOT = "/home/ntu/g1ros2_ws/grasp/selector_dataset"  # 第二步生成的目录
SAVE_DIR      = "/home/ntu/g1ros2_ws/grasp/selector_ckpt"

BATCH_SIZE = 16
NUM_EPOCHS = 50
LR = 1e-3
VAL_RATIO = 0.2   # 训练/验证划分比例
SEED = 42
# =================================


def set_seed(seed: int = 42):
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def main():
    set_seed(SEED)
    os.makedirs(SAVE_DIR, exist_ok=True)

    # 1. 构建数据集
    dataset = SelectorDataset(SELECTOR_ROOT)
    num_samples = len(dataset)
    val_size = max(1, int(num_samples * VAL_RATIO))
    train_size = num_samples - val_size

    train_set, val_set = random_split(dataset, [train_size, val_size])

    train_loader = DataLoader(train_set, batch_size=BATCH_SIZE,
                              shuffle=True, num_workers=4, pin_memory=True)
    val_loader = DataLoader(val_set, batch_size=BATCH_SIZE,
                            shuffle=False, num_workers=4, pin_memory=True)

    # 2. 构建模型
    num_classes = len(dataset.class_to_idx)
    model = SelectorNet(num_classes=num_classes,
                        in_channels=3,
                        emb_dim=16,
                        base_ch=32,
                        feat_dim=128)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"使用设备: {device}")
    model.to(device)

    # 3. 优化器 & 损失
    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)
    # L1 loss（像素级距离）
    criterion = nn.L1Loss()

    best_val_loss = math.inf
    best_ckpt_path = os.path.join(SAVE_DIR, "selector_net_best.pth")

    # 4. 训练循环
    for epoch in range(1, NUM_EPOCHS + 1):
        model.train()
        total_loss = 0.0
        total_count = 0

        for batch in train_loader:
            img = batch["image"].to(device)        # [B,3,H,W]
            cls_idx = batch["class_idx"].to(device)  # [B]
            C = batch["C"].to(device)              # [B,2]
            G = batch["G"].to(device)              # [B,2]
            H = batch["H"].to(device)              # [B,2]

            optimizer.zero_grad()

            t = model(img, cls_idx)                # [B,1] in [0,1]
            t = t.view(-1, 1)                      # 保证是 [B,1]

            # 插值：F = (1-t)*C + t*G
            # C,G,H 形状 [B,2]，广播 t
            F_pred = (1.0 - t) * C + t * G

            loss = criterion(F_pred, H)
            loss.backward()
            optimizer.step()

            bs = img.size(0)
            total_loss += loss.item() * bs
            total_count += bs

        avg_train_loss = total_loss / max(1, total_count)

        # 5. 验证
        model.eval()
        val_loss = 0.0
        val_count = 0
        val_pixel_err = 0.0  # 平均像素误差（L2 距离）

        with torch.no_grad():
            for batch in val_loader:
                img = batch["image"].to(device)
                cls_idx = batch["class_idx"].to(device)
                C = batch["C"].to(device)
                G = batch["G"].to(device)
                H = batch["H"].to(device)

                t = model(img, cls_idx)
                t = t.view(-1, 1)

                F_pred = (1.0 - t) * C + t * G

                loss = criterion(F_pred, H)
                bs = img.size(0)
                val_loss += loss.item() * bs
                val_count += bs

                # 计算 L2 像素误差
                diff = F_pred - H
                dist = torch.sqrt((diff ** 2).sum(dim=1))  # [B]
                val_pixel_err += dist.sum().item()

        avg_val_loss = val_loss / max(1, val_count)
        avg_val_pix_err = val_pixel_err / max(1, val_count)

        print(f"[Epoch {epoch:03d}] "
              f"train_L1={avg_train_loss:.4f}, "
              f"val_L1={avg_val_loss:.4f}, "
              f"val_pix_err={avg_val_pix_err:.2f} px")

        # 6. 保存最优模型
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            torch.save({
                "model_state": model.state_dict(),
                "class_to_idx": dataset.class_to_idx,
            }, best_ckpt_path)
            print(f"  ✅ 新的最优模型，已保存到: {best_ckpt_path}")

    print("训练结束，最优验证 L1 =", best_val_loss)
    print("最终模型保存在:", best_ckpt_path)


if __name__ == "__main__":
    main()
