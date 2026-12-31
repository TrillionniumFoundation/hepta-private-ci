# 两项外部提交的 Cell 接口与权重编辑协议独立审阅

## 1. 结论与范围

本审阅固定 hepta-private-ci 的 04970521849070cb34fde123a2a5e876ca242bd2 与 8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d。它们属于另一工作流；GitHub 返回的 author / committer 均为 ProfHepta。本线程不把其运行、生产读取或新协议归为自己的成果。两项提交补充了 checkpoint 版本关系、现有 Cell / 候选发布接口和下一项 Laya 端口实验设计，**没有新增真实 Laya 权重候选、完整 LLM forward 或独立任务收益结果**。提交自己的 DELIVERY_RECORD 将权重实验明确标为 design_draft_not_frozen_or_executed。[E1][E2][D]

本次完整阅读关键审计报告、权重协议及 5 份实际 Rust 实现；其中前 4 份是外部报告所引用的固定 main 源，另补读其流式摘要依赖。获取的 16 份提交文件和 5 份实现均核对 Git blob 字节身份。Stage 6 的 5 项、Stage 7 的 9 项文件承诺与取得内容一致。图表脚本仅保全和身份核对，没有执行或重做四项旧 HCSN 审计；来源清单也不等于重新审阅其链接的全部历史材料。

本次没有 import 被审源码，没有测试、图或模型调用，没有 NPZ / 权重 payload 读取，没有生产、云或 Git 写操作。哈希、JSON 解析、源码复制和打包是实际元数据工作，成本另列，不称零计算。

主要判断：

- 外部受保护线性写入的可行性条件、最小范数公式及 factor 总量转换正确；它们依赖已知父模型、真实隐藏特征、连续目标、可写布局和数值门，不能从一个自然语言 input / output 推出历史全权重。
- 现有候选发布入口检查绑定、声明的覆盖和证据字节身份，**不自行验证求解、原始残差或真实 forward 的数学内容**。独立 host 验收仍是必要接口。
- 外部 S/g 是共同 primal 坐标的数据分片正规方程；我们的共同 Gramian 是参数块分片、共同 residual-space dual 的汇总。二者可复用共同上下文和误差原则，但统计对象、维度、解码及验证记录不能直接替换。
- 拟定 Pythia 实验与 Laya scorer 单行端口不是相同科学实验。Pythia 可承担一个有限实际生成编辑验证，仍不能代替 Laya 部署、独立收益、物理多节点或候选采用后的后继消费。

## 2. 固定来源与证据层次

### 2.1 两项提交

| 固定提交 | GitHub 记录时间 | 本次文件数 | 作用 |
|---|---|---:|---|
| 04970521849070cb34fde123a2a5e876ca242bd2 | 2026-12-31 09:45:29 UTC / 04:45:29 EST | 6 | runtime 与 checkpoint 的报告、公共投影和来源清单 |
| 8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d | 2026-12-31 09:46:59 UTC / 04:46:59 EST | 10 | Cell 接口、相关理论补充、权重协议、研究索引与交付记录 |

固定 compare 返回 ahead 1、behind 0、total 1，merge base 为 049705；交付记录亦给出该父关系。本轮没有追逐移动 HEAD。两提交的文件位于 research/pft_inverse_boundary_20261231_debb7f791085/。[E1][E2]

### 2.2 独立全文读取的实现

以下 5 文件均来自 hepta-private-ci@d321a7b47afde4d6a5f220e1c0631d5949fdc642。取得内容分别重新计算 Git blob 与 SHA-256；本轮未编译、执行或重跑其测试。

| 文件 | 字节 | Git blob | SHA-256 |
|---|---:|---|---|
| cell_mixed.rs | 7046 | a82bb75106c6b684bfc8e6d595aa79dbb1097e17 | dbc4d54314a6292c5e14b6551d9164c731b81b03b3b839f34312cf3ddf32d70b |
| cell.rs | 12090 | 6d73fd5a3aca796a641265f447b0e9567698573d | 2d4054f16df6598363d87875690a04eca786229dde780ccfeee24da9097a8493 |
| pft_boundary_candidate.rs | 11522 | a8c6982c199c69b6594e17ac9e304d6845e00c41 | fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945 |
| pft_parameter_shards.rs | 11544 | 0d85e9f710ca1d6f7f1244eb573aebee4f4b9c1c | 49f0d5cf9919d5830a18774f840697eb1399f7200d4b655663f3fa9bd9ecf2d0 |
| digest.rs | 4681 | c85e530f710878c4e0bcaaf58b3e0908a19e5b06 | 76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1 |

前两份在 codex-rs/hepta-neuron/src/，中两份在 codex-rs/hepta-learning-artifacts/src/，最后一份在 codex-rs/hepta-types/src/。所有完整 URL、其余 16 文件身份以及本地对照材料见 REVIEW_IDENTITIES_V1.json。[C1][C2][C3][C4][C5]

外部 CHECKPOINT_PUBLIC_PROJECTION 与 RUNTIME_PUBLIC_EVIDENCE 是另一工作流的已保存公开事实投影。本次能独立核对其 Git 来源、内容与报告的一致性；**没有重新打开生产主机、原模型 payload 或那 62 份私有 checkpoint 回执**。摘要承诺不是本线程亲历生产观察的替代。历史可用账号、内存和工具目录只属于外部记录的采样时刻，不作当前 readiness 判断。[K][R]

## 3. checkpoint 审计新增了什么

外部审计的重要进展是把“母模型”“配置父 adapter”“最新已完成 adapter”“当前实际采用”“后继消费”分开：

| 对象 / 记录 | 外部公开记录 | 本轮可接受的含义 |
|---|---|---|
| 母 manifest | 24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7 | 已绑定的 manifest 身份 |
| 母 safetensors | 643835514 B；header 17504 B，另有 8 B 长度前缀；170 个 tensor，321908998 个 header 状态标量 | header 结构观察；不是本轮全文件新哈希或已加载参数计数 |
| 母全文件 SHA | 本轮未重算，公共值为 null | 后续实际准入仍须按正式完整快照规则核验 |
| 配置父候选 | 76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6 | 4 个 F32 factor，2313 标量；adapter 完整 SHA 52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73 |
| 最新完成候选 | 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a | 6 个 F32 factor，2379 标量；adapter 完整 SHA 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |
| job 样本 | 116 个 regular JSON；114 completed、2 failed，采样时 0 running / admitted；116 个同父 | 每个 episode 从同一配置父重启，不是 114 次累计采用 |
| 跨 job 优化器 | 报告为重新创建 AdamW | 不能把单个 job 内连续 epoch 推广为跨 job 连续训练 |
| 最新候选评价 | future_observations=0，NO_FORWARD_TRIAL | 没有独立未来收益，亦不是已经执行的负性能实验 |
| 采用与恢复 | 没有自动将最新工件换成配置父的证据 | 采用、后继实际消费和冷恢复仍需自己的记录 |

其中“3968 个有效坐标变化”和“2251 个 factor 参数变化”是不同计数，不能互相替换。母 F16 保存、loader 的 F32 运行与 adapter F32 字节也须分别绑定。[K]

外部报告给出的 resident model.py SHA 为 64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d。该生产源码原文不在这两提交的新公共文件中；本次没有据这个摘要声称已独立阅读 RowLoRALinear 的完整生产实现。权重协议引用的有效映射与后续准入义务可以保留，下一次实际仍须取得并绑定运行同版实现。[K][W]

## 4. 当前 Cell 的准确接口边界

### 4.1 Kernel 与决策

cell_mixed.rs 的枚举只有 Sparse、Temporal、TemporalV2。类型化 checkpoint 与每个分区绑定的原 kernel 对应，错误 variant 会被拒绝；into_mixed 保留原定义、候选、校准和资源限制。**此 mixed enum 没有 HCSNStem variant**。这不否定其他历史 HCSN 程序，而是限定当前这个接口尚未接入该机制。[C1]

cell.rs 提供以下实际链路：

| 接口 | 已读代码执行的工作 | 尚不能据此声称 |
|---|---|---|
| enter_cell_step | 按语义请求查已提交 receipt，命中直接返回 Replayed | 外部任务全部可无成本重放 |
| prepare_cell_step / prepare_from_snapshot | writable、scope、definition、frontier、deadline、候选 mask、输入上限；执行 encoder 并核维度、Q24 范围与字节账；绑定模型请求身份 | 已求解 NDU、已训练参数或已完成 inference |
| decide_cell | typed native step、校准、成本门；在合法 mask 中选最大正 activation，严格大于比较按规范顺序打破 ties；输出 one-hot 1000000 ppm | softmax 概率或全候选风险优化 |
| commit_cell_step | 向 owner.commit 委托提交 | 本轮已独立审完 owner / 持久化 / 冷恢复的整个实现 |

ndu_snapshot_digest 在所读入口中是必须非零并进入请求 / tick 的身份，不是已经实现完整效用、风险、成本与 variance-NDU 分配算法的证据。资源或期限超限可导致 abstain；该选择仍会记录成本与 state proposal。receipt 的 authority 为 DENY_ALL，不授予候选采用权限。[C2]

完整新接入应保持模型输出、原生 state、owner 代次及事件上下文的一致性。仅把一个 Python 逆解函数放在外层，不会自动新增 mixed kernel variant 或完成普通请求到独立 Outcome、评价、采用和下一次消费的闭环。外部历史 main 审计也明确保留这些未完成项；本轮没有重新验证其所有历史实验。[N]

### 4.2 PFT 候选发布门

pft_boundary_candidate.rs 的模块说明和实现一致：检查身份、声明覆盖和不可变证据，不检查 worker 声明的数学真伪。调用前必须由 admitted host 独立验证线性 primal / metric-dual 与实际非线性 forward。[C3]

可接入的具体字段和门如下：

| 组 | 字段 / 条件 | 工程含义 |
|---|---|---|
| 绑定 | operation、request、training_code、runtime_tuple、graph、variable_metric、residual_metric、variable_layout、batch_measure、base_checkpoint、dataset、boundary、generation | 单独冻结单位、坐标、样本权重、目标与父身份；不以一个模型名代替 |
| 覆盖 | logical_owners ∈ [2,16]；trainable_parameters > 0；participating / accounted 与 expected 精确相等 | 逻辑覆盖声明，不等于独立物理运营商数量，不等于每个坐标都改了 |
| 终态与计数 | Converged；accepted_outer_steps ≤ attempted_linear_solves ≤ outer_step_budget，budget > 0 | 0 accepted / 0 attempted 可满足计数门；实际工作须读证据，不能从 terminal 字段反推运行 |
| 4 份证据 | solver_record、linear_check、forward_check、worker_receipt 各非空、≤ 1 MiB，内容摘要精确匹配 | 任意字节不能因通过摘要门就成为数学验证；大记录可用有界 chunk manifest，但 host 须实际核内容 |
| 候选 payload | 非空、≤ 64 MiB；与 outcome、validated manifest 的 digest / encoded_size 一致 | 可为完整参数工件或受合同解释的小 manifest；本入口不自行解释模型 tensor |
| manifest | Model 或 Parameters；DatasetDerived；generation / code / runtime 相同；source_dataset_digests 正好为一项 expected dataset | 不能为适配接口改写实际 provenance，亦不能静默省略多数据来源 |
| lineage | 含原请求、图、metrics、layout、batch measure、base、boundary、4 证据以及 handoff 身份 | 正确绑定不能替代内容正确性或独立评价 |
| 发布 | Prepared 的 publish / publish_with_shards 委托既有 owner | 既有 lease、head、撤销、采用 gate 仍在；本次未重审下游 owner 全实现 |

handoff 使用固定 magic、一个 terminal byte、17 个 32-byte digest、8 个 big-endian u64，按精确长度解码，额外尾字节拒绝。参数 payload 的“小端浮点”与控制面整数的“大端 u64”不是同一种字节序，应在 adapter 中明确分开。[C3][C4]

## 5. 参数分片接口读到了哪一层

pft_parameter_shards.rs 给出已有授权 Read 上的内容验证，没有自己打开路径、发现远端副本或授予激活权限。spec 包括 owner、parameters、F32LittleEndian / F64LittleEndian、layout_digest；每片再绑定 bytes_digest。owner 按 0 到 n−1 规范排列，片数等于 logical_owners，参数数目非零且乘宽度 checked，单片 ≤ 64 MiB，全片参数总数等于 expected。[C4]

manifest 绑定父 checkpoint、graph、variable layout、generation、逻辑 owner 数及总参数数；解码后须与 admitted_layouts 的完整序列一致。Reader 个数及 owner 顺序也精确匹配。每片调用 Digest32::of_reader，再检查 CountedReader 的实际读数等于预计大小。

为确认最后一项，本次补读 digest.rs：它用固定 32 KiB scratch，最多读 cap + 1 字节，超长返回错误，不返回截断前缀的 digest；短读至 EOF 可能先得到一个 digest，但随后 shard 的精确字节数门拒绝。Interrupted 会在 helper 内继续读；该 helper 自身没有 wall / retry 次数门，因此任意 Reader 的活性与整体 I/O 预算仍由上层已授权执行器保障。**字节上限不是一般远端读取耗时上限。**[C4][C5]

这套门足以表达本次取得的精确字节身份和规范分片布局；没有解析每个浮点值有限性、tensor 命名/shape、factor 乘积、端口权限或 forward。layout_digest 的内容和 semantics 需要 host 在准入时固定并检查。一次成功读取也不能证明未来可用、实际网络分布式训练，或后继节点已经消费。

## 6. 权重协议的数学核对

所读协议 W 的 SHA-256 为 540f83fcedf73250dc2314d0c64e64cd0bcf386fbdb4c24e5c30fb3f5f97ac0a，Git blob 为 daad734ca6c2ceb9f63664770a9596403ac28c33。以下是对其明确假设的静态判断，没有重新做数值实验。[W]

### 6.1 硬保护与硬写入

令 K 为保护特征、H 为目标特征、R 为指定连续目标相对完整父读出的残差。P = I − KK†、X = PH。约束为

\[
\Delta W K=0,\qquad \Delta W H=R.
\]

精确可行条件 \(R=RX^\dagger X\) 与唯一最小 Frobenius 范数解 \(\Delta W_*=RX^\dagger\) 正确。理由是硬保护等价于 \(\Delta W=\Delta W P\)，于是写入等价于 \(\Delta W X=R\)；而 \(X^\dagger P=X^\dagger\)，最小解本身就在保护零空间。全体解

\[
RX^\dagger+Z(P-XX^\dagger)
\]

也正确：两投影嵌套，第二项既不影响保护也不影响 X，且与第一项 Frobenius 正交。X=0、R=0 时零更新合法；X=0、R≠0 时不可行。这里没有发现需要修补的数学漏洞。

协议正确区分：硬保护内的 ridge 仍可有写入残差；有限软保护惩罚一般有保护泄漏；QR/SVD 判秩阈值会改变数值问题，必须回查原 K/H 的残差。这是固定特征、给定目标和足够可写维度下的构造，不是对任意目标可解的保证。

### 6.2 factor 与原父增量

需要实现的是 \(D_1=D_0+\Delta W\)，而非把 \(\Delta W\) 覆盖成完整新 adapter。若两 factor 自由且没有额外结构约束，能否实现取决于总 \(D_1\) 的 rank；固定一个 factor 还需满足其行 / 列空间条件。单行 scorer.3 的 rank-one 总 adapter 可取 B=1、A=D1，避免除旧 B=0。action 端口的 2×64 rank-one 块不能保证任意目标都可表示。[W]

有限 K 的保护只是已声明端口样本保护；父模型不同则上游特征可能不同，不能共用未经证实相同的 H/K。F16 母存储、F32 运算、F32 factor 写回，以及“base linear + 两次 factor linear”与预合并矩阵的舍入顺序，都要由实际部署残差检查吸收。协议已经明确这些区别。

### 6.3 共同先验的数据分片

在固定共同基底 \(\operatorname{vec}(\Delta W)=\mathcal B z\) 后，协议定义

\[
S=\sum_i A_i^\top\Omega_iA_i+\lambda M,\qquad
g=\sum_iA_i^\top\Omega_i r_i+\lambda M z_{\rm prior}.
\]

对其明确的软写入二次目标，这是正确的全局 normal equation。先验只能计一次；全局样本权重必须一致；要表示有效权重距离，应取 \(M=\mathcal B^\top\mathcal B\)，仅正交归一基底下才可直接用 I。S 正定时 z 唯一，奇异时选择规则须明确。\(Sz=g\) 的小残差不代表 \(A_i z=r_i\)，更不代表独立任务收益。协议也正确排除了自由双 factor 的双线性训练和随更新改变上游特征的全网络问题。

## 7. 与共同 Gramian 理论、Pythia 计划的重叠与差异

### 7.1 不是同一个 S

本线程已审共同 Gramian 原文 SHA-256 为 a4f38dd9c9b5b2ac314c43c42ca30ede28de7d6076889c5171db210bb34869c6；本次只作为既有理论对照，不重复旧 peer 或实验。

| 项目 | 外部权重协议第 5 节 | 本线程共同 Gramian |
|---|---|---|
| 分片对象 | 数据 / 观察，节点共享同一个 primal z | 可写参数块，各块有 v_i |
| 目标 | 软加权残差 + 一次共同先验 | 硬端点 \(\sum_i C_i v_i=b\) 的最小块 metric 范数，另可扩为 QP |
| 汇总 | \(S_z=\sum_i A_i^\top\Omega_iA_i+\lambda M\)，并汇总 g | \(S_b=\sum_i C_iM_i^{-1}C_i^\top\) |
| 求解变量 | 共同 z，维度为允许参数 / 基底坐标数 | 共同 dual \(\lambda\)，维度为端点约束数 |
| 局部恢复 | 共同 \(\mathcal Bz\) 后按布局恢复 | \(v_i=M_i^{-1}C_i^\top\lambda\) |
| 验收 | 原写入/保护残差、数值 objective、factor 与 forward | 全局端点、metric-dual、奇异可行性或 QP/KKT、写入与 forward |
| 共同前提 | 同 parent、特征、单位、basis、目标、样本权重、预算和存储语义 | 同类来源义务；不得混用不同参数快照 |

外部第 3 节的硬保护最小范数写入可看作已知有限维线性约束和 Euclidean metric 的实例，与我们的保护投影 / 增广约束相容。应复用这部分理论及来源设计，不将标准最小范数公式重复包装成新数学发现。第 5 节则不能直接把数据统计 S/g 塞进参数块 Gramian 的消息或 residual verifier。

CONCURRENT_THEORY_ADDENDUM 引用的是固定 5b62ef9 中先前端点和观察一致性理论，不是这份后来的共同 Gramian。它准确区分矩形预条件可能丢原残差、同一完整混合输入与不同观察各用不同输入、充分观察误差与必要误差；本次没有重算已完成的 HCSN q 或轨迹。[A]

### 7.2 与拟定 Pythia 的边界

本次读取既有 review_bundle_v1/source/ 下两份准备协议：

- SCIENTIFIC_PROTOCOL.json：3037 B，SHA-256 a8dd3989466e4babe28f55545fc615db721e2bbcc5ab1dee9d8cbce14cd10f39。
- EXECUTION_PROTOCOL.json：6130 B，SHA-256 5a857efefd97ea5e2a84b31222766288771214f80004f1899d51715e0137fb8a。

它们是固定计划快照，不是本轮新的执行结果。后续状态由主线程各自的真实 receipt 决定，本审阅不推测。

| 项目 | 外部 Laya 草案 | Pythia 准备协议 |
|---|---|---|
| 模型 | 生产审计中 Laya / ModernBERT 及选定父 adapter | EleutherAI/pythia-14m@f1545025bb394553a7f4e547db0874886f05ef9c |
| 工件身份 | 母 header 与小 adapter 已有外部记录；母整文件新核验待实际准入 | model.safetensors 28143920 B，SHA 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1 |
| 目标 | scorer.3 的单连续读出端口，具体数据 / 容差尚未冻结 | 4 条公开 synthetic 生成序列，32 条 fitted protection prefixes |
| 科学范围 | 下一实验设计，未构造新候选 | 1 个候选、CPU、F32、eager、batch 1、无 cache / sampling / logit processors；协议状态 prepared_not_executed |
| 预算 / 门 | 需正式冻结 | 构造 margin 1.0002、native margin 1、保护差 1/5000；最多 112 次完整模型尝试 / 900 token positions，均为上限 |
| 独立留出 / 收益 | 尚需合法独立评价窗口 | independent_holdout=false；无 generalization、radius、recovery、speedup 声明 |
| BP / optimizer | 需对目标构造和完整方法各自计费 | autograd_calls=0、optimizer_updates=0 是计划方法约束，不等于零 forward 成本 |

二者共享“已知父模型 + 固定允许端口 + 有定义目标 + 保护约束 + 实际写回检查”的方法方向；模型、读出、任务及部署对象不同。一个 Pythia 有限路径成功不能直接证明 Laya scalar 端口收益，也不必重复外部已经完成的七观察 HCSN 同步比较。Pythia 中 fitted protection 不能重新标成独立 holdout；112/900 不能计作已发生工作。

## 8. 可具体接入的 adapter 合同

以下是后续实现所需的接口映射，**本轮没有创建或运行该 adapter**。它在不改变科学结论的情况下可复用现有工件入口：

| 已有数学 / 实际材料 | 拟映射字段或检查 | 尚需完成的内容 |
|---|---|---|
| 固定父工件、目标、输入和 tokenizer / feature 来源 | base_checkpoint_digest、dataset_digest、boundary_digest、graph_digest | 采用明确 canonical encoding；同时绑定实际上游特征、eval/dtype/cache/stop 条件 |
| 参数块顺序、允许行列、factor / 有效权重表示、单位 | variable_layout_digest、variable_metric_digest | metric SPD / basis 解释与有限浮点值、shape、端口权限检查；不能只存摘要而无可解释原文 |
| 样本权重、重复处理、residual 单位和保护定义 | batch_measure_digest、residual_metric_digest | 区分数据分片与参数块分片，防止先验/样本重复计费 |
| solver trace 与完整成本 | solver_record、worker_receipt | 记录 derivatives / features / solve / factorization / I/O / forward 的真实 attempted、completed、失败与 CPU/wall/RSS |
| 等式 Gramian 的 primal / metric-dual，或不等式 QP 的原始/KKT 检查 | linear_check | 编写独立内容验证器；若当前科学是 QP，不能以等式 verifier 名称掩盖不同验收语义 |
| 写回后的原始 logits / greedy 路径 / scorer 读出及保护检查 | forward_check | 绑定同一候选和运行语义，保留浮点误差预算与完整原始约束 |
| candidate / shard 实际字节 | payload、PftParameterShardSpecV1、admitted_layouts | 同序 owner、精确参数数 / 大小 / 小端类型；真实取得每个 reader 的授权与终态 |
| 通过数学及独立任务门后的工件 | Prepared → owner publication | DatasetDerived 和 dataset 列表须符合真实 provenance，不为通过 gate 伪装 |
| 被接受的 candidate | 后续 owner 采用 / 下一 job parent / 冷恢复 | 独立正常工作流与真实消费证据，本次均未补成完成 |

2–16 是当前 PFT 发布入口的逻辑 owner 合同。单进程单逻辑块试验不能假填两名物理 worker；若后续确实采用两个逻辑参数 shard，应记录它们同进程及覆盖的真实坐标。单个科学试验也可以先保留独立工件，不为适配发布接口更改已冻结的科学方法。

## 9. 仍未执行和不应重复的工作

可直接接纳的新增进度是固定接口、版本关系和正确的线性写入设计。未闭合的具体工作依次为：

1. **真实端口准入**：唯一构造父、完整母身份、实际 RowLoRA 源、可写 profile、数据/目标/容差及特征状态冻结。母 header 和历史小 adapter 不能替代这一准入。
2. **受保护候选与实际读出**：检查精确可行性或明确软问题，构造一次候选，按真实 factor 路径序列化和 forward，回查原 K/H 与部署门。
3. **内容验证 adapter**：把求解、存储、原始残差与完整成本变成可解释的独立 host 验证记录；摘要通过本身不够。
4. **真实多节点收益**：先明确数据分片或参数分片，再测授权传输、重复、撤销、过时代次、失败、完整 CPU/wall/通信成本。七逻辑 owner 不能算七运营商。
5. **独立效用与采用**：预声明独立样本 / 时间窗口、NDU 定义和匹配基线；通过后按 owner 正常采用，并核下一次消费 / 冷恢复。有限 protected logits 不代表全任务保留。
6. **HIA 的具体收益**：可从已验证有限算术、layout、工件状态和热点算子逐项接入；需真实同条件成本比较。外部 runtime 报告仍明确 hosted-python 边界和完整栈未完成，不能由语言或 wrapper 名称宣布全图原生。[R]

四项外部 HCSN 运行已由前次独立审计处理，本轮不重跑、不重复收集，也不将它们的 CPU 比较移植到当前模型。外部旧 Colab / Kaggle 拒绝及 unknown 只是其历史执行证据；本轮没有做新 readiness，亦没有对其未知终态作推断。

## 10. 覆盖、成本和保全

本轮完整语义阅读：checkpoint_audit、runtime_audit_public、main_neuron_audit、current_main_interface_addendum、CONCURRENT_THEORY_ADDENDUM、WEIGHT_EDITING_PROTOCOL、README、DELIVERY_RECORD 及上列 5 Rust 实现。JSON 公共投影和 manifests 按身份、相关字段与互相一致性审查。main_neuron_source_manifest、runtime_source_manifest 的链接目录不扩称为其全部被引源代码的再次语义审计；图表来源与绘图源仅保全身份。owner 下游实现、原生产 model.py、私有 receipts 和权重 payload 未重新读取。

最先取得的 20 文件哈希/落盘 metadata 子进程记录 CPU 0.0059697769999999956 s、wall 0.005976480999379419 s、peak RSS 12416 KiB。后续读取、摘要、报告打包的阶段成本单列在最终身份和 packaging receipt 中；这些数值不代表整个审阅或网络服务的总成本，未单独测量项保持未测。所有科学 / 模型 / 测试 / cloud / Git 写计数为 0。

原获取 ZIP 已优先入 Library，22 members、151833 B、SHA-256 8a05e15d830421ced3b6c6dd5c60112b0f6ca044f9f5a6bdca47e9430cbb5812；Library ID 为 libfile_fde3_f-714b53eba9348191a769b43af66bd580_8da960a3c0b48191a74898256d846263，上传后本地 SHA 与 xattrs 已核。最终审阅包另外包含补充依赖、对照协议快照、本报告、身份和成本记录；不覆盖原包或外部提交。

## 来源

[E1]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/04970521849070cb34fde123a2a5e876ca242bd2
[E2]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d
[D]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d/research/pft_inverse_boundary_20261231_debb7f791085/DELIVERY_RECORD.json
[K]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04970521849070cb34fde123a2a5e876ca242bd2/research/pft_inverse_boundary_20261231_debb7f791085/audit/CHECKPOINT_PUBLIC_PROJECTION.json
[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04970521849070cb34fde123a2a5e876ca242bd2/research/pft_inverse_boundary_20261231_debb7f791085/audit/runtime_audit_public_ZH.md
[W]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d/research/pft_inverse_boundary_20261231_debb7f791085/theory/WEIGHT_EDITING_PROTOCOL_V1_ZH.md
[N]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d/research/pft_inverse_boundary_20261231_debb7f791085/audit/main_neuron_audit.md
[A]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e5b5ba70ce4feff9ea298965dfe0ea2f95bb32d/research/pft_inverse_boundary_20261231_debb7f791085/audit/CONCURRENT_THEORY_ADDENDUM_ZH.md
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-neuron/src/cell_mixed.rs
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-neuron/src/cell.rs
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs
[C5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/codex-rs/hepta-types/src/digest.rs
