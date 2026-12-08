# -*- coding: utf-8 -*-
"""H3 微动片 576x832 -> 4K 竖版 2160x3240（与原图同尺寸）。

链路：av 解码 -> RealESRGAN_x4plus_anime_6B 4x -> LANCZOS 缩到 2160x3240 -> h264 编码。
"""
import sys
import av
import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader

SRC = r"h3.webm"
DST = r"out_4k.mp4"
MODEL = r"RealESRGAN_x4plus_anime_6B.pth"
TW, TH = 2160, 3240
FPS = 24

if len(sys.argv) >= 4:
    SRC, DST, FPS = sys.argv[1], sys.argv[2], int(sys.argv[3])
if len(sys.argv) >= 6:
    TW, TH = int(sys.argv[4]), int(sys.argv[5])


def main():
    desc = ModelLoader().load_from_file(MODEL)
    model = desc.model.eval()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = model.to(dev)
    print(f"model={desc.architecture.name} scale={desc.scale} dev={dev}", flush=True)

    inp = av.open(SRC)
    vin = inp.streams.video[0]
    vin.thread_type = "AUTO"

    out = av.open(DST, "w")
    vout = out.add_stream("libx264", rate=FPS)
    vout.width, vout.height = TW, TH
    vout.pix_fmt = "yuv420p"
    vout.options = {"crf": "16", "preset": "medium"}

    n = 0
    for frame in inp.decode(vin):
        arr = frame.to_ndarray(format="rgb24")
        t = torch.from_numpy(arr).permute(2, 0, 1).float().div(255).unsqueeze(0).to(dev)
        with torch.no_grad():
            y = model(t)
        y = y.clamp(0, 1).squeeze(0).permute(1, 2, 0).mul(255).round().byte().cpu().numpy()
        img = Image.fromarray(y).resize((TW, TH), Image.LANCZOS)
        for pkt in vout.encode(av.VideoFrame.from_image(img)):
            out.mux(pkt)
        n += 1
        if n % 20 == 0:
            print(f"  {n} frames", flush=True)

    for pkt in vout.encode():
        out.mux(pkt)
    out.close()
    inp.close()
    print(f"done {n} frames -> {DST}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
