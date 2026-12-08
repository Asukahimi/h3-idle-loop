# -*- coding: utf-8 -*-
"""MiniMax H3 fl2va 首尾帧闭合循环 —— 横版 1152x768 半身雪景。"""
import json
import sys
import time

import requests

S = "http://127.0.0.1:8188"

UNET = "MinimaxH3\\minimax_h3_fl2va_pruned_int8_convrot.safetensors"
CLIP = "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"
VVAE = "MinimaxH3\\minimax_h3_video_vae_fp16.safetensors"
AVAE = "MinimaxH3\\minimax_h3_audio_vae_fp32.safetensors"
LORA = "MinimaxH3\\minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors"

PROMPT = (
    "subtle idle loop, she breathes slowly and evenly, "
    "loose hair strands drift gently, light snowflakes fall slowly in the background, "
    "eyes stay fully open the whole time, no blinking, no expression change, "
    "mouth stays closed, no speaking, "
    "the sword stays steady in her hands, "
    "camera locked, no zoom, no pan, no camera movement, no pose change, "
    "the motion returns to the exact starting pose, seamless loop"
)
NEG = (
    "camera movement, zoom, pan, morphing, flicker, extra limbs, distorted face, "
    "blink, closed eyes, open mouth, talking, "
    "sword wobble, hand deformation, warping background"
)

W, H, LEN, FPS = 1152, 768, 124, 24


def build():
    return {
        "1": {"class_type": "AUNInputsMiniMaxH3Basic", "inputs": {
            "unet_name": UNET, "weight_dtype": "default",
            "clip_name": CLIP, "clip_type": "Minimax",
            "video_vae_name": VVAE, "audio_vae_name": AVAE,
            "turbo": True, "turbo_lora_name": LORA, "turbo_lora_strength": 1.0,
            "sampler": "euler", "scheduler": "beta",
            "cfg": 1.0, "steps": 4, "seed": 1072,
            "width": W, "height": H,
            "aspect_ratio": "custom", "aspect_mode": "Original",
            "megapixels": 0.5, "multiple": 32,
            "seconds": 5.0, "fps": float(FPS),
            "rife": False, "rife_multiplier": 2}},
        "2": {"class_type": "PrimitiveStringMultiline", "inputs": {"value": PROMPT}},
        "3": {"class_type": "AUNImgLoader", "inputs": {
            "image": "krea2_start.png", "max_num_words": 3}},
        "4": {"class_type": "MiniMaxH3ImageToVideo", "inputs": {
            "clip": ["1", 1], "vae": ["1", 2],
            "prompt": ["2", 0],
            "width": W, "height": H, "length": LEN,
            "first_frame": ["3", 0], "last_frame": ["3", 0]}},
        "5": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["4", 0]}},
        "6": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["4", 0], "negative": ["5", 0],
            "latent_image": ["4", 1],
            "seed": ["1", 9], "steps": ["1", 8], "cfg": ["1", 7],
            "sampler_name": ["1", 5], "scheduler": ["1", 6], "denoise": 1.0}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["1", 2]}},
        "8": {"class_type": "SaveWEBM", "inputs": {
            "images": ["7", 0], "filename_prefix": "krea2idle/h3_sword_wide_b",
            "codec": "vp9", "fps": float(FPS), "crf": 26.0}},
    }


def main():
    if "--dry" in sys.argv:
        print(json.dumps(build(), ensure_ascii=False, indent=1))
        return 0

    requests.post(S + "/free", json={"unload_models": True, "free_memory": True})
    time.sleep(2)

    r = requests.post(S + "/prompt", json={"prompt": build()}, timeout=90)
    if r.status_code != 200:
        print("提交失败", r.status_code)
        print(r.text[:3000])
        return 1
    pid = r.json()["prompt_id"]
    print("prompt_id", pid, flush=True)
    t0 = time.time()
    while time.time() - t0 < 3000:
        time.sleep(6)
        h = requests.get(S + "/history/" + pid).json()
        if pid in h:
            st = h[pid].get("status", {})
            print("状态", st.get("status_str"), "%.0fs" % (time.time() - t0), flush=True)
            if st.get("status_str") == "error":
                for m in st.get("messages", []):
                    print(json.dumps(m, ensure_ascii=False)[:1200])
                return 1
            for nid, out in (h[pid].get("outputs") or {}).items():
                print("  输出", nid, json.dumps(out, ensure_ascii=False)[:300])
            return 0
    print("超时")
    return 1


if __name__ == "__main__":
    sys.exit(main())
