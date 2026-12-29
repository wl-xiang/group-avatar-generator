#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
群头像圆形打底 · 稳定复现脚本
=================================
零依赖算法：解析式距离场 + 覆盖率合成，不用字体、不调用系统绘图原语，
跨平台 / 跨 Pillow 版本输出完全一致（无随机性、无抗锯齿实现差异）。

直接运行即输出确认稿那张「墨藏青 + 白粗环 + 金色细衬线 + 黑底」图：
    python 群头像打底_生成器.py
可选：
    python 群头像打底_生成器.py --style 橙色      # 切换其它主题色
    python 群头像打底_生成器.py --transparent    # 圆外改透明四角
    python 群头像打底_生成器.py --out my.png --size 2048

几何（半径单位 px，画布 1024，圆心 512）：
    黑底(或透明)
      └ R=504  最外 4px 底色细边
          └ R=500..478  22px 白色粗环（与最外边缘留出底色距离）
              └ R=478..466  底色窄带（11px）
                  └ R=466..462  4px 金色细衬线
                      └ r<462  大面积纯色圆底（留空叠 logo）
"""
import argparse
import numpy as np
from PIL import Image

# ------------------------------------------------------------------
# 1. 画布与几何
# ------------------------------------------------------------------
SIZE          = 1024
CENTER        = 512.0
R_EDGE        = 504.0   # 最外底色细边外沿
R_RING_OUT    = 500.0   # 白粗环外沿
R_RING_IN     = 478.0   # 白粗环内沿
R_GOLD_OUT    = 466.0   # 金细线外沿
R_GOLD_IN     = 462.0   # 金细线内沿

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# ------------------------------------------------------------------
# 2. 配色表：默认「墨藏青」即确认稿；其余为同结构主题色
#    (圆底/最外细边, 白粗环, 内圈细衬线)
# ------------------------------------------------------------------
STYLES = {
    "墨藏青":        ((5, 19, 46),   WHITE, (240, 200, 74)),  # 确认稿 #05132E
    "藏蓝":          ((15, 46, 99),  WHITE, (240, 200, 74)),
    "深藏青":        ((10, 28, 70),  WHITE, (240, 200, 74)),
    "黑色":          ((32, 36, 45),  WHITE, (240, 200, 74)),
    "橙色":          ((238, 108, 22), WHITE, WHITE),
    "紫色":          ((112, 58, 184), WHITE, WHITE),
    "高饱和蓝":      ((11, 99, 246), WHITE, WHITE),
    "橙色_反转":      (WHITE, (238, 108, 22), (238, 108, 22)),
    "紫色_反转":      (WHITE, (112, 58, 184), (112, 58, 184)),
    "高饱和蓝_反转":  (WHITE, (11, 99, 246), (11, 99, 246)),
}


def disk_cover(r, radius):
    """r <= radius 的像素覆盖率：边界处 1px 线性过渡（解析抗锯齿）"""
    return np.clip(radius - r + 0.5, 0.0, 1.0)


def ring_cover(r, r_in, r_out):
    """r_in <= r <= r_out 的圆环覆盖率"""
    return np.clip(r - r_in + 0.5, 0.0, 1.0) * np.clip(r_out - r + 0.5, 0.0, 1.0)


def over(bg, color, cov):
    """把 color 按覆盖率 cov 叠到 bg 上"""
    c = np.asarray(color, dtype=np.float64).reshape(1, 1, 3)
    a = cov[..., None]
    return bg * (1.0 - a) + c * a


def render(style="墨藏青", size=SIZE, transparent=False):
    base, ring, line = STYLES[style]
    s = size / SIZE                      # 全部几何按比例缩放
    c = size / 2.0
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    r = np.hypot(x + 0.5 - c, y + 0.5 - c) / s

    # 以底色起稿，逐层向上覆盖；圆外由背景兜底
    img = np.zeros((size, size, 3), dtype=np.float64)
    img[:] = np.asarray(base, dtype=np.float64)

    img = over(img, base, disk_cover(r, R_EDGE))          # 整圆底色（含最外细边）
    img = over(img, ring, ring_cover(r, R_RING_IN, R_RING_OUT))  # 粗环
    img = over(img, line, ring_cover(r, R_GOLD_IN, R_GOLD_OUT))  # 内圈细衬线

    alpha = disk_cover(r, R_EDGE)
    if transparent:
        # 边缘半透明像素保持底色本身，避免出现黑边
        rgba = np.dstack([img, alpha * 255.0])
    else:
        # 圆外压成纯黑，与确认稿一致
        img = over(img, BLACK, 1.0 - alpha)
        rgba = np.dstack([img, np.full((size, size), 255.0)])

    return Image.fromarray(np.rint(rgba).astype(np.uint8), mode="RGBA")


def main():
    ap = argparse.ArgumentParser(description="群头像圆形打底生成器")
    ap.add_argument("--style", default="墨藏青", choices=list(STYLES))
    ap.add_argument("--size", type=int, default=SIZE)
    ap.add_argument("--transparent", action="store_true", help="圆外改透明四角")
    ap.add_argument("--out", default="群头像打底_墨藏青_确认稿.png")
    a = ap.parse_args()
    out = render(a.style, a.size, a.transparent)
    out.save(a.out)
    print(f"已输出 {a.out}  {out.size}  style={a.style}  transparent={a.transparent}")


if __name__ == "__main__":
    main()
