# 固定策略可达裁剪与硬收益漂移：独立同行审阅

## 1. 结论和精确范围

本报告全文审阅 root 的 `ndu_root/reachable_policy_and_hard_drift_v1/THEORY_ZH.md`，原文 15,333 字节，SHA256 `31fb74221a0572b815fa7f2dd555a185df1df8c566cb46eea28a64335b1cf64d`。原文在本包 `provenance/THEORY.reviewed.original.md` 逐字保存，未修改。

**结论：在原文明确的有限、固定策略、固定拓扑和共同合法现金盒条件下，定理 1、定理 2、路径权重界及严格端点接受命题成立；未发现必须改动这些数学命题的反例。** 这不是新运行准入，也不把后续裁剪实现、硬解码局部稳定、浮点反向或共享 W 训练计为完成。

本次独立阅读还覆盖 e322 的训练理论、217ade 的 ROOT exposure 理论，以及其 `ds_contract / ds_generate / ds_exposure / ds_value / jw_budget` 原文。两个父 manifest 做完整字节核和相关成员精确 pin 核，不将 manifest 的字节核冒充所有依赖源码的全文审阅。读集、来源和完整原字位于 `READSET.json` 与 `provenance/`。未调用项目函数、数学实现、候选、reader、H、云、native 或 Git；没有测试执行。

需要在出版文本中校正的两处表述如下，均不改变数学结论：

1. §1 引用的 `repo_audit/ndu_root_exposure_successor_v1/source_package/THEORY_ZH.md` 不存在。实际冻结文件为同目录 `ROOT_EXPOSURE_THEORY_ZH.md`，7,520 字节，SHA256 `31e61f9a9d74e193b50aed0dba60f3523e971da88d9ae63970d0077e932d5742`。
2. §2 等处的 root “common fee” 应明确为源码的完整 `row.fees['root']`，即 `common_prefix_cost = static_total[15] - emit = 10P + common`，不能实现为仅减 `common`。本文按这个完整前缀解释。flow 本文保留符号 `f_s` 是正确的，实际四模态值为 `refine + 4P`。

## 2. 实际值递推和费用映射

原 `jw_budget.fees` 与 `ds_value.candidate / one_class.after_root` 给出下表。所有原 F64 价格先按原 word 精确提升；不另构造理想十进制价格替代保存价格。

| 角色 | 本次 source 对应 | 值中的位置 |
|---|---|---|
| Stop hard 分数 | `scores[key]['value']['hard']['joint']` | `H - emit - decision` |
| flow | `row.fees['flow'] = refine + 4P` | `γ(G - flow) - entry - decision` |
| reset | 原费用 `P` | `V_child - P - decision`，不乘 γ |
| entry | `P` 当且仅当 `entry_paid` 为假 | 在 flow 折扣外扣一次 |
| decision | `P` 当 remaining_flows 大于零 | 当前节点统一扣一次 |
| root 前缀 | `row.fees['root'] = 10P + common` | 在整条 row 根值之后扣一次 |
| 初始聚合 | 固定 μ=(1/2,1/2)，h=1/2，β=1/4 | 只聚合一次，不再按 row 平均 |

现金仅约束可行性；同一费用已经进入上述效用后，不再把 cash 差作为额外费用扣第二次。反向中固定费用导数为零，不意味着其前向值可以省略。

`ds_value.one_class` 将 all-options envelope 与所选策略自己的 children 分别评价。原文的定理只讨论后者的精确固定策略函数；裁剪后没有完整未选动作信息，不能将其 upper 改称最优控制值 upper。

## 3. 定理 1 的独立证明及实施限制

将有限图按依赖边定向为父到 child。用唯一的完整状态身份标识节点；身份应包括当前物理状态、raw/output、历史、fuel、cash、entry 与时钟。由两个 root 出发闭包所有已选动作的依赖，所得集合记 R。

对任一逆拓扑序，Stop 在完整图与 R 中使用同一 hard 数值和费用；reset 使用相同唯一 child；flow 使用相同 16 个概率、16 个 child 及费用。若更低秩 child 均相等，这三个公式的每个实参都相等。因此所有可达节点及最终初始聚合相等。该证明只用函数依赖和有限无环性，不依赖 G 的单调性，也不需要事件独立性。

共享 child 的唯一身份不改变结论，但每条入边必须保留。若两个 row 或两个事件共享同一参数/状态，其伴随按链式法则相加。不能只保留最后一次赋值，不能将重复入边人为除以计数。

若 π 在参数邻域固定、合法性与拓扑固定、所有被求导的数学操作可微，两种实现的理想函数相同，导数因此相同。这里“固定参数的 actor”不足以推出“固定动作”：当前物理状态变动可以穿过同一 actor 的分数并列面。对于原离散 codec、max、预算 mask 和 IEEE 舍入，必须保留原文的额外适用条件；本报告不补造这些条件。

精确数学裁剪还不推出逐字相同的运行。删除未选动作如果改变随机流位置、隐藏 mutable cache、buffer 别名、reduce 顺序、全局 counters 或费用语义，实际实现可能改变。新的裁剪 source 应显式证明这些控制依赖未变化，并用新同输入原件核验。旧 `keep_live=False` 保存档不产生新 live tape；一次使用的句柄也不能跨运行借用。

### 3.1 结构计数

原预定策略在每 row 的 root 选 ROOT；f0 选 U；f15 先 reset 再 U；其他首层节点 Stop；第二层全部 Stop。由完整 16 事件产生：

- 3 个 flow、48 条随机边、1 条 reset 边。
- 节点数 `1 + 16 + 16 + 1 + 16 = 50`。
- 非 Stop 节点为 3 flow 加 1 reset，故 Stop 节点 46。
- 两 row 为 100 节点、96 随机边、2 reset、92 Stop。
- 所选动态物理 ticks 为 `96 × 16 = 1536`。

217ade 理论与 `ds_contract / ds_generate` 的全前向界是每 row 211 节点、208 分支、5 signal parents；两 row 422/416/10，动态 ticks 6656。原 ordinary 的 256 ticks 是父合同中的额外工作；据此两个合计分别为 1792 与 6912。这里只核明示结构，不测运行耗时，也不保证保存量按节点比例缩减。原始 raw/output 和 ledger 可能主导成本。

## 4. q、g 与共同值盒

设 `m=p·v`，`σ²=Σp_i(v_i-m)²`，`S=sqrt(1+σ²/h)`。固定概率时，`dσ²=2Σp_i(v_i-m)dv_i`，所以

\[
q_i=\partial_{v_i}G=p_i[1-\beta(v_i-m)/S].
\]

概率方向满足 `Σdp_i=0`。将方差写为 `Σp_i v_i²-m²` 并微分，得到

\[
d_pG=\sum_i\left[v_i-\frac{\beta(v_i-m)^2}{2S}\right]dp_i.
\]

方括号即 g_i；它可以加同一个常数。q 的和为 1，g 不是概率向量。β=0、v=(0,1)、p=(1/2,1/2)、dp=(-1,1) 时，g·dp=1 而 q·dp=0，足以说明不能用 q 代替概率导数。

在 K=[-1/16,1] 的凸线段上，D=17/16，`S≥1`、`|v_i-m|≤D`。因此 flow 的 q/p 位于 [15/32,49/32]，initial 位于 [47/64,81/64]。各 q 非负且和为 1，线段积分给保序和 sup 范数非扩张。裸 G 的这个证明只覆盖该盒；没有使用未经证明的全域单调性。

### 4.1 插值硬表也须合法：可以在本合同下补全

原文 §5.1 对 `H(t)=Hbar+t(H-Hbar)` 积分，需要整个插值族的递推操作数位于 K，而不只是两个端点的风险输入。该条件在这里可由已经声明的现金合同对任意 `[0,1]` 硬表统一推出。

设节点剩余现金为 b，固定合法策略子节点现金已由同一费用扣除。归纳假设 child 值至少为负的 child cash：

\[
V_{\rm Stop}=H-e-d\ge-b,
\qquad V_{\rm reset}\ge-(b-d-P)-P-d=-b.
\]

flow 的 child cash 是 `b'=b-d-f-ι`。常数保持与盒内保序给 `G≥-b'`，于是

\[
V_{\rm flow}\ge\gamma(-b'-f)-\iota-d
=-\gamma b-(1-\gamma)(d+\iota)\ge-b,
\]

最后一步用现金可行性 `b≥d+ι`。上界由 `H≤1`、费用非负、`γ≤1` 及 G 不超过最大 child 得到 1。root 扣完整前缀后仍至少 -B。归纳从 Stop 开始，因此没有假定待证的盒外保序。任意 H(t) 均在 `[0,1]`，同一证明适用；这补足路径积分的共同合法域。若未来费用、现金或 hard 表不满足此统一前提，则必须另行验证整个插值族，不能只用两个端点在盒内代替。

## 5. 硬收益漂移的两条独立上界

固定候选图、candidate p、费用和候选自己的 π。真实与冻结硬表只在可达 Stop 分数上不同。定义 `ε_l=|H_l-Hbar_l|`。Stop 的值差为 ε，reset 原费用相消而继承 child 差，flow 原费用相消后用非扩张再乘 γ。这直接得到原文 (6) 的反向 E，并在初始聚合再用一次非扩张，证明 (7)。

这个比较不是 baseline law 与 candidate law 的比较。候选参数导致的 law 改变已经留在候选 surrogate 内；只有候选真实硬表与候选冻结硬表的差进入 E。若将 baseline p 偷放进其中一侧，结论即失去前提。

另一路沿 H(t) 求导：每条 flow 边权为 `γq_j(t)`，reset 为 1，initial 为 `q_r^0(t)`。有限 DAG 的链式法则给全部路径乘积和 w_l(t)，并且每个 w 非负。对下游权重总质量作逆拓扑归纳：Stop 为 1；reset 不变；flow 是 q 的加权平均乘 γ；initial 再平均，故总质量不超过 1。共享节点只需要把入边贡献求和，不能漏边或重复新建同一个终端身份。

逐边上界 `a=γmin(1,49p/32)`、`a0=min(1,81μ/64)` 均成立。因为每条实际 q 非负，有限非负乘积与求和保序，所以逐路径乘积上界和 barw 支配 w。于是原文 (10) 的两种合法上界取 min 成立；不要求 barw 的和等于 1。

**归一化 barw 的确会损坏保证。** 例如将 16 个等概率事件分成两组、每组 8 个，第一组子值较低，第二组较高，则第一组真实 q 总质量严格大于 1/2。若所有 barw 相同而将它们强制归一化，第一组只能得到 1/2；对只扰动第一组低值的正方向，这个归一化权重低估真实局部增量。原文正确地禁止该操作。

### 5.1 一个可直接复用的更紧初始界

当前 μ=(1/2,1/2)，initial q 的每项在 [47/128,81/128] 且和为 1。若两个 row 的有效误差界为 E0、E1，则初始误差还可界为

\[
\frac{81}{128}\max(E_0,E_1)+\frac{47}{128}\min(E_0,E_1).
\]

证明仅是两维带上下界 simplex 上线性函数的极值：把最大可行质量给较大的 E。它可以与原 (10) 再取 min；不是另换初始 μ，也不重归一化 barw。此式是已有盒内导数约束的直接推论，非当前实现或新实际。

## 6. 严格接受和不同目标的界线

若 surrogate 的 verified 下界是 Lsur，候选合法漂移界是 εcand，基线真实上界是 U0，则

\[
U_{\rm cand}\ge L_{sur}-\varepsilon_{cand}>U_0\ge U_{\rm base}
\]

给出严格改善。候选与基线可使用不同的固定策略，但漂移内侧那两次评价必须用候选相同的策略和 own children，不能以 optimal teacher 的子值提高下界。原文已正确区分这一点。

如果完整候选硬表已生成，直接评价 candidate own 区间通常更直接。事后 ε 只为解释条件梯度到真实端点的关系，不证明先验 codec margin，不意味着省去了真实候选生成。已接受步的下界可相加，前提是每一步的 baseline 都是上一步实际接受对象、目标/费用/固定外部 μ 一致，且运行失败和 HOLD 不被伪装成接受。

固定 hard 梯度与 full hard 目标梯度相等，还需要原文的同拓扑、同动作、局部可微语义和所有相关 hard 分数局部常数。有限端点漂移界不能推出导数误差界；在硬边界上值差可以任意小而局部导数根本不存在。若 H 可微，额外微分是 `Σw_l dH_l`，不能用数值端点 ε 除一个任意小步长代替统一导数控制。

ordinary J 是另一严格原目标。只改 ROOT α 时它可能保持常数；本定理只证明文中 U 的改善，不能把原要求 J 严格改善的双门暗改为单门。共享 actor、encoder 或 W 的未来联合更新要明确各自真实依赖、fixed-task μ、有限可行域及原验收门。本报告没有为原 hard codec、float RNE 或全 foundation tower 提供梯度资格。

## 7. 可编程的后继验收合同

下列为新的裁剪版本将来可采用的检查合同，不是本次已经执行的 reader：

1. 输入绑定同一 W、两请求、父源、候选参数、全 π 表、每个节点完整身份、原费用及所有16原子。固定动作必须在读取本次 target 前注册；来源门与数学域门分别保留。
2. 从 root 对 π 的依赖作确定性可达闭包。核每个 flow 的16事件无遗漏、无新归一化；每个 reset 仍是相同 root physical、保留真实 raw/output/history；全部共享身份和入边明确。
3. 在完整首跑基准与后继裁剪运行之间核相同可达请求/返回、概率、hard、费用、输入/输出词；如果计算次序不同，只能在额外合法误差门下比较，不能默认逐字相等。
4. 保存两张 Stop 表的精确配对和 ε；逐层保存 E、可选路径 barw 及最终 min 上界。无配对、law变化被遗漏、费用或π不同则拒绝，不能以报告中的 PASS 替代原始关系。
5. 独立读者可逐边重核全部有限代数和 square endpoints；它不能只比较两个同源 summary。未生成分支用于最优值上界时需要另一个完整 action-bound 合同，本定理不提供该信息。
6. 接受保留 baseline 实际上界、candidate surrogate/真实 own 下界、合法漂移界和严格差。负例至少覆盖漏16事件、shared adjoint覆盖、丢 dp、reset乘γ、root前缀漏10P、barw归一化、换baseline law、偷用optimal child、缺hard配对、旧live句柄、只有fixed actor却policy切换。

首次 fresh qualification 仍按原完整422节点/416分支合同完成；本报告不授权减少这次计算或保存额度。裁剪版所需 elapsed/RAM/disk 与 close 时限要另按实际代码界定，不能用理论节点比替代运行预算。

## 8. 审阅状态

数学状态为 `CONDITIONAL_MATHEMATICAL_ADMISSION`。必须保持的条件包括：有限无环图、明确可达身份、合法固定非预见策略、全部原子、相同候选概率与费用、共同现金盒、完整 own children、真实区间来源及严格端点门。

本次只做阅读、纸面推导、文件字节/manifest/AST 元数据检查及归档。没有候选/reader/solver/H/cloud/native/Git 运行；全部新 actual 和 root execution admission 均为空。当前 fresh source 的完整代码审阅与真实运行仍由 root 和其独立保存消费者负责，不能用本数学报告替代。
