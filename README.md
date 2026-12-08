# krea2-h3-idle-loop

**[中文](README.zh-CN.md) | English**

Turn a single static character illustration into a **seamlessly looping idle animation** at 4K, keeping the exact aspect ratio of the source image.

One ComfyUI workflow: image → H3 first/last-frame loop → ESRGAN 4x → 4096×2730 encode. 4K/24fps takes ~280 s end to end; 4K/48fps exceeds the memory ceiling and needs the bundled streaming script instead.

![comparison](assets/compare.png)

> Left: source 4096×2731. Right: first frame of the result, 4096×2730.

---

## Results

| Metric | Value |
|---|---|
| Generation size | 1152×768 (short side 768, multiples of 32) |
| Frames / fps | 124 frames / 24 fps |
| Output | 4096×2730 / 24 fps / 5.17 s |
| Generation time | 84 s |
| End-to-end | 280 s |
| First/last-frame PSNR | 26.9 dB (adjacent-frame delta 9.97) |

---

## Quick start

### Requirements

1. ComfyUI ≥ 0.30 with the H3 checkpoints in place:
   - `models/diffusion_models/MinimaxH3/minimax_h3_fl2va_pruned_int8_convrot.safetensors`
   - `models/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
   - `models/vae/MinimaxH3/minimax_h3_video_vae_fp16.safetensors`
   - `models/vae/MinimaxH3/minimax_h3_audio_vae_fp32.safetensors`
   - `models/loras/MinimaxH3/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors`
2. Upscaler: `models/upscale_models/RealESRGAN_x4plus_anime_6B.pth`
3. Optional interpolator: `models/frame_interpolation/rife_v4.25.safetensors` from [Comfy-Org/Frame-Interpolation](https://huggingface.co/Comfy-Org/Frame-Interpolation)

### Generate

1. Crop the source image to 1152×768 and save it as `ComfyUI/input/krea2_start.png`
   - Short side 768, both dimensions multiples of 32, centered crop preserving aspect ratio
   - `scripts/prep_sword2.py` does this once you edit its two paths
2. Load `workflows/krea2-h3-idle-loop.json`
3. Make sure nodes 1 and 4 agree on width/height, and nodes 2 and 4 carry the same prompt
4. Queue

You get two files under `output/krea2idle/`: the 1152×768 draft and the 4096×2730 final.

### Want 48 fps

Not possible inside ComfyUI (see the memory ceiling), so use the script path:

```bash
# 1. generate at 1152x768 / 24 fps
python scripts/probe_sword_wide.py

# 2. interpolate at low resolution (doing it at 4K will OOM)
ffmpeg -i h3.webm \
  -vf "minterpolate=fps=48:mi_mode=mci:mc_mode=aobmc:vsbmc=1:scd=none" \
  -c:v libx264 -crf 18 -pix_fmt yuv420p lowres_48.mp4

# 3. stream-upscale
python scripts/upscale_4k.py lowres_48.mp4 out_4k.mp4 48 4096 2730
```

244 frames, roughly 6 minutes.

---

## Workflow

```
AUNImgLoader (start image)
  → MiniMaxH3ImageToVideo (first_frame = last_frame = the same image)
  → KSampler (euler / beta / cfg 1.0 / 4-step turbo)
  → VAEDecode
  → [SaveWEBM: 1152x768 draft]
  → ESRGAN 4x → ImageScale 4096x2730 → SaveWEBM (4K)
```

Feeding the same image to both `first_frame` and `last_frame` forces the model to leave from A and come back to A, filling in the motion itself. H3's frame count follows a **17k+5** grid; 124 = 17×7+5, i.e. 5.17 s at 24 fps.

The interpolation nodes (21/22) ship bypassed for the reason below.

---

## Sizing rules

- Short side **768** (H3's native training scale)
- Both dimensions multiples of **32** (VAE compresses 16× spatially, then patchifies 2×2)
- Preserve the source aspect ratio, center crop

| Source ratio | Generation size |
|---|---|
| 2:3 portrait | 576×864 / 768×1152 |
| 3:2 landscape | 1152×768 |
| 16:9 | 1344×768 |

Change the size on **both node 1 and node 4**; miss one and they will not line up.

---

## Memory ceiling

ComfyUI passes whole tensors between nodes rather than streaming, so memory scales linearly with frame count.

| Target | Frames | Tensor memory | Result |
|---|---|---|---|
| 4K 24 fps | 124 | 20.9 GB | ✅ 280 s |
| 4K 48 fps | 248 | 41.9 GB | ❌ allocation failed |
| 2K 48 fps | 248 | 8.3 GB | feasible in theory |

Formula: `frames × 4608 × 3072 × 3 channels × 4 bytes (float32)`.

For 48 fps use the streaming script: one frame in, one frame out, memory holds a single frame.

---

## Dead ends

| Approach | Why it fails |
|---|---|
| Two-stage via in-memory handoff (A feeds B directly, unmute B and rely on cache to skip generation) | `execution_cached` only covers the prompt and image loader; model loading is not cached, so the second Queue reruns generation anyway |
| Two-stage via disk (`LoadVideo` reads A's output) | Works, but `LoadVideo` only lists `input/` while A writes to `output/`, so you copy files by hand every time |
| The `rife: true` flag on the AUN node | Does not interpolate; it only relabels the container fps. Still 124 frames, which turns into a 2.58 s fast-forward |
| Running `minterpolate` at 4K | OOM. The process is killed, output is 0 bytes, and the exit code is still 0 |
| Encoding 4096×2731 | Odd height, h264 refuses it. Use 2730 |
| Putting `blink` in the prompt | The model produces "half-lidded eyes plus parted mouth" for 0.2 s or more — looks drowsy, not like a blink |

---

## Prompt template

Describe only what may move; lock down everything else:

```
subtle idle loop, she breathes slowly and evenly,
loose hair strands drift gently, light snowflakes fall slowly in the background,
eyes stay fully open the whole time, no blinking, no expression change,
mouth stays closed, no speaking,
the sword stays steady in her hands,
camera locked, no zoom, no pan, no camera movement, no pose change,
the motion returns to the exact starting pose, seamless loop
```

Negative:

```
camera movement, zoom, pan, morphing, flicker, extra limbs, distorted face,
blink, closed eyes, open mouth, talking, sword wobble, hand deformation, warping background
```

---

## Files

```
workflows/krea2-h3-idle-loop.json   the full workflow
scripts/prep_sword2.py              source crop and resize
scripts/probe_sword_wide.py         submit generation through the API
scripts/upscale_4k.py               streaming ESRGAN upscale + encode
scripts/add_full_pipeline.py        builds the workflow JSON
```

Path constants inside the scripts need to be pointed at your own setup.

---

## Loop quality

First/last-frame PSNR is 26.9–30.4 dB, which is 13–15× the adjacent-frame delta. Composition and subject hold, but high-frequency detail does not return to its starting state, so a loop shows roughly one frame of judder at the seam.

For a truly invisible seam, cross-fade 2–3 frames at the head and tail in post.

---

## License

Code and scripts are released under the MIT License, see [LICENSE](LICENSE). Models and generated content fall under their respective licenses.
