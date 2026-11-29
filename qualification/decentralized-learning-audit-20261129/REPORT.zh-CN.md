# Hepta / Trillionnium 去中心化在线学习审计

研究截止：2026-11-29。本文区分当前主干、候选分支、实际执行结果与尚待验证的设计。

## 结论

“用户使用其他 agent 时，把获准使用的可见轨迹转成训练材料，训练独立的 Hepta Cells，再通过稀疏通信和持续学习形成能力网络”是可行的研究与工程方向。当前代码已有相当多真实组件：持久化 ledger、独立签名证据、数值更新、模型工件、回滚、运行时授权与若干原生消费路径。

但现有证据没有证明三个更强的结论：用户数增加会自动提高独立模型能力；增加 cell 会自然形成有效且稳定的神经组织；最新权重编辑可以在相同质量、完整成本下普遍替代 BP。当前最缺的是跨组件的真实生产调用、共同表征与可测的学习规则，以及经独立使用验证的收益。

本次发现并实施的是可复现的代码修复。测试、局部性能提升、论文结果和全系统目标分别记账，不能互相替代。

## 1. 审计范围和版本

| 仓库/范围 | 固定身份 | 审计结论的适用边界 |
| --- | --- | --- |
| Hepta main | `4e7e4be101d6ef01421cb78c07312d1bc42262d5` | 完整递归目录 12,333 项；目标链路源码、调用关系、相关测试与合同核查。并非声称逐行读完全部文件。 |
| Hepta 学习候选 | `4652aa8f8c51fe6cfb5ae9cc9b54db7646c2117e` 等明确标识的 PR | SDK capture、opaque teacher、持续学习实验中的多项代码尚未进入 main。 |
| Chain main | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 不等于最新 HIA / useful-cell 候选已部署。 |
| Chain useful-cell/PFT/payment 候选 | `86a222a1934da230228b06388020ac9535e87c7a` | 原生数值验证与开发结算合同已有实现；生产共识资格仍未成立。 |

本地 Rust 验证记录精确输入、实际工具链和缩小工作区的范围。全仓、多平台、Bazel、真实目标机器与托管 CI 均以各自结果为准，不从单 crate 通过推断全仓通过。

## 2. 本次已复现并修复的问题

### 2.1 Cell rollback

[Hepta #7393](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7393) 修复两点：首次成功但回执丢失后，同一回滚请求重试被误判为 CAS 冲突；标记为恢复旧版本的 bundle 可携带不匹配的新参数。

修复把原操作的幂等识别放在当前 head 冲突判断之前，并对回滚目标的 adapter/head、共享基座、状态 schema、优化器 lineage 和 manifest 做精确绑定。原反例 2/2 失败；修后两个回归通过，相关 crate 115 项通过，保留 1 项原有 process-worker 忽略项。后者由另一个 kill/reopen 测试调用，不能将其写成 116/116 普通测试。

### 2.2 开发 receipt 的评分来源和资格字段

[Chain #1035](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1035) 修复离线读回器：它曾接受替换的评分器文件身份，以及重新计算摘要后的错误资格/执行字段。现在使用确切 path→SHA 绑定、封闭字段集合及严格布尔语义。

开发测试 79/79、原生导出读取测试 26/26 通过。原三份开发付费 capture 保持可读。这是 receipt 完整性修复；没有证据表明原问题已能绕过实际链上奖励或共识授权，不能夸大。

### 2.3 回滚评估者的历史角色隔离

[Hepta #7397](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7397) 修复 selection 返回值丢失原 generator/observer 身份的问题。原代码只把 rollback evaluator 与 selector 比较，允许原生成者/观察者换 Evaluator 角色，或由同一 controller 的新身份授权回滚。

修复保留经验证的来源身份，检查 principal、credential、signing key、controller 和上下文。历史来源证据过期后，独立的新 evaluator 仍可回滚；历史身份也不会因过期消失。最初三个回归 1 通过、2 失败；最终 5 个新回归及原测试共 122 通过、0 跳过。测试 lint 前置清理单独位于 [#7396](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7396)，没有更改断言或 lint 政策。

### 2.4 数据集冻结与消费语义冲突

真实 `LedgerWriter` 按目标 objective 收集 authenticated decision/outcome/credit；下游 `against_ledger` verifier 却要求来源等于全部 active 事件。加入 retrieval assignment 或另一 objective 后，合法 owner receipt 被拒绝。另一方面，仅重新计算 receipt 自身摘要，错误的 cut、水位、结果计数及截短 frontier 可以被接受。

最小修复复用原 `freeze_dataset_from_ledger` 重建完整 expected receipt，精确比较 frontier、source set 和所有派生字段。没有将规则放宽成任意子集。六项新回归原来 1 通过、5 失败，修后全部通过；ledger 共 124 通过、1 原有目标主机专用忽略项；eval 兼容测试 122 通过。完整测试 Clippy 的 226 处旧诊断和一处 Windows 专用调用另拆三个机械提交处理，原失败日志保留。最终两 crate 联合测试 246 通过、1 原有忽略项，包含测试的严格 Clippy 零错误；没有改断言、ignore 或 lint 政策。

此校验证明的是与 owner 确定性投影一致，不额外证明 receipt 曾被真实 owner 签发。签名与当前授权仍由既有调用链验证。

## 3. 主干真实闭环到哪里

| 环节 | 代码现状 | 原目标仍缺的动作 |
| --- | --- | --- |
| 观察用户 turn | qualification lifecycle contributor、H7 trajectory store 存在 | 普通用户入口到获准训练材料的生产 caller |
| 数据用途授权 | `SharedExperiencePurposeV1::Replay` 绑定确切 revision、consumer、有效期与撤回 | 外部 teacher capture 到此授权入口的真实产品接线 |
| 经验 ledger | signed decision、outcome、credit，以及真实 retrieval assignment 写入路径 | 将可见 teacher 文本按正确监督语义准入；不能伪造候选完整性或 propensity |
| Cell 训练 | owner terminal trainer 会真实拟合 | 现范围是 constant-state、固定动作的 terminal-value tabular baseline，不是通用文本 SFT |
| Replay→训练→工件 | `AgentdSharedReplayHostV1::train/load/predict` 已实现 | 当前仓库 caller 位于集成测试，尚无实际用户调度 caller |
| 评估→selection | 独立签名评估、longitudinal evaluation、selection API 存在 | 把上述 exact candidate 自动送入这些 API 的 owner |
| 加载与 adoption | `load_evaluated`、`register_selected_shadow` 等消费接口存在 | 真实用户使用链中的调用与实际加载身份回执 |
| Cell split | orchestration、journal 与 ports trait 存在 | 实际 CAS、迁移、child supervisor、CNS cutover、FinalUse owner adapter |

来源：[Shared Replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-agentd/src/shared_terminal_cell.rs)、[terminal trainer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-bellman-operator/src/owner_terminal.rs)、[Replay 权限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-memory/src/shared_experience.rs)、[CellSplit 未完成接线清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md)。

较旧候选的 `sdk_capture.py` 会记录可见 typed items；`paired_opaque_teacher` 可编码 final-answer supervision candidate。它们没有 teacher 隐藏权重、真实候选分布或未知动作执行证明。对应 native consumer 仍不接收该 opaque schema，另一路 terminal binding 也明确不把文本或 success flag 变成 action/value labels。因此，组件存在和实际接通需要分别验收。

## 4. 从用户使用到持续学习：可行实现

第一条生产闭环应只做一个明确监督目标：把授权的可见 prompt、response、tool input/output 与用户修正编码为带 mask 的学习样本，调用真实 trainer，产出可加载的 candidate，完成独立比较，随后由 runtime owner 在真实请求中使用。

数据记录必须区分 teacher 观察、student 自己执行的动作、环境结果和人类修正。未知的 logprob、hidden reasoning、candidate coverage 保持未知。监督学习可以使用未知权重 teacher 的可见答案；因果/off-policy 估计不能凭空获得行为概率。

还需要训练 student 自己会访问的状态。只模仿强 teacher 的成功轨迹，部署后 student 一次偏离就可能进入未见状态。可以按允许的接口请求 teacher 修正 student rollout；这和 DAgger 所针对的分布偏移问题有关，并不要求读取 teacher 私有内部状态。[DAgger 原论文](https://proceedings.mlr.press/v15/ross11a.html)。

外部 agent 不一定需要改写自身执行框架。Agent Lightning v1 的官方设计展示了 proxy 与现有 agent harness 解耦的路线；但 tokenizer、mask、credit assignment、trainer 及验证仍要实现，接上代理不等于完成学习。[官方论文页](https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/)。

## 5. Neural Circuit 怎样才能有效

### 5.1 先定义能学习的对象

每个 cell 应有版本化输入/输出表征、局部状态、可训练参数、适用域、成本和不确定性。不同 cell 的 hidden vector 坐标并不天然一致；共享 encoder 家族可共享表征，不同家族需要真实训练并验证的投影/adapter。

高频 token、状态更新尽量留在同设备或低延迟计算岛内。跨 WAN 交换低频任务结果、受约束摘要、同坐标统计量或参数差分。全网每 token 等待最慢节点会直接把网络延迟放进关键路径。

路由初期可采用稀疏 top-k，允许空路由、预算拒绝与退避。增加一条边的目标应是独立任务收益减去调用、通信、延时和状态维护成本。拓扑生长/剪枝、cell split/merge 都是待检验的学习动作，不以多画几条边作为“组织已经涌现”的证据。

### 5.2 必须做因果通信对照

同一任务、训练量和调用预算下比较：最强单 agent、固定图、随机稀疏图、学习图、扁平 ensemble。冻结参数后删除、打乱或跨任务替换消息。只有正确消息使性能稳定优于这些对照，才支持神经通信确有贡献。

ACTS 提供学习有向通信拓扑的原始研究路线，但其论文实验是小规模 agent 组合，不能直接当成大量独立用户形成神经组织的证据。[作者项目](https://acts-mas.github.io/ACTS/)。Decoupled DiLoCo 支持不稳定低带宽 learner islands 的可行性，但论文存在 central synchronizer，并不自动解决无许可网络的 Byzantine 参与和共识问题。[论文](https://arxiv.org/abs/2604.21428v1)。

### 5.3 共同模型和 agent 网络分别验收

多模型路由可组合能力，但不能仅凭调用外部强模型就证明产生了新的 foundation model。后者至少应在断开 teacher、固定自身参数/计算预算后，在未参与选择的跨域任务上证明能力；还需测长序列、工具使用、旧能力保留与不同 teacher 的冲突处理。

最合理的逐级路线是：真实可训练本地 cell → 稀疏专家网络 → 共同表征与持续蒸馏 → 可独立运行的通用 student。用户数增加带来的是数据和算力机会，同时也带来异质性、重复、噪声和协调成本，结果必须用 scaling 曲线测量。

## 6. HIA 的作用

HIA 适合承载有类型的算子接口、确定性数值语义、有界资源、消息/state ABI、工件版本与可重放的编辑程序。这些对于异构执行、复核与证明系统有实际价值。

HIA 本身不会产生正确的学习目标、表征对齐、独立效用证据，也不会把跨 WAN 的延迟变成本地内存访问。若用于训练，应比较实际 kernel 编译、矩阵运算、数据搬运、验证与冷加载的完整成本。语法或神经算子形状接近大脑不构成学习效率的证据。

当前 neuron 的 Q24 稀疏 tick、leak/clip、局部 top-k、eligibility 与稳态控制是真实数值机制；源码明确 eligibility 不是完整 dense weight gradient，prediction residual 也不是已训练世界模型。Population V2 与 V1 durable journal 还需要显式版本迁移。[执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e7e4be101d6ef01421cb78c07312d1bc42262d5/codex-rs/hepta-neuron/EXECUTION.md)。

## 7. 最新权重编辑能否替代 BP

应分四个层次回答。

1. 已知结构的参数修复/程序编译：有明确目标函数与可写子空间时，直接构造或编辑参数可能很快。
2. 固定表征的关联记忆/二次读出：可用闭式解、RLS、增量 Cholesky 等，无需对 encoder 做 BP。
3. 局部 representation learning：predictive coding、局部能量优化等确有研究基础，但通常仍计算局部梯度或反复 settling。
4. 大规模开放域表征与通用生成：现有证据未证明普遍具有同质量、完整成本优势的全 BP 替代。

BP 是求导方式；Adam/SGD 是优化步骤。手写解析梯度、JVP、Gauss–Newton 不等于“没有梯度”。没有 BPTT 也不等于每次学习更快。

### 7.1 对 Hepta 最直接的无 BP 路线

固定共享特征 `k`，目标 `y`，预测 `Wk`。在共同坐标、共同样本权重和同一正则化定义下，维护：

`G = Σ w·k kᵀ`，`B = Σ w·y kᵀ`，解 `W(G + λI) = B`。

不同 cell 可以精确合并 G/B；正则化只加一次，重复样本必须去重或按预登记权重处理。共同坐标包括 encoder、tokenizer、pooling、normalization、projection 及 target 字典，不能只比较一个模型名。不能一般性地平均已训练的 W 或逆协方差得到同样结果。若特征依赖各 cell 不同的内部状态或 encoder 已变，旧统计量通常不能继续当成同一问题的统计量；若遗忘依赖全局时序，各 cell 还必须使用一致的时间权重。

当前 `FastMemoryV1` 是 f64 的有界 normalized delta 更新，记 W 而不记完整 G/协方差；Q24 eligibility 也是不同对象。这条路线需要真实扩展状态与序列化，并测试条件数、近重复键、撤回/删除、跨 cell 合并次序和数值稳定性。现有权重 clamp ±8；将无约束解裁剪后就不再是该 ridge 目标的精确解，应记录 profile 不合格或明确改成有约束目标。对高维 G 的二次存储/通信成本必须计入，不能默认免费。

### 7.2 截至研究日的新证据

| 工作 | 支持什么 | 不能推出什么 |
| --- | --- | --- |
| [MIT Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) | agent 可在部分神经网络/LLM 子空间直接编写或修复参数 | 通用最优更新器或免费训练。其公开 MATH 日志含 158 agent turns、80 Python runs，总时长 20.3 小时（含服务中断）。[原日志](https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/main/exp8_math/README.md) |
| [SELFWRITE](https://arxiv.org/html/2611.29513v1) | 27B 模型的五代无 BP 自编辑在特定 held test 有有限提升 | 同质量完整成本优于 BP；反复反馈同一选择集也不能自动视为独立新测试 |
| [Gated DeltaNet-2](https://github.com/NVlabs/GatedDeltaNet-2) | 可学习的 erase/write/decay 机制改善固定状态记忆 | 其 1.3B/100B-token 训练仍使用 backward 与 AdamW，局部记忆写入不等于整个网络无 BP |
| [DeltaNet-PC](https://arxiv.org/html/2610.15185v1) | RLS 记忆和局部 predictive coding 可不做 BPTT；在所测记忆任务达到目标所需样本较少 | 单次更新更快。MQAR 报告每 stream 训练约 18ms 对 0.42ms；达到目标总时间约 18s 对 88s，且表示设置不同。不能外推 agent/LLM 全域收益 |
| [MesaNet，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/2c3d5a4eff20d24390a445762d61bfbb-Abstract-Conference.html) | context 内回归的近实时最优求解可做到十亿参数规模并提高任务表现 | 没有成本代价；论文明确需要更多 inference FLOPs |

### 7.3 仓库自己的同质量结果

| 现有研究 | 观察 | 含义 |
| --- | --- | --- |
| [#7149](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7149) 冻结语音父模型读出 | direct solve 与 L-BFGS 同为测试 42/48、保留 31/32；仅求解 37.10 倍，完整路径 50.47→48.93 秒 | 完整节省约 3.05%，不能宣称整体 37 倍 |
| 同研究的随机 HCSN+ridge | 部分设置优于其 BP 对照，但 MFCC+ridge 达 89.73% / 1.44 秒且更强 | 必须保留简单强基线，不能只与较弱 HCSN 对比 |
| [#7326](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7326) transport-GGN | GGN 17/18 质量门、13.879872 秒；BP32 18/18、10.235189 秒 | 未证明同质量加速；GGN 还使用解析梯度 |

这些是重新核对的既有实验，不是本次重新训练。计算完整收益需要纳入 capture、teacher/搜索、特征提取、更新、验证、失败尝试、分发、冷加载与实际采用成本。

## 8. Proof of Useful Work 的实质验收

必须分别证明：确实执行了绑定的训练/推理；独立评估显示对目标任务有用；真实需求使用了该 exact candidate，且没有重复结算。

权重摘要、训练日志或计算证明只覆盖其中部分。重新执行完整计算并不是 succinct proof；可验证的数学运算也不会自动证明任务有经济或用户效用。应用层训练订单结算可以在明确评估者信任假设下推进，不能据此直接声称替代 Nakamoto work security。

当前 Chain 候选的[主线状态文件](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/86a222a1934da230228b06388020ac9535e87c7a/config/consensus-mainline.json)仍明确记录 runtime/work qualification/public testnet/release 未就绪；[useful-cell relation](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/86a222a1934da230228b06388020ac9535e87c7a/formal/pon-nakamoto-v1/useful_cell_relation_v2.py)也将实际请求消费、checkpoint commit、FinalUse、实际模型使用与公开奖励资格标记为未成立。

奖励系统还应绑定独立需求身份、原始材料 lineage、模型父版本、评估家族、全部尝试成本、当前用途授权、实际加载身份和一次性支付。新建 candidate hash 不能重置同一评估家族的多重试验预算；错误、拒绝、缺失和 UNKNOWN 也不能从成本和选择记录中消失。

本次官方 ARM64 压力结果仍未满足原目标：无压力确认延时约 1.89365 秒；16 workers 下 4 秒窗口内确认 0 笔，尽管 7 次诚实提交均成功。客户端逐页重放在原截止时间失败。另一个 retained-pressure job 失败于历史 artifact 不可取回，尚未进入压力执行。这两类失败分别保留。

本次还实际比较了在同一 SQLite owner fence 内避免重复解析候选参数的优化。保留原 37 项及新增 2 组语义测试，共 39 项通过。预先固定的 21 组前后对照、每组 64 次读出、同历史输入得到：读出循环中位数 186.302→183.412ms（下降约 1.55%）；完整冷进程 CPU 中位数 292.050→297.059ms、墙钟 292.582→297.392ms，未改善。因此保留为负面/有限收益实验，不作为生产性能修复发布，也不将其称作训练加速或压力门关闭。

## 9. 关闭原目标需要的证据

| Blocker | 关闭条件 |
| --- | --- |
| B1：真实外部 teacher→训练 caller | 同一授权用户 turn 产生可追溯监督样本，真实 trainer 更新 artifact；未知 teacher 量保持未知 |
| B2：训练→独立评估→真实使用 | exact candidate 经独立评估、selection、runtime adoption 后在后续真实请求中被加载并产生可核结果 |
| B3：有效 Neural Circuit | 相同计算/通信预算下，学习图优于强单体/固定图/随机图；消息因果干预使优势消失或显著下降 |
| B4：用户/Cell 数量扩展收益 | 真实非 IID 用户分布下，记录质量、保留、延迟、带宽、失败与成本随规模的曲线，而非只增加并发数 |
| B5：BP 替代的时间优势 | 新盲测、同父模型/目标/数据/质量与完整成本，对强 BP/PEFT/简单解析基线成立 |
| B6：Useful Work 结算 | 执行、独立效用、实际采用与一次支付在同一订单中闭合；明确 verifier 与共识的信任边界 |
| B7：独立 foundation model | teacher 断开、预算固定后，在跨域未见任务、长期保留与真实工具环境中成立 |
| B8：发布资格 | 所有实际必需的原 CI/目标主机/压力门通过，真实旧失败和缺失证据保留 |

上述条件包含工程工作和尚未证实的科学命题。修复一个合同漏洞、通过一个 crate 或完成一轮负结果实验，可以关闭对应小项，不能把 B1–B8 全部标为完成。当前最有价值的推进顺序是先连通一条窄而真实的训练与使用链，再扩展共同表征、通信和独立效用规模。
