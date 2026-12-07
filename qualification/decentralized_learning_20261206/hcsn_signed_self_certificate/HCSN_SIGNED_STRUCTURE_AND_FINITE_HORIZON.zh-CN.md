# Signed self 搜索的可辨识边界与有限时域 Circuit 增益

本稿是唯一 v2 运行之后的只读结构推导。没有新增 LP、模型 forward、fit、episode 或 holdout，没有修改既有 source、候选、精度、预算或失败结果。文中新的解析界不被追溯计作旧资格运行的通过结果。

固定研究源见 [source v2](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/91bff90361a0d3cc2815d2d41a4ea88befb0469f/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/source_v2)。完整结果已发布于 [唯一 v2 结果及原始归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4ed53a0ae57869e999d2d3f3c5c2e45c34e7439/qualification/decentralized_learning_20261206/hcsn_signed_self_certificate/results_attempt_01/README.zh-CN.md)。发布清单 Git blob 为 e7b8c27496a85dd8ca995c02b5706b63e3c03dc8，archive blob 为 78744ab6431f076be99019347357a0bb11db4a2d；原结果与失败保持不变。

## 1. 这次运行究竟区分了什么

实际执行了 177 次数值 LP，全部返回 infeasible；35 个候选尝试完五个 q，1 个候选只尝试前两个 q，60 个候选没有 LP 调用。61 个候选触发后续搜索停止记录。最后全部 96 个实际候选都是预声明的 uniform fallback。

严格验证反驳了这 96 个固定权重，两个路径的年龄方向比值精确为 19 和 8。这个 uniform 负例在执行前已经推导，因此本轮不能据它宣布新的一般不可能定理。现有结果没有分离以下四种因素：

| 因素 | 当前可以说什么 | 不能从现有结果推出什么 |
|---|---|---|
| age/reset 与路径几何 | uniform 两路径确实失败；旧 v1 的另一条路径还有任意正权重解析障碍 | 新 v2 两路径对所有正权重均失败 |
| q 搜索网格 | 最大提名 q 是 1−2⁻²⁰，严格小于验证 q_cert=1−2⁻²⁴ | 在 q_cert 可行的权重一定能在原 q 网格中被提名 |
| 权重上限 | 每个坐标只允许 1≤w_i≤65536 | 不满足此范围的正权重也不可行 |
| self feedback | 验证实际使用了有符号 Jacobian 的完整定义 | 数值 LP 失败或 uniform 反例由 feedback 导致 |

数值 infeasible 没有附经严格区间验证的不可行对偶证书，故其证明力仍是有限搜索的观察。审计通过仅表示原数据一致，不提升搜索状态的数学等级。

### 1.1 q 网格与最终门槛之间确有逻辑空档

对固定路径和权重，记真实最坏增益为 q_⋆。如果

\[
1-2^{-20}<q_\star\le1-2^{-24},
\]

则同一权重会被全部原提名 q 排除，却满足最终证书门槛。这个区间非空。原网格不是最终验证阈值的完备可行性测试；这不表示实际父体的 q_⋆ 落在该区间。

### 1.2 有限权重上限也会排除某些合法范数

路径范数对 w 的整体缩放不敏感，但坐标比例重要。原约束意味着 max(w)/min(w)≤65536。一般矩阵的稳定性不保证存在满足此比例限制的对角加权 ℓ₁ 范数。

例如对两个坐标的非负交叉算子

\[
H=\begin{pmatrix}0&b\\c&0\end{pmatrix},\qquad b,c>0,
\]

加权 ℓ₁ 门要求 bw_1≤qw_2 与 cw_2≤qw_1。即使 bc<q²，使无限制正权重可行，只要 b/q>65536，原比例范围仍不可行。这是有限权重限制的代数反例，不是对本轮 HCSN 参数的诊断，也没有运行该例子的数值实验。

## 2. 新的必要条件：完整 self 族包含全部 passive 转移族

使用协议的 28 维实数参考状态：26 个 active 坐标及 age0、age1。其转移为

\[
A(u)=
\begin{pmatrix}
R(u)&r&0\\
0&0&1\\
f(u)^T&0&0
\end{pmatrix},
\]

其中 r 是固定、非负且质量为 1 的 reset，R=(I-hQ)^{-1}，fᵀ=1ᵀ−1ᵀR。对应 self Jacobian 为

\[
J(u,s)=A(u)+g(u)[A'(u)s]c^T,\qquad
g(u)=1-(u/30)^2 .
\]

age 两列不依赖 u，所以

\[
A'(u)e_{\mathrm{age0}}=A'(u)e_{\mathrm{age1}}=0.
\]

因此在本次放宽验证域 s∈Δ²⁸ 内，对每个 u 都有

\[
J(u,e_{\mathrm{age0}})=J(u,e_{\mathrm{age1}})=A(u).
\]

对任何固定路径范数 N_w，必然有

\[
\sup_{u,s}\|J(u,s)\|_{N_w,Z}
\ge \sup_u\|A(u)\|_{N_w,Z},
\qquad Z=\{z:\mathbf1^Tz=0\}.
\]

这不是近似，也不依赖 seed 或 self 权重 c。任何完整 simplex self 证书，首先必须满足同一个 passive-family 必要条件。改变 self feedback 无法消除这个嵌入的子问题。

但现有 LP 返回值没有指出是哪个约束导致不可行，不能据上式倒推出 passive 子问题已经失败。若未来需要继续研究，先验证这个共享子问题比重复提名 48 份相同的必要约束更有辨识力。该后续验证尚未执行。

这个必要条件属于本次放宽 family。若未来改成从特定初态出发的可达管，且证明排除了 age 顶点或某些 u/s 组合，必须声明为不同命题，不能沿用“全 simplex”表述。

### 2.1 年龄方向为何不能诊断 feedback

实际固定特征的 age0/age1 两行完全相同，故

\[
c^T(e_{\mathrm{age0}}-e_{\mathrm{age1}})=0.
\]

于是对任何 s,u，

\[
J(u,s)(e_{\mathrm{age0}}-e_{\mathrm{age1}})
=r-e_{\mathrm{age0}}.
\]

本轮 uniform 反例因此完全绕开了有符号 feedback 项。其 19/8 比值源于路径前缀距离与 reset 位置。这解释了为何严格反驳这些 fallback 不能回答“反馈是否破坏稳定”。

## 3. 新的实数驱动扰动界：把底部逃逸作为吸收态

以下推导只针对已定义的实数参考算子。它没有宣称实际 FP32 Thomas、舍入、分支或质量漂移保持这些恒等式。

原 rates 的固定来源是 [backend.py / rate32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/951e6f06b6b5a0595a3714df7767426f8e71c546/qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py)，Git blob 46cf2c980f9017da7ea00bd606e6543fb7e4654f，已由 v2 PINS 绑定。对本稿声明的实数参考，

\[
p_j(u)=(r_{\rm ref}-\mathcal D\,u/V_{\rm top}-F_j)\Delta x/\mathcal D,
\qquad p_j'(u)=-\Delta x/V_{\rm top}.
\]

这里连同中间的除法都按参考实数运算解释；不是声称原 FP32 的中间比值、舍入分支或其导数满足同一精确等式。

令 h>0 为时间步，𝒟>0 为 diffusion，Δx>0 为空间步，V_top>0 为原 drive 标度，并令

\[
\kappa=\frac{\mathcal D}{\Delta x\,V_{\rm top}}.
\]

原 rates 使用 Bernoulli 函数 B(z)=z/(e^z−1)，B(0)=1。已知 B′∈[−1,0]，且由 B(−z)=B(z)+z 得

\[
B'(z)+B'(-z)=-1.
\]

对未关闭的内部边，

\[
u_j'=\kappa B'(-p_j)\le0,\qquad
d_j'=-\kappa B'(p_j)\ge0,
\]

因此 |u_j′|+|d_j′|=κ。顶端上行边固定关闭，其导数为零；不会增大下面的界。

### 3.1 保守的 27 维生成元

把唯一 bottom escape 当作流入一个真实吸收坐标，而不是把它作为丢失的质量。定义

\[
\bar Q(u)=
\begin{pmatrix}
Q(u)&0\\
d_0(u)e_0^T&0
\end{pmatrix}.
\]

它的非对角项非负，每列和为零。每个 active 列的导数绝对值和为

\[
|u_j'+d_j'|+|u_j'|+|d_j'|\le 2\kappa,
\]

边界列仍满足同一上界，吸收列的导数为零。因此

\[
\|\bar Q'(u)\|_1\le2\kappa.
\]

这里的范数是完整 27 维诱导 ℓ₁ 范数，bottom derivative 的质量项已经包含在同一列中，不能再在外面重复加入。

### 3.2 使用列随机 resolvent

令

\[
K(u)=(I-h\bar Q(u))^{-1}
=\int_0^\infty e^{-t}e^{ht\bar Q(u)}\,dt.
\]

由于每个半群矩阵非负且列随机，K 同样非负且列随机，故 ∥K∥₁=1。其块形式为

\[
K(u)=
\begin{pmatrix}
R(u)&0\\
h\,d_0(u)e_0^TR(u)&1
\end{pmatrix}.
\]

求导得到

\[
K'(u)=hK(u)\bar Q'(u)K(u).
\]

明确取 27 维输入 \(x=(s_{\rm active},0)\)，最后一个吸收坐标初始为 0；这时 x≥0 且 ∥x∥₁=m_active(s)=m≤1。一般带有吸收质量的输入，应先剔除其吸收分量，因为 K′ 的吸收列恒为 0，不能把整个输入质量直接称作 active mass。

对于这个 x，K 保持其 ℓ₁ 质量，且 K′x 的总质量为零。因此

\[
\mathrm{TV}(K'(u)x)
=\tfrac12\|K'(u)x\|_1
\le h\kappa\,m.
\]

在原 28 维 A 中，reset 与 age-shift 不依赖 u，A′只作用于 active 部分。把上述导数嵌回原坐标可得

\[
\boxed{\mathrm{TV}(A'(u)s)\le
\beta_\star m_{\rm active}(s),\qquad
\beta_\star=h\kappa
=\frac{h\mathcal D}{\Delta x V_{\rm top}}.}
\]

特别地，在整个 simplex 上 β_⋆ 即为统一上界。它比此前分别控制 active 与逃逸分量后得到的 2hκ 界少一因子 2。这里的 h、𝒟、Δx、V_top 均应取原已冻结 binary32 位值对应的精确实数，不能悄悄替换成理想十进制常数或某个简化分数。

对固定 s 积分还得到

\[
\mathrm{TV}((A(u)-A(v))s)
\le\beta_\star m_{\rm active}(s)|u-v|.
\]

该改进没有更改此前 M₂ 计算或 12 个负结果。旧 shortest-path epsilon 极小的结构问题，也不会因常数减少一半就自动解决。

## 4. 不要求全局严格收缩的有限时域误差界

考虑两条实数参考轨迹，所有 Cell 状态均在 simplex 内，使用相同的固定图、同一同步更新顺序和同一投递语义。记

\[
e_i(t)=\mathrm{TV}(s_i(t)-\tilde s_i(t)).
\]

设原 raw drive 中来自 cell j 的系数为 c_ij=F w_ij，定义 C_ij=osc(c_ij)=max(c_ij)−min(c_ij)。由于两状态差为零质量，

\[
|c_{ij}^T(s_j-\tilde s_j)|\le C_{ij}e_j.
\]

原外层 30 tanh(raw/30) 是 1-Lipschitz。A 对固定 u 为列随机矩阵，因而对零质量差 TV 非扩张。拆开状态误差和 drive 误差后可得

\[
e_i(t+1)\le
e_i(t)+
\beta_\star\sum_j C_{ij}e_j(t)+d_i(t),
\]

其中 d_i 必须由已声明的外部输入、合法消息扰动或另外已证的零质量扰动界构造，不能只是把所有实现误差命名为 η。

更明确地，若 raw drive 差满足 |Δraw_i(t)|≤Σ_j C_ij e_j(t)+ν_i(t)，则可以取 d_i(t)=β_⋆ν_i(t)；另外加入的 η_i 只有在扰动作用后仍属于声明的 simplex、且其零质量 TV 界已经证明时才合法。

令 M=I+β_⋆C，则对任何有限非负整数 n，

\[
e(n)\le M^n e(0)+
\sum_{k=0}^{n-1}M^{n-1-k}d(k).
\]

这是分量非负的有限时域上界，不要求 ρ(M)<1。因为参考状态属于 simplex，还可与逐分量上界 1 取较小值。若已经证明比较轨迹的 active mass 有共同上界 m_i(t)<1，可以在相应行使用更小的 β_⋆m_i(t)；观察到几个样本的 active mass 较小，不能充当该证明。

### 4.1 当前三角跨 Cell 图有闭式路径和

已固定的 recurrence 只有 self 和 0/1→7 跨 Cell 边。于是

\[
M=\operatorname{diag}(a_i)+N,\qquad
a_i=1+\beta_\star C_{ii},
\]

且 N 仅可能有 N_70=b_0=β_⋆C_70、N_71=b_1=β_⋆C_71 两个非零元素。对 j∈{0,1}，

\[
(M^n)_{7j}
=b_j\sum_{k=0}^{n-1}a_7^{n-1-k}a_j^k
=
\begin{cases}
b_j(a_7^n-a_j^n)/(a_7-a_j),&a_7\ne a_j,\\
b_jn a_7^{n-1},&a_7=a_j .
\end{cases}
\]

对角元素为 a_i^n，其他跨 Cell 元素为零。该式明确区分自反馈放大与一次 feedforward 传播，不把无限时域统一收缩设为唯一可用证书。

如果未来允许版本切换，应使用实际矩阵乘积与显式状态迁移误差；逐版本的 ρ<1 不保证任意切换稳定。若路由器在两条轨迹中会选出不同路径，上述“同一图/投递”的比较前提也失效，需要路由 margin 或单独的切换分析。

### 4.2 与任务输出相连的验收方式

若读出对各状态满足已证的 Lipschitz 系数 ℓ_i≥0，则

\[
|\hat y(n)-\tilde y(n)|\le\sum_i\ell_i e_i(n)
\]

给出有限时域输出扰动界。在固定候选集的 argmax 分类中，若原最高与次高 logit 的 margin 超过两倍最大 logit 扰动，argmax 可以保持。真实路由若另有 eligibility、拒答或置信门，还需分别检查那些边界。没有相应 margin 时，有界状态不保证动作不变。

需要长期记忆时，应声明所需 horizon、输入可区分性、读出精度和任务容差。全局统一 q<1 会指数压缩相同后续输入下的初态差，不能同时被解释为无限期稳健保存任意初始信息。真实 Memory 外部存储、按任务触发的重置、有限深度计算和有界但不统一收缩的 Cell，均是不同设计方向，需要分别资格。

### 4.3 仍未被该推导覆盖的实现义务

实际 FP32 状态可能存在质量漂移；非零质量差不属于 Z，不能直接放进路径范数或零质量 TV 推导。需要单独证明质量控制/分量误差，或明示采用某个经验证的概率投影；本稿没有修改实现。

陈旧消息、量化、丢包和异步更新需要与真实 receipt 语义对应的 d_i 或历史窗口递推。网络当前权限、撤回与发布线性化也不由数值增益界提供。上述推导只提供一个更合适的有限时域数学目标，不是这些义务已经完成的声明。

## 5. 下一项应生成哪种有辨识力的证据

本稿不授权另一次执行。若后续要研究路径可行性，优先问题应是 passive-family 的严格必要约束，而非再让所有 self 候选回退到已知失败的 uniform 权重。

对某些冻结点的 H_σ=P A(u_σ)B，固定 q 的路径条件为

\[
\sum_i |(H_\sigma)_{ij}|w_i-qw_j\le0.
\]

可把这些约束与 1≤w≤R 写成 Aw≤b。一个数值 solver 的 infeasible 状态不够；真正可独立检查的否定证书可采用 y≥0、yᵀA=0、yᵀb<0 的严格 Farkas 证书。

若矩阵项是严格区间，先以各系数的精确下界 L≤A 构造放宽约束 Lw≤b（这里 w≥0 是必需条件）。证明这个更宽可行集仍为空，才足以反驳原约束。对偶向量及严格余量均须保存、以有理/区间算术验证；现有 177 次日志没有这样的证书，不能补写为已有结果。

如果目标转为实际有用 Circuit，则应直接围绕冻结任务时域、完整接收信息、读出类、误差和成本选择验收量。上面的 passive 必要条件、β_⋆ 与三角有限时域路径和，为这个选择提供解析基础；它们不保证自动组织、普适表示或 foundation model 已经形成。
