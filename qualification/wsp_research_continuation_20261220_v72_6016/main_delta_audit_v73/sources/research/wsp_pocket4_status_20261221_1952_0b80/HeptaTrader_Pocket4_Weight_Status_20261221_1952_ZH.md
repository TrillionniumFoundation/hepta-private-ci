# Pocket4 HeptaTrader 权重与运行状态复核

观测时间：2026-12-21 19:52:32 America/New_York（2026-12-22 00:52:32 UTC）。这是原只读任务的已保存观测时间，不代表后来任意时刻的实时状态。

## 当前能确认的事实

训练服务 `heptatrader-laya-trainer.service` 为 active/running，但其主进程是资源守卫。控制记录显示 ADMITTED 0、RUNNING 0、COMPLETED 114、FAILED 2；状态为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，阻点包括 `HOST_FULL_MEMORY_PSI_PRESSURE`。累计 completed 不能解释为 114 次连续累积更新：记录明确每个 job 从配置父模型启动，并在 job 之间重置优化器。

最新登记候选仍是 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。候选 JSON 与 adapter 均实际读取并校验，和本任务前次观测的身份相同。

| 对象 | 字节数 | SHA256／此次检查范围 |
| --- | ---: | --- |
| adapter.safetensors | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，本次完整读取 |
| candidate.json | 219,353 | `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`，本次完整读取 |
| base model.safetensors | 643,835,514 | 本次只 stat；未重新读取 644 MB 基座 |
| 基座 manifest 所列模型身份 | — | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`，此前已完整核验，本次仅复核 manifest 记录 |

适配器 profile 仍为 F32，最多 3,968 个有效坐标，全局相对限制 0.0025、每层 0.005。PRICE 使用同训练行的中心化 Brier 校准；ACT 的标签是父模型答案正确性，不是交易许可。当前候选没有新前向试验，future observations 为 0，登记状态 `NO_FORWARD_TRIAL`；旧验证窗口没有连续开市窗口可容纳计划。该状态不等于已经测得性能差，也不能作为收益证据。

## 数据来源仍是独立阻点

当前行情段 `CAPTURE_UNAVAILABLE`，记录 42 次失败、0 条报价，失败原因为 `SOCKET_CONNECT_FAILED`。普通交易时段日历显示开启，但日历不证明行情可用或报价新鲜。原记录的有效报价比例为 0，未恢复此前开市期间的来源故障。

进程观测看到资源守卫、source readiness、resident feed、shadow source 及 consumer launch 等模块。它是相同 UID、显式模块参数的瞬时匹配，不是对机器所有可能训练程序的完整证明。跨文件读取不是原子快照；每个已读文件的描述符稳定性单独记录。因此本轮能确认控制器报告零运行训练任务，不能把它外推到任意未列程序或后来时刻。

## 原检查的恢复与成本

原 durable job 为 `1a29b3c283d-d253-6d04`。最初 SSH 读回超时，随后查询同一 job 得到 succeeded、exit 0、stdout/stderr 完整且持久化；没有重启检查或用新 job 替代未知事件。完整 stdout 为 39,712 字节，分三段按偏移取回，逐字核对 hex 与 ASCII 文本后拼接；stderr 为零。

原输出记录 CPU 0.015364896 s、wall 0.021620153 s；这是检查器记录的内部时钟，不包含 SSH 等待或 Agent 研究。模型调用、参数写入、训练启动、服务修改全部为 0。

环境更新造成先前只存在于 functions.store 的原启动源码／请求缓存丢失；本交付保存了取回的原 stdout、三页原始返回和权威终态，没有把重建脚本冒充原启动源码。`SNAPSHOT.private.json`、`READBACK_RECEIPT.private.json` 和 `OBSERVED_SUMMARY.json` 给出完整观测及该限制。

这次复核进一步确认，当前最有价值的实验路线是复用已经封存的真实模型和轨迹，明确评价每次权重编辑；恢复实际前向质量试验还需要独立闭合资源准入与行情来源问题。没有因本轮研究而放宽这些条件或修改生产参数。
