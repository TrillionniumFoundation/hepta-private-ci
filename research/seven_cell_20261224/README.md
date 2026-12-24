# Hepta 的七类细胞能否持续改进自己

[学习阶段的中断恢复](ITERATION_ZH.md)在 13 个阶段逐一换进程。首代采用、次代保留，7,104 个下一任务输入与原执行一致。

[更新后的全树统计和四条分支进展](TIP_2045_ZH.md)复核 20 份上游结果，更新分组训练、标量成本、控制与验证的结论。

[对象与分批方式](OBJECT_ZH.md)核对 22 次固定提案，同条消息完整同序 18 次。跨消息另两次才查齐，另外两次共缺七个对象。

[第 43 个 HIA 核与历史列表的失效](HISTORY_ZH.md)把 10 次命中提高至 18 次，另有一次误报。在 2,530 次第三来源决策中误提三次。

[第 42 个 HIA 核与可见历史](REPEAT_ZH.md)在已固定的 10 次提议中，学习器命中 5 次，历史长度对照命中 10 次。其余 214 个真实多调用仍未覆盖。

[第 41 个 HIA 核和多任务校准](INTENT_ZH.md)的完整历史主方案未通过。最近请求对照提出 10 次，完整命中 4 次，另外 6 次数量不对。

[第 40 个 HIA 核与多调用预测](MULTICALL_ZH.md)检查了 5,203 个助手决策。当前主方案 0/224，硬套列表长度命中 58 次，误提 358 次。

[第 39 个 HIA 核与逐步保护](PREFIX_ZH.md)在 489,552 个时刻保持双重预算。相对本站少读 390 次，收益门槛 0/4。

[跨进程读取与重复送达](HANDOFF_ZH.md)通过 50 个独立进程、269 笔实际读取的核对。[四条上游研究与分支复核](TIP_1930_ZH.md)补充 6 份定版结果的检验。

[Agentd 读取接口](LOOKUP_V2_ZH.md)在恢复的所有者上复核 236 份意图。24 个区块决策一致，2 个请求继续待定。

[第 38 个 HIA 核与跨站计数](COHORT_ZH.md)完成四个新目标的独立复算。相对本站外推合计少读 137 次，四个任务都没有通过迁移条件。

[第 37 个 HIA 核与实测检索](CROSSING_ZH.md)在 PM10 上使 12 站预测损失下降，4 站读取减少，合计少读 64 次，未过九站门槛。

[冻结动作的成本](ROUTE_ZH.md)实测跳过 119,150 次方向计算，动作相同。带实际读取时仍未通过比两条静态基线更快的条件。

[十二站时间迁移](DIRECTION_ZH.md)中，方向信息改善了十二站的概率预测。只有八站实际减少逻辑读取，低于九站门槛。即使事先知道答案，现有收缩公式逐叶独立调参仍最多通过八站。

[实际分区读取](LOOKUP_ZH.md)中，在线更新相对冻结基线节省 8 次读取，仍比只读最新记忆多 9 次。两次没有结果的查询保留未决。

[最新分支与七类进展](TIP_UPDATE_ZH.md) · [96 维控制的数值边界](E96_ZH.md) · [时间尺度与反馈延迟](SCALE_ZH.md)

**跨任务结果。** [两代迁移](TRANSFER112_ZH.md)完成 112 次选择，全部保持原参数。96 个实际产生的更新在后续 350 个窗口均比各自父版本差。[分化试验](NICHE_ZH.md)和[首尔迁移](SEOUL_ZH.md)显示，48 份计数不足以保留关键条件。把 96 份计数压到 384 字节后可以逐次精确复现完整分组。[复核方法](TRANSFER_REPRODUCE.md)单列。

**从选择到恢复。** [实际选择器](FORECAST_ZH.md)在同一读集上因原问题的反馈改变了下次准备的动作。[独立进程恢复](FORECAST_COLD_ZH.md)进一步核对了含待定问题的完整状态和五次持久确认。

[新地点预设比较](ENERGY_ZH.md)中，趋势回归从验证第一降至未来 0.20398，输给频率 0.18520。折扣权重为 0.17912。[四个新 HIA 核](DECAY_ZH.md)用 72 字节数值状态复现了 392 次决策。[原件与重建](ENERGY_REPRODUCE.md)单列。

**[七类职责与架构判断](CONTINUATION_ZH.md)** · [分支清点](inventory_late.json) · [真实共享编码与两代更新](SITE_ZH.md) · [表示下界](SITE_THEORY_ZH.md) · [复核 36 个 HIA 标量核](REPRODUCE_MORE.md)

最直接的架构限制出现在预测头。一次编码供四个头读取的结果与各自独立编码一致。两代选择后的头仍输给同输入的简单趋势回归。在这批样本上，即使允许改变全部 49 个数值参数，原来的范围和投影也无法追平。详见上方推导。

[ACT 回执恢复](OPERATIONS_ZH.md) · [跨进程迟到信用](PROCESS_ZH.md) · [原学习协调器](OBSERVED_ZH.md) · [付费传感器控制](ROOM_ZH.md) · [历史前缀](PREFIX_HISTORY_ZH.md) · [改进器交换](CROSS_ZH.md) · [可恢复分支](LEAF_ZH.md)

以下保留首轮采样的数字与结论。后续验证发现适合的基线随数据变化，图像任务优先使用低成本条件阈值，模拟助手任务必须同时比较按角色拟合的回归头。

2026-12-24 · TrillionniumFoundation/hepta-private-ci · 源码审计、可运行原型与实验证据

**我的判断是保留现有宿主，重构细胞的状态和学习接口。** Hepta 已经能在有明确边界的任务上让细胞保存状态、提出更新、接受延迟反馈、按版本恢复。把一次实际决策及其可追溯后果作为基本单位，有希望比每步都重新组织一组大模型更省资源。最值得押注的能力是决定**什么时候值得获取额外信息、修改哪一份状态、什么时候应当保持不变**。在公开图像任务中，简单的分视图阈值目前胜过这里尝试的共享学习规则。

建议沿用仓内[七谱系设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3fd371a34996e00d1cee410fcbfaaa937ac1693d/research/cell_system_audit_20261223/seven_lineage_priority_v1/SEVEN_LINEAGE_PRIORITY_V1_ZH.md)的 **1 份共同执行规范、4 个内核家族、7 类职责、按实际收益调整实例数量**。这一轮把七个职责都接上了真实 HIA 计算，宿主是独立研究程序。另一路使用实际 Agentd 测试发布物、Worker 参数和 CJ04 持久记忆。两条路径还没有合成默认产品。现有数据也不能证明改进器本身会跨代变强，或可在所有任务上超过现有 agent。

- [七类进展、神经科学依据与 HIA 开发顺序](ARCHITECTURE_ZH.md)
- [数学推导、适用条件与反例](THEORY_ZH.md)
- [实验记录、成本与负结果](RESULTS_ZH.md) · [独立复核的 Worker 双父结果](worker_recheck.json)
- [改进器交换、两代搜索与训练分布干预](IMPROVER_ZH.md)
- [正式 V4 九处失败的原始定位、修复与计时](v4/README.md)
- [构建、复算与证据范围](REPRODUCE.md)
- [分支遍历](inventory.json) · [源码与依赖映射](source_map.json) · [公开文献索引](papers.json)

## 本次最影响决策的结果

- 原累计更新有一个真实宿主上的确定反例。64 个消费键产生的原候选会把条件平方误差扩大到 49 倍。带保留代价的整数步在该例重写和读回正确，跨分布时仍需独立验证。
- 在 15,292 次跨书写者决策中，共享学习规则省了 713 次读取，却因少量高损失错误使总损失上升。暂时保留按视图设阈值的普通规则。随后在 [MNIST 的 40,000 次决策](RESULTS_ZH.md) 上预先检验了最高票为 6 时的分化规则，改善未通过。使用 500 张新域图校准简单阈值更有效。
- 相同预算下，加入短暂反转训练情景可使第二代合成任务误差下降 0.012419。32 个配对种子全部同向。单纯递归展开没有独立增益。
- 正式 V4 因预算终止。8 个最小二乘基线还同时受到读写字段不一致的影响。候选补丁已通过 512 行合成数据和原生特征计算，正式独立评估仍未完成。

## 一、先弄清系统已经做到了哪一步

| 问题 | 可复核的结论 | 直接影响 |
|---|---|---|
| Cell 能作为基本单位吗 | 独立的作用域、参数版本、状态、输入、转移、消费和恢复已有多条可执行路径。外部效果和认定事实的权力留在宿主 | 以可恢复的有状态决策为基本单位，避免给每个细胞配置完整 agent、工具账户、数据库和优化器 |
| 更新是否会累积成进步 | 真实记忆链路里，64 次合法消费使一个固定步长候选的条件平方误差达到父版本的 49 倍。新整数步在该例恢复目标值 | 先修正累计步长、版本信用和迟到结果归属。不能用更新次数代理学习质量 |
| 是否需要七类 | 七类覆盖感知、记忆、预测、控制、执行、验证和学习。新原生程序能把它们接成一次有费用的决策 | 先明确职责，允许共享计算。物理分化要证明不同状态需要不同动作，且收益足以支付路由、通信和恢复 |
| 当前架构能否承受高灵活度 | 有可复用的不可变工件、作用域、日志、回执、采用与回滚机制。默认运行路径仍与具体内核和手工分支紧耦合 | 局部重构状态编码、实际读集、选择和发布接口，保留可运行旧路径与独立回退 |
| 能否确认 RSI | 合成正例发生了采用和下一代使用。真实跨书写者数据两轮均保持原规则。另一个合成实验中改进器参数连续两次改变，结果与等预算展开程序完全相同，弱于简单条件规则 | 将改进器从固定的有限搜索空间扩展为可替换、可回滚的对象，在相同底座上交叉检验其产出的后代 |

## 二、仓库覆盖及版本边界

本次按 **全部分支尖端的树结构 → 主线及记忆候选的指定语言源码 → 关键调用链人工阅读 → 编译、调用和复算** 四层审计。一个分支名可能与另一个分支指向相同提交，提交也可能共用同一棵树。以下数字不能相加理解为独立实现数。

| 层面 | 本次覆盖 |
|---|---|
| 冻结的远端分支 | [refs.tsv.gz](refs.tsv.gz) 记录 5,894 个分支，5,868 个独立尖端提交，5,832 棵不同根树。递归读取 91,785 个不同 Git 树对象，见到 301,777 个不同叶对象 ID |
| 语言分布 | 5,891 个尖端含 Rust，501 个含 `.hia` 或 `.hepta`。326 个含 `joint_module_roles.json`，1 个含 `cell_mem_credit_owner.rs`，冻结时没有同时含这两个确切文件名的尖端。只作集成线索，重命名或其他实现不能由此排除 |
| [主线取样](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fd736034772fe27e3b7717aca8883909eea30843) | 18,340 个路径。逐文件核对 6,970 个 Rust、1,748 个 Python、717 个 TypeScript、13 个 HIA 文件。Rust 含 2,708,249 个物理行，49 个 Hepta crate 内有 1,542 份 Rust 源，解析到 157 条包内普通依赖关系 |
| [当前研究基座](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/daf747f89c32a3937db88c599522ef5842b191f0) | 18,511 个路径。核对 7,094 个 Rust、1,752 个 Python、717 个 TypeScript、13 个 HIA 文件。49 个 Hepta crate 内有 1,666 份 Rust 源、159 条普通依赖关系。相对主线 `codex-rs` 有 172 条变更路径 |
| [HIA 集成线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8c1456bad6b6169c68591fece26f2da111d82b06/hia) | 19,943 个路径、140 个 HIA 文件，`joint_module_roles.json` 列 116 项，其中 111 个选择启用项、5 个参考实现。清单不等于安装运行结果 |
| [主线后续变化](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c85ff8b89a7111f5deb37e0c42434ab78dac2026) | 复查发现 80 个发布和隐私路径变动，`codex-rs` 与上述四类源码无变动。研究分支已跟随当前主线的公开证据树，未重建被撤回材料。原始分支快照继续保留采样时点 |

[清点程序](inventory.py) 遍历每个可见尖端的树，未遍历每个历史版本的全文。[源码程序](source_map.py) 读取相应文件并核对 Git 对象，解析 Cargo 普通依赖，按编程语言和符号引用统计，包含条件编译和注释。对关键模块作语义检查，未把批量统计报告成全部代码逐行人工复审。第三方二进制、私有材料、已撤回数据和正式终评数据不属于这次内容复核。

### 主线和候选的差别在哪里

1. [主线角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-types/src/cell_role.rs) 的 11 个角色已有明确语义。两份源码中 `CellRoleV1`、`CellDefinitionV2` 和 `CellStepReceiptV1` 分别出现在 14、2、2 份 Rust 文件里，直接命中均限于 `hepta-types`。目前缺少可由运行轨迹验证的通用角色分派。
2. [主线 Agentd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-agentd/src/intelligence_product.rs) 的 `collect_neural_signal` 调用 `sparse_tick` 后以 `(_, receipt)` 接收结果，在这个调用点没有接管下一 checkpoint。[候选 Agentd](../../codex-rs/hepta-agentd/src/intelligence_product.rs) 已有可配置的托管执行，区分 Sparse、MemPair 与组合消费，核验实际输入和作用域；原先的分支仍在。`CellOwnerJournalV1` 在 Agentd 的引用从 0 份变为 5 份。
3. [MEM 信用所有者](../../codex-rs/hepta-neuron/src/cell_mem_credit_owner.rs) 在候选的 6 份 Neuron 源中被直接引用。本次示例把它与真实测试发布物、读取器和三种 HIA ABI 接通。[序列桥](../../codex-rs/hepta-infer-worker-host/CELL_SEQUENCE_BRIDGE_V1.md) 的一个配置仍将标量投影到单坐标，`prediction=0`。部署原始多模态编码器仍有独立的工程工作。
4. [分裂执行器](../../codex-rs/hepta-agentd/CELL_SPLIT_OWNER.md) 需要实际发布、迁移、评估和最终用途适配。历史的 10 维到两个 5 维安装实验支持有限迁移，尚不能得出默认进程会按收益自主分裂。
5. [学习迭代代码](../../codex-rs/hepta-learning-artifacts/src/) 中 `LearningIterationCoordinatorV1` 的直接命中全部在该包。检验正式闭环要从普通任务起点跟踪到下一代用户任务，连接独立评估的实际结果，不能用局部函数存在代替。

## 三、怎样判断是否真正自我改进

令 $I$ 表示改进器，包括更新规则、提出结构的方法、搜索与预算分配。$B$ 是接受改进的模型和初始状态。以相同开发输入、相同总预算及独立未来任务定义

$$
 J(I,B)=E[U(\operatorname{Train}(I,B,D),E_{\rm fresh})]-C_{\rm full}.
$$

$C_{\rm full}$ 包含获得反馈、试错、比较所有候选、推理、缓存、验证、失败恢复和实际采用费用。若效用中已经计过某一费用，就不重复扣减。相同底座上的关键对比为 $J(I_{g+1},B)-J(I_g,B)$。只观察 $J(I_{g+1},B_{g+1})$ 上升，无法区分改进器、底座、更多信息和额外搜索造成的变化。

| 对照 | 固定什么 | 要回答的问题 |
|---|---|---|
| 同一底座交换新旧改进器 | 任务、反馈、预算与初始权重 | 新规则本身能否产生更好的后代 |
| 同一改进器交换新旧底座 | 搜索空间与成本 | 已有参数和表征进步占多少 |
| 固定规则重训、最优档案选择、单 agent 配工具、协调式多 agent | 同模型能力、工具权限、可用观测、终评者与资源上限 | 收益能否超过强替代实现 |
| 反馈打乱、冻结、无效候选、劣化更新与正确保留 | 样本和接口 | 是否利用了真实因果反馈，是否能拒绝负迁移 |
| 至少连续两次改进器变更，再换独立任务家族 | 不重置历史和成本账，评测者在变更权限之外 | 是否形成递归、是否能迁移、能否回退并恢复 |

这里的代数下限用于初筛。每代都要保留父候选和失败记录，独立决定通过条件。即使通过也只能主张在冻结的任务和预算分布上改善。对于任意策略，若允许相同观测对应相反奖励，就能构造令其中一个动作占优的两个环境。不存在从这批实验推出对全部环境严格占优的逻辑路径。值得争取的目标是**跨任务的同预算净效用、可迁移的改进器和对恶化的可靠拒绝**。

## 四、行动判断

先把普通任务经过的状态、动作费、实际消费、独立评分和下一代使用放进同一条记录，再让学习规则逐步接管可撤销的决定。当前可以继续做局部 HIA 优化、真实宿主接线和对照实验。暂不把七个职责分别部署成七个模型，也不替换默认选择策略。

版本入口为 [#8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)、[#8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795)、[#8667](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8667)、[#8796](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8796) 与 [#8781 的第二十版记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5af22bba0bf244889079456fb9ccd7733bee38c8/research/cell_system_audit_20261223/AUDIT_ZH.md)。另见 [V4 失败和收集终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3fd371a34996e00d1cee410fcbfaaa937ac1693d/research/cell_system_audit_20261223/learn_a4_b2_formal_v4_terminal_v1/README_ZH.md)。本分支不改变产品默认行为。
