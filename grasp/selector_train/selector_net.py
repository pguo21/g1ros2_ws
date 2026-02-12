# selector_net.py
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
        x = self.conv(x)
        x = self.bn(x)
        x = self.act(x)
        return x


class SelectorNet(nn.Module):
    def __init__(self, num_classes: int,
                 in_channels: int = 3,
                 emb_dim: int = 16,
                 base_ch: int = 32,
                 feat_dim: int = 128):
        """
        num_classes: 类别数
        emb_dim: 类别 embedding 维度
        base_ch: 第一层通道数
        feat_dim: 最终视觉+类别特征维度
        """
        super().__init__()

        # 简单 CNN 提取局部视觉特征
        self.backbone = nn.Sequential(
            ConvBlock(in_channels, base_ch),
            nn.MaxPool2d(2),   # 80x80 (如果输入160x160)
            ConvBlock(base_ch, base_ch * 2),
            nn.MaxPool2d(2),   # 40x40
            ConvBlock(base_ch * 2, base_ch * 4),
            nn.MaxPool2d(2),   # 20x20
            ConvBlock(base_ch * 4, base_ch * 4),
            nn.AdaptiveAvgPool2d(1)  # 输出 [B, C, 1,1]
        )

        # 类别 embedding
        self.class_emb = nn.Embedding(num_embeddings=num_classes, embedding_dim=emb_dim)

        # MLP 融合视觉特征 + 类别信息
        # 视觉特征通道数 = base_ch*4
        vis_feat_dim = base_ch * 4
        self.fc = nn.Sequential(
            nn.Linear(vis_feat_dim + emb_dim, feat_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
            nn.Linear(feat_dim, 1)   # 输出一个标量 t_raw
        )

    def forward(self, x, class_idx):
        """
        x: [B, 3, H, W]
        class_idx: [B] long
        返回 t: [B,1]，范围 [0,1]
        """
        feat = self.backbone(x)      # [B,C,1,1]
        feat = feat.view(feat.size(0), -1)  # [B,C]

        emb = self.class_emb(class_idx)     # [B,emb_dim]

        f_all = torch.cat([feat, emb], dim=1)  # [B, C+emb_dim]
        t_raw = self.fc(f_all)                 # [B, 1]
        t = torch.sigmoid(t_raw)               # 压到 [0,1]

        return t
