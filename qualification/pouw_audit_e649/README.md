# Hepta 在线学习、Neural Circuit 与 PoUW 全库审计记录

审计编号：`e649`。这是持续更新的工程与研究记录，初始快照时间为 **2026-12-01 22:25 America/New_York**。运行日志中的 UTC 日期可能已经是 12 月 2 日。

## 结论与完成口径

**经用户授权，旁路采集其他 agent 的可见交互和工具轨迹，在隔离的 Cell 内在线学习，再以独立后续任务的实际收益决定采纳和奖励，是可实现的系统方向。现有两个仓库已经提供了相当多的执行、身份、恢复、候选和结算基础。**

现有证据仍不能支持三个更强的结论：用户和 Cell 数量增长会自动带来净能力增长；连接这些 Cell 就已经形成了新的 foundation model；直接权重编辑已经普遍取代 BP 并取得全流程时间优势。这些结论需要真实、独立、预算匹配的实验，不能用类型定义、签名、哈希、测试数量或长时间运行替代。

本轮工作直接修复和验证了可复现的工程缺陷，并启动了真实 24 小时权重编辑配对实验。没有用每小时续研任务代替执行，也没有把尚未通过的科学条件改为通过。代码修复、原生包测试、托管 CI、正常合并和科学结论分别记录，不相互冒充。

## 1. 审计范围与不可混用的版本

| 对象 | 固定提交或候选 | 本次含义 |
| --- | --- | --- |
| hepta-private-ci main | `7898157a33d95e552891c40e203448f961e08129` | 初始生产源码审计和独立修复 PR 的基线 |
| Trillionnium-Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 链主线基线 |
| Chain 当前学习集成候选 | `ad2732aac49280915bf4745cf0b392c1682d77a6` | #1054；本轮 #1055/#1056 在其上分层修复 |
| Hepta HIA 候选 | [#6402](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6402)，`5c07ad6792d73357f3678a27874d0565a479d474` | 独立迁移分支，不等同于当前 main |
| Chain HIA 候选 | [#949](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/949)，`fbcd90e09c5690afeef057d502d97555a71c99f3` | 本次读回的更新快照；先前 `169650b5` 的 421 组件统计不作为当前数 |
| Chain HIA 工具链基线 | Hepta `f33d8da316de8fdf27b504371f1a5310997ff548` | 语言与编译资格的来源，不能转作模型有效性证明 |

Hepta main 的完整递归 Git tree 有 **12,723 项、11,270 个 blob**；`codex-rs/Cargo.toml` 显式列出 **190 个 workspace member 条目**，其中 `codex-rs/hepta-*` 下直接模块为 **49 个**。声明条目数与 Cargo metadata 自动解析的成员数分别核算，不混用。额外的 ext 包、browser 子项目和 fuzz 清单不混入这个 49 口径。完整路径与 blob 标识用于确定范围；并不声称 11,270 个文件都经过逐行形式化证明。核心执行、恢复、学习候选、拓扑、授权、计量、链上评估和结算调用路径另做语义审计及原生反例。

同一个 Hepta main 快照的完整 tracked tree 中，`.hepta` 与 `.hia` 文件数为零；补齐全部 Git 对象后，tracked 文本对 `hepta.hia.program|hia-asm` 的检索也为零。这一结论仅适用于该 main 快照，不否定两个 HIA 候选分支中的实际代码。

Chain 独立数值修复后的小提交 `848d3f78b20263c72af206a2145745732bcd4022` 对应 tree `61379a1bb0e1486672659b437f23eb942767ea2a`，已通过原始 `verify_ci_source.py`：**42,503 个 tracked entry、4,034,264,536 字节**逐字节校验。该检查证明源码与清单一致，不能推出历史实验全部有效。26 个 Rust 包的原始全特性基线另在隔离完整工作树运行，测试身份为 local `eadf7409dea289f22340daecb56c094979aec025` / tree `9b8fb5d29805765e3996326605c10cb5aa33dfac`，与已发布 business 修复的源树一致。首轮因本地临时目录路径超过 Unix socket 长度限制而失败；保留该失败后，仅切换到权限 0700 的短临时目录，同一枚原编译 checkpoint-store 测试二进制的 35 项全部通过。完整 runtime 重放仍在进行，quality 分片尚未完成。

## 2. 现有系统真正具备什么

| 层 | 已存在的实现 | 仍需证明或接通的能力 |
| --- | --- | --- |
| Neuron 状态与执行 | 有界稀疏状态、抑制、top-k、稳态调节、eligibility、持久 journal 与独立 witness | 实际共享语义 encoder、跨任务表示学习、稳定的全模型身份冷恢复 |
| Cell 执行 | 模型加载/卸载、请求与资源边界、Q24 仿射 action/value/uncertainty head、签名批执行入口 | 将可见用户轨迹变成真实可更新模型，再让后续任务使用同一候选 |
| Circuit | Circuit V2 持久执行、顺序路由、租约/fence、完成 receipt；动态图候选和执行替换 | 学到具有因果增益的边、带语义的张量通信、跨 Cell 信用分配 |
| Plasticity | Add/Remove/Replace/Split/Merge 候选；独立 Generator/Observer/Evaluator 角色 | 稳定在线生产入口、真实梯度或其他学习器、收益和保留能力验收 |
| 执行授权 | FinalUse 独立签名、epoch、revocation、持久 claimed nonce；NDU 和租约约束 | 外部用户来源与真实训练用途的认证不能由这些执行签名自动推出 |
| 链端开发闭环 | 冻结候选评估、实际资金 reserve/delivery/settlement、重开 authenticated store、业务 readback | 任意真实 Cell 模型族的执行、独立任务收益、公共奖励与未知 Sybil 假设 |

重要源码定位：

- [shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-neuron/src/shared_encoder.rs)：共享特征接口存在；对该 main 的调用检索没有找到实际生产 encoder driver 和生产调用方。
- [model_worker_shared_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-infer-worker-host/src/model_worker_shared_v2.rs)：这里的 SharedFeatureBatchDriver/run 路径受测试配置约束。不能把这个局部结论扩张为“所有批执行都只有测试”。
- [neuron_microbatch.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-infer-worker-host/src/neuron_microbatch.rs)：`run_authorized` 是实际编译的生产接口，验证 FinalUse/epoch/revocation，并要求指标持久化。附带 reference backend 复制指定特征作为 drive，prediction 为零；它没有学到 encoder/head。
- [topology_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-plasticity/src/topology_v2.rs)、[topology_product.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-intelligence/src/topology_product.rs)、[topology_plasticity_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-agentd/src/topology_plasticity_host.rs)、[topology_execution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-runtime/src/topology_execution.rs)：动态图候选、签名接纳、独立持久 anchor 和实际 graph replacement 已经存在。
- [circuit_v2.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7898157a33d95e552891c40e203448f961e08129/codex-rs/hepta-automation/src/circuit_v2.rs)：控制图中的 digest 路由并不等于可学习的语义张量消息。

当前表示还存在明确边界：SharedEncoder/CellHead 支持至多 4096 维 Q24，而 NeuronRuntime/NeuronFeature 路径至多 512 维；CellHead 是有界、不可变的仿射头，动作数至多 16。不能静默截断维度，也不能把 head 输出的 drive/prediction 当成 encoder 的共享潜变量。需要版本化的 feature ABI 和明确的投影、量化与校准契约。

源码内的 temporal-credit 候选表达和 topology 改写机制不自动成为训练器。generic native ModelDriver/NeuronFeatureDriver 状态机存在，但该 main 的检索未发现实际生产实现；AppServer 调用已有 provider 是另一条可执行路径，不能据 worker 测试通过就认定本地权重训练已接入。此次真实 Agentd 构建报告 PlasticityProducer 的 submit 入口未使用；进一步全仓调用检索只见 state 内部转发及 lifetime tests，尚未找到实际轨迹事件触发这些入口。

## 3. 本轮已实施的修复

下表的“原生验证”属于各自明确的代码快照和测试范围。不同包及重复覆盖不能相加成一个独立的全库测试总数。PR 状态以实时 GitHub 为准。

| 缺陷 | 行为修复 | 原生验证 | 发布 |
| --- | --- | --- | --- |
| batch digest 拼接歧义且漏 cell 身份 | 域隔离、数量及长度分帧，纳入 request/cell/scope/generation/顺序 | 新反例在原版失败；infer-core 58 pass、1 既有 skip | [#7932](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7932) |
| 历史 scope 空队列不断驻留 | drain 后移除空队列，保持轮转与再次使用语义 | 原版 retirement 反例失败；同上完整包 | #7932 |
| Circuit terminal 后精确 receipt 重试被拒 | 先做完成 receipt 的精确读回，再处理 terminal guard；保留 owner/fence/lease 检查 | 真实 SQLite 关闭/重开，四种 terminal；121/121 | [#7933](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7933) |
| 冷 journal 已落后独立 witness 仍执行模型 | 模型调用和 journal append 之前检查当前 witness | 原版三项失败；147/147；实际文件 witness 与 model-call 计数 | [#7934](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7934) |
| 本地 lifecycle admission 失败后永久不能重试 | 保留 active handle，释放 attempted，使同一 ExtensionData 显式启动可重验 | 原版失败；102/102；crash fixture 先持久提交 admission | [#7935](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7935) |
| driver 终止未知时仍可下一次执行/卸载 | DriverFailure、IndeterminateLifecycle、terminal 未观察到时设置现有 poison fence | 原版第二次物理 driver 调用反例；106/106、0 skip | [#7937](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7937) |
| metrics WAL 已满却先执行 batch | 共享只读容量预检前置到 FinalUse claim/backend 之前，保留 append 最终检查 | 公共 append+fsync 填满真实 64MiB；254/254、0 skip | [#7938](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7938) |
| 大帧测试 peer 在客户端消费前释放 | 保持服务端存活直到 typed response 消费与 client shutdown 完成 | Linux app-server-client 27/27、0 skip；Windows 待原平台验证 | [#7944](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7944) |
| arbitrary_precision 数值被读成内部 map | 原始 JSON 边界解析、有限数值、重复键/深度/集合限制和原 policy 字节保持 | 功能开/关各 7/7；原 native 17 pass、8 既有 live-input ignore | [Chain #1055](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1055) |
| 已付款合同可关联错误模型/输入/评估协议 | 比较 baseline、completed-task receipt、evaluation profile 的业务语义 | 三种合法已付款合同曾被错误归因；修后六项 join 负例拒绝；native 20 pass、8 既有 ignore | [Chain #1056](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1056) |
| CI collector 仍要求旧 4 项数值测试 | 同步为实际新增后的 7 项，仍要求零失败与正常退出 | 原托管 artifact 中 7/7 和四个 live-input 案例均过；保留原 failed 结论；新 d586 exact head 的原 workflow 两个 job 均成功，all_cases_passed=true | #1055 后续提交，真实双 parent merge 进入 #1056 |

这些修复的边界也明确：

1. witness 预检拒绝“已经观察到的不一致”，不消除所有并发 TOCTOU，不等于分布式 exactly-once。
2. worker poison 保护同一个实例，不自动提供跨重启恢复。
3. WAL 预检只提前发现已知容量不足，不保证未来磁盘 I/O 成功，不添加自动 rollover。
4. Chain JSON 修复处于开发证据读取测试路径，不是修改共识 JSON parser。
5. 业务 join 拒绝错误关联，不撤销原本有效的普通资金合同，也不证明该合同已经产生有用学习收益。
6. 没有修改 DENY_ALL、FinalUse 权限、公共奖励资格、服务预算或原科学阈值。

链端 published/local commit 的时间和父节点可能不同；本次分别核对了完整 Git tree 相等，未用本地 commit SHA 冒充公开 commit：

- JSON 修复：published `4681cbe143f8d72b29246898c6928e3f3d1c115b` / local `442a28945daca2083a9a2b39185906192c4505ee`，tree `7f854d32084fa92347cffac3fe2a43c17be9ace7`。
- roster 后续：published `d58692f4a572acd9fdb508aa9b9ead3c7d453cdd` / local `848d3f78b20263c72af206a2145745732bcd4022`，tree `61379a1bb0e1486672659b437f23eb942767ea2a`。
- business 修复：published `365a515a0cdd64e1a2f390912f76452fa3e5196c` / local `eadf7409dea289f22340daecb56c094979aec025`，tree `9b8fb5d29805765e3996326605c10cb5aa33dfac`。
- business 合入 roster 后：published `1f2216ba2cff9de64fd79f1c480587fd7c93a978`，两个真实 parents 为 `365a515a...` 和 `d58692f4...`，tree `fa31d74ee939edd524c8723e03f6bf22f7645928`。

Windows 的原 main `CreateProcessWithLogonW failed:1326` 仍是独立待查项；固定 OS 账户与各 CODEX_HOME 私有凭据的失配已形成源码支持的候选机制，但尚无该次 CI 的账户更新日志或真实 Windows 反例，详见 [1326 审计](windows1326/REVIEW.md)。#7935 的新 Windows shard 另观察到大帧 WebSocket 测试的 10054 reset。[#7944](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7944) 已修复测试 peer 过早释放的问题，保留 17MiB+1024 payload 和完整 typed response 断言；Linux app-server-client 原生 27/27、0 skip，随后 scoped fix/fmt 完成。该修复以真实双 parent merge 进入 #7935，新 head `11d2d70dddbe2b1de46bec846e65f542a38024d6`；Windows 原平台结果仍待确认，不能由 Linux 通过代替。

## 4. 用户轨迹在线学习：需要闭合的实际回路

外部 agent 的可见轨迹能提供问题、上下文、工具调用、工具结果、可见回答、用户修正与成功/失败信号。它通常不提供教师的隐藏推理、内部激活、全部候选搜索或权重。因此，“模仿轨迹”首先是策略和可见行为蒸馏；它不能自动复制教师的全部能力。

可落地的顺序是：授权事件接入 → 来源/预算固定 → 本地候选更新 → 候选自己的闭环 rollout → 冻结 future/retention 任务 → 冷加载同一候选 → 后续真实任务 → 接纳/拒绝及结算。训练器应先在不影响用户当前任务的旁路运行；只有接纳后的版本才能得到生产 FinalUse。

采用学生自己的 rollout 很关键。只在教师走过的状态上拟合，学生一旦走偏就会遇到训练分布外的状态。[DAgger](https://proceedings.mlr.press/v15/ross11a.html) 给出了这一问题及交互式数据聚合的经典处理；对本系统的含义是：不能把教师脚本重放成功当成学生闭环成功。[Agent Lightning](https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/) 则说明将 agent 执行与训练解耦是有实际工程路线的，但并不替 Hepta 证明来源认证、跨用户收益或公共奖励安全。

每个训练候选至少应固定这些身份：

- 来源事件、任务与权限范围；用户明确授权的保留和使用条件。
- 父 checkpoint、模型族、encoder、head、tokenizer、normalizer、量化、运行时与 feature ABI。
- 所有尝试、随机种子、教师和评估调用、原始输出、失败、停止原因与实际成本。
- 训练输出的内容地址、独立评估版本、实际加载证明、采纳或 NoUpdate。
- 对下一真实任务的效果，以及授权撤销、冷恢复、回滚的行为。

“更多用户”必须指独立、获授权的来源，而不能把同一个人的多个 session、进程、随机种子或付款地址当成独立用户。异质用户也可能提供互相冲突的目标、重复数据或投毒；独立评估与显式拒绝路径因此属于学习系统的一部分。

### 已有实验的负结果不能删掉

仓库中已经做过真实训练和学生 rollout，因此“此前从未训练过”不准确。可核读的关键限制包括：

| 既有证据 | 实际观察 | 对目标的限制 |
| --- | --- | --- |
| [#3737](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/3737) 的六实体合成图任务 | no-edge 0/6，fixed/random/learned/capability 1/6，direct-parameter 2/6，exact-source 6/6 | 学到的边没有展示超越固定图的能力组合增益 |
| [#6696](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/6696) 的学生 rollout | reference A 6/6 与作者动作相同；controlled A 4/6 低于 initial 5/6，最终 B 0/3，含冷加载 | 有真实学生执行，但未闭合独立 B 泛化 |
| 同一研究的 E4 | 162 图、306 模型调用，learned 与强 feed-forward 对照均 A 5/6、B 0/3，且有回归 | 图搜索与调用数量不能当作图结构收益 |
| [#7033](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7033) | 两路并发固定 prompt 吞吐约 1.685 倍 | 是吞吐结果；1/4/16/64 独立用户学习曲线仍无数据 |
| [#7508](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7508) | 真实设备 12 次生成、6 次加载；编辑 18 个 router 系数，两个 tiny base 权重未变 | 局部路由编辑，不能叫全模型学习融合 |
| [#7819](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7819) | 20 个编辑 Cell、2,280 预测、640 次真实 forward；FULL/QA/arrow/word-answer 为 103/82/10/92（分母114），ICL 为110/107/109/109 | 明显格式敏感，不能只报告最好格式 |
| [#7918](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7918) | 原 20 项仍为 null，DENY_ALL，科学接纳为零 | 继续保留未知，不用新工程 PASS 回填科学结论 |

已经结束的 CREMA-D sustained matrix 也无需再以“续跑”为名重复：4 架构 × 3 种子，每格 3,150 活跃秒，16 个测试 actor、1,311 clips；首个 session 启动到整个矩阵终态跨 37,882.64 秒，约 10.52 小时。literal 相对 no-wire 的 NLL 差为 +0.002718，actor-cluster 95% CI [-0.006835, 0.01188]；边界 wire 本身没有显示可靠增益。LIF/SDPA 对照差异不能转写为该边界机制成功。[#7260](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7260) 及其 results 分支保存了原记录。计时定义来自 results 分支的 `crema/study.py`：矩阵结束时间减去 `sessions.jsonl` 首行的 `boot_unix`，不是首个单格结果的终态时间。

## 5. 高效 Neural Circuit 的设计判据

应把控制图和信息图分别定义。控制图回答谁能调用谁、如何签名、什么时候撤销、崩溃后如何恢复。信息图回答各 Cell 传递什么表示、哪些边被学习、消息是否真的改善预测。现有控制图能力可以复用；信息图的增益要另外测量。

建议的计算单元是有界状态更新，而不是任意长度的全文互发：

```math
z = E(x),\qquad
m_{j\to i} = Q(P_{ji}h_j),\qquad
h_i' = F_{\theta_i}\!\left(h_i,z,\sum_{j\in\mathcal N_i}g_{ji}m_{j\to i}\right).
```

其中 encoder、投影、量化和门控的版本必须在 ABI 中固定。该式是设计建议，不代表仓库已经实现可训练的分布式张量网络。

| 位置 | 建议的执行方式 | 必须测的成本或风险 |
| --- | --- | --- |
| 同一进程/设备 | 一次共享 encoder，多个轻量 head；共享只读 buffer，批量调度 | encoder 重算、显存驻留、批等待、p95/p99、生命周期边界 |
| 同机不同进程 | 有界共享内存/IPC，内容及代际身份；可验证回收 | 复制、序列化、锁等待、故障隔离 |
| 局域网内 Cell | 稀疏 top-k、压缩特征、任务级或少量递归往返 | 带宽、排队、陈旧状态、重传与部分失败 |
| 跨互联网 Cell | 较粗粒度专家调用与分层组织，尽量避免逐 token 全互连 | 往返延迟可能抵消模型并行收益；隐私和恶意节点边界 |

如果 N 个 Cell 每步全互连，通信边数可按 N² 增长。限制每个节点 fan-out 为 k 后，边数按 Nk 增长，但错误路由和信息瓶颈也会增加。因此 k、消息维度、递归深度、延迟与实际准确率必须一起优化；不能只画一张神经网络形状的图。

[Neural Finite State Machines](https://aclanthology.org/2026.acl-long.1543/) 提供从轨迹学习转移与通信策略的一类研究方向。[Decoupled DiLoCo](https://deepmind.google/blog/decoupled-diloco/) 表明低通信频率的分布式训练可以有实用价值，但它仍有明确的模型、优化器和同步协议，不能直接推出异质 Cell 自动构成统一模型。

### 最小因果对照

相同来源数据、教师调用、总 token、内存、墙钟预算下，至少比较：单一模型、强 feed-forward 集成、固定图、随机图、学习图。对最终学习图，再冻结权重进行删边、边置换、消息置零、替换为无语义 digest、延迟/断连消融。

只有学习图优于合适的强对照，且消融能定位所依赖的信息通路，才有“Neural Circuit 有用”的证据。节点更多、模型调用更多、图 modularity 更高或吞吐更大都不能替代这个检验。

增长曲线需要分别回答两个问题：

1. 固定总预算、增加独立来源：测来源多样性是否产生净增益。
2. 固定每来源预算、同时增加来源和总算力：测整个系统的规模收益与代价。

把这两种曲线混为一条，会把更多计算误报为去中心化或用户多样性的收益。新 Cell 的晋升、拆分、合并、退役还应受保留能力、计算/通信预算和独立后续任务约束。所谓“自发组织”需要这些可优化的反馈机制，不能只依赖节点自行增加。

## 6. PoUW：已有实账本，但 usefulness 尚未等于可支付资格

链端已有真实开发路径：

- [dev_circuit_evaluation.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f2216ba2cff9de64fd79f1c480587fd7c93a978/scripts/dev_circuit_evaluation.py) 绑定冻结 parent/candidate/request，校验分离子进程加载的模型、future/retention 和原始计量材料。进程分离不等于独立控制者。
- [circuit_evaluation.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f2216ba2cff9de64fd79f1c480587fd7c93a978/trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs) 覆盖实际 reserve、执行、cost/settlement 和 authenticated store 重开。本轮托管失败 run 中原四个 live-input 案例实际执行并通过，整体失败原因另为旧 roster；同步 roster 后，exact head `d58692f4a572acd9fdb508aa9b9ead3c7d453cdd` 的[原 workflow run 46801600868](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46801600868) 已成功，七项数值 controls 与四个原 live-input 案例均通过。
- [cell_learning_business_join.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f2216ba2cff9de64fd79f1c480587fd7c93a978/scripts/cell_learning_business_join.py) 与 native learning_contract 连接 HEPLCP02/03、Selection/NoUpdate、同一次请求/结果及本地签名资金合同。本轮补上三个遗漏的业务字段约束。
- [trnm-data-availability](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/1f2216ba2cff9de64fd79f1c480587fd7c93a978/trillionnium/crates/trnm-data-availability) 已有原生 TCP/BEP52 传输、分块及完整 payload 哈希校验、缓存恢复和失败成本保留；这些实现不能概括为不存在 P2P/DA，也尚不证明公开网络中的长期可用性、参与者独立性或训练规模收益。

### 必须纠正的 V6 结论

已知 source-alias 包装的奖励膨胀不是当前仍未修复的问题；现有 V6 已按完整 parent-relative source delta 聚合后，再做正部、预算归一与分配。奖励守恒比较限于两种表示都通过相应 profile 的接纳条件、并保持相同完整 source game；准入限制和交易费用另计，不构成未知同控身份或串谋抵抗证明。两个 profile 分别是：

| Profile | 范围 | 当前保证的边界 |
| --- | --- | --- |
| linear-source-composition-dev-v6 | revision 17，1–4 components | 同一已安装 source 的完整 delta 统一评估与分配，随后内部拆分 |
| linear-factor-source-composition-dev-v6 | revision 18，2–4 components | 已安装 source/payee，代表 CID 承领 |

实际路径从 `pon_executor` 调用 `model_evidence_v3::reserve_release`，再执行 source settlement 检查与 source budget reserve，进入 tag8/tag9。已安装 known-source、双方均通过 admission 且完整 source game 相同的实验保持 source gross；额外组件费用另计。不能把旧 V4 漏洞重新当作当前 V6 漏洞。

当前 `config/pon/model-evidence-v3.json` 有 25 条公开回溯材料、4 个 author 映射项、3 个不同已安装 source。这不是“全链只能 25 条数据/3 个用户”。`model_task_windows_v1.rs` 已有面向 unpublished V5 的 operator 预装、owner 签名外部任务窗口，仍使用明确的 ASCII token 特征任务族；generation 和 task-root 路径也存在，candidate 不能自行替换这些固定窗口。

关键限制是：这两个 V6 的完整 source 反事实评估 `evaluate_complete` 明确要求 `cfg.task_windows.is_none()`。现有外部窗口支持尚未自动扩展成任意 Cell/V6 公共接纳。MAX_COMPONENTS=4 也只是上述两个有界 development profile 的上限。

### 四个相互独立的证明责任

1. **来源身份**：谁有权提供轨迹，哪些身份实际独立，是否泄漏或重复。
2. **实际执行**：加载了哪一版本，究竟执行了什么，失败/重试花了多少成本。
3. **实际效用**：相对父版本及强对照，独立未来任务和 retention 是否改善。
4. **经济机制**：在未知 Sybil、串谋、复制、隐瞒失败和评估成本下，支付是否仍成立。

签名和哈希主要绑定材料与身份，不自动证明其中所有陈述为真。[对 Proof-of-Learning 的攻击研究](https://arxiv.org/abs/2208.03567) 也说明训练轨迹证明不能直接当成不可伪造工作量或有用性证明。

任意 Cell 接入还需要实际的模型族执行器：当前 V6 的 ILM2/ILF2 exact-integer 模型不能通过换一个 digest 就变成 LoRA、外部 LLM 或 Neural Circuit。真实候选的加载字节、父 checkpoint、训练操作、反事实评估和完整成本必须一并进入版本化接口。当前 `prospective_accepted`、`independent_accepted`、`public_reward_eligible` 等仍为 false；这是待补的证据，不是应该绕过的标记。

## 7. HIA 的实际作用

HIA 有用，但作用应落到能验证的执行边界上：有界数值核、typed buffer ABI、权限和 effect 限制、确定性 replay、权重编辑的允许写集合，以及相同输入下与独立 oracle 的语义一致性。它可以让“某个更新究竟执行了什么”更清楚，也可能减少特定内核的解释器或跨语言开销。

它不能单凭语言、编译器 fixed point 或整数算子，证明表示学得更好、跨任务泛化、来源独立或学习奖励正确。存在类神经算子也不等于已有可学习的 foundation-model 训练目标。

当前候选的机器记录：

| 候选 | 已登记范围 | 未通过的整套验收 |
| --- | --- | --- |
| Hepta #6402 @5c07ad6792 | 37 configured modules、34 opt-in caller kernels、3 oracle-only；35 borrowed-buffer、2 scalar | whole Codex、生产默认分发、全 workspace、跨平台、性能与 legacy 退役均未获资格 |
| Chain #949 @fbcd90e09 | 424 components、110 native foundations、26 retained Rust packages | system I/O、persistent node、cryptography、node integration、service budget、cross target、model loop、consensus research、retirement 九项 OPEN |

来源为各自提交中的 [Hepta migration](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c07ad6792d73357f3678a27874d0565a479d474/hia/migration.json)、[Hepta verification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5c07ad6792d73357f3678a27874d0565a479d474/hia/verification.json) 和 [Chain migration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fbcd90e09c5690afeef057d502d97555a71c99f3/config/hia-migration-v1.json)。PR 描述里较旧的 83/316/738 等统计不覆盖最新机器清单。

Chain 分支中 `hia/src/state/cell_source_train.hepta` 和 `integer_training_fused.hepta` 是实际的有限训练核；后者明确包含 backward 和 update。因此 HIA 训练核存在，并不意味着 BP 已经被替代。相应 source 内容和版本必须与资格 artifact 一起核对。

本轮对旧部署工具入口的只读核查，还发现一个历史 HIA describe job 因已不存在的 Python venv 路径退出 127。那是工具部署问题；不能把它说成新语言内核运行失败，也不能把旧原生 PASS 移植到新源码。本轮没有修改其他 owner 的活动 HIA 重写分支或全局部署配置。

## 8. 权重编辑能否取代 BP

### 三类机制不能混称

| 机制 | 可以解决什么 | 主要限制 |
| --- | --- | --- |
| 固定表示上的闭式解、RLS 或局部读出更新 | 低维 head 的快速在线拟合，避免对整个 encoder 反传 | 仍使用监督信息；不能从固定表示中创造不存在的语义特征 |
| 直接权重编辑与可复用编辑程序 | 在既有参数结构中做定向、稀疏或程序化修改 | 搜索、诊断、失败评估、保留能力和迁移成本可能占主体 |
| BP/LoRA/其他梯度学习 | 学习或共同调整表示、路由和读出 | 反向状态、优化器和通信有实际成本，但比较须同任务同预算 |

以固定特征 z 的 RLS 为例，若 P 为协方差逆的维护量，可以进行：

```math
k = \frac{Pz}{1+z^\top Pz},\qquad
W' = W+(y-Wz)k^\top,\qquad
P' = P-kz^\top P.
```

这可以绕开深层 BP，但维护 P 通常仍有 O(d²) 的状态和更新代价。遗忘因子、数值稳定、定点饱和和分布漂移仍需解决。[full-FORCE](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0191527) 给出了利用目标动力学和递归最小二乘训练递归系统的具体路线；它的前提不能直接迁移为任意 LLM 或当前 Hepta operator 的成功证明。

### 最新公开结果支持探索，不支持全面替代结论

| 原始来源 | 与本项目相关的发现 | 本审计采用的限制 |
| --- | --- | --- |
| [WeightCode v2](https://arxiv.org/html/2611.25476v2) | 探索可复用的参数编辑程序；报告在多个 ViT 上迁移增益及 discovery/replay 时间 | discovery 不是零成本；从视觉模型迁移不能推出跨 LLM 架构通用 |
| [OpenWSP](https://arxiv.org/html/2611.36676v1) | 扩展到多任务、小到中型语言模型与坐标/表示扰动 | 可复用规则与某个 checkpoint 的索引技巧需要区分 |
| [ICL 到 WSP 的研究](https://arxiv.org/html/2611.26841v2) | 在已见任务模板上出现接近 ICL/FT 的表现，也有明显 wording fragility 和未完成运行 | 必须保留不同格式、未完成和失败，不能只挑最好模板 |
| [作者 Qwen WSP 说明](https://rikiyat.github.io/blog/weight-space-programming/) | 对 Qwen3.5-0.8B 做极少量参数编辑，报告较大数学提升 | 是作者的特定模型与评估条件结果，需独立重建和配对验证 |
| [公开模型卡](https://huggingface.co/RikiyaT/Qwen3.5-0.8B-weight-space-programming) | 公开复核有 MATH 500×4 的 candidate 生成；43.4M token，部分输出达到 cap | 同页小规模 base smoke 不是完整同条件 baseline，不能直接拼成精确配对效应 |

最有希望的工程顺序是：先让轻量 head、投影和局部状态更新便宜而稳定，再测可复用权重编辑是否能补足能力；需要学习新表示时保留梯度或其他真实学习器。选择混合训练路线应由同预算结果决定，不能因为架构名字像神经系统就预先排除 BP。

### 时间优势应按全流程计算

```math
T_{\rm total} =
T_{\rm data/teacher}+T_{\rm diagnosis/search}
+T_{\rm failed\ attempts}+T_{\rm update}
+T_{\rm evaluation}+T_{\rm distribution/cold\ load}.
```

其中重叠的墙钟区间不能重复相加，CPU/GPU 活跃时间、墙钟、能耗和费用分别报告。未知能耗不以 TDP 推算为实测，未知教师费用不填零。

若一种可复用编辑程序 discovery 成本为 D，每个新 Cell 的 replay 成本 R，而同条件 BP 成本 B，那么仅在 B>R 时，复用数量达到 N>D/(B−R) 才可能摊薄搜索成本。这是成本关系，不是现有实验的结果。还需保证 replay 在新来源、任务和 checkpoint 上保留效果。

只计几毫秒/几秒的 delta 写入，而忽略编辑器调用、探针、选优和独立验证，不能称为训练时间优势。

## 9. 本轮实际运行的 24 小时配对实验

### 目的与身份

实验重新构建一个已经公开的固定编辑，不进行新编辑搜索，不接入 Hepta 生产训练，不做联邦聚合，也不学习 Neural Circuit。它回答的是：在固定、可重建的本机运行和评分条件下，这个公开编辑相对同父模型是否产生数学收益，以及所测 instruction-following 是否发生回归。

| 项目 | 冻结条件 |
| --- | --- |
| parent | Qwen/Qwen3.5-0.8B @ `2fc06364715b967f1860aea9cf38778875588b17` |
| edit source | RikiyaT/lm_understand-logs @ `4d09ba6d6a7e891dd8063974dfe81b3d78e3494f`，exp8_math/runs/p50c/edit |
| parent shard SHA256 | `04b1c301231dd422b8860db31311ab2721511346a32cb1e079c4c4e5f1fe4696` |
| candidate shard SHA256 | `fd1e42acdd118ac1b300d37500fd2885e75f5a09de3a33010d802bf7f737b553` |
| 实际参数改动 | 全 checkpoint 488 tensors 中仅两层 down_proj 改变；130,188 个 BF16 值改变，其余 486 tensors 逐字相同 |
| 实际加载核对 | 每个 worker 对 320 个语言 tensor 与原始 checkpoint 逐字节核对，约 1.505 GB；视觉 tensor 未参与文本执行 |
| 后端 | Apple M5 / MLX 0.31.1 / mlx-lm 0.31.2；BF16，不做模型或 KV 量化 |
| 数值适配 | 保留原 BF16 norm offsets，在 FP32 做 1+offset；不是默认 MLX 的 BF16 预折叠 |
| sampling | temperature 0.6，top-p 0.95，top-k 20，presence penalty 1.5；完整生成历史，排除 prompt |
| 生成上限 | 每次 32,768 new tokens；prompt >2,048 明确失败，不截断 |
| 样本顺序 | SHA 固定题目顺序；两对 MATH 后一对 IFEval；parent/candidate 先后交替 |
| 面板 | MATH-500 全 500 题、未来每题四重复；IFEval 全 541 题、每题一重复 |
| 本阶段工作量 | 上述完整未来矩阵的固定时间前缀，不冒充完成 5,082 次生成 |
| 内存 | MLX allocation 6 GiB、cache 512 MiB；不是进程 RSS 的硬性总上限 |
| 报告 | 每题内先平均配对差，再按题目 cluster bootstrap；缺臂、grader error、失败和 token cap 显式保留 |

公开作者后端为 vLLM，本轮是新 MLX 评估。精确的权重字节不意味着跨后端 logits、随机序列或输出相同，不能把本轮称为 bit-identical 原作者复现。

### 先完成的工程试跑

只用了公开编辑仓库中的前两条 GSM8K TRAIN 问题做硬件与长输出准入，没有用 MATH-500/IFEval 输出来选择参数、编辑、顺序或评分规则。

上述两题的完整试跑生成 **80,344 token**，耗时 **1,431.55 秒**。两次 base 均达到 32,768 cap，分别为 577.40 / 604.57 秒；candidate 分别自然停止在 5,185 / 9,623 token，用时 80.46 / 153.60 秒。MLX 峰值约 2.091 GB，进程 RSS 峰值约 5.009 GB。pilot 原 terminal 的评分状态保留，后置评分另存，不能改写原记录。

该结果用于预算估计，不作为独立数学准确率或 BP 时间优势证明。按本机实测速度，完整数学四重复双臂矩阵可能需要数百小时；24 小时前缀只能检验较大的效应，尤其不能从少量 retention 样本的“不显著”推出无回归。

### 评分器与上游异常

math-verify 0.9.0 和作者原始末尾 box 提取规则固定。IFEval 使用固定提交的官方 strict checker，并固定每题构造随机种子及 langdetect seed。

官方 LetterFrequencyChecker 对两个非字母要求会替换为随机英文字母：原 key1122 的“#至少4个”在本 profile 中固定为 g≥4；key1129 的“!至少6个”固定为 m≥6。原始题目和 kwargs 不修改、不删行；主分保留完整官方冻结 profile，另报告两行的字面符号敏感性结果。若这两题未进入观察前缀，明确写未观察。不能把该官方 profile 的分数说成严格的原符号遵从率。

冻结 constructor profile SHA256：
`416608e35a25393d33422a16f6a652e558d0fb97c6b2354f3d2d564d8aba8f8c`。

正式准入包括 26 个数值 sampling 控制、原 offset norm/presence 检查、数学等价/提取控制、官方 541 个 IFEval 规格的构造和检查，以及 9 个配对、缺失、成本、哈希与恢复控制。模型配置、分词器和 chat template 的完整文件清单也逐 worker 校验，不能只核对权重。

### 实际启动与持久恢复

- 正式 job：`1a234c416a2-50d7-1617`，任务自有 Mac 工作目录。
- 开始：**2026-12-01 22:19:56.413 America/New_York**。
- 绝对截止：**2026-12-02 22:19:56.413 America/New_York**，重启不得重置或延长。
- manifest identity：`4694c055f16298df3a4b81da659824bd5b2e781761d174137f07efc9ecd0cd52`。
- manifest 文件 SHA256：`badca2e79535608ae4e6414548978df0bd27fadc66836eb3f726c291ec96fe29`。
- PROTOCOL SHA256：`6e505a0a9c4514d7811c49e0927abd80857f6bb7f7aa5e38228543fc4fee6f08`。
- 正式首个 base 已加载并核对 320 tensors，load+audit 3.07165 秒；已观察到真实生成 heartbeat。
- 每 256 个 token fsync 原始 journal；完整样本只有在身份和 raw hash 校验后才复用；中断重试保留旧尝试全部成本。
- 剩余少于 2,400 秒不再接纳新 pair；已开始的一对只可在原绝对截止前补齐。最后缺臂显式保留。
- 外层仅多 120 秒用于结束和报告，不给生成追加时间。
- 运行中的冻结源码和协议不为格式化、CI 或观察到的成绩而改写。

这是一项已经运行的计算任务，不是未来每小时才尝试接续的计划。正式准确率、配对效应和 retention 结论必须在终态或明确的固定观察点，从真实原始结果计算；此初始报告不预填结论。

## 10. 剩余 blocker 的关闭条件

“关闭”必须指对应行为得到证据支持。降低阈值、把 false 改 true、把缺失填零、删除失败或把本地成功当托管成功，都不是关闭。

### 工程与集成

| 编号 | 当前事实 | 可关闭条件 |
| --- | --- | --- |
| E-CI | 多个最小修复已发布；部分 required checks 尚未结束 | exact PR head 的原 required checks 全过，并按正常权限合并；不自批或强推主线 |
| E-WINDOWS | 原登录1326和新大帧10054属于不同错误 | 各自定位、原平台真实验证；保持 sandbox 与大帧原断言 |
| E-COLD-ID | 已原生复现仅换 encoder_digest 即重标旧 checkpoint；journal/witness 未变 | 完整模型 tuple 在独立可验证的持久身份中绑定；新版本恢复拒绝错配；旧格式缺失信息不能自动补造 |
| E-PHYSICAL | 共享 encoder 接口和 authorized batch 已有，实际学习 encoder/完整 live hook 尚未闭合 | 真实加载、表示 ABI、producer 到训练/候选的公开调用链与反例测试 |
| E-CHAIN-FAMILY | V6 和开发 circuit 评估实际可运行，但模型族有明确边界 | 实际 Cell/LoRA/Circuit 执行器、完整成本和独立反事实接口接入，不以 digest 代替执行 |
| E-HIA | 两条迁移候选有实际内核；整套资格未通过 | 各自原始平台、持久、服务预算、整套节点和模型回路通过；之后才讨论旧栈退役 |

V2 持久身份记录层已发布 [#7945](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7945)，head `cb2c442bef3be79e2b01187a33f93ae652dbb363`，6 文件、507 新增行，实际 Neuron 全包 151/151、0 skip。这个第一阶段只完成有界记录和完整 tuple/native config 身份，实际 bootstrap/recover、canonical export 的强制约束仍在下一阶段；不能把记录层的测试通过说成 E-COLD-ID 已关闭。

冷恢复反例使用真实 journal 与独立 file witness，head/generation/native config 和原始字节保持不变，旧模型调用数仍为一；只更改 config.encoder_digest 后 canonical checkpoint 的 encoder 标签改变。这个公开组件缺陷已实际复现，但 main 中尚未发现 crate 外构造/恢复的生产 owner，因此不声称线上用户已经可达。修复不能偷偷改变 V1 body hash 或从旧日志猜测原模型身份。

### 科学与经济

| 编号 | 需要回答的问题 | 最小有意义的验收 |
| --- | --- | --- |
| S-TRACE | 旁路轨迹是否带来学生自己的行为学习 | 真实获授权来源、所有尝试和成本；学生自行 rollout，独立未参与选优的 B 任务与冷加载 |
| S-UTILITY | 学到的更新是否值得采用 | 相对父模型和强对照的 future 收益，同时保留 retention 与 NoUpdate；真实下一任务使用同一候选 |
| S-CIRCUIT | Cell 之间的边是否有因果贡献 | 同预算 learned/fixed/random/feed-forward 对照及删边、置换、消息消融 |
| S-SCALE | 更多独立来源和并发 Cell 是否提高净能力 | 区分固定总预算与固定每来源预算；真实独立来源数曲线、延迟、成本、故障和效果同时报告 |
| S-EDIT | 编辑是否比 BP 更快且保持能力 | 相同模型/数据/质量条件，含搜索、失败、验证、冷加载的全成本对照；跨格式/新任务/新checkpoint |
| S-POUW | 能否安全发放有用工作奖励 | 来源与执行认证、独立效用、完整成本、未知 Sybil/串谋/复制假设分别验证；实际公开资格 |
| S-FOUNDATION | 能否形成一个新的 foundation model | 共同表示及可学习的生成目标、可训练跨模块接口、跨任务泛化和持续学习；不能仅是外部模型调用编排 |

当前 24 小时试验直接补 S-EDIT 中“公开编辑的独立同后端配对观察”这一缺口。即使结果显著，它仍不自动关闭 S-TRACE、S-CIRCUIT、S-SCALE 或 S-POUW；它也没有测新编辑 discovery 与 BP 的总训练成本。

## 11. 目标架构与最低集成路径

一个可检验的最小端到端版本，应让如下链路真正运行一次并保留拒绝分支：

```mermaid
flowchart TD
  A["获授权的可见 agent 轨迹"] --> B["固定来源、父模型与全部预算"]
  B --> C["隔离 Cell 候选更新"]
  C --> D["学生自己的 rollout"]
  D --> E["独立 future 与 retention 评估"]
  E --> F{"收益与边界通过"}
  F -->|通过| G["冷加载同一候选"]
  F -->|未通过| H["NoUpdate 与全部失败成本"]
  G --> I["独立授权后的下一真实任务"]
  I --> J["效用与成本审查"]
  H --> J
  J --> K["符合实际资格的结算"]
```

这张图是待验证的目标闭环，不是当前生产部署图。最小版本先固定一个明确的模型族和 feature ABI，不立即要求把所有异构大模型的参数合并。

“综合现有大模型的长处”可以分三个层次验证：任务级选择和专家调用；统一可见行为/工具契约下的多教师蒸馏；最后才是共同生成目标和可训练表示中的能力融合。不同模型的 tokenizer、层数、宽度、参数坐标和校准不同，不能通过逐元素平均或共享 receipt hash 直接融合。

去中心化可用于分布执行、数据保留、专家选择和贡献归属；它本身没有提供学习目标。即使每个 Cell 都便宜，也需要实验证明更大的系统比同预算强单模型或集中式集成更好。

## 12. 证据和运行纪律

- GitHub 提交按用户授权直接发布；独立修复保持小范围，stack 使用真实父节点和非强制 compare-and-swap 更新。
- 代码与原生反例先审，完整相关包测试之后执行 scoped fix/fmt；遵守仓库要求，不在最后 fix/fmt 后重复测试。
- unknown 的远端启动必须按同一个 job/idempotency 身份核对，不换 key 盲重放。
- 原始失败、缺依赖、工具链误选、下载失败、环境不满足和代码缺陷分别记账；不相互抹去。
- 原生产安全和授权约束、科学阈值、服务预算保持不变。
- 数值为 null 表示尚未知道；未测过的收益、能耗、独立用户、公共奖励与跨平台资格均不补零。
- 全树 inventory、源码逐字节相等、组件单测、实际原生调用、原托管 CI、科学效果和生产资格是不同层次的证据。
- 他人活动 checkout、运行任务和迁移分支只读核查；本轮使用独立工作树、状态目录和限定资源。
- 时间记录区分 UTC 与用户的 America/New_York 时区；任务启动不写成已经运行满20或24小时。

后续更新应追加新的真实终态、对应精确提交和变化原因。原始实验协议、冻结样本顺序、绝对预算及既有失败不因更新报告而改写。

## 13. 发布后增量记录

- 2026-12-02 UTC：WSP 冻结实现和证据已分四段发布为 [#7939](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7939)、[#7940](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7940)、[#7941](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7941)、[#7942](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7942)。冻结发布 snapshot `973f8259268185f015f7e10126aba9c57c2cfab5`，53 文件、1,278,993 字节，53/53 Git blob SHA-1 与大小逐一核对；中间 stage 不是完整独立可运行全套。运行中的冻结协议和实现未改变。
- Chain #1055 新 exact head `d58692f4...` 的原 funded workflow [run46801600868](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46801600868) 已真正 SUCCESS；7 controls 和原4个 live-input 案例通过，原 failed run 保留。该 scoped workflow 通过不等于所有 required checks 或全库 baseline 已通过。
- Chain 全26包首轮测试出现 Unix socket SUN_LEN 失败。相同源和同一编译 ELF 换用0700短私人 TMPDIR 后，checkpoint-store 35/35 原测试通过；完整原 baseline 在独立输出目录恢复，首轮失败不覆盖。

- 首三项修复已在两项 required checks（CI required、Architecture required）都成功后通过正常合并接口进入 main：#7932 → `f7375899d3ac018dd335667159a1f7eef020536a`，#7933 → `5bf36ca184132c1234b8aa3517530bef20723e75`，#7934 → `ca038cae022d5371b6ee0a44c333d221d03c002c`。合并时各 Rust CodeQL 仍在运行；没有自批、force 或修改保护规则。
- #7942 原托管 Codespell 把两个真实上游模块名 报为拼写错误。后续 head `296aee0641fbb778bd1426fcddc214f285090bf0` 只向现有 .codespellignore 加这两个词；完整53文件用 CI 同版 codespell 2.4.3 从精确两项误报的 exit65 变为 exit0。冻结 qualification 源码、manifest、模型、评分与预算全部字节保持不变，原 failed job 保留。
- 精确范围内的旧 Chain CI 清理见 [原作用域](chain_obsolete_ci_scope.json)、[原失败分类](chain_ci_failure_classification.json) 和 [取消与读回记录](chain_ci_retirement.jsonl)。仅处理本轮被新提交替代的两个旧 head；terminal success/failure 原样保留，正常 cancel 的网络超时与未完成读回也保留，不将请求已接受写成全部运行已终止。
- 固定顺序的首个正式 pair 已完整结束：`test/number_theory/516.json`、replicate0、两臂相同 seed3608198923。base/candidate 均为32,768 token cap，耗时619.049/607.667秒，均未得到有效最终box提取，`correct=false`、`grader_error=null`；原始 [base terminal](wsp_first_pair/base_terminal.json) 和 [candidate terminal](wsp_first_pair/candidate_terminal.json) 保留原字节。这是 n=1 的描述性观察，不能推出数学收益、无回归或总体等效；实验继续原顺序和原预算。
