# Pocket4：实际 Checkpoint、数据源根因与既有缓存核查

证据日期：2026-12-30，时区 America/New_York。本文件只发布聚合信息；账户、订单标识、主机文件路径、凭据、原样本文本和权重字节保留在私有证据。

## 核查结论

**当前没有正在运行的训练 worker；实际权重仍是同一 Laya encoder + PRICE choice scorer + ACT/ESCALATE adapter。生产数据源不可用的直接链条已定位到 Execution 的恢复校验失败。** 该故障发生在工具 socket 建立之前，不能通过修改神经网络权重补齐原 PAPER 生命周期的缺失终态。

本次还恢复了容器重建前取得的真实 32 行缓存、原 parent/child adapter 和完整前向材料，并重新对既有 480/226 行缓存做了原 manifest 绑定的文件校验。没有重新运行 encoder、梯度训练、生产参数编辑或 broker 请求。既有实验与本次身份核验分别计数。

## 1. 当前运行状态

| 观察项 | 本次实际证据 |
|---|---|
| Controller，2026-12-30T23:51:28.737000-05:00 | `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`；COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0 |
| Canonical owner | 尚未连接 |
| 重训练资源门，2026-12-30T23:51:28.550000-05:00 | available memory=5,062,709,248 B，低于 8,589,934,592 B；full PSI avg10=1.31、avg60=0.62；admit=false |
| Source readiness，2026-12-30T23:51:49.694000-05:00 | 24/24 `INPUT_UNAVAILABLE`；`HOLD_NEW_FUSION_WINDOW` |
| 最新生产 authoritative quote | 2026-11-03T23:59:12.990000-05:00；观察时已过 56.99487 天 |

守护进程存活不等于训练或数据源就绪。每个训练 job 从配置的 parent 重新开始并重置 AdamW；114 个完成 job 不是 114 次累积模型更新。既有 PRICE 训练使用 32 个独立行、4 epoch、64 optimizer step；ACT 辅助阶段是另外 40 行、80 step。当前候选没有使用 PnL reward。

## 2. 实际权重与接口

| 文件角色 | 字节 | SHA256 |
|---|---:|---|
| Base | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| Parent adapter | 9,572 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Current adapter | 9,988 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

Base 共 170 个 tensor，包含 321,908,995 个 F16 参数元素和 3 个 F32 temperature buffer 元素。Current adapter 是 6 个 F32 tensor、2,379 个参数；parent 是 4 个 scorer tensor、2,313 个参数。不能把 parent 中不存在的 ACT 因子当成已存储的初始化权重。

PRICE 路径是 LayerNorm(768) → 768×768 RowLoRA → exact GELU → 1×768 RowLoRA。实际 LoRA 执行为嵌套 F32 线性运算，`B@A` 的实数等价形式不能自动替代它的逐 word 浮点语义。最后一层是共享的标量 choice scorer，不是七个独立类别 head。两个 ACT 输出对应 ACT/ESCALATE。

当前 checkpoint 尚无已验证的 First-Passage/Reset、Call/Put、Belief、Continuation Q 或 NDU 参数地址映射。因此当前可证明的直接编辑对象是已绑定的 scorer/ACT 层；不能把另外的 Hepta Neuron 解析算子实验直接称作这些生产模块已修好。完整结构与原实验绑定见 [既有 checkpoint 审计](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/docs/research/wsp_checkpoint_20261221_a467/AUDIT_ZH.md)。

## 3. Stale quote 的具体因果链

1. 23:33:26 的 resident collector 当前段有 289 条 FAILURE、0 条 QUOTE；全部是 `SOCKET_CONNECT_FAILED`。轮换创建新 segment 没有产生新的 authoritative quote。
2. CLI 与 gateway 配置指向同一工具 endpoint；当时该 endpoint 不存在。23:36:39 的 gateway 日志每约 240 秒报 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`，exit 7，再由原服务策略重试。仅显示 active/running 不等于 gateway 已 ready。
3. 23:37:08 的 Execution 处于 auto-restart、MainPID=0，连续报 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，exit 6。systemd 保留的 execution listener 队列为 4097/4096；listener 存在不能证明有消费进程，更不能当作订单数量。
4. 23:40:02，使用 O_RDONLY 完整读取原 baseline、restart checkpoint、配置和 OMS journal。四个输入 SHA 与 12/25 的完整 E5 投影逐项相同；journal 为 53,092,563 B、47,519 行。部署 Execution 二进制 SHA 也相同。

第四项是**当前固定配置输入身份的复核**：它支持沿用既有确定性 E5 诊断，即 accepted submission 没有符合原合同的完整 execution 或严格零成交取消终态。它没有重新运行原生 evaluator，也没有把一个新 daemon invocation 的完整进程环境绑定到该分支。逐文件稳定不等于跨文件原子快照。

这一结论与 [12/25 完整诊断](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/pocket4_catchup_telemetry_20261225/pocket4_current_diagnosis/DIAGNOSIS.zh.md)一致。原六分支诊断 patch 已在仓内，既有差分测试也已完成；本次没有将它重复计作新修复。缺失的经济终态不能由更换模型、删除 ledger、合成取消或跳过 guard 产生。

## 4. 既有 Native WATCH 路线与真实缓存

独立 observation-only Native WATCH 路线已经存在。旧 prepared scope 仍满足 PAPER、observation-only、trade-disabled、watch-only；旧运行目录已清理，旧 capture 已非空。原 runner 的排他检查会拒绝重用该周期。它可以作为新独立周期的实现依据，但不是当前正在运行的新行情会话，也不能修复原全局 Execution 的 E5。

| 数据集 | 本次重新校验 | 数据角色 |
|---|---|---|
| 原训练 32 行 | 103 个缓存文件，3,064,580 B；完整 original forward 包 152 文件 | 已 TRAIN/selection 暴露；只可作重放与诊断 |
| 既有 480 行 | 6,241/6,241 个文件通过原 manifest SHA；30,615,774 B 含逐行回执 | 历史选择已暴露，不是新的独立 holdout |
| 既有 226 行 | 1,130/1,130 个 F32 tensor 文件通过原 manifest SHA；10,425,832 B | 原冻结未来评价 cohort，已经完成固定工件评价 |

480 与 226 的远端原 manifest 已不在原路径；本次从**既有 Library 原证据包**恢复原 manifest，再校验今天仍在 Pocket4 的缓存字节。两组都没有缺失或 SHA 不符的文件。226 缓存包含真实 scorer1/scorer3 输入各 `[1,7,768]`、ACT 输入 `[1,772]`、PRICE logits `[1,7]` 和 ACT logits `[1,2]`，因此无需为固定层重放重新运行 encoder。

32 行的 metadata 已按原 sample/outcome digest 重建，并与训练 row ID 及 feature row ID 逐项绑定。**显式按 anchor 排序验证后，原 index 0..31 本来就严格递增。** 时间切分还必须要求 outcome 已在相应 cutoff 前可得；重排旧行不能制造新的独立检验集。原始 event-group ID 未在该材料中提供。

既有 226 行来自自然成熟的 300/900 秒 horizon；相邻时间和重叠 horizon 不是独立市场实验。它们继续保留 evaluation-only 角色，不能把本次恢复或回放当成另一次未来验证。

## 5. 质量证据的正确口径

以下是既有实验结果，不是本次文件核查产生的新优化结果。

| Cohort | 固定比较对象 | 正确数 | Current CE | Direct ridge CE | Permuted-label ridge CE |
|---|---|---:|---:|---:|---:|
| 历史 480 | 14 个不同 artifact | 全部 28/480 | 2.337625876913 | 2.326759601903 | 2.326759847563 |
| 冻结未来 226 | 14 artifact + base + parent | 全部 10/226 | 2.5369640011 | 2.5220983875 | 2.5220984702 |

两组均没有 PRICE argmax 或研究版 ACT 建议改善。置乱标签的 ridge 几乎复现了 CE 下降；未保护编辑还破坏了 ACT 的原浮点保护门。不能据此声称模型能力、NDU 或净收益已提升。实际分析见 [冻结未来评价](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/docs/research/wsp_checkpoint_20261221_a467/FUTURE_EVALUATION_ZH.md)。

当前有复用价值的是这些真实缓存与已有不可达性证据。继续在同一支持集和预算上重复优化，应先证明尚未被已有证据排除的行为改进空间；新的状态表示或多通道结构需要新的可识别参数映射、冻结方案和实际评价。

## 6. 计算入口与未闭合事项

本次 HeptaRuntime 主机发现返回 7 个已注册物理主机别名，没有直接注册的 Colab/Kaggle host。这个结果不等于用户没有云账号、配额或历史会话。本次没有绕过原重训练资源门，也没有以公共行情代替原 source。

仍未闭合的是原 PAPER 生命周期终态、生产 source freshness、符合门槛的新重训练资源 admission，以及端到端价值改进。已闭合的是实际权重身份、旧缓存恢复、32 行顺序误述校正、stale-source 故障链定位和 480/226 缓存当前字节一致性。

## 证据说明

私有证据保留完整 H 读取回执、只读命令、输入哈希、原 Library 文件身份、逐 chunk 传输校验和最终保存回执。报告中的 SHA 用于内容身份，不构成来源签名或能力证明。所有当前状态均对应表中时间，不外推为持续运行保证。
