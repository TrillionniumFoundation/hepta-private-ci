# Pocket4 最新只读复核：参数未变，训练、行情与前瞻阻塞分列

本次完整读取三个独立版本状态文件，并取得 adapter 的完整 SHA256。三个状态文件不是跨文件原子快照；设备时钟作为生产者元数据保留，不用于用户日期或研究持续时长。完整公共数值和原件身份见 `PUBLIC_SUMMARY.json`。

训练累计 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0，仍处于 `HOLD_NEW_TRAINING_FORWARD_WINDOW`。阻塞为 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT` 与 `HOST_FULL_MEMORY_PSI_PRESSURE`。可用内存为 16,392,159,232 字节，超过 8 GiB 最低数量门；full-memory PSI avg10=0.51、avg60=1.56，数量门通过不等于压力门通过。现有材料没有建立具体工作负载的压力因果归属。

当前采集进程为 RUNNING，但数据状态为 `CAPTURE_UNAVAILABLE`；新片段 FAILURE=35、QUOTE=0，失败均为 `SOCKET_CONNECT_FAILED`。这些计数属于当前片段，不与旧片段计数相减推断故障速度。没有最新有效报价。活动预测 worker=0，历史 observed=1,005、censored=3,431、REJECTED=71。自动交易为 false、已发送 broker 订单为 0。

adapter 仍为 9,988 字节，SHA256 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，与研究冻结对象一致。原有参数分析继续适用于该对象。本次没有重新加载模型或重跑原实验。

训练 lineage 仍明确每个 job 从配置父模型开始，并在 job 之间重置 optimizer；114 个完成任务不构成同一模型的 114 次累积更新。当前没有运行中的训练 worker，因此不能把本轮观察描述成“模型正在持续训练”。

权重修复实验与有效数据恢复、运行资源排期、前瞻统计效力分别验收。该只读核查为 0 新 Actor、0 新训练/推理 worker、0 行情请求、0 broker 请求和 0 生产参数写入。它没有因输入不可用而判定某种模型质量较差，也没有把实验图收益替代真实交易收益。
