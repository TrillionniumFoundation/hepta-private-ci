# 合法前缀选择与终端图像参数块的条件信用

状态：独立 SOURCE ONLY 推导；旧三次训练、资格、目标、参数与原件不修改。本文不报告新拟合或方差实测。对象是当前有限 T→I 终端结构及原 OCE 部分梯度，不是一般递归 NDU 的替代目标。

## P1．固定对象、信息集与数值范围

一次更新开始时，固定模型参数 w=(θ,φ)、独立 critic 参数 γ、训练输入 x、标签 ℓ、目标图像 y、此前优化器状态、已揭示的随机历史和费用状态。标签只供训练信用计算；实际 selected rollout 仍不得读取标签或目标。令 v=vγ(x)，费用单价 λ=5×10⁻⁶，β=5，ψ(R,v)=(1−exp[−β(R−v)])/β；β=0 用 R−v。

模型部分目标的单路径积分项为 ψ(R,sg(v))；critic 部分为 v+ψ(sg(R),v)。sg 表示取导时保持常数。v 是 OCE 的独立变分变量，不是可任意替换的 score baseline；本提案仍使用零额外 score baseline，不引入跨 lane LOO。

定义联合前缀信息集 𝓗：包含上述更新前信息、全部输入/lane 的初始 token Z₀、第一 actor 动作 A₀，以及对 A₀=T 的 live 文本细化概率表 p_T。初始 token 与 A₀ 已实际抽样；它们不是 forced 正确标签。p_T 已计算但细化 token Z₁ 尚未抽样；第二 actor A₁ 尚未抽样。𝓗 包含确定计算的值，并不意味着切断这些值到 encoder/heads/actor 参数的 AD 边。 完整PRNG内部状态和种子只属于单独的复现审计元数据，既不纳入本条件期望的信息集，也不提供给gate或供其推演未来字。本文IID/条件独立命题在抽象独立随机创新定义的p/q核上成立；固定PCG程序的功能复现不构成对其完整内部状态条件化之后仍严格IID的声明。

𝓗 不包含 Z₁、A₁、最终 route/图像/质量、实际后缀费用、suffix RNG cell、完整 path logp、当前样本梯度或“是否已抽中正确 TI”。共享 row gate 必须相对于整个联合 𝓗 合法，不能只检查每个 lane 自己的局部 prefix。

下文条件期望首先指同一声明有限核上的数学对象。ideal_p 取理想类别核 p；midpoint_q_integrand 取已声明的中点 proposal q，但 score 仍为 ∇log p，q 权重停止求导。因此后者保持既有积分项的均值，不是 ∇E_q，也不消除 p 目标的有限格点偏差。

现有程序存在已保存的 batch/GEMM 舍入与重复 prefix 核差异。原共享资格仅支持固定容差内的数值实现；本文不得读作任意 batch 程序逐字相同或其随机程序均值精确相等。新分组改变 batch 形状，仍须单独核验同核接口和全部差异。

## P2．全参数的 G₀、G₁ 与未被积分的费用

在 A₀=T 的路径上，最终收益 R=Q−λc，Q=1{Z₁=ℓ}q_image，c 是真实完成路线费用：T 为9568，TI为14496。记

F_c=ψ(−λc,sg(v)),　Δ=ψ(R,sg(v))−F_c,　S=∇w log p(Z₀,A₀,Z₁,A₁)。

模型梯度向量分解为 B_w=∇wF_c+F_c S，C_w=∇wΔ+ΔS。critic 向量为 B_γ=∇γ[v+ψ(−λc,v)]，C_γ=∇γ[ψ(sg(R),v)−ψ(−λc,v)]。将两组拼为 B、C；符号是梯度上升，实际 loss 取负。

原 selected 积分项为 G₀=B+C。当前完整条件信用为 G₁=B+μ_C，μ_C=E[C|𝓗]；仅正确 token 的 STOP/I 两个后缀需要显式求和。B 仍使用实际抽样后缀的费用及完整 score；它通常不是 𝓗 可测量量。非 T 路径保持原估计器。

这正是冻结 credit_losses 的代数：T 行 base_reward=−λc；对正确 token 两后缀累加 detached mass × [Δ+sg(Δ)(prefix_logp+suffix_logp)]。不能把它称为整个 G₀ 的 Rao–Blackwell 化。

## P3．合法选择的均值命题

令 D=μ_C−C，E[D|𝓗]=0。gate I∈{0,1} 可以是 𝓗 的确定函数，或由给定𝓗后独立于整个(B,C)的额外 coin 生成，P(I=1|𝓗)=ρ。要求条件二阶矩存在。则

G_I=G₀+I D，　E[G_I|𝓗]=E[G₀|𝓗]。

证明：E[ID|𝓗]=ρE[D|𝓗]=0。ρ=0、ρ=1 均允许；不需要1/ρ，因为未展开时完整 G₀ 仍保留。若实现为 B+Iμ_C 而丢弃未选行 C，则一般有偏。

gate 的模型相关输入可以保持 live 值供其它路径使用，但 gate/ρ 在构造梯度估计器时停止求导。它是计算估计器选择，不是实际 portfolio 动作；不能未经新目标推导给 gate 加 policy score，也不能把 ∇ρ 乘上两个 surrogate 的值差混入原梯度。

对共享 row r，定义 D_r 为该 row 全部被处理 T-lane 修正的加权和。合法条件是 E[D_r|𝓗]=0，且整组 gate 向量在给定 𝓗 后独立于所有待积分后缀。仅有 E[D_lane|局部prefix]=0 不足以支持任意跨 lane 选择。

## P4．部分展开的方差没有统一方向

对固定于 𝓗 的 PSD 度量 W，记 Var_W(C|𝓗)=E||C−μ_C||²_W，Cov_W(B,C|𝓗)=E〈B−EB,C−EC〉_W。直接展开得

E[||G_I||²_W−||G₀||²_W|𝓗]
=ρ E[2〈G₀,D〉_W+||D||²_W|𝓗]
=−ρ[Var_W(C|𝓗)+2Cov_W(B,C|𝓗)]。

均值相同，所以这也是条件方差的变化。若 B 为 𝓗 可测或与 C 条件正交，才得到非增；随机费用 score 与质量项可负相关，不能省略该项。

多个 row 的完整式还含 2Σ_{r<s}P(I_r=I_s=1|𝓗)E〈D_r,D_s〉_W。固定数量的 gate coins 相关也必须使用真实联合纳入概率。若原后缀在 row 间条件独立且各 D_r 条件均值0，该交叉项才为0。共享确定参数/计算图本身不破坏这一概率条件；共享随机噪声可以破坏。

## P5．实际四个 image_refiner 张量为何特殊

令 u 专指 image_refiner.0/2 的 weight、bias 四张量；不包括 encoder、image_head 或 actor。对 A₀=T，逐项源依赖为：

|项|冻结源位置|对 u 的依赖|
|---|---|---|
|draft h、text logits、image logits|selected_paths.draft|只调 encoder/text_head/image_head；无 u|
|Z₀、A₀ 及根 actor feature|rollout 的初始 draw、step0|发生在 image_refiner 之前；无 u|
|T 的 logits、Z₁ 概率|rollout 的 text_rows 分支|context 用未细化 draft image，仅调 text_refiner；无 u|
|第二 actor 与 STOP/I mask|rollout step1、path_math.features/legal_actions|image_before 仍是 draft image；没有 u|
|TI 的图像细化|rollout 的 image_rows 分支|在第二 actor 之后调 image_refiner；这是终端载荷|
|其后 score/费用|used.all 后强制结束、path_math.score|没有第三 actor；费用为整数路线常量；只有终端图像质量依赖 u|
|critic v|shared_training_step 的独立 critic(inputs)|模型积分项 sg(v)，critic 不共享 u|

故在 T 前缀上 S_u=∇u log p=0、∇u c=0、∇u v=0，严格有 B_u=0。这是该终端有向图的局部事实；I→T 路线可能让图像进入后续 text/actor，不能套同一零依赖声明。

设正确标签 ℓ 固定为训练条件，后缀 Z₁、A₁ 仍按原核抽样。令
w_H=q_T(ℓ|𝓗)q_A(I|𝓗,Z₁=ℓ)，
g_H=exp[−β(R_TI−v)]∇u q_image(ℓ)。

在理想 profile 中把 q 换成 p。R_TI=q_image(ℓ)−λ·14496，actor 的 STOP 不执行 image_refiner。所有导数保留 u 的 live 图像图；没有给终端 token 作离散 pathwise 求导。于是

G₀,u=1{Z₁=ℓ,A₁=I}g_H，　G₁,u=w_H g_H，
E[G₀,u|𝓗]=G₁,u，　Var_Wu(G₀,u|𝓗)=w_H(1−w_H)||g_H||²_Wu。

因此图像参数块的替换是真正条件期望，而全22张量替换不是。w_H 的 detached proposal 权重不会丢失 u 导数，因为此结构中 w_H 本来就不依赖 u。

## P6．只改图像块的批量结论及边界

令 G₀ 是完整 batch 原积分梯度；每个 row 中被处理的 T-lane 图像梯度和为 C_r,u，其条件均值 μ_r,u。其它所有模型及 critic 分量仍用原 G₀。定义

G_block=G₀+Σ_r I_r P_u(μ_r,u−C_r,u)。

均值保持只需 P3 条件。要证明方差非增，另要求固定核下 IID suffix；给定联合 𝓗，每 row 中未改 I/IT 路线的图像梯度与被积分 T 后缀条件独立，各 row 后缀亦独立。令 W=diag(W_other,W_u) 为 𝓗 可测 PSD 块对角度量，则

E[||G_block||²_W−||G₀||²_W|𝓗]
=−Σ_r ρ_r Var_Wu(C_r,u|𝓗)≤0。

证明：其它参数分量逐样本保持；图像块的未改贡献与各零均值修正正交，P4 余项消失。多 lane 的系数包括原1/(batch_size×K)；共享图像表达式的系数相加，不额外除以 group size。

这里未证明整个协方差矩阵按 PSD 顺序下降：跨参数块协方差可以变化。也未证明当前样本 Adam 更新的二阶矩下降；其分母使用当前梯度，不能充当事前固定 W。只对更新前固定的块对角预条件器可使用相应度量。LHS/共同随机数、dropout、跨样本归一化或其它共享 suffix 必须另核交叉项。

## P7．按预算选 group 必须先预留

若在所有 T 文本概率表算完、Z₁ 尚未抽样时截断，已经支付 draft、根 actor 和 T 的 TEXT。余下 selected 最大 Linear MAC 为5216N_T+8416N_I：T 后缀为288+4928，I 前缀尚需4928+288+3200；STOP为0。独立 critic 的4128×batch_size也要纳入本步账本，不能遗漏。

选择 row r 的全部 n_r 个 T-lane 需要额外4928+288n_r MAC，n_r∈{1,2,3,4}。分别为5216、5504、5792、6080；按 lane 平均为5216、2752、5792/3、1520。图像只计算一次，actor 仍逐 prefix。

硬预算准入须满足：已付费用 + 已绑定 gate 费用上界 + 全部未完成 selected/critic 最坏预留 + Σ_selected(4928+288n_r) ≤ 当前预算。把真实剩余 suffix 费用先看完再选 I，会泄露 Z₁/A₁，不能使用 P3。若不分拆现有 rollout，事后函数也必须仅消费预先定义的 prefix view 和预留上界；这只是可实现的静态接口，旧训练并未执行该硬预算门。

MAC只包含声明 Linear 工作。排列/排序/概率/检查/存盘、额外 VJP 与 gate 学习成本必须单列实际 wall/CPU；若预算约束是时长，需独立可审计上界或硬超时合同，不能将 MAC 预留说成时间保证。

可用精确0/1 knapsack 按声明收益代理选择 row；这只是计算配额优化。真实方差收益含 ||g_H||²，当前保存的 tensor 最大梯度、w_H 或 n_r 都不能单独给出它。按 n_r 优先仅是摊薄 image 固定开销的策略，不是已证明的最优训练选择。

## P8．最小精确反例

以下 Y、Y₁、Y₂ 均为独立 Bernoulli(1/2)，除另述外 B=0、C=Y、μ_C=1/2。

|例|错误规则或比较|精确结果|
|---|---|---|
|实际费用挑选|后缀费用=Y，展开费1，总额度1；只在Y=0展开|E G=3/4，而原均值1/2|
|共享 row 泄漏|row中两个lane；看Y₁=0才同时展开|row均值5/8，而原1/2|
|丢弃 fallback|独立I~Bernoulli(1/2)，只留Iμ_C|均值1/4，而原1/2|
|部分RB增方差|B=1−Y，C=Y；G₀=1，G₁=3/2−Y|均值均1；方差从0升到1/4|
|跨块度量|G₀=(Y,Y)，仅第二块换1/2；W=[[1,−1],[−1,1]]|W为PSD；中心二阶矩从0升到1/4|
|误微分 gate|T₀=wY，T₁=w/2+1，ρ=w；直接微分(1−ρ)T₀+ρT₁|在w=1/2均值导数3/2；停止gate导数时为正确1/2|

这些反例是精确有限代数，不是旧模型的额外实测。最后一例说明 surrogate 的任意常数不应经 gate 导数进入模型目标。

## P9．实现与验证缺口

先实现受限 prefix view 与 GatePlan，再实现两种明确 profile：full_partial（P3均值保持、无方差方向）和 image_block（P5–P6额外条件）。二者不得在报告中混称。

image_block 必须保留其余18张量的原 selected 梯度，对四图像张量加上 CF−sampled_T 的差；不能把 CF 直接叠加导致双算。也不能对整个终端图像 detach，因为那会误删 encoder/image_head 的原梯度。最先使用显式参数分组 VJP/梯度拼接，逐张量核验，再研究反向复用；额外 backward 成本目前未知。

新资格需证明：无 suffix 字段泄漏；gate=0退化为原积分项、gate=1符合各自定义；四图像块与其余18张量分开匹配；初始 token 真采样、正确 token 只在 CF 求和固定；独立critic/模型 detach 正确；预算预留对全部后缀成立；图与参数不混接；actual RNG不被gate流扰动；保留所有 batch/GEMM差异。完整概率梯度与一般递归 NDU 仍服从既有分别限定的伴随/score合同。

保存日志只足以分析成本、prefix数、实际梯度最大值和记录的 suffix质量。它们没有同一状态下 G₀、D 的完整向量，不能回溯计算 P4 全参数协方差或证明本轮训练方差变化。任何对既有步的预算选择只能标为离线费用分析；不构成新的实际训练轨迹。
