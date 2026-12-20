# 四组持续学习 v2：完整冻结确认与独立冷复核

日期：2026-12-19（America/New_York）。训练/评价源码固定在 `423817d64e5f07251c0dc9d9bf4f0b75506e46af`。本文件记录已经执行的结果，协议仍使用原先冻结的 `joint_continual_protocol_v2.json`。

## 1. 结论与样本单位

**全取或全拒的联合更新没有胜过普通四组合枚举。** 主比较 joint minus enumeration 的 seed 等权确认 NLL 差为 **+0.013620199774550298**；NLL 越低越好，8 个 seed 中 6 个差值为正。这个结果要求把“选择哪个组件组合”和“如何原子发布选定组合”分开设计。

两份 Colab 训练分片共 24 个案例：8 个预先指定的新 seed（2026121941–2026121948），每个 seed 有三个输入相关性条件 −0.6、0、0.6。每个案例都是 A、B、C、A 四阶段，反馈延迟 2 个 batch；确认覆盖原 Gaussian 与 shifted Laplace 两种声明的输入族。sampling unit 是 seed，相关性、阶段、任务面板和输入族均不作为额外独立样本。

各 seed 先等权聚合相关性、阶段、已引入任务及两种输入族，然后对 seed 等权平均。raw NLL 无界；固定 old panel 在门控中重复使用。本结果保持描述性，不给出显著性、置信区间、一般任务支配或 RSI 的结论。新鲜有界 gate 的理论另见 `FRESH_GATE_DERIVATION.md`，没有追溯套用于本实验。

| 方法 | 确认平均 NLL |
| --- | ---: |
| Frozen | 1.2334823021761763 |
| Sequential | 0.7922823867564568 |
| Joint | 0.7999298231190842 |
| Enumeration | 0.7863096233445339 |

| Seed | Joint − Enumeration |
| ---: | ---: |
| 2026121941 | +0.00013085579096416833 |
| 2026121942 | −0.0036776932040736288 |
| 2026121943 | +0.028053223207958 |
| 2026121944 | +0.0007849836788301756 |
| 2026121945 | −0.020956712423708446 |
| 2026121946 | +0.06239053985779408 |
| 2026121947 | +0.018428482583574546 |
| 2026121948 | +0.02380791870506349 |

次要描述性比较：joint minus sequential 为 +0.0076474363626274；enumeration minus sequential 为 −0.0059727634119229。v1 使用不同 seed、协议与比较对象，因此不能把 v1/v2 的数字变化当成同任务因果改进。

## 2. 实际比较了什么

每个适应方法在每次释放反馈时，分别从自己的当前状态生成一个 MEM SGD 候选和一个 GRU/Adam 候选；顺序决策之间不追加训练。四个旧/新组合都用缓存的组件 logits 评分。三个适应方法具有相同的候选生成次数和四组合评价结构；采纳后各自轨迹会分开，后续候选并非逐参数相同。

- Sequential 在每一步中间状态通过门控后，进行一次或两次有序单点采纳；先后顺序按冻结规则交替。
- Joint 只允许保持 00 或一次 `adopt_group` 采纳 11。
- Enumeration 在同一可行集内选择 gate NLL 最小的 00、10、01、11；平局优先更少变更、再按 mask。选中 11 时同样使用一次真实 `adopt_group`。

gate 目标是当前已释放任务面板与固定 task-0 old panel 的等权 NLL。绝对 old guard 绑定初始模型的 task-0 NLL，容差 0.02；任务 1/2 的保持被测量，但没有宣称它们也受到同样的 gate 约束。source 若违反绝对 old guard，案例在采纳前失败；不会悄悄把它当成可行保持选项。

在**同一个冻结候选对**上，枚举的可行集合最小值不会高于任何其他可行选择，这来自集合最小值定义。它不保证跨轨迹、跨未来训练或新确认数据的长期支配。本次完整确认提供了独立于这个单步事实的描述性轨迹比较。

## 3. 全 cohort 封存后才确认

两份训练分片均由原请求身份正式完成 collect，状态 `COLLECTED` 且 release confirmed。两个 prepare 阶段各恢复 924 个 sealed pair 和 12 个 prewarmup pair，合计 **1,872 个模型对**，均记录尚未生成确认标签。随后全部 24 案例形成同一个 global seal；confirm 子进程再次恢复 1,848 个 sealed pair 后才生成确认数据，后续独立 verifier 再覆盖 sealed 与 prewarmup。这里的 1,872 是模型对的范围数，不是所有阶段恢复调用次数的总和。

保存的材料包括 warmup、固定 old、stream train/gate 数组，无标签在线输入，反馈释放逻辑时钟，MEM/GRU 参数与 Adam 状态，owner 的观测、消耗记录、单点/组采纳模式，以及所有确认数组。完整证据归档保留原训练映像和失败历史。

新进程独立复核状态为 **VERIFIED**：重新计算 **1,440 个 gate panel**，核对 owner/模型/数组身份、实际四组合选择、确认与 prequential 风险，以及 seed 主结果。重新聚合的主差为 +0.01362019977455027；与结果原件差 2.8e−17，属于浮点归约顺序差异。

本次复核没有重新逐 optimizer step 训练，也不等于独立标签保管、所有单点多写者 population CAS 或完整物理总成本的证明。这些边界写在原 `COLD_VERIFY.json` 中。

## 4. 固定身份

| 原件 | SHA-256 |
| --- | --- |
| Source manifest | `fdce1a21015579df60a5f06136682574f1b2efe58b5ceaec41416cc48705708e` |
| Frozen driver | `c97174c0d94dc310c9df2a5ba521c0011fd4eb4e73a34505bb9109efbd73edb6` |
| Global fit seal | `ee6fbca857895bfcee2174b49b4710689b4b0597d046a3fd0bc943cbcd2eb0db` |
| RESULT.json | `f4173959c64300f639256a54822369e62416bf1e4d6a59275516ca40d2b132d6` |
| COLD_VERIFY.json | `2b4da97afee339b73689164380eb6fa2ab49ebf404435c8e88ba1673e4e14fef` |
| PIPELINE_RECEIPT.json | `50472680b080d25005279a1e39f340c6ff791bf3c5a98c45d1065774299b5a4c` |
| Fit0 collected receipt | `fd0c2a8df18be58b5a9d54a26bd060cd2e483eaa45764c3082bcc57a16813f0d` |
| Fit1 collected receipt | `07507cc846a727fbd27653db8614ed243808d4f8b4d32f2a9ecf22c4621d841f` |

Fit0 请求 `hepta-cell-37580-v5-fit0-20261219`，digest `e94e12f9287678225353781a208ed835d9b1ef19cd4a80f83b038d4ddd20ad4a`，provider job `17220647-c222-4aec-946f-765669aa4d52`。Fit1 请求 `hepta-cell-37580-v5-fit1-20261219`，digest `faf3eb5ddec7fc95e57e4334cd8078e24a874de577a0f7594ee756b9390874d4`，provider job `182d7092-6b1e-4ac6-8356-31e07418560b`。

第一轮 launch unknown、宿主命令 timeout、fit1 首次 collect 的 `PROVIDER_OBSERVATION_TIMEOUT`、后续 `DISPATCH_LEDGER_INVALID` 都保留。对同一实际账本的只读复核由原函数返回 VALID，SQL schema/quick_check/唯一性/身份检查通过，内容 SHA 前后相同；原错误根因没有重现。没有删除账本、放宽检查或用新业务身份绕过未知状态。之后仍用原身份正式 inspect/collect 成功。SHM 元数据时间发生变化，因此只声明内容 SHA 不变。

## 5. 时间与成本范围

| 阶段 | 实测 wall 秒 | 实测 process CPU 秒 |
| --- | ---: | ---: |
| Colab fit0 内部拟合/选择阶段 | 275.145139336 | 196.217101279 |
| Colab fit1 内部拟合/选择阶段 | 445.210748254 | 283.689801577 |
| 冷恢复/复制/确认内部阶段 | 25.836874447 | 11.912638864 |
| 冷处理外部 pipeline：prepare-fit1、seal、confirm、verify | 64.093287864 | 未在该层汇总 |

外部 pipeline 包含内部确认阶段，不能与它相加。并行 arm/case 的 process-clock 区间也不能相加成总 CPU。Colab 两分片的训练时间、宿主等待、正式回收、归档与服务开销分别保存；没有把这些阶段包装成一次“20小时实验”。dense MAC 只计已执行的指定 dense products，不包含所有标量、优化器逐元素、I/O；能耗和峰值物理内存未测量。

## 6. 文件与重建

仓库保存未改写的 `results/joint_continual_confirmation_v2.json`、明确标注摘要的 `results/joint_continual_cold_summary_v2.json`，以及 `plot_joint_continual_v2.py`。完整 `COLD_VERIFY.json` 的 5,188 项输入摘要、8,022,348 字节 global seal、完整模型/数组/owner、原始 provider 失败与回收记录均在 `Hepta_Continual_V2_Full_Evidence_20261219.tar.xz` 中。摘要不能替代原件。

作图程序要求原 RESULT 与 COLD_VERIFY 两个 SHA 都匹配，重新聚合全部 seed；图中保留所有不利 seed，不加显著性标记。重建使用归档内冻结源码与原数组进行 `joint_continual_verify_v2.py --require-confirmation`；重新训练是另一项复现实验，不会被描述成原运行。

下一项方法改进应在新的开发任务上优化组合选择、评价预算或候选生成，再冻结新的确认任务。原子采纳继续负责把已经选定的组合一致发布；它本身不会使选中的组合更好。
