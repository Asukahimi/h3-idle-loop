# -*- coding: utf-8 -*-
"""把 15-Lumira-黑紫拔剑 缩成 H3 循环用的 1152x768 起始帧（3:2，短边 768）。"""
import sys
from PIL import Image

SRC = r"input.png"
DST = r"krea2_start.png"
W, H = 1152, 768


def main():
    im = Image.open(SRC).convert("RGB")
    sw, sh = im.size
    target_h = round(sw * H / W)
    if target_h <= sh:
        top = (sh - target_h) // 2
        im = im.crop((0, top, sw, top + target_h))
    else:
        target_w = round(sh * W / H)
        left = (sw - target_w) // 2
        im = im.crop((left, 0, left + target_w, sh))
    im = im.resize((W, H), Image.LANCZOS)
    im.save(DST, "PNG")
    print(f"src {sw}x{sh} -> {DST} {im.width}x{im.height}")


if __name__ == "__main__":
    sys.exit(main())
