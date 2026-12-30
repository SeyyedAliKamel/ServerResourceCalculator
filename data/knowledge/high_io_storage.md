# High Read/Write Storage & High-IOPS Workloads

## IOPS & Throughput Guidelines
- **Standard HDD:** ~100-200 random IOPS, 150-180 MB/s sequential. Suitable only for cold backups, media archives, or low-volume logs. Never run transactional databases or high-concurrency apps on HDD.
- **Enterprise SATA SSD:** ~10,000-15,000 IOPS, ~550 MB/s. Good for small-to-medium PostgreSQL/MySQL databases, Redis persistence, and moderate CMS traffic.
- **NVMe Gen4 SSD:** ~80,000-120,000+ IOPS, ~3,500 MB/s. Essential for write-heavy workloads, message queues (Kafka/RabbitMQ), search indexes (Elasticsearch/OpenSearch), vector databases, and analytics.
- **NVMe RAID-10 / Enterprise Array:** 200,000+ IOPS, ~6,000 MB/s. Uses 2x raw storage overhead for mirroring + striping, delivering maximum random write durability and low tail latency.

## Read/Write Ratio Impact
- **Write-heavy workloads (>40% writes):** Random writes amplify SSD wear and require higher IOPS headroom (typically 1.35x-1.5x buffer) plus battery-backed/NVMe write caching and WAL separation.
- **Write amplification & RAID:** Always account for filesystem overhead, database compaction (RocksDB/LSM trees need 25-30% free disk space), and snapshot retention.
