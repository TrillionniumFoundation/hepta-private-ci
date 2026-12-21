# hepta-private-ci 全仓结构与 NDU 输出组合进度核对

日期：2026-12-20，America/New_York。本文件记录本轮最初的只读审计快照；下文的“当前”均相对于已注明的固定 SHA。之后 root 已推送联合控制实验及其他增量，本文件不代表研究分支的最新状态。最初审计阶段未修改仓库、未推送、未启动模型或编译任务。

恢复说明：执行环境随后离线，本文件从先前成功的完整写入工具输入重建（tool-input reconstruction）。没有离线前原文件的独立哈希，因此不宣称已验证与失联文件逐字节相同。配套 manifest 由保留的原始树结果重建，另已修正枚举 ref 与根 tree SHA 的区别。

## 1. 核心判断

用户提出的方向已是本仓库一条有实际代码和实验的研究线，不能作为从零出现的新想法。当前存在可复用的有限状态控制、一般递归推导、原仿射 NDU 参数训练、真实 Qwen 引导生成和 HIA 定点控制核。仍缺少达到任务质量的联合多模态生成器、实际 encoder 状态、全局递归价值与动态分配的联合训练，以及普通产品入口的完整装配。

最重要的工程差距不是再增加一份 Merton 类比说明，而是把真实输入、候选内容、生成转移、同次评价、实际费用和最终完成接入同一执行路径。既有数学研究也已经明确时间份额与幅度权重的不同；不得把该区别重新宣传为本轮首次发现。

## 2. 本轮独立核对范围

固定 main / 枚举 ref：`dd25ea192c1be82044066706d38d894f74865ee6`。该 Git commit 的实际根 tree SHA 为 `7dbed7e359f00a64af682449c248624fe734c2d7`，已从 Git commit 对象核对；重新读取的 56 个直接根条目与原枚举完全一致。通过 GitHub API 实际读取根树及全部 23 个一级目录的递归树，每份结果均 `truncated=false`。

| 项目 | 本轮值 |
| --- | ---: |
| Git blob 路径 | 12,636 |
| Git tree 路径 | 1,671 |
| 当前树 blob 逻辑字节 | 176,528,579 |
| Rust 源码路径 | 6,918 |
| .hepta / .hia 路径 | 0 / 0 |
| Cargo workspace 显式成员 | 190 |
| 名称含 hepta 的显式成员 | 52 |
| main 的 research blob | 8 |
| main 的 hepta-ndu blob | 60 |

Cargo 成员数来自本轮读取固定 main 的 `codex-rs/Cargo.toml`，blob `7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8`。40 个 canonical 产品域均有技术文档路径；这表示目录和文档存在，不能据此推出运行完成。

审计快照中的 NDU 研究分支：`research/ndu-completion-control-20261219-ec2b`；当时实际远端 head 为 `977189be6495ef5b37a38c36f95468c7484183e6`。PR #8660 open、非 draft、未合并；API 当时返回 2,022 changed files、215 commits。PR base 记录为 a7c6c378；这不是当前 main 的别名。

审计快照中的 HIA product 候选 PR #8733：head `ec0748d4165d2accc613dcdc8bb95deb31195d60`；open/draft、未合并；API 返回 2,223 changed files、282 commits。

研究分支 codex-rs 与 research 子树也分别完整读取，均未截断。进一步对 15 个关键 Rust 文件及当前研究总报告做了本地内容的 Git blob 校验，全部与当前 977189be 远端对象一致。清单及 23 子树统计保存在同目录 `repo_audit_manifest.json`。

本轮是完整主线结构枚举、关键源码及已有研究证据审阅。没有逐行验证 12,636 个文件，没有穷尽约 5,800 历史分支语义，也没有运行 Rust/HIA 全套测试。

## 3. 主线、研究线和 HIA 线必须分别描述

| 层级 | 当前可确认内容 | 实际边界 |
| --- | --- | --- |
| main | 固定预算的模态组合 owner；标量递归效用；通用候选评价；Cell、推理控制、状态持久化基础 | 尚无 .hepta/.hia 文件；不是完整 learned joint-generation 系统 |
| NDU 研究 977189be | 有限联合生成 Bellman、完成与逐路径 modeled budget；真实 AppServer driver；native V2 完成原候选；NDU 训练研究 | 真实七 owner provider、学习型 encoder、实际成本结算与普通入口仍未装配 |
| HIA product ec0748d4 | 独立产品迁移候选，含 NDU/Context 源码 | PR 仍 draft；不能以此重写 main 已完成 |
| HIA NDU 研究核 | 已有 376 唯一输入 ABI 对照及 17 状态接口 | HIA 只执行预算过滤与定点比较，上游 Bellman 值仍由其他实现给出 |

主线 `hepta-ndu/src/modality_portfolio.rs` 顶部明确声明：比较外部 supplied utilities、收费并要求实际 neural acknowledgment；不解 Bellman、不执行 kernel。配置固定为 351,232 MAC budget、3,584 initialization、最多 2 次 refinement，各模态 decoder/refine 成本也为固定 profile。不能把该模块解释为已学习四模态最优投资组合。

主线 `hepta-ndu/src/recursive.rs` 是有限时域、标量、零噪声递归：
`U[k]=project(instant[k]+discount[k]*U[k+1])`。其数值和身份合同有用途，但它不是已学习的随机 FBSDE。

固定主线来源：

- [modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/modality_portfolio.rs)
- [recursive.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/codex-rs/hepta-ndu/src/recursive.rs)
- [shared stem 设计记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dd25ea192c1be82044066706d38d894f74865ee6/docs/design/shared-stem-multimodal-ndu-fastpath.md)

## 4. 实际调用链

以下关键源码均已与当前 977189be 远端 blob 对齐。

| 边界 | 源码事实 | 需要完成的衔接 |
| --- | --- | --- |
| Agentd composition provider | `config.rs` 默认 runner/provider 均 None；`intelligence_ingress.rs` 定义 trait | 本地全 codex-rs 搜索发现的具体 provider impl 在测试文件。需要实际产品 owner 派生并安装 provider |
| 七 owner utility | `intelligence_product.rs:383` 调真实 evaluate_candidates_with_policy，并保存同次 receipt；全部 effectful candidate 不可行则拒绝准备 | 不能由外部伪造贡献替代真实模型/状态估计；完整成功 abstain 与排序 policy 仍需明确定义 |
| 七 owner neural | 同文件 `collect_neural_signal` 消费调用者供给的 SparseConfig/SparseTick，调用 sparse_tick | 这里没有实际 encoder、CellPopulation 或模型 forward；需要与实际 inference state 接通 |
| NeuronRuntime | `neuron_runtime.rs` 的 AgentdNeuronOwner 持有 runtime 和 inference.control，tick 真实可调用 | 文件明确构造 owner 不自动激活 daemon startup |
| Shared encoder | `shared_encoder.rs` 支持一次 driver 编码供多 Cell 共享；CellDefinition 绑定 model/encoder/head/weights | CLI 非测试示例 driver 为 IdentityEncoder，原样返回输入 Q24 features；不是原始四模态学习编码器 |
| Cell execution | cell_inference 具有 admission 在先、真实排队、inference receipt、commit/recovery 合同 | 与异步 SequenceReader host 和普通产品 runtime 的适配仍需保持原事件次序 |
| 独立生成 worker | native generation profile + AppServerModelDriver 实际执行模型 | 初态来自 JSON profile；状态主要为最多八个字段的完成 mask，不是内容敏感 latent |
| native generation V2 | `native_generation_exact_candidate.rs` 接线精确候选完成 | 需要普通入口每一步 intelligence/context 与 owner binding |
| CLI 组合 | `native_cli.rs:129–138` 明确拒绝 output-generation 与 intelligence/context 组合 | 不能通过删除限制宣称完成；先建立逐步绑定与真实资源结算 |

关键源码链接：

- [Agentd inputs/provider](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/codex-rs/hepta-agentd/src/intelligence_ingress.rs)
- [utility 和 neural 执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/codex-rs/hepta-agentd/src/intelligence_product.rs)
- [Shared encoder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/codex-rs/hepta-neuron/src/shared_encoder.rs)
- [有限生成完成求解器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/codex-rs/hepta-ndu/src/generation_completion.rs)
- [native CLI 组合边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/codex-rs/hepta-infer-worker-host/src/native_cli.rs)

研究求解器本身的范围明确：最多 256 states、budget 4096、horizon 32、每 state 最多 8 refinements、每 action 最多 16 outcomes，另受 500,000 value cells 和 8,000,000 edge work 限制。utility 仅 expected-value 或固定风险 entropic。它对给定模型做有界反向归纳，不估计真实转移和终端媒体质量，不解决任意高维 HJB。

## 5. 已有理论，后续不能重复计作新闭合

当前总报告的 Git blob 是 `59951ecda1ff0dece6ca721e5aa28001cb68b79e`，本地与远端完全相同。

- 原仿射 driver 为 `g=r-delta*y`，不含 Z；entropic profile 是另外的目标。固定偏好、delta=0 的生成训练不能代表完整偏好形成或一般递归 NDU。
- 时间份额与幅度控制区别已经明确：时间份额可能使 drift/covariance 对份额线性，simplex 上产生集中/切换；二次风险内部解需要其他动力学或凹收益依据。
- encoder 充分性已经给出折扣推前核条件、L1 误差和 2e 策略损失界，包含联合随机耗时反例。
- 精确内层最优与外层训练已经有有限最大值包络、并列方向导数、近似内层下降反例。
- 移动质量约束已经有策略混合 LP 的对偶导数及非光滑反例。
- 硬预算责任已经区分已消耗 C、未决 L、完成预留 m，保持逐资源 `C+sum(L)+m<=B`。
- 联合训练路径梯度已覆盖 actor、generator、encoder、随机时间、成本和 STOP，禁止对同一依赖重复加入 score/pathwise 项。
- 已有 Poisson 稀有失败使均值—方差排序出错的解析例、一般递归误差传播和 Merton 局部 QP 验证。

这些数学成果均不能替代真实自然媒体核、任务成功率和独立数据收益。

## 6. 现有实验应如何解释

以下为当前远端冻结研究报告与对应已发布结果的审阅，不是本轮新运行。

| 已有实验 | 报告的实际结果 | 能说明什么 |
| --- | --- | --- |
| S32 四模态小模型 | 827,123 F32 参数；真实四塔 cached encoder；产生文本/RGB/PCM/video；代表性文本常量、图像视频近灰度 | 证明执行过四模态参数训练与解码；未达到任务质量 |
| 旧 online NDU | 32/32 contexts 与 always-initial 输出及质量完全相同；always-refine 调用翻倍但质量仍同；整句 0/32 | 当前旧生成器下动态精修收益未建立 |
| 有限条件生成器 | entropic vs NLL 的开发测试 CE 0.4031141153 vs 0.3926659619；新 6 人 48 contexts 主 CE 差 +0.0016776562 | 有限模型上部分目标改善；参与者 3 增 3 减，抽样指标未全面改善 |
| affine 真实训练 | 同一 848,350-logit 模型，100 步；sealed_test 期望缺字正确率比 NLL +1.21936 个百分点 | 原仿射目标真实参数更新，固定偏好/delta=0；没有动态资源、STOP 或 encoder 训练 |
| 冻结 Qwen v3 | NDU guide 20.3215% vs NLL guide 18.3498%；32例 2胜29平1负；整句仍0/32 | 有限 guide 可改变真实模型行为；不是 Qwen 权重训练，也不是盲测泛化 |
| HIA 定点核 | 376 唯一输入 ABI 比较匹配；另 17 状态 Bellman 接口 | 特定控制核功能链；没有媒体质量、完整FBSDE或加速结论 |

source：[当前完整研究报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/977189be6495ef5b37a38c36f95468c7484183e6/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_20261220_ZH.md)。

报告同时保留了未闭合的原生验证：331 五包 1,168 PASS/1 FAIL/2 TIMEOUT；054cc 两包 325 PASS/2 FAIL/2 TIMEOUT，另 signed 单例失败；后继59395三个fixture精确回归通过，四个不同超时仍未取得修后通过。不能把旧通过总数当作当前组合源码树已全绿。

## 7. 建议的实质推进顺序

1. 固定一个可产生合格联合输出的监督基线。先实际贯通两个通道的同步和联合评价，再扩至四模态；同时保留最终四模态目标。
2. 明确能执行的事件菜单和 transition kernel。区分时间分配、并行运行、选一条路由、成品融合，配对采样测真实条件转移和成本。
3. 用同一真实候选做 STOP/refine/verify 比较；完成当前候选不新增一次随机生成。完成质量硬约束必须独立于省算力收益。
4. 将 learned critic 与动态 actor 接入已有有限接口，先比较 frozen generator 条件下的质量—成本曲线，再联合更新 generator/encoder。
5. 用全部任务的递归目标和完整执行轨迹训练，明确原仿射路线与 entropic 对照的目标差别；固定外部任务指标，防止偏好状态变化代替任务质量。
6. 为 ordinary Agentd 真实 provider、每步模型版本、内容状态、计费结算与恢复装配同一流程，并通过当前源码的 scoped native gates。
7. 在控制与数据语义固定后迁移 HIA。它适合确定预算、可行性、状态更新、小型线性代数和 action selection；GPU/NPU、tensor、autograd、distributed training 的实际能力分别验收。

没有新增真实数据和部署链时，继续写更多有限 Fraction 算例的边际价值已经低于真实联合模型和调用链闭合。新增数学工作应针对尚未覆盖的明确机制，并用真实或可辨别的执行语义验证，而不是更换变量名称重复既有结论。
