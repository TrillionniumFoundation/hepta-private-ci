# Hepta 七类细胞的架构审计与联合候选

初次审计 2026-12-24 美东时间　[七项干预](FACTORIAL.md) · [普通任务接入](HOST.md) · [同包加载](ARTIFACTS.md) · [交叉复核](CROSS.md) · [整体复算](SUITE.md)

**建议保留 V8 的宿主和权责边界，把细胞内部的计算、状态与改变自己的方式拆开。** 一个有状态、可追溯后果、可拒绝更新的 DecisionCell 可以作为共同基本单位。先保留七种功能职责，允许同一职责产生多种时间尺度和专业化实例。本次在一个 Rust 候选树中接通了类型化时间状态、持久记忆信用、分裂与学习阶段恢复，在研究程序中跑通了七个 HIA 数值职责。现有证据不支持一般性递归自我改进或全面胜过已有 Agent。

## 最新验证

| 目标 | 新增事实 | 决定 |
|---|---|---|
| [普通 Agentd 学习](AGENTD.md) | 运行时可绑定签名任务来源、数据冻结、训练、保持和采用。两个受控场景各走两轮，新进程都复核两轮的选择和使用。三包 935 项通过，后续加强恢复后 Agentd 单包 331 项通过，两者重叠 | 保留显式开关。模型回复和评分任务仍受控，保持并不总是正确，生产外部评价及更新仍待验证 |
| [十二模块、十六入口](EXPANDED.md) | 两个新进程各核对 26,461 字节实际代码，复算原始选择与新增策略。另有 13 份输出精确复现 | 继续用同一构建验证研究核。守护进程安装包尚未接入整个集合 |
| [有限集判决](FINITE.md) | 466 个提案的 38,081 个位置只需检查 2,861 个就可重现 B 采用结果，C 仍少 64 分 | 可优化复核量，不能用它解决迁移失败 |
| [迁移](TRANSFER.md)与[交集](VETO.md) | 收缩单用少 261 分。新六表双重同意少读 5,078 次，少答对 262 次，按预定价格多 886 分。最坏改两条原始标签即可抵消总分收益 | 局部正结果，未经任务级复制。对某些来源直接不读更好 |
| [耦合与迟到信用](COUPLED.md) | 四连接导数、560 组中途重启梯度一致。完整信用相对固定搜索在两个起点仅 3/10 和 5/10 来源改善 | 按来源检验未过。该核在十二模块包之后单独构建 |

较早一轮的两项干预给出了不同方向的证据。第一，把最后一个读取进程的策略文件拿掉，改由 Rust 重启后读回的 ACT 数值驱动 HIA，真实交付和预测仍一致。第二，固定父代只换改进器，十个时间来源的平均绝对误差上升 0.001508468。前者说明状态和选择能被实际消费，后者约束了可以宣称的学习能力。

另一次独立的[时间参数实验](ELIGIBILITY.md)把 PRED 和 LEARN 放在同一模型里。在线资格迹对一个冻结标量的连续代理梯度与 T4 完整自动微分最大相差约 4.16 × 10⁻¹⁷。修正了两次取整的错误界，增加[单次取整 HIA 核](eligibility_q24.hepta)。在 393 个未来时点，十个来源等权损失从父代 0.123125 降到 0.117369，仍高于 B 直接选七档的 0.105808。严格通过 0/10。事后穷举在七个来源找不到可过关的固定参数，优先扩展读出和状态。

[七项全组合](FACTORIAL.md)在另四个未用于前述实验的来源中，逐项干预 128 种配置，另有 8 项按需对照。独立逐行交付核对了 1,088 项分格净分。全开相对一次性提前读节约 12,722 行，相对按需父代却少答对 57 行，少买 443 行，净分下降 469。四个来源中 CTRL 的八档阈值、ACT 的按需交付和 VERIFY 的严格选择逐项去除都损失净分。其余机制依赖任务和已有组件。

后续[批量 ACT](BATCH.md)在冷恢复的同一批 27,520 行上先变慢，再将完整十二行展开。含打包的中位耗时从逐行 HIA 的 0.635 毫秒降到 0.282 毫秒，C 单行仍仅需 0.080 毫秒。[共享预算](SHARED.md)给出三档价格的精确最优法，第三次 T4 核对 4,608 个最优值。换到另四个来源后，新方法相对逐组保护少得 750 分，主终点 0/8。保留反例和旧方法。

[十二个来源的交叉复核](CROSS.md)最直接回答了是否支持递归改进。固定逐组保护学习器，接在只选全买与不买的父代后增加 8,772 分，接在八档阈值父代后少 64 分。后者按所有位置求和为负，按来源等权的每行差为 +0.002184。两种计法方向不一致。留一来源再选学习器的结果可由同预算枚举完全复现。本批未通过持续改进要求。

[采用需要的观测量](EVIDENCE.md)给出另一个限制。466 个相对八档父代有改动的逐组提案中，454 个即使不计任何负反馈，仍无法越过本次单项证据门槛。只通过 1 个，未来段 +40 分。在 4,608 项一起考虑的更严格门槛下全部保持。该事后分析按固定规则计算可达性，没有给出产品错误率保证。

[普通任务入口审计](HOST.md)区分了已启用、按配置启用和仅定义组件。可塑性服务已有可选启动路径。该初始截面中学习交接尚待连到普通任务。后续受控入口见上表。

## 1　仓库的实际边界

审计基线为 [main c85ff8b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c85ff8b89a7111f5deb37e0c42434ab78dac2026)。[总计划](../../docs/DEVELOPMENT.md)覆盖本地优先的模块化执行、跨任务记忆、效用与长期学习。[状态页](../../docs/STATUS.md)说明了静态登记的范围。运行、采用与发布必须按同一候选的证据判断。

| 层级 | 实际覆盖 | 可以据此判断的事实 |
|---|---|---|
| [第一次全分支扫描](tips.json) | 5,906 个分支尖端，5,881 个不同提交，5,845 棵根树，92,710 个树对象，309,790 个不同叶对象 ID | 当前各版本树的构成与交集。另有 512 个分支带 HIA 相关后缀 |
| [逐对象复核](coverage.json) | main 全部 18,326 个文件，共 311,899,662 字节。七类研究分支全部 19,165 个文件。其余八个重点版本覆盖 codex-rs 与 hia | 共 21,184 个不同 blob，360,935,400 字节，逐一重建 Git 对象 ID，并核对三个联合清单的源文件、摘要和链接路径 |
| 主干 | 6,970 个 Rust 文件，49 个有 src 下 Rust 源码的直接 hepta-* 包。13 个 .hia 或 .hepta 文件均在 research | 主干的可执行基础主要在 Rust。其他分支的 HIA 集成需要逐项追踪 |
| [同路径交集](coexist.json) | 1,081 个分支含角色文件，1,162 个含 Agentd 分裂所有者，2,338 个含学习迭代，196 个含种群 CLI，328 个含联合清单 | 初始只有 2 个含 MEM 信用所有者，1 个含类型化 kernel，1 个含 Agentd 学习所有者。时间核与 MEM 信用没有同树 |
| [接入后复扫](refresh.json) | 5,909 个分支，5,884 个提交，5,848 棵根树。相对首次新增 3 个、前移 4 个 | [2399047](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2399047e1810b88adcb018b7ec5642539c46a1c2) 同时具备时间核、MEM 和学习所有者。该次扫描仍无分支同时具备 MEM 信用文件和顶层 HIA 联合清单 |

[后续截面与同包实测](ARTIFACTS.md)覆盖 5,910 个尖端、5,885 个不同提交、5,849 棵根树，主干未动。一个研究集合在干净目录构建九个 HIA 模块、十三个导出，两个新进程各自核对 23,553 字节已加载代码并复算 256 份选择。此集合保留在研究目录，尚未成为默认守护进程安装包。

[再次扫描](refresh_iteration.json)以 25adf48 为本分支截面，覆盖 5,911 个尖端、5,886 个提交、5,850 棵根树。相对首次新增 5 个分支，前移 4 个，主干不变。仍只有一个尖端同时出现指定时间核与 MEM 信用文件，尚无同树包含这两项和顶层 HIA 清单。

全分支覆盖的是尖端树，未逐行审读全部历史、执行所有分支或恢复已撤回材料。精确路径没有命中时，其他命名仍可能实现同样功能。代码中出现一个类型也不能证明运行时曾调用它。遵守[隐私说明](../PRIVACY_REDACTION_NOTICE_20261224.md)，这里只提交公开数据的程序与汇总。

三个 HIA 清单的口径不同。[0f3d844](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f3d844e0a8caa475af0a57076681a194d5a02e7/hia/joint_module_roles.json) 为 76 个可选生产模块和 3 个保留对照，[8c1456b](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c1456bad6b6169c68591fece26f2da111d82b06/hia/joint_module_roles.json) 为 111 和 5，[f5018b4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f5018b4451fed384a4e84ad205931ce7fb523a99/hia/joint_module_roles.json) 为 92 和 5。三份清单的路径和源摘要核对均为零不一致。模块有重叠，不相加。实际加载字节、主机 ABI、构建链、运行预算和默认启用仍需整包复验。

## 2　基本干细胞和分化数量

[功能仿生规范](../../docs/learning/NEURAL_BIOMIMICRY_SPEC.md)与[共享编码器实验](../../docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md)值得保留。干细胞共享的是一次可重放决策的结构。允许 PERC、MEM 和 CTRL 使用不同参数、状态形状和学习机制。每个实例需要能回答以下问题。

1. 谁提出了这一行动。固定主体、数据作用域、目标、谱系、代次、参数、编码器版本、内核类型与 ABI。
2. 当时能看到什么。记录事件时间、可用时间、失效时间、实际读集、版本及缺失原因。延迟到达的结果不能进入先前判断。
3. 改变了什么。给出前一检查点、数值状态、备选行动和置信度、拒绝理由、下一状态提案与时间、字节、能耗、调用计量。
4. 谁消费了结果。把写入、读取、实际使用、效果、撤销及迟到结算关联到原操作和原版本。丢失确认先读回，未能确认就保持未决。
5. 谁能发布。局部细胞可以提出调整，验证和生效由分离的主体执行。改进器不得修改目标函数、评估规则、权限或自己被比较的分母。

内核起步用三类计算加一组固定服务。共享表征上的小型读出负责便宜预测，时间核维护动态状态，持久记忆核维护精确记录和可选的学习式索引。固定服务负责权限、预算、校验、结算与恢复。先在同一读集和资源上比较共享与独立编码，再决定哪几层共享。起步时七个职责可以在同一个进程，也可以有多个 PRED 或 MEM 实例。每个实例对应一个可测功能边界，无需为每个职责启动一个大模型。

[CellRoleV1](../../codex-rs/hepta-types/src/cell_role.rs) 实际有 11 个角色。下表保留已有语义标签，Communication 穿过各职责。数值型 VERIFY 只能提供证据，不能自行授予权限。

| 职责 | 现有角色及最强证据 | 本次 HIA 和下一项开发 | 判断是否继续分化 |
|---|---|---|---|
| **PERC 感知** | Representation。[共享编码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/SITE_ZH.md)在 128 个窗口把四头前向由 512 降至 128，读出相同 | `perceive` 只使用廉价最高票、首邻一致性、半径。下步在[共享编码](../../codex-rs/hepta-neuron/src/shared_encoder.rs)与[多模态入口](../../codex-rs/hepta-neuron/src/multimodal_stem.rs)绑定采样与可用时间，批量输出缺失掩码和可复用统计量 | 与独立编码、同价缓存比较，按新来源测误差、延迟、失效和缺模态表现。共享引起负迁移才复制适配层 |
| **MEM 记忆** | MemoryRead。[V6](../../qualification/memory-cell-v6/RESULTS.md)中参数读者未超过同路由的精确读者，结构搜索计费后仍选固定结构 | `remember` 用四个 16 位槽累计反馈。[持久信用](../../codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs)保留首次、最新写入与实际读取的版本。下步绑定 HIA 寄存器真实返回与普通任务的读集 | 与 exact-key、仅最新、固定容量回放比较。过期、撤回和跨主体误用是硬约束。只有前向未用信息能改善新任务且覆盖维护费时才增生 |
| **PRED 预测** | Predictor。[受限头分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/SITE_THEORY_ZH.md)在 211 个窗口的 Brier 下界 0.09040，高于趋势回归 0.03699 | `predict` 计算相对净值，`temporal_q24` 跟踪多时间尺度。下一步提供条件分布、延迟及不确定性，按组比较线性残差、GRU、状态空间模型与 HCSN | 按时间外推报告 Brier、CRPS、校准与决策价值。若最优可达值仍落后，先扩展输入或读出族 |
| **CTRL 控制** | Value、Decision、Planner、Router。[有限状态规划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/VALUE_ZH.md)核对 497,295 个状态，跨环境收益仍不稳定 | `control` 按价选父阈值。下一步把等待、再读、直接答、退出列成有成本的互斥行动，加入未来状态和 NDU 延续价值 | 同预算比较固定阈值、一步信息价值、有限动态规划。必须超过强基线且不突破尾延迟与预算 |
| **ACT 行动** | ActionProposal。[真实读取交接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/HANDOFF_ZH.md)中 236 份意图、269 次读取，仍有两份待定 | `read_gate` 只给允许读取的长度，宿主负责真正执行。下一步把意图、幂等键、目标对象和最终效果读回接到普通工具调用 | 与现有工具路由器并行记录，报告精确对象匹配、完整序列、漏做、重复和未决。收到模型文本不足以判成功 |
| **VERIFY 验证** | Evaluator。[原逐次选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/EVIDENCE_ZH.md)降低了合成误采用，仍须证明净收益 | `verify` 在 B 严格改善才选择。下步单独持有评价集，独立执行环境回查，保留拒绝、无候选和超时 | 固定漏检风险后比较召回、误拒和总价。模型评分与确定性检查分别报告，独立方是生产采用前提 |
| **LEARN 学习** | Plasticity。[上游迁移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/TRANSFER112_ZH.md)112 次选择全部保留，96 项实际更新在后续 350 窗口劣于各自父代 | `local_credit` 对固定分组做最坏损失控制。下步按实际消费的写入与反馈时差更新资格迹，分别提出参数、路由或分裂变更 | 做同父代、同预算的改进器交换，比较不更新、固定学习器、强搜索、全量反传和局部训练。检查新任务、旧任务和冷恢复收益 |

七类职责的数量是工程起点。要检验它是否合理，在同一条任务轨迹上交叉移除 PERC 缓存、MEM 持久化、PRED 时序、CTRL 前瞻、ACT 自适应、VERIFY 评分、LEARN 可塑性，保留每个方案相同的基础权限和确定性检查。再比较合并 PRED 与 CTRL、拆开情景与语义记忆、分开快慢预测器。对每项切分计算新来源的配对净提升、最差任务族退化、版本总字节和故障恢复时间。无行动差异的重叠实例优先合并，失去支持的实例先停写、等迟到信用结算再退役。[分化的条件价值](STUDIES.md)给出局部增生的数学理由。

## 3　框架改造与合入顺序

**保留执行和治理层，分阶段改造状态和学习层。** V8 的 App Server、Agentd、权限、工具执行、账本、持久化和限定资源形成稳定边界。高频小状态留在本地，跨细胞只传带版本的实际读集和有计量的消息。推理使用请求时固定的版本集合，训练和拓扑候选在另一个周期生成，切换时用同一组版本。旧请求继续按旧快照完成。

| 变更 | 已完成 | 还没有证明 |
|---|---|---|
| [学习所有者 0a14acb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0a14acb1056b3b51dd257e728b3cd6619096fe8c) | 从 [68d5180](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68d5180bbc9602e38489528eb76b3cc565b6a800) 移植显式接入的 [AgentdLearningOwnerV1](../../codex-rs/hepta-agentd/src/learning_owner.rs)。经历、数据、训练、评估、提案、选择、下一任务逐段预留和确认。采用 7 段、保持 6 段换进程复核 | 新测例使用受控回执。真实主体认证、独立防回退见证、普通任务默认自动学习仍待接入 |
| [多内核 2d64710](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2d6471077dc95e91def3de67a23e41b6e8f0fa1f) | 移植 [f42e330](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f42e3301166abb982cf98653c71f2cee1fd436d9) 的 [CellKernelV1](../../codex-rs/hepta-neuron/src/cell_kernel.rs)，默认 Sparse，新增 [TemporalTrace](../../codex-rs/hepta-neuron/src/temporal_trace.rs)。保留旧字节样例 | 内核是封闭实现。时间核目前是单极点平滑器，不能替代训练过的序列模型 |
| [记忆与分裂 2399047](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2399047e1810b88adcb018b7ec5642539c46a1c2) | 以 [0709c7d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089) 的 neuron/src 为基础合并冲突。[回放](../../codex-rs/hepta-neuron/src/cell_journal_profile.rs)在打开目录时按类型固定。写前和恢复共同[重算状态](../../codex-rs/hepta-neuron/src/cell_journal_transition.rs) | CJ03 支持类型化核，CJ04 支持 Sparse 与 MEM，CJ05 支持指定的 Sparse 分裂。时间与 MEM 仍为两份日志，未证明跨日志原子发布及任意混合分裂 |
| [七职责研究链 3ffbe02](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3ffbe0237d2654fcf6c385380c2630744acbe59c) | [五个新入口](roles.hepta)、[学习](local_credit.hepta)和[实际读取](read_gate.hepta)贯通 HIA、Rust 版本切换和冷读。另有独立的[时间内核](temporal_q24.hepta) | 这条路径使用公开分类任务和宿主。生产联合清单、加载字节、实时延迟、端到端收益和自动采用仍需在同一版本证明 |

[联合脚本](REPRODUCE.md)的 Neuron 414 项、Agentd 327 项、Learning Artifacts 190 项通过，8 项跳过。包含[跨日志例子](../../codex-rs/hepta-neuron/src/cell_temporal_mem_tests.rs)。先持久预留 MEM，保存返回，重开后重复确认仍只提交一次。已恢复的值 6 与原时间状态 4 合成为 5，下一进程看到相同结果。这里使用受控模型与寄存器端口。独立 HIA 路径另有二进制和输入摘要，两条证据不能合并宣称默认守护进程已通过。

接入顺序有三个实际依赖。

1. **同一个安装包。** 冻结源码、HIA 编译器与检查器、目标 ABI、清单、实际加载的二进制、状态版本和资源上限。只把通过真实宿主读写测试的核移入生产清单。读取判断已完成[批量核微基准](BATCH.md)，下一步在真实服务上测总 CPU、P95、峰值内存、字节和失效开销。上游[音频结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/TIP_2045_ZH.md)中 27 位保持判决，标量 HIA 中位数 8.1861 ms，C 为 0.7783 ms。精度相同不推出加速。
2. **普通任务生命周期。** 由实际请求生成经验，训练方生成候选或无候选，独立方持有 B 及只读基线，宿主决定采用或保持，下一任务 C 真正消费并在停机后恢复。处于未决状态就按原操作查询。用一次有效采用和一次正确拒绝覆盖完整路径。测试配额、迟到、版本冲突和撤销，保留所有失败在分母中。
3. **先证净收益，再扩大分化。** 首选可度量成本的 MEM 读取与 CTRL 停止，把时序预测当可替换部件。先比较精确检索、固定阈值、在线专家聚合、简单趋势与学习路由。保护策略在本批数据落后于无保护，保留为影子候选。达到跨任务收益与保留条件后，再让 LEARN 产生改进器版本。

## 4　RSI 怎么验

称一个固定方法把参数训练得更好为一级学习。称搜索找出更好的执行体为执行体改进。要把改进归因给改进器，必须固定执行体再交换改进器，并说明新改进器确实由系统内生地产生，能在后续独立问题上继续产生更好的改进器。

令 $Y(P_i,I_j)$ 是从父代 $P_i$ 出发，给定相同任务、模型、数据权限、时间与总预算，用改进器 $I_j$ 生成后代后的独立净效用。工具、搜索、失败、复核、回放和冷启动都计入。先报两项交换差 $D_i=Y(P_i,I_1)-Y(P_i,I_0)$，再报交互 $D_1-D_0$。只看对角线会把父代升级误记为改进器升级。一个可展开为相同预算固定搜索的递归调用还要和展开程序比较。若二者逐步做相同的读写与更新，给它们同一外部随机流，可对调用顺序归纳得相同输出分布。单靠递归写法没有额外收益。

[上游交叉交换](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/DISCOVERY_ZH.md)的 2,400 个唯一终评输入在八格只有 1 胜、5 平、2 负。本次重算上游汇总与混合上限，结论相同。新做的两轮读取预案通过 1/8、0/8，十个时间来源通过 1/10。上游 [HAR V4/V5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224/v4/V5_PLAN_ZH.md)保留 V4 的 112 次机会、88 次关闭、55 次拒绝、16 次保持、17 次无候选、零采用。复查时原 V5 进程仍在运行，本次未重启、未打开其终评、未将运行状态计为成功。

下轮把普通 Agent、普通加 NDU、Hepta、Hepta 加 NDU 做成四组。冻结同一基础模型、工具与可用信息、搜索次数和总成本，报告 NDU 的边际效果、Hepta 的边际效果和交互。对手至少覆盖 [SWE-agent](https://github.com/SWE-agent/SWE-agent)、[OpenHands](https://github.com/OpenHands/OpenHands)、[DSPy/GEPA](https://github.com/stanfordnlp/dspy)、[Agent Lightning](https://github.com/microsoft/agent-lightning) 与 [Darwin Gödel Machine](https://github.com/jennyzzt/dgm) 中可匹配的配置。按代码修复、[多轮工具协作](https://github.com/sierra-research/tau2-bench)、长期记忆、多模态互补、及时停止和旧任务保留分别评分。对手是下一轮比较对象，本次没有运行完整竞品基准。即使多代在这些分布显著占优，外推范围也只到已测任务和预算。

一个普遍严格胜出的命题本身也过强。若已有策略在一个确定任务上只读必要输入就达到效用上界，额外学习即使完全正确也只能持平，正成本下会落后。研究目标应固定任务分布、成本与风险约束，争取同等质量更低全成本或同等预算更高独立效用。

[计算神经科学对应的可证伪机制](SCIENCE.md) · [完整数值、假设和反例](STUDIES.md) · [脚本、版本和执行边界](REPRODUCE.md)
