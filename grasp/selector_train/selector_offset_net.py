# selector_offset_net.py
import torch
import torch.nn as nn
import torch.nn.functional as F


class ConvBlock(nn.Module):
    def __init__(self, in_ch, out_ch):
        super().__init__()
        self.conv = nn.Conv2d(in_ch, out_ch, kernel_size=3, padding=1)
        self.bn = nn.BatchNorm2d(out_ch)
        self.act = nn.ReLU(inplace=True)

    def forward(self, x):
        return self.act(self.bn(self.conv(x)))


class SelectorOffsetNet(nn.Module):
    """
    输入：局部 patch + class_idx
    输出：Δ = (dx, dy)，表示从质心 C 的偏移
    """
    def __init__(self, num_classes: int,
                 in_channels: int = 3,
                 emb_dim: int = 16,
                 base_ch: int = 32,
                 feat_dim: int = 128):
        super().__init__()

        self.backbone = nn.Sequential(
            ConvBlock(in_channels, base_ch),
            nn.MaxPool2d(2),   # 80x80
            ConvBlock(base_ch, base_ch * 2),
            nn.MaxPool2d(2),   # 40x40
            ConvBlock(base_ch * 2, base_ch * 4),
            nn.MaxPool2d(2),   # 20x20
            ConvBlock(base_ch * 4, base_ch * 4),
            nn.AdaptiveAvgPool2d(1),  # [B, C,1,1]
        )

        self.class_emb = nn.Embedding(num_classes, emb_dim)

        vis_feat_dim = base_ch * 4
        self.fc = nn.Sequential(
            nn.Linear(vis_feat_dim + emb_dim, feat_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
            nn.Linear(feat_dim, 2)   # 输出 Δx, Δy
        )

    def forward(self, x, class_idx):
        """
        x: [B,3,H,W]  patch
        class_idx: [B] long
        返回 Δ: [B,2]
        """
        feat = self.backbone(x)        # [B,C,1,1]
        feat = feat.view(feat.size(0), -1)  # [B,C]

        emb = self.class_emb(class_idx)     # [B,emb_dim]

        f_all = torch.cat([feat, emb], dim=1)  # [B, C+emb_dim]
        delta = self.fc(f_all)                 # [B,2]
        return delta
