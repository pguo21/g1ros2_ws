# train_selector_offset.py
import os
import math
import random

import torch
from torch import nn
from torch.utils.data import DataLoader, random_split

from selector_dataset import SelectorDataset
from selector_offset_net import SelectorOffsetNet


# ============ 配置区域 ============
SELECTOR_ROOT = "/home/ntu/g1ros2_ws/grasp/selector_dataset"
SAVE_DIR      = "/home/ntu/g1ros2_ws/grasp/selector_offset_ckpt"

BATCH_SIZE = 16
NUM_EPOCHS = 50
LR = 1e-3
VAL_RATIO = 0.2
SEED = 42

LAMBDA_DELTA = 0.01   # 偏移正则系数
# =================================


def set_seed(seed: int = 42):
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def main():
    set_seed(SEED)
    os.makedirs(SAVE_DIR, exist_ok=True)

    # 1. 数据集
    dataset = SelectorDataset(SELECTOR_ROOT)
    num_samples = len(dataset)
    val_size = max(1, int(num_samples * VAL_RATIO))
    train_size = num_samples - val_size

    train_set, val_set = random_split(dataset, [train_size, val_size])

    train_loader = DataLoader(train_set, batch_size=BATCH_SIZE,
                              shuffle=True, num_workers=4, pin_memory=True)
    val_loader = DataLoader(val_set, batch_size=BATCH_SIZE,
                            shuffle=False, num_workers=4, pin_memory=True)

    # 2. 模型
    num_classes = len(dataset.class_to_idx)
    model = SelectorOffsetNet(num_classes=num_classes,
                              in_channels=3,
                              emb_dim=16,
                              base_ch=32,
                              feat_dim=128)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("使用设备:", device)
    model.to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4)
    # 只用 L1，偏移正则我们自己算
    l1 = nn.L1Loss()

    best_val = math.inf
    ckpt_path = os.path.join(SAVE_DIR, "selector_offset_best.pth")

    for epoch in range(1, NUM_EPOCHS + 1):
        # ===== 训练 =====
        model.train()
        total_loss = 0.0
        total_count = 0

        for batch in train_loader:
            img = batch["image"].to(device)        # [B,3,H,W]
            cls_idx = batch["class_idx"].to(device)  # [B]
            C = batch["C"].to(device)              # [B,2]
            H = batch["H"].to(device)              # [B,2]

            optimizer.zero_grad()

            # 预测 Δ
            delta = model(img, cls_idx)            # [B,2]

            # 预测的最终点 u_pred = C + Δ
            u_pred = C + delta

            # L1 距离 u_pred 与 H
            loss_main = l1(u_pred, H)

            # 偏移正则项：平均 ||Δ||
            delta_norm = torch.sqrt((delta ** 2).sum(dim=1) + 1e-8)  # [B]
            loss_reg = delta_norm.mean()

            loss = loss_main + LAMBDA_DELTA * loss_reg
            loss.backward()
            optimizer.step()

            bs = img.size(0)
            total_loss += loss.item() * bs
            total_count += bs

        avg_train_loss = total_loss / max(1, total_count)

        # ===== 验证 =====
        model.eval()
        val_loss = 0.0
        val_count = 0
        val_pix_err = 0.0

        with torch.no_grad():
            for batch in val_loader:
                img = batch["image"].to(device)
                cls_idx = batch["class_idx"].to(device)
                C = batch["C"].to(device)
                H = batch["H"].to(device)

                delta = model(img, cls_idx)
                u_pred = C + delta

                loss_main = l1(u_pred, H)
                delta_norm = torch.sqrt((delta ** 2).sum(dim=1) + 1e-8)
                loss_reg = delta_norm.mean()
                loss = loss_main + LAMBDA_DELTA * loss_reg

                bs = img.size(0)
                val_loss += loss.item() * bs
                val_count += bs

                diff = u_pred - H
                dist = torch.sqrt((diff ** 2).sum(dim=1))  # [B]
                val_pix_err += dist.sum().item()

        avg_val_loss = val_loss / max(1, val_count)
        avg_val_err = val_pix_err / max(1, val_count)

        print(f"[Epoch {epoch:03d}] "
              f"train_loss={avg_train_loss:.4f}, "
              f"val_loss={avg_val_loss:.4f}, "
              f"val_pix_err={avg_val_err:.2f} px")

        if avg_val_loss < best_val:
            best_val = avg_val_loss
            torch.save({
                "model_state": model.state_dict(),
                "class_to_idx": dataset.class_to_idx,
            }, ckpt_path)
            print(f"  ✅ 新最优模型已保存到: {ckpt_path}")

    print("训练结束，best_val_loss =", best_val)
    print("最优模型保存在:", ckpt_path)


if __name__ == "__main__":
    main()
