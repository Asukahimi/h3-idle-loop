# -*- coding: utf-8 -*-
"""完整一条龙工作流：生成 -> RIFE 插帧 2x -> ESRGAN 4x -> 缩回原图 -> 48fps 编码。"""
import json
import shutil
from pathlib import Path

WF = Path(r"workflows/krea2-h3-idle-loop.json")
BAK = WF.with_suffix(".json.bak-before-full")

RIFE = "rife_v4.25.safetensors"
ESRGAN = "RealESRGAN_x4plus_anime_6B.pth"
TW, TH = 4096, 2730
FPS = 48.0


def node(nid, ntype, pos, size, inputs, outputs, widgets, title=None, order=0, bypass=False):
    n = {
        "id": nid, "type": ntype, "pos": list(pos), "size": list(size),
        "order": order, "mode": 4 if bypass else 0, "inputs": inputs, "outputs": outputs,
        "properties": {"cnr_id": "comfy-core", "Node name for S&R": ntype},
        "widgets_values": widgets,
    }
    if title:
        n["title"] = title
    return n


def main():
    d = json.loads(WF.read_text(encoding="utf-8"))
    if not BAK.exists():
        shutil.copy2(WF, BAK)

    d["nodes"] = [n for n in d["nodes"] if n["id"] <= 8 or n["id"] == 20]
    for n in d["nodes"]:
        if n["id"] == 7:
            n["outputs"][0]["links"] = [18, 19]
    d["links"] = [l for l in d["links"] if l[0] <= 18]

    n21 = node(21, "FrameInterpolationModelLoader", (1650, 520), (340, 90), [],
               [{"name": "INTERP_MODEL", "type": "INTERP_MODEL", "links": [20]}],
               [RIFE], title="RIFE 模型", order=8)
    n22 = node(22, "FrameInterpolate", (2010, 520), (300, 100),
               [{"name": "interp_model", "type": "INTERP_MODEL", "link": 20},
                {"name": "images", "type": "IMAGE", "link": 19}],
               [{"name": "IMAGE", "type": "IMAGE", "links": [21]}],
               [2], title="插帧 24->48（默认旁路，4K 会爆内存）", order=9, bypass=True)
    n23 = node(23, "UpscaleModelLoader", (1650, 660), (340, 90), [],
               [{"name": "UPSCALE_MODEL", "type": "UPSCALE_MODEL", "links": [22]}],
               [ESRGAN], title="放大模型", order=10)
    n24 = node(24, "ImageUpscaleWithModel", (2010, 660), (300, 60),
               [{"name": "upscale_model", "type": "UPSCALE_MODEL", "link": 22},
                {"name": "image", "type": "IMAGE", "link": 21}],
               [{"name": "IMAGE", "type": "IMAGE", "links": [23]}],
               [], title="ESRGAN 4x", order=11)
    n25 = node(25, "ImageScale", (2010, 760), (300, 130),
               [{"name": "image", "type": "IMAGE", "link": 23}],
               [{"name": "IMAGE", "type": "IMAGE", "links": [24]}],
               ["lanczos", TW, TH, "disabled"], title="缩回原图尺寸", order=12)
    n26 = node(26, "SaveWEBM", (2010, 920), (360, 300),
               [{"name": "images", "type": "IMAGE", "link": 24},
                {"name": "filename_prefix", "type": "STRING", "widget": {"name": "filename_prefix"}, "link": None},
                {"name": "codec", "type": "COMBO", "widget": {"name": "codec"}, "link": None},
                {"name": "fps", "type": "FLOAT", "widget": {"name": "fps"}, "link": None},
                {"name": "crf", "type": "FLOAT", "widget": {"name": "crf"}, "link": None}],
               [{"name": "images", "type": "IMAGE", "links": None}],
               ["krea2idle/h3_full_4k", "vp9", 24.0, 20.0], title="Save WEBM (4K 48fps)", order=13)
    d["nodes"] += [n21, n22, n23, n24, n25, n26]

    d["links"] += [
        [19, 7, 0, 22, 1, "IMAGE"],
        [20, 21, 0, 22, 0, "INTERP_MODEL"],
        [21, 22, 0, 24, 1, "IMAGE"],
        [22, 23, 0, 24, 0, "UPSCALE_MODEL"],
        [23, 24, 0, 25, 0, "IMAGE"],
        [24, 25, 0, 26, 0, "IMAGE"],
    ]
    d["last_node_id"] = 26
    d["last_link_id"] = 24

    d["groups"] = [
        {"title": "A 生成 1152x768 24fps", "bounding": [-20, -180, 1600, 1040],
         "color": "#3f789e", "font_size": 26, "flags": {}},
        {"title": "B 插帧 + 放大 4096x2730 48fps", "bounding": [1620, 460, 780, 820],
         "color": "#8A8", "font_size": 26, "flags": {}},
    ]

    WF.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    print("updated", WF, "nodes", len(d["nodes"]), "links", len(d["links"]))


if __name__ == "__main__":
    main()

