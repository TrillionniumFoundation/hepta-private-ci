# 有限递归 NDU 参考实现：独立科学复核

## 结论与范围

在本包声明的有限数学 profile 内，未发现新的确定阻断。J17、J19、J20、J21 的误差与有符号改进公式、同一根 law 下的条件化、完整可观察历史策略表、包含零质量分支的硬资源检查，以及两输出条件风险资本，均与实现及保存案例相符。没有据此要求修改作者冻结源。

本复核对象是 delivery INDEX 3c21cd4b8c56de70406dbc527f76f278cb7cc99b 所列原件：15 个 payload 加 INDEX/MANIFEST，共 17 个不同对象、490,064 B，首末完整读取逐字相同。核心为 finite_joint_recursive.js（47fbe500367b4509fc7da250240c264bab60afc7，210 行）；正文为 FINITE_JOINT_RECURSIVE_NDU_ZH.md（9c958c0c2d6a79111f7a254225edf9c3090c9557，259 行）；原 RESULT 为 49f6017234178b15f3116857d58bc1b1b446cb46。完整 byte/SHA、阅读范围、83 处内部身份接合与未扩展的父文稿指针见 READS.json。

本轮没有调用 jointExactReference、固定入口或 fixture builder；没有重跑原 19 次调用，没有 H、宿主、模型、PEN/UJI 数据读取、exp/log、随机抽样或普通 ref 更新。仅有源语义审阅、手工数学推导，以及对已保存 JSON 的身份、预期字段、轨迹和计数接合。报告中的“吻合”不表示本轮重新观察了作者的运行进程。

## 1. 实际审阅覆盖

完整语义阅读了核心 210 行、证明 259 行、固定 driver 38 行和 builder 179 行，以及 SCHEMA_AND_SCOPE、执行计划和作者实际总结。FIXTURES 与 RESULT 已完整取得，并逐案检查全部 19 项输入、预期项、实际错误、完整策略表和保存轨迹。没有把完整字节清单冒称对仓库其他模块的语义审阅。

SOURCE_FREEZE 的 9 个源/输入对象合计 334,403 B，与原 RESULT 中 source/fixtures/driver SHA 及 preexecution index 逐项接合；原 INDEX、ACTUAL_SUMMARY、RESULT 的 passed/错误/调用数/检查数/工作计数相同。嵌套身份共 83 处吻合。两个更早数学父稿及两件未执行源码前身只作为索引来源保留，本轮没有扩读或给它们独审结论。

当前数学对象是共同值盒 [0,1] 上的
Fτ(y)=y+τ(y²−y)/2，0≤τ≤1，
及 Bμ,a(v)=Σ pμ,i Fτi(vchild_i)；另一允许 driver 是 zero。它是非线性的离散 y-only 递归算子。源码不把它称为连续 BSDE 的精确时间流，也没有 z/jump、神经拟合、真实状态认证或物理价格求解器。

## 2. J17/J19/J20/J21：负改进的符号正确

依据：核心 148–190 行，证明 §6 的 R17–R21；合同字段以 J17–J21 命名，两者对应同一组公式。

在 [0,1] 上，
Fτ′(y)=1+τ(y−1/2)∈[1−τ/2,1+τ/2]。
因此原子偏导下界 m_i=p_i(1−τ_i/2)、上界 M_i=p_i(1+τ_i/2) 非负，L=ΣM_i。共同核下真实和近似 driver 的整盒缺陷由
d=Σp_i |τ_i−hatτ_i|/8
覆盖，因为 max_[0,1] |(y²−y)/2|=1/8。此缺陷只覆盖当前 zero/quadratic driver 差；不能外推到未识别转移、encoder、费用或终端误差。

J17 实现为 E=ρ+dπ+Lπ max Echild，terminal E=|u−T|。其中 ρ 是实际近似 backup 残差。将真实 B(u_child) 和近似 Bhat(u_child) 插入即可得到三角界；源码在同一盒内接纳 critic，再计算 E。terminal 的界按定义相等，非 terminal 另有显式检查。

J18 的单步 lower 是
ell=Bhatσ(u_child)−u−dσ−Lσ max Eπ_child−Eπ_current。
它同时扣去当前旧值误差和 σ 后续旧值估计误差，没有把两者混成一个残差。

J19 为
gLip=ell−Lσ max_child max(0,−gLip_child)。
它只使用最坏负 child 下界，不奖励正 child 下界。若真实 child gain Δ_i≥g_i，沿两条真实子值之间积分，非负导数且行和≤L 给出 ΣA_iΔ_i≥−L max(0,−g_i)。核心第 177 行的负号正确。

J20 为
gSigned=ell+Σ[m_i max(gchild,0)+M_i min(gchild,0)]。
核心第 178 行对负 child 下界乘的是 M，而非 m。证明只在真实 Vσ_child 与 Vπ_child 之间积分；不要求 Vπ_child+gchild 仍在盒内。对于 g<0，真实 Δ≥0 时下界显然成立；若 g≤Δ<0，则 A≤M 给 AΔ≥MΔ≥Mg。这处理了负号翻转。

J21 为
unew_root−uold_root−Enew_root−Eold_root。
核心第 185–186 行及证明的三角界相同。actor gap 被独立报告；当前直接残差路径没有再重复加入该 gap。正 actual gain 不会强迫保守 lower 也为正。

四个保存案例给出有区分力的见证：

| 案例 | 保存的 actual gain / 关键字段 | 独立符号核 |
|---|---|---|
| F08 | actual −1；J20 −3/2；诊断 wrong-m −1/2；J21 −1 | −1/2 不是 −1 的下界。源码把该错误公式仅存为反例，不用于接受门。 |
| F09 | actual 1；J19 0；J20 1/2；J21 1 | J19 丢弃正 child 收益仍安全；J20 可使用 m=1/2。 |
| F10 | Eold=(3/8,1/4,0,0)；J21=15/32 | F1(1/4)=5/32，根残差 0，child 残差 1/4，经 3/2 放大；1−5/32−3/8=15/32。 |
| F11 | Eold=(7/8,1/2,0,0)，Enew=(1/8,0,0,0)；J21=−1/2 | 近似 zero driver 的整盒 d=1/8 被保留；即使 actual gain=1，负 lower 也没有被抹掉。 |

这些值来自已保存原件和显式代数；本轮未调用作者 API 来制造第二份结果。

## 3. 同根 μ、非矩形约束和完整历史

依据：核心 29、35–37、60–63、76–84、104–146 行；证明的固定根 law 与策略目录部分；F02/F03/F05/F12/F13/F14/F17。

每个 root law 是同一完整有限 world 集上的概率向量。每次 backup 的 pμ,i 均由该 μ 在当前 history-support 上条件化，整个 policy evaluation 不更换 law。μ 质量为零的节点用满支持均匀参考版本定义条件值；零质量节点的这个版本不改变该 μ 的根值。

每张策略表在所有非 terminal 历史都有动作，且不带 μ 下标。枚举使用同一张表评价全部 K 个 root laws，再取 min_k，最后在共同表中 max。per-law 独立最佳 serial 只是诊断。另算的 independent_node_mu_value_NOT_original_problem 明确属于另一个问题，不进入原 robust 最优值。

F05 中 μ_i=(511/512)U4+(1/512)δ_i。固定共同 root law 的值向量为
(511/1024,513/1024,511/1024,513/1024)，最坏值 511/1024。
两个可见区域分别重新挑不利条件 law 得到 511/1026。后者比前者差来自允许了新的矩形 law 组合，源码没有把它冒称原问题的解。

F12 的两张表值向量分别为 (1,0) 和 (0,1)，共同表的 robust 最优值为 0；若按 μ 各选一表会伪造值 1。源码保留这一差别。

优化只覆盖列出的有限 root-law catalogue。F13 两端点目录的最坏值为 1/2；F14 加入中点 law 后降至 3/8。因此它不证明整个凸 law 集的非线性 value 可仅检顶点；代码明确输出 infinite_convex_U_solved=false。线性风险约束可单独作凸组合扩展，不能把这一性质转给非线性 utility。

信息结构检查也实际参与准入：history 长度=rank；child 的 history 必须恰是 parent history 加当前 action/observation；同 action 下相同 observation 必须进入同一 child；child-support 必须为对应原子并集；每个非根节点恰有一个 grouped incoming action。全局重复 history 拒绝。这给出显式完整可观察历史树，不允许按隐藏 atom 分配不同后续动作。F17 的 duplicate_observable_history 在策略枚举前拒绝。

F02/F03 则展示为什么不能只保单动作终值边际：交换 observation–outcome coupling 后，P 的最佳策略在 Q 中值为 0，尽管各静态动作值仍为 1/2。当前有限 world 表将这种 coupling 写成模型输入；它不证明来自外部数据的 kernel 已被识别。

## 4. 条件风险资本确实由实现保证

依据：核心 54–66、106–108、134–135 行；SCHEMA_AND_SCOPE.risk；F16/F19。

取满支持参考 ρ(w)=1/N，并令 W_k(w)=N μ_k(w)。每个 terminal 的资本必须覆盖
Eρ[W_k(w)(error_j−baseline_j) | history]。
所有可达或不可达 action、每个 law、每个输出都检查
Σ_i ρ(atom_i | history) C_child_i[k,j]≤C_parent[k,j]，
且根资本≤0。terminal baseline 按 world 在全部叶和动作之间必须一致。

对任一已准入的完整历史策略，按有限树归纳，风险差的 ρ 条件期望≤当前资本。根处即
Eμk(error_j−baseline_j)=Eρ[W_k(error_j−baseline_j)]≤Croot[k,j]≤0。
同 observation 的隐藏原子共享一个 child 和一份资本，不能逐隐藏 world 自由配资本。因此这里是实际的条件资本约束，而不只是给状态增加一个名为 capital 的字段。

源码又从完整 world 路径独立算两列根风险并检查≤0。这是额外一致性门，不能代替前述 child-capital 准入。

F19 给右输出 child 资本 +1 和 −1，根为 0；两个 world 的右风险差分别 +1、−1，均匀根风险为 0。这个局部损害与补偿被合法接纳，说明实现不是把每个节点风险强行≤0。F16 则在一个 scalar utility 仍合法、左风险改善而右风险恶化时，由 terminal_risk_capital 拒绝。

限制也明确：资本是输入中固定的 label，全部 action 必须符合这组 label。实现没有搜索所有条件资本分配，故“全部策略”是指这个固定 capital-labelled catalogue 下的全部历史表，而非原资源问题的所有可能策略/资本组合。风险评估、baseline 和 world-law 的外部真实性仍是模型来源前件，当前代码不认证经验置信上界。

## 5. 零质量、资源、paid 和失败前缀

依据：核心 38–50、74–105、113–126、208 行；F06/F07/F15/F18。

硬资源准入先于任何 utility 概率加权。每个节点的 used/held/remaining 非负且逐坐标和为 limit；每个 action 的 reserve≤remaining；每个完整结构 atom 的 debit+release≤reserve、used′=used+debit、held′=held+reserve−debit−release。后继节点同一守恒式同时确定 remaining′=remaining−reserve+release。clock/cursor 增量、首次 paid bits、completed mask 和成功所需 paid/completed bits 都有对应检查。

这些检查遍历全部 structural atoms 和 actions，包含 μ 质量为零的历史/分支。F15 的该节点 reserve 超出剩余额度，在 action_reserve 处拒绝；不能以概率 0 免除结构硬约束。

head action 要求对应侧已 paid；只有 emit 能增加一个 paid bit，且第二资源 debit 等于新 paid 位数。第一资源 debit 与两个 cursor advance 的和相等。失败 terminal 保存模型中声明的 used/held/paid/completed 前缀，不会自动转为成功 fallback。F06/F07 的相同根效用并未掩盖失败路径 paid=1 与 paid=3、Emit 消费不同的事实。

第三资源、失败发生条件、state 和 duration 仍是该数学输入的声明，并非真实 forward/decoder/IO 计量；clock 不是 CPU/wall。此模型的 reserve/release 只释放本步新预约部分，不能从旧 held 任意取回；它是明确的受限转移合同，没有覆盖所有生产 escrow 生命周期。也没有把一个 declared assessment terminal 等同“两个真实模型输出均交付”。

F18 在已枚举两张完整 policy 后，因 critic 超出共同盒返回 complete=false、first_error=common_value_box，保留 admitted 和两个 policy_complete prefix。已完成前缀并不使整次 API 通过。

## 6. 保存的 19 次调用与 110 项检查

本轮对原 FIXTURES/RESULT 作字段连接，全部 110 项预定期望与保存值相等：38 项 complete/error 判断，加 72 项值/前缀判断；15 个完成、4 个指定拒绝。拒绝原因依次为 action_reserve、terminal_risk_capital、duplicate_observable_history、common_value_box。逐项清单见 SAVED_RECORD_AUDIT.json。

原 work 的逐案加总与 RESULT/INDEX/ACTUAL_SUMMARY 相同：

| 字段 | 原记录总量 |
|---|---:|
| integer / rational / gcd | 74,581 / 11,839 / 11,839 |
| comparisons / guards | 4,380 / 24,270 |
| structural atoms | 76 |
| completed policy tables，含 F18 前缀 | 30 |
| node backups | 244 |
| forward steps | 117 |
| error nodes | 32 |
| 最大被检查整数位宽 | 32 |

没有通过重放作者算术指令独立重算 integer/rational/gcd/comparison/guard 五类细粒度数；这些数的本次证据是保存逐案求和与各身份文件一致。

另外，按源码循环静态独立推出 atoms、policy tables、node backups、error nodes：
设 D 为 decision 节点数、A 为 action 总数、K 为 law 数、C 为完整表数，正常无 improvement 的 backup 数为 K(CD+A)；有 improvement 时为 K((C+5)D+2A)，error_nodes 为 2K×节点数。F18 在两次选定 policy 重新评价之后、critic box 准入时中止，所以其 backup 是 K(CD+A+2D)=11，error_nodes=0。所有 19 案的这四类计数与保存值一致。

还逐条连接了 28 张完成结果中的 54 条 world 路径：保存 policy、action、observation、world-support、child、terminal state/errors 全同；这些轨迹共 113 步。F18 保存的两个完整表前缀按其固定单 world 两边路径贡献 4 步，合计 117。没有从这个轨迹接合声称重新执行了状态机。

passed=true 表示这 19 个冻结数学案例的期望全部满足，包括负改进和预期拒绝；不是“所有候选均被采用”，也不是新任务质量或外部工程端到端成功。

## 7. 精确算术与条件 J22 的边界

核心使用 BigInt 有理数，分母为正，gcd 约分，比较通过精确交叉乘积。被接受的算术结果在约分前经 128-bit 检查；固定结果最大检查位宽为 32。输入字符串、节点、action、atom、表数和算术调用均有有限帽，超限返回失败。

这不是 u128/HIA 后端证明：JavaScript BigInt 先产生运算结果，再检查其位宽；某个拒绝路径可短暂形成更宽的临时数。检查计数也不覆盖每条 VM 指令、分配或物理费用。实现面向固定普通 JSON，不在此给 hostile getter/proxy 或任意对象结构的安全 parser 结论。

J22 另外要求 supplied moments 真正已认证、正且≤1，并按同一 μ 配对。代码只核输入数域，计算 U=max_k(Mnew−Mold)，U<0 时给 −U/5。由 log(1+x)≤x 与 Mold≤1，这个条件推论正确；F09 的 5/8→1/2 给 1/40。该分支没有计算或认证 exp/log，也没有把 supplied moment 的来源或 entropic 目标与一般递归 NDU 自动合并。

## 8. 可接受结论与仍需独立完成的接口

本包可作为以下范围的独立参考证据：显式有限 observable-history tree、已声明联合 world law、固定可行 capital-labelled menu、共同有限 root-law catalogue、当前单调非线性 y-only backup，以及精确有理误差/改进检查。在这个范围内，没有发现需要阻断当前参考发布的确定错误。

不能由本审推得：生产 encoder/状态充分性已识别、完整随机模型/费用/失败 law 已认证、连续时钟 BSDE/QVI 已求解、无限 law 集或任意随机化策略已优化、神经参数全局最优、实际 HIA/native 执行、物理成本门通过，或任意外部 task 的收益通过。后续将实际程序映射到此参考时，必须另外提供合法 state/action/paid/completion 映射、共同 kernel、资本与资源、driver/边界误差和精确 root law 的绑定；不能把当前合成计数和案例结果填为这些缺项的证明。

本轮源改动：0。作者 API/固定 driver/builder 新调用：0。模型、H、宿主、PEN/UJI、普通 ref：0。交付仅为新的独立审阅原件，原源码、预定输入和失败记录保持不变。
