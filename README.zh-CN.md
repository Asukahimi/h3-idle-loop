# krea2-h3-idle-loop

**中文 | [English](README.md)**

用 MiniMax H3 把一张静态立绘做成**可循环微动视频**，输出 4K，画幅与原图一致。

一条 ComfyUI 工作流：图 → H3 首尾帧闭环 → ESRGAN 4x → 4096×2730 编码。4K/24fps 实测 280 秒出片；4K/48fps 内存上限不够，要走附带的流式脚本。

![对比](assets/compare.png)

> 左：原图 4096×2731　右：成片首帧 4096×2730

---

## 效果

| 指标 | 值 |
|---|---|
| 生成尺寸 | 1152×768（短边 768，32 倍数） |
| 帧数 / 帧率 | 124 帧 / 24fps |
| 输出 | 4096×2730 / 24fps / 5.17 秒 |
| 生成耗时 | 84 秒 |
| 全流程耗时 | 280 秒 |
| 首末帧 PSNR | 26.9 dB（相邻帧差 9.97） |

---

## 快速开始

### 准备

1. ComfyUI ≥ 0.30，装好的 H3 模型：
   - `models/diffusion_models/MinimaxH3/minimax_h3_fl2va_pruned_int8_convrot.safetensors`
   - `models/text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`
   - `models/vae/MinimaxH3/minimax_h3_video_vae_fp16.safetensors`
   - `models/vae/MinimaxH3/minimax_h3_audio_vae_fp32.safetensors`
   - `models/loras/MinimaxH3/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors`
2. 放大模型：`models/upscale_models/RealESRGAN_x4plus_anime_6B.pth`
3. 插帧模型（可选）：`models/frame_interpolation/rife_v4.25.safetensors`，来自 [Comfy-Org/Frame-Interpolation](https://huggingface.co/Comfy-Org/Frame-Interpolation)

### 生成

1. 把原图裁到 1152×768，存成 `ComfyUI/input/krea2_start.png`
   - 短边 768，宽高都是 32 的倍数，保持原图比例居中裁
   - 用 `scripts/prep_sword2.py` 改两个路径就能跑
2. 导入 `workflows/krea2-h3-idle-loop.json`
3. 确认节点 1 和节点 4 的宽高一致，节点 2 和节点 4 的 prompt 一致
4. 点 Queue

输出两样：`output/krea2idle/` 下 1152×768 的原料和 4096×2730 的成品。

### 要 48fps

ComfyUI 里做不到（见"内存天花板"），走脚本：

```bash
# 1. 生成 1152x768 / 24fps
python scripts/probe_sword_wide.py

# 2. 低分辨率插帧（在 4K 上做会 OOM）
ffmpeg -i h3.webm \
  -vf "minterpolate=fps=48:mi_mode=mci:mc_mode=aobmc:vsbmc=1:scd=none" \
  -c:v libx264 -crf 18 -pix_fmt yuv420p lowres_48.mp4

# 3. 流式放大
python scripts/upscale_4k.py lowres_48.mp4 out_4k.mp4 48 4096 2730
```

244 帧，约 6 分钟。

---

## 工作流结构

```
AUNImgLoader（起始图）
  → MiniMaxH3ImageToVideo（first_frame = last_frame = 同一张图）
  → KSampler（euler / beta / cfg 1.0 / 4 步 turbo）
  → VAEDecode
  → [SaveWEBM 存 1152×768 原料]
  → ESRGAN 4x → ImageScale 4096×2730 → SaveWEBM（4K）
```

首尾帧接同一张图，模型被强制从 A 出发回到 A，中间自己补运动。H3 的帧数遵循 **17k+5** 网格，124 = 17×7+5，对应 5.17 秒 @ 24fps。

插帧节点（21/22）默认旁路，原因见下。

---

## 尺寸规则

- 短边 **768**（H3 原生训练尺度）
- 宽高均为 **32 的倍数**（VAE 空间压缩 16×，再 patchify 2×2）
- 保持原图长宽比，居中裁切

| 原图比例 | 生成尺寸 |
|---|---|
| 2:3 竖版 | 576×864 / 768×1152 |
| 3:2 横版 | 1152×768 |
| 16:9 | 1344×768 |

改尺寸要同时改**节点 1 和节点 4**，漏一个就对不上。

---

## 内存天花板

ComfyUI 节点之间传完整张量，不是流式，所以帧数直接线性放大内存。

| 档位 | 帧数 | 张量内存 | 结果 |
|---|---|---|---|
| 4K 24fps | 124 | 20.9 GB | ✅ 280 秒 |
| 4K 48fps | 248 | 41.9 GB | ❌ 分配失败 |
| 2K 48fps | 248 | 8.3 GB | 理论可行 |

算法：`帧数 × 4608 × 3072 × 3 通道 × 4 字节(float32)`。

要 48fps 就用流式脚本——一帧进一帧出，内存只占一帧。

---

## 踩过的坑

| 做法 | 为什么不行 |
|---|---|
| 两段式内存传递（A 生成直接连 B 放大，手动解禁 B 靠缓存跳生成） | `execution_cached` 只缓存 prompt 和图片加载，模型加载不缓存，第二次 Queue 生成照样重跑 |
| 两段式落盘（`LoadVideo` 读 A 的成片） | 能跑，但 `LoadVideo` 只列 `input/`，A 段成品在 `output/`，每次手动搬文件 |
| AUN 节点的 `rife: true` 参数 | 不插帧，只改容器 fps 标签，124 帧照旧，结果变成 2.58 秒快放 |
| 4K 上直接跑 `minterpolate` | OOM，进程被杀，输出 0 字节但退出码仍是 0 |
| 4096×2731 编码 | 高度单数，h264 拒编，改 2730 |
| prompt 写 `blink` / 眨眼 | 模型给的是"眼皮半垂 + 嘴微张"持续 0.2 秒以上，像犯困不是眨眼 |

---

## prompt 模板

只写允许动的，其余全部锁死：

```
subtle idle loop, she breathes slowly and evenly,
loose hair strands drift gently, light snowflakes fall slowly in the background,
eyes stay fully open the whole time, no blinking, no expression change,
mouth stays closed, no speaking,
the sword stays steady in her hands,
camera locked, no zoom, no pan, no camera movement, no pose change,
the motion returns to the exact starting pose, seamless loop
```

负面：

```
camera movement, zoom, pan, morphing, flicker, extra limbs, distorted face,
blink, closed eyes, open mouth, talking, sword wobble, hand deformation, warping background
```

---

## 文件

```
workflows/krea2-h3-idle-loop.json   完整工作流
scripts/prep_sword2.py              原图裁切缩放
scripts/probe_sword_wide.py         API 方式提交生成
scripts/upscale_4k.py               流式 ESRGAN 放大 + 编码
scripts/add_full_pipeline.py        构建工作流 JSON 的脚本
```

脚本里的路径常量需要改成自己的。

---

## 闭环质量

首末 PSNR 26.9~30.4 dB，是相邻帧差的 13~15 倍。构图和主体一致，高频细节回不到起点，循环播放时接缝处有约 1 帧顿挫。

要无痕：后期做首尾 2~3 帧交叉淡化。

---

## 许可

代码与脚本以 MIT 发布，见 [LICENSE](LICENSE)。模型和生成内容按各自的许可。
