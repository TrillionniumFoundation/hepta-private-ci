第 74 轮完成。在公开 TUG 的 23 位逐折留出受试者、237 个真实手机—手表配对窗上，去掉原始信号旁路后，首达相对恒驱动下具有相同事件全律的对照，额外时钟收益为 **−0.000635 nat**，按人配对 95% 区间 **[−0.001939, +0.000788]**，未达到预设的 +0.01 nat 门槛。首达的原生检索 NLL 低于两个 Transformer 基线，事后加入的普通单状态低通也取得接近的成绩。 [完整报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0074/work/REPORT.zh.md) · [公开数据](https://zenodo.org/records/8398688)

新证明给出了一个可复验的反例：一次合法换挡可以**增加整窗累计发火，同时减少后半窗发火**。有理数证书验证了两个符号。从原始 CSV 完整复跑，151 件数据、权重、评分和校验文件逐字节一致。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0074/work/PROOF.zh.md) · [复跑方法](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0074/work/REPRODUCE.zh.md)

本轮复用了历史队列，结论限于短窗和三态固定壁。最值得检验的是，在独立硬件同步队列上锁定触地相位后，能否先放大两核的**分段发火差**，再把它转化为未见受试者上的检索收益。