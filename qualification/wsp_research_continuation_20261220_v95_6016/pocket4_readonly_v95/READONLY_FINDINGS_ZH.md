# Pocket4 V95：冻结检查点未变，训练窗口、主机压力与输入采集分别阻塞

本次通过正式 HeptaRuntime 读取 control、evaluation、input 三个完整小文件，并独立取得 adapter 的完整文件 SHA。三个文件各有版本及完整 SHA；它们不是跨文件原子快照。设备生产时钟原样保留在私有原件中，不用作用户当前日期或本轮研究持续时长。

| 项目 | 本次完整状态读取 |
| --- | --- |
| 训练任务 | COMPLETED 114，FAILED 2，RUNNING 0，ADMITTED 0 |
| 训练状态 | HOLD_NEW_TRAINING_FORWARD_WINDOW |
| 当前阻塞 | TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT；HOST_FULL_MEMORY_PSI_PRESSURE |
| 可用内存 / 最低内存门槛 | 13,218,459,648 B / 8,589,934,592 B |
| full memory PSI | avg10=0.0，avg60=0.14；这是状态内既有观察 |
| 活动预测 worker | 0 |
| 输入采集 | 进程 RUNNING，数据 CAPTURE_UNAVAILABLE |
| 当前片段 | FAILURE 215，QUOTE 0；全部失败归类 SOCKET_CONNECT_FAILED |
| 自动交易 / 发送 broker 订单 | false / 0 |
| adapter | 9,988 B；与研究冻结对象逐字身份一致 |

内存数量超过门槛，不代表内存压力门通过。状态中已有进程与 cgroup 的有限观察明确没有建立因果归属；本次不将压力归因于某个应用，也不停止其他工作。V93 的“resource blockers 为空”保留为当时观察，本次报告覆盖当前判断。

adapter SHA256 仍为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。因此此前基于这个检查点的权重、秩与受保护响应分析仍然针对同一参数对象；这次没有重新加载模型或重复原实验。

训练 lineage 明确每个 job 从配置父模型开始，job 之间重置 optimizer；一个 episode 内跨 epoch 保持 optimizer。114 个完成任务不能当成一个模型的114次连续优化。evaluation 累计 observed=1,005、censored=3,431、REJECTED=71；这些历史汇总不能替代本研究候选在合格未来行情上的匹配对照。

215 是本片段的捕获记录数，不能视为独立市场更新，也不能与其他片段的184或278直接相减得到故障速度。当前没有新鲜有效报价。主分支另有 source-bound execution/gateway 诊断，可以说明调查方向；本次未重新读取订单恢复状态，因此不把旧具体恢复分支写成这次已重新证明的根因。

本次没有启动训练、推理或采集，没有连接行情 socket、请求 broker、修改服务、改变原统计门或写生产权重。完整安全投影及原件身份见 [PUBLIC_SUMMARY.json](PUBLIC_SUMMARY.json)。科研计算继续使用独立研究资源，检查点编辑实验与真实数据恢复分别记账和验收。
