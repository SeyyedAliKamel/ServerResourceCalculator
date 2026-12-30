# GPU-Dependent Workloads & AI Infrastructure

## LLM Inference VRAM Formula
- **Weights memory:** Roughly `2.0 - 2.2 GB per billion parameters` in FP16, `~1.1 - 1.2 GB/B` in INT8, and `~0.65 - 0.75 GB/B` in INT4/AWQ/GGUF Q4.
- **KV Cache & Activations:** Add `0.5 - 1.0 GB` per concurrent streaming user depending on context length (4K-32K tokens).
- **Examples:**
  - 7B-8B model (INT4): ~5-6 GB weights + KV cache -> fits comfortably on a single 16 GB (T4) or 24 GB (L4 / RTX 4090) GPU.
  - 14B model (INT4): ~9-10 GB weights + KV cache -> fits on a 24 GB GPU (L4 / RTX 4090) for 4-10 concurrent users.
  - 70B model (INT4): ~40-44 GB weights + KV cache -> needs 1x A100 80GB or 2x 24GB/40GB GPUs.
- **Host CPU & System RAM:** Pair each GPU with at least 4-8 vCPUs and system RAM equal to `1.5x` total VRAM for model loading, tokenization, and API serving.

## ML Fine-Tuning / Training
- Training in FP16/BF16 with AdamW optimizer states and gradients requires roughly `8x - 10x` parameter count in GB (or ~3-4 GB/B with QLoRA). Needs fast NVMe storage (500+ MB/s) for dataset streaming.

## Video Transcoding & Diffusion
- **NVENC Live Video Transcoding:** ~1.0-1.5 GB VRAM per 1080p/4K transcode stream, plus ~1 vCPU and 1.5 GB host RAM per concurrent stream.
- **Image Diffusion (SDXL / Flux):** 10-16 GB base VRAM plus ~2.5 GB per concurrent generation worker.
