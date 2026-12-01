# Renewal 状态、事件语义与 B49 修复：证据范围整合

## 当前结论与执行边界

当前证据支持“模型内 deadline 概率可由合法状态信息计算”和“特定 oracle 终止方向干预可改善历史有限 DAG”；它尚未支持“只修改 B49 已把这个干预编译成通过真实策略门的权重修复”，也没有把研究 DAG 的 NDU 变成真实交易收益。

本记录只整合已经保存的源码与结果，不导入模型、不执行 encoder、头、图、DP、求解器或新世界。**新 fit53 B49 有限证书筛查只执行过一次：已完整观察外层退出码 0 和 wait4 终态，但原 RESULT、内层 owner、ZIP 尚未独立读回，科学结论保持 UNREAD。** 本文既不宣布排除，也不宣布没有排除；不会重放该请求。原观察保存于 [PUBLIC_STATUS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93d6083db1c89f388f7ef5a2f0815296b280e10a/qualification/wsp_fit53_b49_finite_screen_20261201/evidence/actual_20261201_v1/PUBLIC_STATUS.json)。

以下逐项区分真实 checkpoint 诊断、公开制造机制、源码推论、数值提案和实际权重结果。

## 一、参数与接口映射

| 对象 | 该 Renewal checkpoint 中的实际位置 | 是否是本轮可编辑 tensor | 不能从名称推出的结论 |
|---|---|---|---|
| State / sensor history | 43 维 public features、合法 observation history、pending/broken/charges、33 维过滤 mass 和 9 维 bank | 在 B49 研究中全部固定 | 同一 current mass 不代表整个 public/H49 输入相同 |
| First-Passage | 一个与 endpoint 不同的路径事件；原 bank 预测 endpoint | 没有独立的 learned “First-Passage tensor” | 将 bank 改为 first-hit 是目标/状态接口改变，不能自动称为权重修复 |
| Endogenous reset | 原 33 态 CTMC 的 boundary/refractory 到 interior 的恢复转移 | B49 研究不修改转移表或生成器 | 原模型并非完全缺少 reset 动力学 |
| REPAIR | 传感器 broken 状态、费用及下一步 READ 合法性 | 不是对潜在物理状态发出的 reset tensor | REPAIR 不能仅凭名称等同 commanded physical reset |
| Belief | H49 上的一行 49 个仿射权重 B49；H49 为 48 个 tanh 输出加 bias | 强 B49 研究唯一自由部分 | 合法 Bayes 概率在输入中可计算，不保证固定 H49 后线性可恢复 |
| ContinuationQ | WAIT、READ、REPAIR 各 49 个权重，共 Q147 | 强 B49 研究逐字保护 | Q147 不是两个 Call/Put head |
| 两个终止提交分数 | 从同一个 Belief 概率产生的 SUBMIT_0 / SUBMIT_1；STOP 为 0 | 没有两行独立 learned Call/Put tensor | 对称分类 utility 不是已绑定的金融期权价格、收益或下单接口 |

原接口为 43 + 33 + 9 = 85 输入，经过 48 单元 tanh 得到 H49，再读出三项 Q 与一项 Belief logit。原 strict F64 路径为

\[
z = \operatorname{readout}(H,\beta),\quad
p=\operatorname{fl}\!\left(1/(1+\exp(-\operatorname{clip}(z,-700,700)))\right),
\]

六分数顺序是 \([0,Q_{\rm WAIT},Q_{\rm READ},Q_{\rm REPAIR},1-2p,2p-1]\)，随后按 legal mask 取最低索引的最大分数。实数中的 \(\pm\tanh(z/2)\) 是推导记号，不能替代这条完整浮点操作序。来源：[原 strict_scores](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py)、[原任务语义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py)。

## 二、33mass：合法模型内 posterior 已在输入路径中

对原 current-at-due、deadline6 任务，33 维 mass 是 checkpoint 所声明的 31 个内部格点和两个 refractory 状态，在合法已观察历史条件下的当前过滤分布。它来自公开先验、公开时长/drive、已完成的传感器观察及 checkpoint 内 transition/confusion；没有把 evaluator 的未来标签或 graph.posterior 作为表示输入。传感器失败在该任务中独立于潜在状态，因此这里的缺失观察不需要隐藏状态相关的额外似然。换成另一丢包机制时必须重证此点。

当前 mass 的正侧和一般只是当前时刻的 sign 概率。原 bank 已把它沿已知未来转移传播至 deadline6；第三个 horizon 的中间 threshold 项 **bank[7]**，对应 85 维输入的零基索引 **83**，就是声明模型内的到期正侧概率。原 OwnTableLaw oracle 使用同一 checkpoint 表与 confusion，所以两者在同模型、合法历史和实数算术下表达相同条件概率。

这项信息的可计算性已有历史实现：原 planning.WorldPolicy.feature 返回 H49 和 bank[7]，structural="P" 已将它接入 Belief/终止读出。不能把复用这个结构化 readout 再称为首次发现 Bayes 修复。完整静审和八源 pin 见 [MASS_OBSERVABILITY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14bd60f861108cc5a00feea3b7690bfd06883754/qualification/wsp_renewal_mass_observability_20261201/MASS_OBSERVABILITY_ZH.md)。

仍有四个明确边界：

1. **模型内概率不等于外部真实后验。** 有限 checkpoint 的 transition/confusion 正确性是条件，未校准的真实环境不自动满足。
2. **实数函数相同不等于 F64 word 相同。** bank 使用完整 mass 与 threshold mask 的乘加，Oracle 使用正坐标子集归约；原 checked arithmetic 不会把两个不同求和顺序变成同一序列。
3. **输入可观察不等于固定表示可线性读出。** bank[7] 在压缩前可用；只允许 B49 线性编辑时，仍需固定 H49 上的可表示性、半径及真实 F64 策略验收。没有发现同 H 冲突也不等于存在球内线性解。
4. **使用完整概率会改变 confidence。** 更准的终止概率可以改变终止与 continuation 的相对排序；不能据概率误差下降推出 NDU 不降。

指数恢复的无记忆性让两个 refractory 模式足以描述这里的当前有限 Markov 模型，但该当前状态分布不自动保存 first-ever-hit、reset 次数或任意 refractory age 的联合历史。

## 三、First-Passage / Reset：已经做过哪些真实诊断

### 3.1 旧五 checkpoint 诊断确实已完成

PR4840 的原 [RESULTS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) 与最终 [independent_semantic_review_r3/REVIEW.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/independent_semantic_review_r3/REVIEW.json) 已逐源核对：

- 五个 checkpoint 各 64 个原 TRAIN schedule，**合计 320**；每个 schedule 的 3 horizons × 3 thresholds，共 **2,880** 项 endpoint/strict-first-hit 比较。不是五组各 320 世界，也不是所有可达状态。
- 60 个存储 generator/transition 对、300 个独立数值 transition 比较；最终 r3 的最大原分区误差为 \(1.3145040611561853\times10^{-13}\)。这些是冻结容差下的数值诊断，不是向外舍入的连续扩散证明。
- 所有 2,880 项差异超过原报告阈值 \(2\times10^{-8}\)。例如 deadline6、threshold0 的 endpoint 均值为 0.49506464585775756，first-hit 为 0.8880236537283983；后者包含起点已命中的 0.5 原子。这个差异不能全部归因于 reset。
- 同 tick 的 **320 项 WAIT/REPAIR 对照**具有完全相同的 latent mass 和 bank；Q、Belief 和 READ 合法性可以改变。r3 记录 320 项 Q 差异、320 项 Belief 差异和 320 项 READ 重新开放。这是传感器状态/费用作用路径的真实诊断，不是潜在物理状态 reset。
- 原 generator 中已经有 boundary 到 interior 的恢复；deadline6 的原描述性均值包括预计 reset departures 0.44071239972323556。它不是观测到的真实市场 reset，也不是一个策略修复结果。

原严格阈值的补集是 \(X_T\le K\)，不是 \(X_T<K\)。原 threshold0、deadline6 的平均 equality mass 为 0.041023770833517215。两个 first-exit cause 还须加上 survival 才归一；不能拿互为补集的 endpoint 二分类公式替代两侧 first-hit。

这批结果已经否定“First-Passage/Reset 完全没做过诊断”的笼统说法。但它没有编辑 checkpoint，没有证明任务原本就应是 first-passage，没有提供新样本 NDU 效力。原 worker 和早期 reviewer 的失败仍在原目录；最终语义结论取 r3，不能用 failed root REVIEW.json 覆盖它。

### 3.2 新公开事件记忆机制也已完成，但接口不同

新机制底层物理过程仍是两态 CTMC

\[
Q=\begin{pmatrix}-1&1\\1&-1\end{pmatrix},
\quad X_0=0,\quad s=\log 2,\quad t=2\log 2.
\]

它另外采用三态联合过滤 schema \((\mathrm{unhit0},\mathrm{hit0},\mathrm{hit1})\) 来记忆 ever-hit。两态物理链与三态事件过滤器是两个层次，都不等于原 33mass/85/H49 checkpoint。

其联合状态与信息界的推导见同冻结源的 [THEORY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07d7732429b878119355d04bab799d2d10bb2190/qualification/wsp_first_hit_memory_rust_20261201/THEORY.md)。实际源是 **07d7732429b878119355d04bab799d2d10bb2190**；**ac1b753...** 是独立完整读回证据，不能误写成科学执行源码。原 [PROTOCOL.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/07d7732429b878119355d04bab799d2d10bb2190/qualification/wsp_first_hit_memory_rust_20261201/PROTOCOL.json) 冻结 checked i128 有理运算、两项费用、三个固定线性读出与 40 个有限策略期望；[FINAL_SUMMARY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ac1b753ac684f000e21888a6d8df5f5aaf17204f/qualification/wsp_first_hit_memory_rust_20261201/evidence/independent_archive_readback_20261201/FINAL_SUMMARY.json) 记录一次官方执行及 6 个外层、24 个内层成员完整读回。原 ZIP 的全部字节后来在 [完整保存清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fdb9465705c350a9b8116acf426f3d7f5bfa6427/qualification/wsp_first_hit_memory_rust_20261201/evidence/public_artifact_original_20261201/ARTIFACT.json) 独立保存，没有重跑机制。

在同初始条件下，历史 \((X_s,X_t)=(0,0)\) 与 \((1,0)\) 的最终 current state 都是 0，但 ever-hit posterior 分别为 \(9/25\) 和 1；仅按 \(X_t=0\) 合并时为 \(9/17\)。因此当前状态后验可以丢失路径事件信息。该公开有限例中：

| 费用 | ENDPOINT_READOUT 选后净值 | COLLAPSED_READOUT_EDIT 选后净值 | JOINT_EVENT_LINEAR 选后净值 |
|---|---:|---:|---:|
| \(1/8\) | \(7/16\)，SKIP | \(1/2\)，SKIP | \(19/32\)，READ |
| \(1/4\) | \(7/16\)，SKIP | \(1/2\)，SKIP | \(1/2\)，SKIP |

联合历史的 READ gross 为 \(23/32\)，仅 current-state 信息的 gross 上限为 \(1/2\)，信息差为 \(7/32\)。费用为 \(1/4\) 时仍选择 SKIP，不能把 gross 信息差直接称为净收益。新增 schema 上的三态 readout \((-1,+1,+1)\) 是显式解析线性模块；不是把原 H49 的 B49 改好。

原 Python/SciPy 机制协议仍 NOT_RUN；这次完成的是独立 Rust 机制。原 checkpoint 读取、梯度、随机样本均为 0。它不给出“原 H49 缺少同样历史”的结论；原 H49 还依赖其他 public/history 特征，必须以相同完整可观察输入与目标身份另行证明。

## 四、SIGN / CONF 与强 B49 的目标不是同一个集合

### 4.1 已有 SIGN 正例是 oracle 干预，不是共享权重成功

原 160 世界 factorial 的 [完整实际摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8036d6cafafe86ce1dd02b1698c6ccc41b0e4fc0/qualification/wsp_renewal_posterior_factorial_20261130/evidence/actual_20261130/ACTUAL_SUMMARY.json) 保留以下严格 F64 词结果：

| 干预 | 均值 | 比 KEEP 低的世界数 |
|---|---:|---:|
| KEEP | 0.2377466527289763 | — |
| SIGN | 0.2383131793284697 | 0 / 160 |
| CONF | 0.23735753747879315 | 24 / 160 |
| FULL | 0.23831429802046555 | 21 / 160 |

SIGN 按 graph 参考的终止期望奖励方向交换原两个 terminal score，保留原幅度及 continuation 比较类别；它不重新训练共享头，也不凭终止实数 logit 写一个新的 B49。其标签是声明模型的 oracle 条件期望，不是部署时已取得的未来实际类别。表中均值为历史池描述，不是 fresh 泛化或交易证据。

CONF/FULL 的负世界说明方向与幅度必须分开：即使 full posterior 对该模型的终止概率更准确，改幅度后会改变 READ/WAIT/REPAIR 与提交的比较。置信度校准不自动等于策略改进。

### 4.2 原强 B49 提案已经尝试过，五父都是实现上限弃权

强版要求在所有原 32 图、所有相关状态保持原 continuation 类与动作，并使每个旧 terminal 状态选到最佳期望终止奖励。这比“只翻有访问概率的一个错误提交且不伤害其他状态”强；它还可要求原 STOP 变成有益提交，而原 SIGN 干预保持 STOP。固定 margin 也比只保持最终动作的必要条件更强。

旧实际 [SCIENTIFIC_RESULT.original.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5598c8ebd6adaa8c6b535d537626d69d2ea649b6/qualification/wsp_renewal_b49_actual_results_20261130/SCIENTIFIC_RESULT.original.json) 的五项原因一致：

| fit | 约束行数 | 弃权时 active 行数 | 原精确依赖 fallback cap | 返回候选 / 新 head / DP |
|---|---:|---:|---:|---|
| 11 | 17,096 | 49 | 16 | 0 / 0 / 0 |
| 23 | 18,030 | 49 | 16 | 0 / 0 / 0 |
| 37 | 21,738 | 49 | 16 | 0 / 0 / 0 |
| 53 | 19,060 | 49 | 16 | 0 / 0 / 0 |
| 71 | 19,936 | 49 | 16 | 0 / 0 / 0 |

精确原错误为 dependent-row exact fallback support cap；guard 先于 fallback attempt 计数，所以五父该计数均 0。它不是证实不可行，不是逐个排尽了所有有益 terminal 方向，也不是已有有效 Farkas λ。保存了 RHS 与 scalar traces，但没有返回 λ、完整 active indices 或候选。浮点 trace 的 primal/dual/gap 不能直接升级为精确半径证书。完整旧证据审计见 [8406727...](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8406727491b06d31fd5d21a9419a663bc6e4561c/qualification/wsp_b49_saved_evidence_audit_20261201/EVIDENCE_INDEX.json)；具体源与结果以本文件旁 EVIDENCE.json 的精确映射为准。

原 [belief_cell.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f6146c05933447b62cc83e9686bdec146460a8f/qualification/wsp_renewal_b49_class_20261130/belief_cell.py) 保存的是

\[
A\,\Delta B\ge b,\qquad
A_i=s_iH_i,\qquad
b_i=\operatorname{ceil}_{64}
\bigl(\ell_i-s_i\langle H_i,B_0\rangle_{\mathbb Q}\bigr),
\]

而不是 \(AB\ge b\)。原半径为 \(R_0^2=\|Q_{147,0}\|^2/4\)，Q147 与全部非头字被保护；所以 B49 后验球检查等价于 \(\|\Delta B\|^2\le R_0^2\)。

原 continuation 有 \(0<m<1\) 时用两侧 slab，\(m\ge1\) 时自动保留；原 terminal 若 \(m\ge1\) 会因“较早索引 continuation 不可能被有界终止分数击败”拒绝。原阈值使用两次 log1p，固定 margin 为表示值 \(10^{-8}\)，RHS 再向上舍入。这是一个记录过的 affine proxy，不是已证足够的完整 F64 exp/clip/argmax 外包。固定 margin、饱和与 strict tie 的限制必须与“终止方向本身不可实现”分开。

更弱 safe-cell/一次 L-infinity 提案已有源码及制造控制；其已保留 actual adapter 状态仍为 DRAFT/NOT_RUN。它不是此次筛查的新方法，也没有可借来升级为原件 B49 成功的结果。

## 五、这一次有限证书筛查能回答什么

已冻结 family 仅在原 fit53 的 19,060 行、原 RHS/行顺序和原 Q147 半径上执行一次，只读认证来源后检查：

- support1：对正 RHS，以精确平方比较单行所需最小半径与 \(R_0\)；
- support2：对 exact H-word 同组、相反 sign 的固定极值行，用 \(\lambda=(1,1)\) 检查正 RHS 和形成的 Farkas 排除；
- 仅在原真实期望奖励非零且相反、终止 mask 和旧 terminal 类均已认证时，另给有限的同 H 语义冲突分类。

所有行身份不完整即拒绝，原 logit threshold、margin、H、图、DP、solver 都不重算。该 family 的 NO_EXCLUSION 仍不等于可行；原 toy 中的 support3 反例专门保证这个边界。

**当前只能报告执行观察，不能报告上述检查的结果。**

| 层 | 已有事实 | 尚未读回 |
|---|---|---|
| 两项新公开 toy | 一次 2/2 PASS，原完整 result/log 已保存 | 无须重跑 |
| 唯一原件筛查 | 外部 wait4 观察 owner exit 0、direct reaped | 内层 P_ALL/process/owner 原回执 |
| 实际费用 | whole waited CPU 2.672045 秒；wall 2.677323317 秒；observer CPU 前缀 0.047616924 秒单列 | 最终 observer 尾费、独立读回和保存费用 |
| 科学结果 | UNREAD | 原 RESULT、认证清单、所有证书/无排除/失败前缀及 ZIP |
| 允许结论 | 该唯一请求确有外层终态观察 | 没有任何新球排除、Farkas、semantic alias、可行或质量结论 |

CPU 为包含被等待后代的外层累计观察，不能再和内层数值相加。工具观察值不是原文件字节；先前保留的 stdout 不冒充原 EXTERNAL_WAIT 文件 SHA。环境恢复后只读回现有结果、owner 和完整归档；不换主机重算、不更改 cap、不重发原请求。

## 六、最小剩余依赖与不能跨越的结论

| 结论目标 | 已有前提 | 最小未关闭项 |
|---|---|---|
| 固定 fit53 strong affine proxy 的有限排除 | 原输入完整恢复、6 源冻结、2 toy 一次通过、唯一外层终态 | 只读既有 RESULT/owner/ZIP 并核整件来源；不得以 exit 0 推断答案 |
| 原终止类别的语义不相容 | 原 H/terminal/mask/cache 来源可认证 | 必须有满足完整语义前提的真实 witness；一般 proxy Farkas 不替代它 |
| 固定 H49、共享 B49、原球内实际修复 | 原真实 strict 路径与保护合同存在 | 需要具体 serialized 候选通过全部真实 F64 类别/动作、occupancy/expense/value 门；当前无此返回候选 |
| 复用合法 bank 概率的结构化策略 | 原 bank[7] 与历史 P 路径已存在 | 承认程序族改变并核数值与实际效力，不能称 B49-only 修复或首次方法 |
| 旧 checkpoint 的 first-hit 历史修复 | 已有 endpoint/first-hit 诊断和独立公开事件反例 | 固定新目标/联合状态及真实 checkpoint 接口；不能从公开反例推原 H49 缺陷 |
| Fresh 或真实 live 收益 | 仅有有限 own-law 研究结果 | 独立质量、数据可用性与真实 wrapper 身份均需各自证据；研究算子或本证书不会自动关闭这些门 |

顺序是：**先恢复这次已完成调用的原结果，再按它实际支持的 proxy / semantic / F64 层报告。** 即使随后某层排除成立，也只能排除相应固定族；没有排除则保留“不确定”，不把数值弃权、有限筛查空集或解析信息可用性包装成部署成功。

---

本记录的 Git 读取与文本哈希是证据整理，不是新实验。新增 encoder / head / graph / DP / solver / entropy / scientific retry 均为 0。没有发布私有数组、输入定位符、账户或 host 路径。
