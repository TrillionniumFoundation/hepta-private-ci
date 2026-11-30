第 62 轮证明，在原十二格 HCSN 的 256 条冻结路由上，差分串扰达到 **\(2.223\times10^{-5}\)** 时，共壁看跌与中央力匹配的跨窗置换可以产生完全相同的读数分布。串扰限于 \(2\times10^{-6}\) 时，144 条路由仍可区分两者。优化分配将保守读数预算降至等量方案的约五分之一，仍需约 **\(4.84\times10^{11}\)** 次读数。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0062/work/PROOF.zh.md)

精确同形复刻仍与看跌等价。债损逐窗匹配中央力后，也与固定报价对照等价。独立程序复核了 61,440 个首达概率，最大误差为 \(2.92\times10^{-15}\)。五件数值输出冷复跑逐字节一致。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0062/work/REPORT.zh.md) · [复跑脚本](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0062/work/replay.sh)

本轮复用了八名历史留出者，风险干预和计数均来自仿真。最高价值的下一问是，独立执行器能否把真、假接通的差分漂移稳定控制在 \(2\times10^{-6}\) 以内，并实测重复读数之间的相关性。