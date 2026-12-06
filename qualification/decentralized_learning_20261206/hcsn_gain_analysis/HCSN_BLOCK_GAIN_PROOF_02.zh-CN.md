# 从 pinned HCSN 解析更新到 Circuit 增益：一步反例与两步充分条件

## 范围与源码身份

本文是源码绑定的条件数学推导，未 import 模型、未运行 forward、未生成数据、未拟合、未读取新的 holdout、未调用 HIA。它不修改已冻结的 receiver 研究。以下“实数参考”把原离散格式中的系数按数学实数解释；它不把 NumPy FP32 的 Thomas 消去、expm1、tanh 或舍入说成逐 bit 列随机算子。

仓库为 TrillionniumFoundation/hepta-private-ci，固定 commit 为 **951e6f06b6b5a0595a3714df7767426f8e71c546**。前三个文件已完整只读并核对；第四个文件取得完整固定字节并核对本文相关的 SUPPORT/TRUTH 常量及 geometry 接线：

| 文件（相对于仓库） | SHA256 | Git blob |
|---|---|---|
| qualification/hcsn_continuation_20261205/dynamic_network/model.py | e24dd3073101785d361a573b9d548a0c766089c867789483696e960e0ea4193a | 63dba78acc3178977c90627c2fd671896a35d0a5 |
| qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py | fe8013f7d6a6d70f3c087ebd869d79fbbf533dd852ce287f5d9f1183853ab696 | 46cf2c980f9017da7ea00bd606e6543fb7e4654f |
| qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py | 35d722c1729cd5e4e44229004b1e2f023651331dce846684e8ad2d8e72343e3f | 24922df4c8e76098b4c5e654af2cef1faf1d7db4 |
| qualification/hcsn_reset_identification_20261204/hx_reset_bridge/study.py（reset 常量） | 3e362cceeda9164d729ad2f782f448cc783a1c5e258b0035973ef02b8d1cf7de | 5d7ee99c4a58df474c89edb58179e102aa7ed38e |

来源链接：[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/model.py)、[backend.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)、[原 rates/geometry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_reset_identification_20261204/dynamic_flux_qualification/study.py)。

实际默认 HCSN 为 26 个 active 网格坐标加 2 个 refractory age 坐标，DT=0.025，DIFFUSION=0.004，TOP=1.3，dx=TOP/26=0.05，drive=30 tanh(raw/30)。模型每格传出 3 个线性特征；两个 age 行完全相同。本文把固定 reset 向量记作 r。原 [reset 常量源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_reset_identification_20261204/hx_reset_bridge/study.py) 明确 SUPPORT=(0.15,0.40,0.65)、TRUTH=(0.25,0.50,0.25)；geometry(26) 将其放到零基 active 坐标 (2,7,12)。因此此固定 reset 表的非零项为精确 dyadic (1/4,1/2,1/4)，r≥0、1ᵀr=1 已由这个具体构造闭合。后续证明仍显式需要该条件；不能从“曾经采样 mass error 很小”升级为任意版本或整个 FP32 更新的精确守恒证明。reset、force 和 reward 固定，训练输入/反馈权重另行处理。

## 1. 写出真正的 extended state 算子

令 h=DT，m=26，s=(p,a₀,a₁) 属于 m+2 维概率单纯形。Q(u) 是 active 部分的列生成矩阵：

- Qjj=−(upⱼ+downⱼ)；
- Q(j+1),j=upⱼ，Q(j−1),j=downⱼ；
- up(m−1)=0，down₀ 的流量离开 active 网格。

因此 1ᵀQ=−down₀ e₀ᵀ。原 Thomas 更新在实数参考中正是

\[
R(u)=(I-hQ(u))^{-1},\quad
v=R(u)p,\quad f(u)^T=h\,down_0(u)e_0^TR(u).
\]

非负有限 rates 使 I−hQ 为 nonsingular M-matrix，R≥0。由
1ᵀ(I−hQ)=1ᵀ+h down₀e₀ᵀ 得

\[
1^TR+f^T=1^T,\qquad f^T\ge0,\qquad \|R\|_1\le1.
\]

扩展更新为

\[
s^+=A(u)s,\qquad
A(u)=
\begin{pmatrix}
R(u)&r&0\\
0^T&0&1\\
f(u)^T&0&0
\end{pmatrix}.
\]

A 非负且每列和为 1。对任意两个等质量状态，以 TV(s−s′)=½||s−s′||₁ 记距离，同一 u 下只能直接得到 TV(A(u)(s−s′))≤TV(s−s′)。

## 2. 一步严格 TV 收缩在完整状态域上不成立

取 s=e_age0，s′=e_age1。这两个状态的 3 个传出特征完全相同：在实数参考中均为 (9.8,−0.6,−0.5)。其他 Cell 状态和外部输入相同，则无论当前反馈权重怎样，本步 raw 和 drive 均相同。

然而

\[
A(u)e_{\mathrm{age0}}=(r,0,0),\qquad
A(u)e_{\mathrm{age1}}=(0,1,0).
\]

两输出支撑不交，故更新前后 TV 均为 1。这不是仅有边界点的例子：在允许小扰动的内部点，把 ±ε(e_age0−e_age1) 加入两状态，仍具有同样的 message/drive 与不缩的 TV 差异。

因此，只要所声明的域包含这对 age 方向的变化，且每 Cell 误差用普通 L1/TV，一步非负误差矩阵的对角局部保留系数必须至少为 1。任何正 v 都无法使该 M 满足 Mv≤qv、q<1。

这不证明 HCSN 发散，也不证明实际已生成轨迹能到达全部单纯形点；它证明“一步 TV 收缩”不能在完整状态域上直接作为其未验证前提。合法替代包括两步或更长时间块、在等质量子空间上证明另一种范数，或严格证明更窄可达域。三个投影特征相同也不代表未来状态相同：age phase 信息在后续 reset 中会显现。

## 3. 不依赖样本 Jacobian 的 drive 灵敏度界

暂取连续 Bernoulli 函数 B(z)=z/(exp(z)−1)，B(0)=1，而不把浮点分段近似当成精确连续函数。对所有实数 z，−1≤B′(z)≤0。一个直接证明是 B(z)=1/∫₀¹exp(tz)dt，所以 B′<0；再由 B(−z)=B(z)+z 得 B′(z)>−1。z=0 处导数为 −½。

令 κ=DIFFUSION/(dx·TOP)。原 rates 的 pe 对 u 导数是 −dx/TOP，故内部网格

\[
up_j'=\kappa B'(-pe_j),\quad down_j'=-\kappa B'(pe_j),
\quad |up_j'|+|down_j'|=\kappa.
\]

顶部把 up 及其导数置零，只使上界变小。逐列求绝对值可得 ||Q′(u)||₁≤2κ。由逆矩阵导数

\[
R'(u)=hR(u)Q'(u)R(u),\qquad
\|R'\|_1\le h\|Q'\|_1.
\]

因为 f′ᵀ=−1ᵀR′，A′ 只有 active 输入列非零，且

\[
\tfrac12\|A'(u)\|_1\le\|R'(u)\|_1
\le 2h\kappa=:\beta.
\]

对概率状态 s，积分得到

\[
TV((A(u)-A(v))s)\le\beta|u-v|.
\]

按源码中的精确十进制实数参考，
h=1/40、DIFFUSION=1/250、dx=1/20、TOP=13/10，
因此 κ=4/65、**β=1/325**。这个有理数不是 FP32 执行的无条件常数；FP32 已舍入的物理常数、B 的截断小参数分支和底层数值误差，需要单独包络。

外层 drive φ(raw)=30 tanh(raw/30) 的实数导数≤1，不能再凭空乘或除一个 30。

## 4. 从有界 drive 写出显式两步 mixing 下界

固定 |u|≤U=30 与有限 force 表。记

\[
z_j^-=(REFERENCE-force_j)dx/DIFFUSION-(dx/TOP)U,\quad
z_j^+=(REFERENCE-force_j)dx/DIFFUSION+(dx/TOP)U,
\quad S=DIFFUSION/dx^2.
\]

B 递减，因此对于内部边：

\[
up_j\ge S B(-z_j^-),\quad up_j\le S B(-z_j^+),\quad
down_j\ge S B(z_j^+),\quad down_j\le S B(z_j^-).
\]

顶部 up=0，不纳入所需正相邻边的最小值。可用这些显式数选取

\[
0<r_{\min}\le\min\{\inf up_j:j<m-1;\ \inf down_j:j>0\},
\quad
\lambda\ge\max_j\sup(up_j+down_j)>0.
\]

无需连续优化：逐项代入有限表及端点即可；必须使用有保证的向外舍入，不能用普通浮点的最小值冒充严格下界。

令 P(u)=I+Q(u)/λ，a=hλ/(1+hλ)。P 非负、列次随机，且

\[
R(u)=\frac1{1+h\lambda}\sum_{k=0}^{\infty}a^kP(u)^k.
\]

沿任意 active 坐标 k 到 j 的最短邻接路径，长度 d=|j−k|≤25，得到

\[
R_{jk}(u)\ge
\frac{h^d\prod_{\text{path}}rate_{\min}}
     {(1+h\lambda)^{d+1}}=:L_{jk}>0.
\]

这是真正可从 rate 区间与 Thomas 矩阵构造的下界。一个更保守但简单的统一形式是

\[
\theta=\frac{h r_{\min}}{1+h\lambda},\qquad
c_R=\frac{\theta^{25}}{1+h\lambda},\qquad R_{jk}\ge c_R>0.
\]

对两个可不同的 drive u₀,u₁，A(u₁)A(u₀) 的 active 行有三类输入列：

\[
\text{active 输入}:R_1R_0,\quad
\text{age0 输入}:R_1r,\quad
\text{age1 输入}:r.
\]

本版本可选 j*=7、r(j*)=1/2；一般选择一个 r(j*)>0 的 reset 位置即可得到所有列共享的质量下界

\[
\epsilon_{\rm one}
=\min\{r_{j*},c_R,26c_R^2\}>0.
\]

更紧的、仍显式的 common minorization 是

\[
b_j=\min\{r_j,(Lr)_j,\min_k(L^2)_{jk}\},\qquad
\epsilon=\sum_j b_j.
\]

各列逐行至少为 b，因此 0<ε≤1，并可写 A₁A₀=b1ᵀ+(1−ε)\widetilde A，其中 \widetilde A 为列随机矩阵；ε=1 时余项为零。等质量差异满足

\[
TV(A_1A_0(s-s'))\le(1-\epsilon)TV(s-s').
\]

如此得到的是任意允许驱动序列的两步实数 mixing 充分界，而不只是“紧致性保证存在”。ε 可能极小；不得删掉小数、用 underflow 到零假装证明失效，或者据存在性宣称有实用收敛速度。本文没有计算当前 force 表的 ε 数值，也未声称当前反馈权重通过该界。

## 5. 将消息与反馈接入两步 Circuit 矩阵

本节限定**同步、每 tick 全 Cell 更新、两条轨迹相同投递时刻且无跨 tick 陈旧消息**，并使用相同固定参数、相同外部输入。它没有把异步通信原样折成两步模型。

令 F 为固定 28×3 特征表，wᵢⱼ 为 Cell j 的三维消息接到 Cell i 的 feedback 权重。定义

\[
C_{ij}=\operatorname{osc}(Fw_{ij})
=\max_k(Fw_{ij})_k-\min_k(Fw_{ij})_k\ge0.
\]

对等质量状态差，常数偏置在内积中消失，故
|wᵢⱼᵀFᵀ(sⱼ−s′ⱼ)|≤Cᵢⱼ TV(sⱼ−s′ⱼ)。原 reward 两列在 [0,1]，scale=(10,3,2)，所以还有较松的
Cᵢⱼ≤10|wᵢⱼ,0|+3|wᵢⱼ,1|+2|wᵢⱼ,2|。
全非负 C 不保留有符号抵消，因此是充分证书用的保守量。

写 eᵢ(t)=TV(sᵢ(t)−s′ᵢ(t))，则
|δu(t)|≤Ce(t)，一步 e(t+1)≤B e(t)，B=I+βC。
两步差异需要沿驱动扰动作 telescoping，而不能把两个实际不同 u 的映射当成同一个线性积：

\[
e_i(t+2)\le(1-\epsilon)e_i(t)
+\beta(|\delta u_i(t)|+|\delta u_i(t+1)|).
\]

这是先用同一条参考驱动序列的 A₁A₀ 控制初始差异，再用 A 的 TV 非扩张与第 3 节灵敏度控制两次驱动变化。代入中间一步界，

\[
e(t+2)\le M_2e(t),\qquad
\boxed{M_2=(1-\epsilon)I+2\beta C+\beta^2C^2}.
\]

若不同 Cell 有 βᵢ、εᵢ，令 Dβ=diag(βᵢ)，对应
M₂=diag(1−εᵢ)+2DβC+(DβC)²。

例如 Cv≤cv、v>0，且

\[
2\beta c+(\beta c)^2<\epsilon,
\]

则 M₂v≤q₂v，q₂=1−ε+2βc+(βc)²<1。这里给出了接入非负 Circuit 证书的真实算子级条件。它可能极为保守；未通过不等于真实系统不稳定。C=0 时仍可得到两步收缩，而一步 TV 证书仍不成立。

若每一步在正确共同域中另有 TV 扰动 d(t)，同一分解给出
e(t+2)≤M₂e(t)+B d(t)+d(t+1)。扰动可包含已证明界内的数值误差或额外输入/模型改变；不能把未经界定的误差直接写成一个小数。

延迟、事件触发、丢包、异步更新会使 u(t+1) 依赖更长的接收历史。必须重新建立块历史和更新时间索引，或在原时间网格用增广状态证明；不能把旧延迟 D 原封不动放进两步证书，也不能把只在相同投递序列上成立的稳定性说成密集与稀疏策略之间的准确率等价。

## 6. 实际 FP32 需要哪些额外证据

backend.py 的 rates 小参数分支、expm1、Thomas 消去、event 乘法、reset 乘加与外层 tanh 都在 FP32。实数列随机性质没有自动成为逐 bit 不变量；观察到近似 mass=1 也不是任意输入域的证明。两个实数解析分支的极小截断差异亦应归入误差，而非未经处理地套用全域连续导数。

可建立一个不使用 BP 的局部数值证据接口：

1. 固定原运算顺序与 source/runtime 身份，记录实际有限 rates、p、计算出的 v̂、event 与下一状态。只读这些中间数不改变原运算。
2. 对非负 rates 构造精确参考 K=I−hQ，并用向外舍入或精确浮点位值的有理数算术界定 residual ρ=p−Kv̂。
3. 由于 R≥0 且 1ᵀR+h down₀e₀ᵀR=1ᵀ，active 误差与同一 event 误差合在一起满足
   ||[v̂−Rp; h down₀(v̂₀−(Rp)₀)]||₁≤||ρ||₁。
   这比随意使用未验证的矩阵条件数更直接。
4. 另外界定 event 单独乘法、reset 乘加、reset 表舍入，以及实际 rates 相对连续参考 rates 的误差。shift/copy 只有在确认为同 dtype 的原样搬运时才可记作无算术误差。
5. 若实际状态离开精确概率单纯形，必须给质量/正性共同域及相应系数放大，或者把与理想轨迹的数值偏差作为受控扰动；不得偷偷归一化改变原模型。

以上只是验证接口与数学界，不是新增已经实现/通过的证书。实际要闭合的仍是 interval rate/solve 误差、共同状态域、参数版本的统一 C/ε、以及通信调度前提。当前训练或 holdout 分数没有用于选择这些推导条件。

## 可否证结论

- 若声称该 28-state HCSN 在完整概率单纯形上一步严格 TV 收缩，age0/age1 反例直接否证。
- 若声称 block 证书适用于实际父体，应交付真实 force/reset rate 区间、向外舍入 ε、C 与正 v/q₂；本文没有替代这些物件。
- 若把有符号 recurrence 权重的谱半径或样本 Jacobian 最大值直接当作上述 M₂ 的全域界，前提不成立。
- 若未来完整证书通过，它只证明声明范数、域、版本与调度下的误差稳定；不证明任务信息充分、teacher 一致、真实有用工作、foundation model 涌现或来源授权。

## 版本补充

本 v2 仅在 v1 已审数学推导上加入第四个固定源码的 reset 常量与对应网格索引，闭合本版本 r 的概率条件；没有更改实验、模型、公式条件、候选或阈值，没有执行新的数值检验。原 v1 文件保留。
