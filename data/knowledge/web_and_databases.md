# Web Applications, Frontend SSR vs SPA, and Databases

## Frontend Hosting Patterns
- **Static SPAs (React/Vite, Vue, Angular, Astro):** Served as static JS/HTML/CSS bundles via Nginx or Caddy. Runtime CPU and RAM usage on the server is minimal (~100 MB RAM and <0.2 vCPU for up to 500 RPS), though bandwidth scales with average bundle size (350 KB - 850 KB per initial load). Offloading static assets to a CDN eliminates most origin bandwidth and CPU load.
- **Server-Side Rendered Frontends (Next.js, Nuxt, SvelteKit):** Require persistent Node.js worker processes. Expect ~0.4 GB base RAM plus ~120-140 MB per 100 concurrent SSR users and ~0.7-1.0 vCPU per 100 SSR requests/sec. Building Next.js/Angular on the same server can spike RAM by 1.5-2.5 GB during CI builds.

## Backend Frameworks
- **Go (Gin/Fiber):** Very memory efficient (~100 MB base, ~30 MB per 100 concurrent users, ~0.22 vCPU per 100 RPS).
- **FastAPI / ASP.NET Core:** Moderate footprint (~250-300 MB base, ~75-90 MB per 100 concurrent users).
- **Node.js (Express/NestJS):** ~300 MB base, ~110 MB per 100 concurrent users; single-threaded event loop benefits from multiple worker processes (PM2/cluster) for multi-core servers.
- **Django / Laravel / Spring Boot:** Higher baseline memory (~350-900 MB base, ~160-180 MB per 100 concurrent users). Spring Boot JVM typically needs at least 1 GB RAM even at low traffic.

## Database Sizing Heuristics
- **Working Set in RAM:** Aim to keep 20% to 35% of active database indexes and hot rows in RAM (shared_buffers / InnoDB buffer pool) for fast queries.
- **Replication & Backups:** Enable 2x disk overhead when planning WAL logs, snapshots, and point-in-time recovery. High-availability N+1 adds at least one standby replica.
