# ServerResourceCalculator

A lightweight Python Web UI (**FastAPI + plain HTML/CSS/JS**, no Node.js or heavy frontend frameworks) for estimating server infrastructure requirements—CPU, RAM, high-IOPS storage, bandwidth, and GPU resources—with **separate Frontend & Backend calculations**, **multi-project server aggregation**, **English / فارسی (Persian) toggle**, and a **Gemini + Local TF-IDF RAG** assistant for custom or unlisted workloads.

## Features
- **Lightweight Python Web UI:** Served locally via `FastAPI` + `uvicorn` ([main.py](main.py) auto-opens your browser).
- **Bilingual UI (English & فارسی):** Instant switch with native RTL layout when Persian is selected.
- **Traffic & Stack Inputs:** Choose between real-world project scale examples or exact user counts, plus target platform (`Linux VPS`, `Docker`, `Kubernetes`, `Windows Server`, `Managed PaaS`), **separate Frontend packages** (`Static/Astro`, `React/Vue/Angular SPA`, `Next.js/Nuxt/SvelteKit SSR`), and **Backend frameworks** (`FastAPI`, `Django`, `Node.js`, `Go`, `Laravel`, `ASP.NET Core`, `Spring Boot`, `PyTorch/vLLM`).
- **Multi-Project Server Toggle:** Turn on *"I want to run other projects on the server"* to add multiple projects one by one, share base OS/platform overhead once, and size cloud tiers for the combined total.
- **High Read/Write & GPU Sizing:** Calculate IOPS/throughput storage tiers (`HDD`, `SATA SSD`, `NVMe Gen4`, `NVMe RAID-10`) and GPU VRAM/counts for LLM inference, ML training, diffusion, or video transcoding.
- **Gemini + Local RAG:** Ask about unlisted workloads (e.g., *"What do I need for a modded Minecraft server for 30 players?"*), inspect retrieved local knowledge docs, and load/add the structured estimate directly into the calculator.
- **Exports:** Download reports as Markdown (`.md`) or JSON (`.json`).

## Quick Start

1. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```

2. Configure your Gemini API key in `.env` (already pre-configured if created, or copy `.env.example`):
   ```powershell
   Copy-Item .env.example .env
   ```

3. Run the Web UI:
   ```powershell
   python main.py
   ```

4. Run unit & API tests:
   ```powershell
   python -m pytest -v
   ```
