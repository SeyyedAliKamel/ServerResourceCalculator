# Game Servers, Media Servers & Custom Workloads

## Minecraft Server Sizing
- **Vanilla / PaperMC (10-20 players):** 2-4 high-single-thread-performance vCPUs (e.g., Ryzen/EPYC/Xeon >= 3.5 GHz), 4-6 GB RAM (plus 1 GB OS overhead), 20-30 GB NVMe SSD, ~100-300 GB monthly bandwidth.
- **Vanilla / PaperMC (30-60 players):** 4-6 high-clock vCPUs, 8-12 GB RAM, 40-60 GB NVMe SSD (chunk loading benefits strongly from NVMe IOPS).
- **Modded Minecraft (Forge/Fabric, 150-300 mods, 20-40 players):** 4-8 high-clock vCPUs, 12-16 GB RAM (heavy modpacks need generous JVM heap + GC headroom), 50-100 GB NVMe SSD, 500-1000 GB monthly bandwidth.
- **Note:** Minecraft's main game loop is heavily single-threaded, so CPU single-core clock speed matters more than having 16+ slow cores.

## Other Game & Custom Servers
- **CS2 / Valheim / Palworld (16-32 players):** 4 vCPUs, 8-16 GB RAM (Palworld uses 16-32 GB for large guilds), 30-50 GB SSD.
- **Plex / Jellyfin Media Server (5-10 concurrent 1080p/4K transcodes):** 4-8 vCPUs (or 1 entry GPU like T4/Intel QuickSync for hardware transcoding), 8 GB RAM, 2 TB+ HDD/SSD media storage, 2-5 TB monthly bandwidth.
- **Self-Hosted GitLab + CI Runners:** 4-8 vCPUs, 8-16 GB RAM, 100+ GB NVMe SSD (Docker builds are I/O and RAM bursty).
- **Vector Database (Qdrant / Milvus / pgvector for 1M-10M vectors):** 4-8 vCPUs, 16-64 GB RAM (HNSW indexes live in RAM), 100-300 GB NVMe Gen4 (high random read IOPS).
