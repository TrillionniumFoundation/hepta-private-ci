# 因果 population-feedback 数学与接口独立复核

审阅对象：

- 数学正文 Git blob f0477d52197e06716e94d56d3c6712719add106c。
- 接口契约 Git blob 9812768b7780d97c3a9075839b7c0b04bc2c25c6。

结论：K 步共同原子、反馈比较矩阵、完整 JVP/VJP 与接口的同步时间顺序在声明条件下成立。未发现需要阻断实现的数学错误。本复核没有导入或调用 population/coupled 科学模块，没有资格运行、求解或训练。实现仍须单独冻结、执行及原数组审查。

## 1. 共同原子为何成立

每 cell 固定格点、扩散、queue 长度和相对 reset 分布。假设 Δt>0、σ_i>0、严格 CFL 裕量 s_*i>0；任选一个 reset 支持节点 j_i*，使 v_i,j_i*>0。取
\[
K\ge\max_i\{N_i-1,R_i,1\}.
\]

以 j_i* 为共同 atom 比“queue 释放后再统一走到节点 1”的构造更紧。从 active 节点到 j_i* 最多 N_i−1 次相邻跃迁；从任一 queue 槽经过最多 R_i 次推进即可以正概率释放到 j_i*。剩余时间均在该 atom 自环。strict CFL 为所有 active 节点提供统一正的 stay 概率；σ>0 为所需左右跃迁提供统一正下界。顶点只需要向内跃迁，修正后的双倍扩散 downward rate 不破坏该下界。

将正文列出的四个概率下界的最小值记为 η_i。确定性 queue 推进的概率为 1，因此每条补齐后的 K 步路径概率至少 η_i^K。这个下界对任意有限输入序列统一成立，不要求冻结后的 rates 在 K 步内不变。这里的“冻结输入乘积”意为将每个时刻的实际 I_n 当作给定，构成时变 Markov 核乘积。

所以
\[
P_i\ge\epsilon_i e_{j_i^*}{\bf1}^{\mathsf T},
\qquad \epsilon_i=\eta_i^K>0.
\]
减去共同 atom 后的余项非负且每列和为 1−ε_i。对每个 cell 零和的扰动，
\[
\|P_i\delta x_i\|_1\le(1-\epsilon_i)\|\delta x_i\|_1.
\]
合并 cell 得 \(\kappa_0=\max_i(1-\epsilon_i)<1\)。

必须限定每个 cell 各自零和，不能只限定全网总和为零。不同 cell 之间相反的质量差虽然全网和为零，却分别永久保留，不会被 block-diagonal 原核消除。

## 2. 反馈导数和 K 步矩阵

固定当前 x，输入导数 G 的第 i 列仅支撑该 cell。一份 downward 流的输入变化分别改变源格和目的格；吸收目的地是 queue 最后槽。因而
\[
\|G\|_1\le
g=\max_i\frac{\Delta t\,\Delta v_i M_i}{2h_i}.
\]
此界用的是 cell 总质量 M_i，不是错误地假设 active 质量恒为 1。每列 G 的 cell 总和为零。

固定参数、外部输入的一步状态 Jacobian 确为
\[
J=
\begin{pmatrix}
T+GZL&GW\\
\alpha B D H L&(1-\alpha)I
\end{pmatrix},
\qquad D=\operatorname{diag}(\operatorname{sech}^2\eta).
\]
正文的非负比较矩阵 \(\mathcal M\) 因此成立。上左块通常含负元素，不能沿用列随机 T 的非扩张结论。单独 \(1-\alpha<1\) 也不能推出联合收缩。

记 \(a_f=g\|ZL\|_1,b_f=g\|W\|_1,c_f=\alpha\|B\|_1\|HL\|_1,d_b=1-\alpha\)。沿任意轨迹对概率扰动使用 variation of constants，初始项用 κ_0，其余 stochastic 乘积只用范数≤1，中间扰动用 \(\mathcal M^j\)。于是
\[
(\mathcal C_K)_{1,:}
=(\kappa_0,0)+(a_f,b_f)\sum_{j=0}^{K-1}\mathcal M^j.
\]
边界扰动递推的衰减卷积直接给出
\[
(\mathcal C_K)_{2,:}
=(0,d_b^K)+c_f\sum_{j=0}^{K-1}
d_b^{K-1-j}(1,0)\mathcal M^j.
\]
两行索引正确，含 \(\alpha=1\) 时的 \(d_b^0=1\) 项。范围 \(0\le\alpha\le1\) 保证这些比较项非负。若 α=0，第二对角项为 1，严格谱半径条件本身便不成立；无需把 α=0 误报为稳定例。

非负 2×2 矩阵 \(\rho(\mathcal C_K)<1\) 的对角/行列式判据也正确。它提供统一加权范数下的 K 步收缩，不是每步 Jacobian 都收缩的结论。

从线性扰动到两条有限差分轨迹还需要以下一步：固定质量 simplex 与不变边界盒的乘积是凸集；沿初态连线积分 K 步映射的 Jacobian。共同 atom 和导数界对连线的每条轨迹均统一成立，故得到相同的有限差分收缩界。常输入时 F 的 K 次迭代是该完整不变域上的收缩；其唯一固定点也被 F 保持，从而是 F 的唯一吸引固定点。公共时变输入只得到同驱动轨道忘记初态，不自动得到静态平衡。

## 3. VJP 与事件通道

正文的完整反向顺序正确：

1. 原 one-step core reverse 将下一步 queue 最后槽伴随与当前事件损失伴随相加，得到 \(\zeta=\bar q^+_{R-1}+\bar e\)。
2. 以固定 I 的局部 reverse 得到 \(\widetilde{\bar x},\bar I,\bar w_C,\bar w_P\)。
3. 由保留的下一步边界伴随计算
\[
\bar\eta=D\,\alpha B^{\mathsf T}\bar b^+,\qquad
\bar m=Z^{\mathsf T}\bar I+H^{\mathsf T}\bar\eta.
\]
4. 当前状态伴随为
\[
\bar x=\widetilde{\bar x}+L^{\mathsf T}\bar m,\qquad
\bar b=d_b\bar b^++W^{\mathsf T}\bar I,
\]
再加任何直接状态损失项。

W、Z、H、β 的外积梯度，以及通用 B、α 梯度，维数与符号均正确。局部权重梯度中的 Call 负号、Risk 正号由
\[
I+w_P P-w_C C
\]
直接产生。事件输出对当前 x/I 的显式导数也正确；其额外反馈链必须经过同一 \(\bar I\)，不能将生成的 I 序列冻结后只做孤立 cell 的整段 reverse。

首版固定 B/α/L 合法。若后续学习 L，两个 m 使用分支都必须贡献梯度；若学习 grid、reset、queue 长度或依赖绝对坐标的 features，则当前公式不完整，须另定义接口与资格。

## 4. 接口时间与坐标

接口统一使用旧 x_n、b_n 计算 m_n、I_n、η_n，两个 cell 均完成后才发布新状态。当前 u_n 可影响 x_{n+1} 和 e_n，却不直接影响 b_{n+1}；它对过滤器的影响最早通过下一时刻的 m 进入。改变未来 u_k 时，x_n/b_n 的不变前缀是 n≤k；I_k 本身当然会立即改变。

b0 的导数保持 margin 初态固定，与“保持绝对 V 分布固定”不同。当前模型定义 V=b+S，绝对运动本身包含 db，所以不额外加入边界扫过固定 V 分布的吸收。正文已准确说明此范围；b 是设计的过滤状态，而非已证明最优的移动 QVI 边界。

## 5. 实现与解释的保留条件

- 多步收缩针对质量切空间。其对偶应理解为对各 cell 常数质量协向量取商的范数；不能据此宣称完整未投影 adjoint 都衰减。总质量损失的初始概率伴随仍为 1，参数、输入及 b0 梯度为 0，与切空间收缩完全相容。
- \(\eta_i^K\) 可能很小。浮点下溢或 \(1-\epsilon_i\) 舍入成 1 只表示当前数值表示不能认证严格裕量；不得把它当成数学不混合，也不得强行改成一个通过的收缩常数。当前候选资格不检验此全域谱条件，正文已明示。
- 强收缩会减弱长期初态记忆；未归一化累积损失的梯度仍可随时间长度增长。没有自动得到长记忆、训练速度或任务精度优势。
- 非负与质量守恒逐步成立，但实际 floating-point 误差仍须保留，禁止 clip/归一化掩盖。
- 本次接口的稳定 sech² 建议正确。精确数学导数与浮点 tanh 饱和后的程序差分需分别解释，不从中等范围的资格推断全尾部精度。
- 本次结论只属于固定截断格点、反射上边界、固定相对 reset 和整数 queue 的有限映射，未证明连续极限、连续梯度收敛或全网随机个体事件相关性。

这些是实现与报告边界，不构成对现有数学稿的阻断项。后续应对实际 forward、reverse 和独立 JVP 的所有路径逐式静态核对，再按完整冻结协议运行一次。

