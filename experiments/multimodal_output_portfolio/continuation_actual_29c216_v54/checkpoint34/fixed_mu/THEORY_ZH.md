# 固定外部任务分布的 shared-W / joint-G⁺ 初始层

## 1. 对象、来源与本次结论

本稿给冻结 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca` 的真实 joint-source 提出独立后继。数学依据是 CP31 的固定任务与条件初始律定理，原文 `201910fa9bae82b94504ab08675af2ed5074eb2180abd2154ef331bea0ee4de3` 全文保存在 `provenance/CP31_FIXED_TASK_THEORY.original.md`；所读父源的字节、完整路径和哈希在 `SOURCE_PROVENANCE.json`。下文关于父源行为的依据分别是保存的 `jw_value.py`、`jw_adjoint.py`、`jw_projection_bridge.py`、`jw_proposal.py` 与相应独立 reader。

目的很具体：把两个不同输入请求之间的外部任务权重固定为

\[
\mu=(1/2,1/2),
\]

使新初始目标的提高不能仅来自把参考权重移向本来较容易的请求。每个请求的真实输入投影、400 维初态、当前联合律、物理演化、reset 对同一 W 依赖初态的回流都保留。父研究的可训练 \(\nu_W\) 继续保存为诊断，不进入新目标、方向、门或选优。

这是新目标的源码草案与有限域推导。不是 f4cb 的数值结果或失败修复；本包没有运行项目函数、模型、native、codec、solver、FD、autograd 或保存 reader。完整运行 profile 尚未组装，全部新 actual 为 null。原 f4cb 字节不变。

## 2. 固定任务与不变的每行生成问题

两条任务按原顺序固定为以下 packet identity：

| 行 | 原 packet identity |
|---|---|
| 0 | `d5b3e58e7e560371c82bfde44b0154e457820b210aa151cd6ec75db01fecce90` |
| 1 | `3236ca1723131ea42faabc1e558de9cce550f4a635e846a9afa50292c360b406` |

它们是两个不同请求，不解释成同一请求的潜在初态场景。\(\mu\) 是这组有限参考任务的外部规范性选择，不是已辨识的世界任务分布，也不证明原编码器具有语义充分性。

令 \(V_r(W)\) 表示端点 W 下第 r 行实际生成、实际硬评分后，由父源逐节点选择其自身可行策略所得到的净值。父源选的是所有合法动作区间下端点的最大者，平局次序为 Stop、flow、reset；它不是经过严格证明的真实最优策略。每行先完成此过程，之后才进行初始聚合，因此初始权重不影响同一 W 下这一步的行内策略选择。

以下合同逐项不变：

* 共享矩阵是 \(768\times512\) 的 F32 W，输入投影供两条请求、四模态共八个 unit；固定输出 head、原 F、原数据/目标来源不变。
* 两个实际 kernel 的边际词 \(u,v\) 精确提升为有理数，在 \([1/16,15/16]\) 内。四原子顺序仍为 \((--,-+,+-,++)\)，\(D=u(1-u)v(1-v),c=-D/2\)，联合律为
  \[
  p=((1-u)(1-v)+c,(1-u)v-c,u(1-v)-c,uv+c).
  \]
  原有归一、两边际、每原子至少 \(1/512\) 和两个 Jacobian 列之和为零的关系均保留。
* 两输出实际份额 \(a=1/2\)、相关参数 \(\kappa=-1/2\)、mask 5、text/audio 对应的实际模态路由、gain、16 个物理 ticks 不变。flow 风险时钟 \(h=1/4\)、\(\beta=1/2\)、\(\alpha=5/4\) 不变；物理步长、flow duration 和风险时钟仍分列。
* 最大物理 flow 层数 2、reset 次数 1、现金上限 \(1/16\) 不变。Stop、controller、entry、root common、emit、refine、reset 的原费用和位置不变。现金约束只控制可行性，不把已入效用的费用再扣一次。
* reset 的物理目的地仍为本端点、本行第一次 prepare 的 W 依赖实际 root400；当前 raw/output 被 carry，时间、已付 entry 标记、现金及 reset rank 不清零。
* joint 生成与原 ordinary 生成先各自完整封存，随后一次转发原目标 release；不能让诊断权重或评分目标参与生成。

父证明域为 \(K=[-1/16,1]\)。本后继只替换初始权重；若父的现金、硬分值、可行性及单调包络条件被实际 reader 确认，则两个 \(V_r\) 及中间 F 仍在同一个 K。不能仅据本稿替任何实际端点填写通过。

父 f4cb 的起点仍是其绑定的原 W `3b564…` 和原固定 head。普通 W v1r2 新选中的 `65d06f…` 是另一实际产物；它不会因本稿而自动成为新起点。以后若要采用它，须另做明确的来源与同点基线准入。

## 3. 新初始目标的精确公式

固定初始合同为

\[
h_0=1/2,\qquad\beta_0=1/4,\qquad\Phi_0=\mathrm{id},\qquad c_0=0.
\]

初始 h 不能误用 flow 的 \(1/4\)。对两行值 \(v=(v_0,v_1)\in K^2\)，定义

\[
U_\mu(v)=G^+_{\mu,h_0,\beta_0}(v),\quad
m=(v_0+v_1)/2,\quad d=v_0-v_1,\quad
A=\sqrt{1+d^2/2}.
\]

父 G⁺ 的非负概率约束在该域内不活跃，故

\[
\boxed{U_\mu(v)=m-\frac18(A-1).}\tag{1}
\]

证明：\(\operatorname{Var}_\mu(v)=d^2/4\)，代入父算子
\(m-h_0\beta_0(\sqrt{1+\operatorname{Var}/h_0}-1)\) 即得 (1)。其对 child value 的最坏概率权重为

\[
q_0=\frac12-\frac{d}{16A},\qquad
q_1=\frac12+\frac{d}{16A}.\tag{2}
\]

因为 \(|d|\le17/16\)、\(A\ge1\)，有

\[
\frac{111}{256}\le q_i\le\frac{145}{256},\qquad q_0+q_1=1.\tag{3}
\]

所以该候选概率严格可行；父 KKT/凸对偶结论使 G⁺ 等于此处 G0。这里的域结论属于 word-real 风险计算：实际保存的有限字被精确解释为有理值，然后对原风险公式作包络。它不是 hard codec 或整个 IEEE 程序的可微性结论。

由 (2) 得 \(U_\mu\) 在每个值坐标严格单调、对 sup norm 为 1-Lipschitz，并且

\[
D^2_vU_\mu=-\frac1{16A^3}
\begin{pmatrix}1&-1\\-1&1\end{pmatrix}.\tag{4}
\]

因此它是值向量上的凹函数。两行确切值同时非下降且至少一行严格上升时，确切 \(U_\mu\) 严格上升；反过来不成立，\(U_\mu\) 的提高可以伴随某一任务下降。本后继没有悄悄添加逐任务或四硬质量下限。

固定 \(\mu\) 后若两行值不变，则 \(U_\mu\) 精确不变，投影第一个 text word 或旧 \(\nu_W\) 怎么变化都不能单独提高它。这里既不把 G⁺ 换成外层期望，也不将跨任务风险解释为输入内随机性。若用户将来选择固定任务期望 \((V_0+V_1)/2\)，那是另一个应明确命名的目标。

## 4. shared W 的完整条件导数

先固定当前端点的硬质量表、已选有限策略、合法动作集合和时钟；所有下述导数都只作用于该条件模型的光滑物理/概率路径。真实参数 W 仍同时影响两个请求，不能把行参数当作独立参数。

由 (1)–(2)，任意可微路径 \(W(t)\) 满足

\[
\boxed{\frac{dU_\mu}{dt}=q_0\frac{dV_0}{dt}+q_1\frac{dV_1}{dt}.}\tag{5}
\]

外部 \(\mu\) 不随 W 变，因此没有 \(g_0-g_1\) 乘初始任务权重导数的直接项。但每行的初态 \(s_r^0(W)\)、encoded、物理缓存及内部 joint law 继续随 W 变。若写成局部坐标形式，链式法则为

\[
dV_r=(\partial_W\widetilde V_r)\,dW+
 D_s\widetilde V_r\,Ds_r^0(W)\,dW.\tag{6}
\]

式 (6) 的两个加项只是一种参数拆分；实现应避免把同一路径计两遍。父源码的 once-only origin/input 调用和 reset 汇回 origin 的拓扑给出了具体计算次序。

在固定选中的节点，已保存 child value 和法则允许写

\[
dF_{\mathrm{flow}}=\frac1\alpha\left(\sum_iq_i\,dF_i+\sum_ig_i\,dp_i\right),
\quad
g_i=v_i-\frac{\beta(v_i-m)^2}{2\sqrt{1+\operatorname{Var}_p(v)/h}}.\tag{7}
\]

\(\sum_i dp_i=0\) 是必要的单纯形切向条件；加到所有 g 上的共同常数不改变此式。固定收费在这里导数为零。选中 Stop 时硬回报按条件定义保持不变，其直接种子为零；选中 reset 时

\[
dF_{\mathrm{reset}}=dF_{\mathrm{reset\ child}},\tag{8}
\]

而 child 的物理初态依赖 W，必须把它的状态 cotangent 汇回同一行真实 origin400，不能在 reset 处 detach。

式 (7) 的 \(dp\) 仍由原两个实际 kernel 的 \(du,dv\) 及完整四原子 Jacobian 产生。固定外部 \(\mu\) 不会令这些内部概率导数为零。父源每个选中 flow 的四条实际物理反向、两次 kernel VJP、当前 cache readout、origin/input 反向保持。

旧研究目标的条件导数是

\[
dU_\nu=\sum_rq^{\nu}_r\,dV_r+(g^{\nu}_0-g^{\nu}_1)\,d\nu_0.\tag{9}
\]

**不能只从旧 Ubar 中减去第二项。** 新方向还必须把所有下游行反向的顶层种子从 \(q^{\nu}\) 改成 \(q^{\mu}\)。例如在 \(v_0=v_1\) 时，\(q^\nu=\nu\)、\(q^\mu=\mu\)；若 \(\nu_0\ne1/2\) 且 \(dv=(1,0)\)，删去旧直接项后仍得到错误系数 \(\nu_0\)，而正确系数为 \(1/2\)。本例只是解析反例，不声称这些扰动已由实际 W 达成。

固定任务也不意味着把两行反向种子恒设成 \(1/2\)。例如 \(v=(0,1)\)、\(dv=(1,-1)\) 时，正确导数为 \(1/(8\sqrt{3/2})>0\)，均匀顶层种子给出零。源码必须使用新 \(G^+_\mu\) 自身的 q。

## 5. 数值包络、风险种子误差和仍未闭合的梯度

每行先返回自己的区间 \(I_r=[\ell_r,u_r]\subset K\)。由 (2) 的单调性，沿用原 72 位外向 dyadic 包络核：

\[
G^+_\mu(\ell_0,\ell_1)\le U_\mu(V_0,V_1)
 \le G^+_\mu(u_0,u_1).\tag{10}
\]

正平方根核用整数平方关系限定端点；独立 reader 检查每个矩、平方、正概率、外向舍入和 K 交集，不调用生产核。旧二维 `jw_law_risk.enclosure/adjoint` 和独立 `jwr_risk` 的 h0、beta0 ABI 正好适用，不能因改目标就放松它们。

设区间中点为 \(\widehat v\)，\(\eta=\max_r(u_r-\ell_r)/2\)。由 (4)，

\[
\|q(v)-q(\widehat v)\|_1\le\frac14\|v-\widehat v\|_\infty
\le\frac14\eta.\tag{11}
\]

加上原已保存的 q midpoint→RNE64 转换界，得到每个实际顶层 q 种子的保守风险误差界。式 (3) 的归一性指确切实数 q；逐坐标 RNE 后不额外归一化，也不要求其机器和恰好为 1，原转换误差必须保留。g 仍保存在原风险记录中供独立检查；外部任务律直接导数精确为零，所以本层没有非零的 \(d\nu\) 转换项。流内 g 及其误差界不删。

式 (11) 不能升级成完整 W 梯度误差界。原物理/ActiveStep/kernel/input VJP 的统一数值误差仍未资格化；真实 hard decoder、F32/F64 舍入、max-lower 选策、可行集合边界也不能被当作光滑函数。候选跨过 codec 或策略边界时，条件方向甚至不等于对应 hard 目标的方向导数。新包保留 `hard_quality_derivative=None`、`primitive_error_qualification=None`、条件 VJP 标识和全部真实记录。

只在另行证明所需连续光滑原语、局部硬输出/策略稳定和完整数值误差条件后，才可对局部 real surrogate 使用普通微分结论。本次不声称这些附加条件已成立。

## 6. 同一目标下的两门选步

普通 paid J 函数、固定 \(\eta\)、状态依赖但参数冻结的偏好映射、hard targets、费表、head 与原完整五列反向均保持原字节。新方向使用两条分别绑定的 embedding 种子

\[
\bar E_{\mathrm{mixed}}=\bar E_{J,\mathrm{cond}}+
\bar E_{U_\mu,\mathrm{cond}},\tag{12}
\]

系数仍为 \((1,1)\)。q 已包含外部权重，不再除以二。对每个 F64 坐标先按原次序相加，再做一次 F32 种子转换；八个真实输出共用一次 actual shared-W VJP。旧 ν 诊断不做额外反向，不能重复消费原 one-use context。

两个预先规定步长仍是 \(1/512\)、\(1/8192\)，都用同一个 current W 和同一个新 mixed bar，在任一 trial 前生成。方向仍由原 dyadic20 规则产生，F64 加法后落 F32。实际 393216 项有理点积为正只是候选资格条件；不是端点改善证明。投影后原 6144 坐标真实输入漂移门仍为 \(1/1024\)，不推广到全输入空间。

对实际完成的候选 j，只在以下两个条件同时成立时进入 eligible：

\[
J^{\mathrm{word}}_j-J^{\mathrm{word}}_0>0,\qquad
\underline U_{\mu,j}-\overline U_{\mu,0}>0.\tag{13}
\]

第二门的双方必须是固定 \(\mu\) 的同一新目标，不能拿旧 \(U_\nu\) 基线来比较。区间不分离是“不确定”，不是证明下降。候选逐次实际重新生成、评分、按原 max-lower 策略求其自己的值区间，不能把最优上界当成已部署 policy 的下界。

eligible 中按原 **paid J 确切增益最大** 选择；相同增益按较早 slot，也就是原 choice 0 优先。两门任一失败、word-domain HOLD、输入门 HOLD 或零方向均完整保留；没有 eligible 就 HOLD。四 H 的下降诊断继续报告，不新增四 H floor，不删除 Stop，不为制造流梯度而改变选策。

这些门只给该有限候选集和该有限两个请求上的比较。它们不证明参数全局最优、其他任务的改善、持出质量或真实自然输入端到端训练成功，也不自动 adopt 选中的 W。

## 7. 保留旧 ν 归因，隔离它的控制权

用同一批已生成、已评分的行值，继续记录

\[
\nu_0(W)=\frac12+\frac{s(e_0)-s(e_1)}8,\quad
s(e)=\frac{e}{1+e^2},\quad\nu_1=1-\nu_0.
\]

对每个实际完成的 trial，原三项诊断为

\[
A=G^+_{\nu_0}(V_0),\quad B=G^+_{\nu_0}(V_1),\quad
C=G^+_{\nu_1}(V_1),\qquad C-A=(B-A)+(C-B).\tag{14}
\]

这里下标 0/1 表示端点，不是任务行。B 是共享中间量，各区间差的依赖关系必须保存；不能把独立区间端点相加冒充精确分解。旧 `initial_decomposition` 与独立 `R.decomposition` 原字保留。它们从真实 text word 重建诊断律，不从预测标签构造。

新目标的分解更简单：

\[
\Delta U_\mu=G^+_\mu(V_1)-G^+_\mu(V_0),\qquad
\text{外部任务重权项}=0.\tag{15}
\]

(15) 的 downstream 区间与 total 区间使用同一对象；重权项为精确 \([0,0]\)，不是两次近似计算之差。因此可同时看到新目标增益和旧研究中重权项的正负。除非 \(\nu(W_0)=\mu\)，不能把旧 fixed-ν downstream 误认成新 \(\Delta U_\mu\)。

解析负例：令 \(V=(1,0)\) 固定，旧 \(\nu\) 从 \((3/8,5/8)\) 变为 \((5/8,3/8)\)。两端方差同为 \(15/64\)，故旧 \(U_\nu\) 恰好提高 \(1/4\)，新 \(U_\mu\) 精确不变。该例展示定义上的混淆，不宣称实际 W 已产生此迁移。

计算安排可保持原规模：每个端点只算一个正式 fixed-μ 初始 enclosure；每个实际比较保留原三个 learned-ν 诊断 enclosure，正式 fixed-μ 差复用端点区间，不新增 enclosure。最多三个端点、两个比较时，仍为九个 n=2 enclosure，加 current 的一个 n=2 adjoint point；每个 enclosure 含两次 point。旧 ν 没有第二次 reverse。若没有已完成 trial，就没有这组三点诊断值；不能伪填不存在的归因。

## 8. 必须成对修改的源码边界

`source_next/fm_initial.py` 与 `saved_next/fmr_initial.py` 是新增初始层核；六个成对 review 模块及 `INITIAL_LAYER_EXACT.patch` 给出相对冻结原字的精确差分。每行值、物理逆传播主体、旧 J 五列、一次共享 W 与两候选算法均可按源码证明保留；本包静态记录不会冒充运行结果。

一个实际有限词细节不能省略：固定外部 law 的直接项为 +0 时，**必须删除** `embedding[0,0,0] += initial_direct` 这条加法。二进制浮点中 `-0 + +0` 会成为 `+0`，所以“把系数设零但仍做加法”不等于把真实 through-origin cotangent 原字 carry。本草案复制 through-origin，独立 reader 同时核全数组形状和完整 raw bytes 相等。

新 PROFILE、mixed seed schema、conditional-U column、initial law/endpoint schema 与 objective 字段必须一致。`jw_contract`、`jwr_contract`、`jwr_current` 的 profile 字面量、资源命名空间、全 source MF、binding、producer/saved normals 和 root review 都要另版组装。尤其 `jwr_current.PROFILE` 参与 node identity，不能只改 producer 常量。新 profile 身份变化会改变相关身份字；不应以旧身份逐字相等代替新来源检查。

现有初始核显式拒绝继续使用 f4cb 的 PROFILE/SEED_SCHEMA。本包没有伪造新的 whole-source hash、root 审批或 normal。待组装项目详见 `ASSEMBLY_CONTRACT.json`；这不是已安装的完整 profile。

## 9. 有限验收与尚待闭合事项

最小实际实验仍是同一 fresh current 加两条同起点候选，完整原 ordinary paid-J 与新 joint 每行生成。检查实际任务顺序、固定 law、h0、同 W/target/head、完整 q/g 平方包络与 RNE、两行顶层 q、零直接项、reset 回源、两个内部 law 梯度、共享投影原字、两门与最终选择。所有失败前缀和 HOLD 都需保存。

`ACCEPTANCE_CONTRACT.json` 逐项区分来源/关闭检查、实际数学关系、双门，以及尚未运行的拒绝例。没有经验训练损失替代统一误差界，也没有用本文的解析例子替代 actual records。

后续真正输入内的可训练潜在 law 应另定义 \(\kappa_W(dz\mid x_r)\)，先对**同一输入**的真实条件初态/生成法则做内层 NDU，再由固定外部 \(\mu\) 聚合各任务值；相应内部 law 导数不能删除。此处没有实现或证明那一层，也不能通过给两个不同请求改名来声称已经实现。

本次已闭合的是有限目标与其条件 reverse 的数学/源码接口。仍待完整组装 source identity、全消费者复核、当前环境与 root 准入、实际生成/反向/端点、独立保存读取及根端最终入账；所有这些 actual 字段均为 null。
