# V3 继承限额修正说明

V2 已唯一实际失败于 preexec，完整原始 unknown 标志、claim和成本保留。依据同版本 CPython error-pipe 静审，派生 target entry/worker 执行数为0；不以缺少文件单独推断。新 V3 是显式独立请求，旧 key 不重投。九个科学模块、entry、十二原输入、十节点/全比较/安全集/BFS均逐字不变；仅 child CPU 20/21→7/8，worker合作CPU18→6，父8/10与所有其他上限不提高。父封套新增继承hard限额和优先级/affinity的纯元数据门，并绑定九件原失败/静审依据。原CPU成本保留为0.001117秒子 rusage；不将本次新资格称为对旧已完成数学的重跑。

原目标算法仍尚未执行；更严预算是否足够未知。下面是保留原数学方法、仅修正资源数字的完整正文。历史V2方法另存 history/METHOD_V2_ORIGINAL_ZH.md。

# 固定原策略目录的精确 DAG 核、增量资格与 Bellman 安全动作

## 1. 当前状态与真实输入

本文件与同目录新源码是一个独立的 source-only 准备。尚未导入目标模块、解析保存价值为 Fraction、执行 min/max 递推、BFS、测试、Actor、native head、优化器或模型。唯一实际数据工作是普通文件复制、全字节 SHA256 核对以及 JSON 字段形状读取。原 Q147 区间规划器 V1 原字保留；本次不改变其算法或任何旧实验结果。

本次域明确为 `finite_saved_policy_catalog`。原 `reference_r3`、`native_final`、`adam_final` 三条完整保存策略来自不同 checkpoint；它们不是某一 Q 坐标的两个端点，也不能套用 Family56、F32 秩或单调 head 假设。新核接收完整合法动作集合，最多六个动作；没有 Q/B/Reset 参数、checkpoint 改写或 first-legal 求值接口。

固定唯一世界为 `old33_08_train_07`，原 case ordinal 8，319 个状态，root 0，原 `old33` / `original49` / `train` 身份。两条 law 是同一原 world 内保存的 `independent` 与 `learned`；名称 learned 不意味着为本次策略重新构造 own-law。

十二个原始文件总计 72,463 B，包含一个完整 raw world、原 selected-subset manifest、三条 319 B actions、六个完整 exact VALUES 与原 case summary。每件全字节 pins 已列于 `provenance/BYTE_COPY_INPUT_READBACK.json`，并与根节点恢复的 `ORIGINAL_INPUT_SELECTION.json` 对齐。原完整177结果包 SHA 为 `5ac814cec5b5787d5507f1a370073467d17d72f3633a77bd461c3d8ada0fa291`；world 的原来源链另保留原外层 packet / archive / selected-originals / member 身份。

六条原 VALUES 是独立比较目标，每条含319个规范 Fraction 字符串及 arm/law/case/root 标识。新程序不会调用原 `evaluate` 重建它们，也不使用 summary 中已保存的数值结果挑选节点、动作、预算或目标。Adam 的身份界限是原177 producer 的 arm 标签加完整 action/value pins；本次不重新读取三个模型的权重，不能称为新增 checkpoint 身份验收。

## 2. 从原 law 到精确算子

逐字复用原 `frozen_value_core.py`，4,912 B，SHA `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314`。其 `prepare_law` 先核完整 mask、状态时钟、合法连续动作边行以及原 F64 数值，再以 exact Fraction 做每行 raw mass 归一化。若 raw mass 为 m、行和为 R，则 p=m/R；R 必须严格正。归一化发生在 `prepare_law`，随后 `_row` 直接消费 p，不再次归一化。

对状态 s、合法动作 a 和后继值向量 v，固定算子为

\[
 B_{\ell,s,a}(v)=
 \begin{cases}
 r_{\ell,s,a},&a\in\{0,4,5\},\\
 \sum_{e=(p,j,f)}p\,[v_j-f],&a\in\{1,2,3\}.
 \end{cases}
\]

所有 p 非负，fee 非负；即使 v 为负，算子对每个后继值仍单调。零质量边仍在原始 law 身份和扫描计数中，只在依赖与可达图中省去。完整边必须满足 j>s、tick(j)=tick(s)+1。所有状态都验证，包含根不可达状态。

`PreparedFixedLaw.identity` 同时绑定 domain/world/case、law 名、完整 raw-law 派生 SHA 和原归一化源码 SHA。两条 law 拥有独立缓存；同一个 state index 不允许跨 law 或跨世界复用。

## 3. 通用动作包围域及十个预定节点

对于保存策略子目录 C，定义

\[
 A_C(s)=\{\pi(s):\pi\in C\}.
\]

此集合非空、合法、去重并按动作编号排序。通用核只依赖这些集合和同一有限 DAG；它不假设这些局部选择能由某组共享神经权重同时实现。

每条 law 的固定五节点树如下，两条 law 共十个 bounds：

| 节点 | 直接父节点 | 保存策略成员 |
|---|---|---|
| catalog_all | 无 | R3、native、Adam |
| pair_r3_native | catalog_all | R3、native |
| singleton_r3 | pair_r3_native | R3 |
| singleton_native | pair_r3_native | native |
| singleton_adam | catalog_all | Adam |

所有节点、父子关系、成员与遍历顺序在协议中固定。子目录严格变小不要求每个状态的允许动作集合严格变小；若局部动作相同，该状态不在变化集合中。

原 Q-only 封套未来可以调用同类动作包围核，但仍须独立提供自身的端点单调性、完整 checkpoint 承诺、F32 可行域及各项硬门。当前资格只覆盖表中真实有限目录，不能升级为 Q 区间、全部95族、B49、NDU 或部署资格。

## 4. 完整上下界与包含证明

按状态编号从大到小定义

\[
 L_C(s)=\min_{a\in A_C(s)}B_{\ell,s,a}(L_C),\qquad
 U_C(s)=\max_{a\in A_C(s)}B_{\ell,s,a}(U_C).
\]

若任意策略在每个状态选择 A_C(s) 中的动作，则由 DAG 逆序归纳得到

\[
 L_C(s)\le V_{\pi,\ell}(s)\le U_C(s).
\]

归纳步骤使用 p≥0，因此所有后继下界代入后给出该动作下界，后继上界给出上界，再取动作 min/max。该包围允许跨状态混合不同目录成员，通常比仅三条完整策略更宽；它是合法外包围，不声称目录中真的存在达到每个逐态极值的同一策略，更不声称某 checkpoint 可实现这些极值。

若子节点 D 满足每态 A_D(s)⊆A_C(s)，同一归纳还给出

\[
 L_C(s)\le L_D(s)\le U_D(s)\le U_C(s).
\]

当 D 为单策略目录时，每态仅一个动作，L_D=U_D=V_D。三个 singleton 对两条 law 的全部319行都与原保存的六条 VALUES 比较。这是独立的逐态精确 gold 检查，而不是把新实现输出当作自己的期望值。

## 5. 父允许动作图与增量等价

在父节点 C 建图：只要存在 a∈A_C(s) 且其原边 p>0，就包含 s→j。令 D_0 为子节点相对父节点动作集合发生变化的状态集合，令 R 为 D_0 加上此完整父图中的所有反向祖先。

只在 R 上按逆拓扑顺序重算子节点 min/max，其余值保持父缓存。若 s 不在 R，它自己的动作集合未变，而且所有可能影响它的父允许正质量路径都未触及 D_0。对拓扑顺序归纳，所有它需要的后继值与父值相同，故它的子值也相同。因此该增量结果逐字表示同一个精确有理数结果，等于完整子域递推。

必须使用全部 parent-allowed 正边，而不能使用某一保存策略的可达图，也不能只用 child-allowed 边。新源码 `build_reverse_graph` 明确扫描全部允许连续动作；重复边在计数后取并集。完成一次子更新后重建完整子允许图，以备下一个子节点。这部分当前仍是全图扫描，不能据祖先局部重算宣称总耗时下降。

父缓存为不可变 tuple。子更新先复制到局部列表，全部行完成后才提交 `BoundState`；失败不会污染兄弟或父节点。祖先集合、变化集合、完整 lower/upper、完整反向图和每行检查都会保存。

## 6. 资格检查与坏结果保留

每个节点检查其所有成员的完整原保存 V 是否在 L/U 中，含不可达状态。每个子节点对每一行检查父下界≤子下界及子上界≤父上界。每个 singleton 额外分别检查 L=gold 与 U=gold。数值比较失败会完整记录行号、原值、计算值与关系，并继续其他结构上有效的固定比较；类型、图、预算或 I/O 失败则保留已完成节点与原始前缀。

`catalog_worker` 的结果只能说明新核在这十个固定域上的实际资格。旧三模型的原46686拒绝、质量损失、历史 law 差异等不会被覆盖。原保存三策略并非因此获得新采用资格。本次无新 policy、checkpoint、优化器、head、Actor、训练或旧 `evaluate` 调用。

十次 bounds 是新的精确 DAG 递推工作，不能因为不调用原 `evaluate` 而把 DP 成本写成零。完整输出同时保留新递推、law 准备、Fraction 解析、全部比较、BFS 和 I/O 成本。

## 7. 从保存 R3 值导出两-law 共同安全动作

对每条 law，先对全部319状态验证保存的 R3 向量满足

\[
 B_{\ell,s,\pi_{R3}(s)}(V_{R3,\ell})=V_{R3,\ell}(s).
\]

这是直接代入，不构造新的 R3 值递推。两条 law 共638个等式全部成立后，才允许输出安全动作。若任一等式失败，安全动作阶段阻断；其余已完成核资格记录保留，整体不能通过。

随后对所有合法动作定义精确 advantage

\[
 a_{\ell}(s,a)=B_{\ell,s,a}(V_{R3,\ell})-V_{R3,\ell}(s),
 \qquad
 S(s)=\{a:\forall\ell,\ a_\ell(s,a)\ge0\}.
\]

原 R3 动作的备份值直接复用已经完成的等式代入结果，其余动作各做一次原 `_row` 代入。完整 backup、advantage、符号与两-law交集逐态保存。由于 R3 等式已经核实，S(s) 必含 R3 原动作。

若未来某合法策略在每态都选择 S(s) 中动作，则 T_π V_R3≥V_R3；由有限 DAG 逆序归纳，在两条固定 law 下所有状态均弱优于保存 R3。这是充分条件，不是必要条件：下游改善可能补偿某个局部负 advantage。输出集合也不证明存在共享权重实现所需联合动作。

本次不挑选 S(s) 中的动作，不构造新策略，不把共同安全动作直接写入生产权重。

## 8. 原三策略的局部见证与可达性

对每条保存策略及每条 law，固定 root 0，仅沿该策略实际选中动作的正质量边做一次 BFS，共六次。所有状态的所选动作 advantage 以及 reachable 标记保存，负项另列为局部见证。零质量边不产生可达性，terminal 动作不展开后继。

这些 BFS 不传播概率、occupancy 或价值；没有额外世界或新策略。即使某个负 advantage 在根正支持闭包中可达，也不能单独断言该策略的最终根价值较差，因为别处正项可以补偿。新程序只报告原局部符号和实际正支持可达性，原完整保存 V 与旧质量结论仍是独立事实。

## 9. 明确计数与有限资源

令 N=319。以下是预先的上限，不是实测结果；实际 counters 由每个操作阶段单独记录。

| 项目 | 上限 |
|---|---:|
| 原保存价值 Fraction 解析 | 6N = 1,914 |
| raw-law 准备 | 2 次 |
| 全 root bounds / 增量 child bounds | 2 / 8 次 |
| bound 状态重算 | 10N = 3,190 |
| min/max 原 `_row` 代入 | 32N = 10,208 |
| R3 Bellman 直接代入 | 2N = 638 |
| 其余合法动作的新代入 | 10N = 3,190 |
| 全部 `_row` 代入合计 | 44N = 14,036 |
| 全部合法动作 advantage 条目 | 12N = 3,828 |
| 保存 V 包含关系比较 | 32N = 10,208 |
| singleton 的两个 gold 等式 | 12N = 3,828 |
| 子节点两个单调关系比较 | 16N = 5,104 |
| BFS 次数 / 顶点访问 | 6 / 6N = 1,914 |
| BFS 原边扫描 | 6N×64 = 122,496 |

动作集合去重和局部缓存会减少实际工作；上限使用 root最多3动作、pair最多2动作、三个singleton各1动作。通用核本身接受最多6个合法动作，但当前十节点合同不会偷偷扩大至其他目录。每条连续动作原边最多64条，所有 edge scan 与 semantic row calls 分开记录。意图计数在操作前递增，已完成节点另记；失败时不能把意图数称为完成数。

源码还限制保存有理数的 numerator/denominator 位数 B。若输入有理数均≤B位，单项 p(v−fee) 的未约分分子/分母最多约3B位；m≤64项求和的保守未约分界为3Bm+ceil(log2m)+1。每个完整 `_row` 输出再次核B位，超过即失败，不扩预算。该分析只给位长上限，不把 rational operation 次数当作恒定位复杂度。

冻结的独立 child 封套：CPU软7秒/硬8秒、wall45秒、AS512MiB；worker合作门CPU6秒/wall40秒；每文件8MiB、worker全输出64MiB。父进程另限CPU8/10秒、wall75秒、AS1GiB，父子CPU上限分别合计15/18秒，单核0、nice15。完整协议、解释器 ELF 身份、父进程与 entry 源码及精确 argv 均由逐字元数据准备绑定，待根节点审阅后才允许唯一实际执行。这里不沿用或扩大任何旧 unknown 云任务，也不承诺此预算必定完成。

## 10. 实现映射、失败语义与后续边界

| 数学/来源要求 | 实际源码 |
|---|---|
| 12原字、319状态、六保存值和真实目录身份 | catalog_domain.py |
| 原 mass 归一化与 `_row` | frozen_value_core.py，原字不改 |
| action envelope、完整 min/max、父图祖先更新 | fixed_law_envelope_core.py |
| 全轴包含、singleton gold、子域单调 | catalog_qualification.py |
| R3代入、全部advantage、共同safe、六BFS | bellman_safe_actions.py |
| 有理位数、语义操作计数、合作时间门 | catalog_contracts.py |
| 固定阶段、原始坏行与失败前缀 | catalog_worker.py、原 value_io.py |

worker 的 `worker_passed` 仅表示其数学阶段。它明确把 entry 与父进程最终源码/输入/解释器/资源读回标为 pending；只有真实后续执行封套全部完成才可能给整体通过。硬超时可能没有 RESULT，父进程应保存原 stream、已完成文件、启动与 wait/rusage，不改写成算法拒绝或成功。任何失败/unknown都不自动重跑。

entry 预加载列明的标准库，再从已经全字节验证的源码内存字节按实际绑定 origin 编译。没有 unbound pycache 放行；正常 SyntaxError 的原源码取文仍限于已经验证的真实 origin。新 audit 约束文件、子进程、网络与动态库等 Python 操作，但不冒称 OS syscall sandbox，也不声称整个标准库镜像已逐文件哈希。完整解释器 ELF、目标源码、原输入和资源 profile 前后核对。父进程使用 Popen.wait 和 RUSAGE_CHILDREN 前后差值，明确标为 waited-child rusage delta，不写成显式 wait4。

后续接回原生 weight-space planner 仍需 Q-domain 的真实端点数据、native profile、完整模型承诺、共享权重可实现性、原46686/R4/box门及注册 NDU 完整硬门。当前有限目录核资格不提供这些未知模块，不改变已经 retired_unobserved/fenced 的 iid17 原任务状态。
