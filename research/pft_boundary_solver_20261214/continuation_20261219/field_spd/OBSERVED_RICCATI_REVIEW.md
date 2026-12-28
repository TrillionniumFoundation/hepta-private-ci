# Observed Riccati adapter：独立公式与功能审阅

## 审阅结论

给定有限时域、实数线性动力学、状态与动作无关的零均值加性噪声，以及严格为正的逐步动作代价，本次新 adapter 的反馈、线性值函数项和完整常数项递推正确。时变观测矩阵、时变 target、逐步 h/λ、drift 和 noise 的位置及符号均与 Bellman 展开一致。

审阅发现并修复一个输入域错误：原 adapter 对 complex NumPy 数组执行 float64 转换时，仅发出 ComplexWarning，随后使用丢掉虚部的数据返回一个已接受的实数解。transition、owner block、covariance、step、effort、observation、target、drift 八类输入均可重现。新 adapter 明确拒绝这些 complex 输入；原冻结 field_spd.py 和原 momentum_core.py 没有改动。

修复后 9 项单元测试通过。另以完整全时域 KKT 系统核对 5 个独立有限矩阵问题、每个剩余 horizon 的完整值函数和第一步策略，共 80 个组件比较通过。相关噪声的完整六分支三步树也通过。

在原 GPT-2/Pythia-70M 存档数组上，按事先冻结协议新构造的四维线性模型与固定原版 momentum_core.riccati 的完整 116 维 dense 对照全部一致。16 种 dataset/target/owner 配置共完成 80 个 SPD 阶段求解、400 个 RHS；最大 K 绝对差为 7.105427357601002e-15。

## 公式核对

令 n 为 horizon，状态维度为 r，动作维度为 m，观测维度为 p。问题为

\[
y_{k+1}=F_ky_k+c_k+D_ku_k+w_k,\qquad
\mathbb E[w_k\mid y_k,u_k]=0,\quad
\mathbb E[w_kw_k^T\mid y_k,u_k]=Q_k.
\]

阶段和终端代价分别为

\[
L_k(y,u)=\frac{h_k}{2}\|E_ky-t_k\|^2+
          \frac{a_k}{2}\|u\|^2,\qquad a_k=h_k\lambda_k>0,
\]
\[
V_n(y)=\frac12\|E_ny-t_n\|^2.
\]

采用值函数约定

\[
V_k(y)=\frac12y^TP_ky+\ell_k^Ty+\gamma_k.
\]

终端条件应为 \(P_n=E_n^TE_n\)、\(\ell_n=-E_n^Tt_n\)、\(\gamma_n=t_n^Tt_n/2\)，与代码一致。令下一阶段值函数参数为 \(P,\ell,\gamma\)，则

\[
W=a_kI+D_k^TPD_k,\quad
K=W^{-1}D_k^TPF_k,\quad
v=-W^{-1}D_k^T(Pc_k+\ell).
\]

策略为 \(u=-Ky+v\)。field_actions 的各 RHS 返回负解，因此从完整返回矩阵取负前 r 列得到 K，最后一列直接得到 v。代码的两处符号正确。

定义 \(A=F_k-D_kK\)、\(b=c_k+D_kv\)，代回完整原目标得到

\[
P_k=h_kE_k^TE_k+A^TPA+a_kK^TK,
\]
\[
\ell_k=-h_kE_k^Tt_k+A^T(Pb+\ell)-a_kK^Tv,
\]
\[
\gamma_k=\gamma+\frac{h_k}{2}t_k^Tt_k+
\frac12b^TPb+\ell^Tb+\frac12\operatorname{tr}(PQ_k)
+\frac{a_k}{2}v^Tv.
\]

这正是新 adapter 使用的闭环形式。应用最优性方程可将它化为原 momentum_core.py 使用的 Schur 消元形式；两者没有遗漏 drift 交叉项、反馈 effort 交叉项或 noise trace 常数。正定动作代价使每步有限 LQ 最小值唯一；这里没有要求 E 满秩，也没有要求 D 满行秩。

噪声只改变常数项的结论依赖上述条件均值和条件协方差假设。状态或动作相关协方差、非零条件均值、控制对噪声分布的影响不在这个接口的数学合同中。F 可以是不稳定矩阵；本次是有限 horizon 结论，不是无限时域稳定性结论。

## 输入和数值接受边界

| 项目 | 实际接受条件 |
| --- | --- |
| F、Q | 同形状 (n,r,r)，n、r 非零，有限实数 |
| E、target | 分别为 (n+1,p,r)、(n+1,p)，p 非零；矩阵可矩形、奇异和随时间变化 |
| owner blocks | 每步至少一个非空 (r,m_i) 实数块；每步总动作维度相同；owner 数可以变化 |
| h、λ | 正的有限实数标量或长度 n 的向量；逐步乘积也必须有限且严格为正 |
| drift | None 表示零，或者形状 (n,r) 的有限实数数组 |
| covariance | 对称性和 PSD 使用原 helper 的有限精度容差筛查 |
| 中间值 | 终端和每一步 P、ell、constant、K、v 都必须有限 |
| action solve | 沿用冻结 field_actions 的原始未截断方程 residual 与 action-error 双重接受检查 |

complex 输入拒绝只加在新 adapter 的入口，不修改冻结 field_spd.py 的通用转换行为。新增回归同时覆盖 effort 乘积上溢、下溢以及非有限标量。普通 float 转换和近 PSD 筛查不是区间算术证明；没有声称覆盖全部极端尺度的可解输入，也没有把数值容差当成严格协方差证书。

## 独立验证设计与结果

### 单元测试与整体 KKT oracle

原有 7 项测试涵盖四维 observed-state 的整个 horizon 一次动作消元、36 组初始状态/owner 配置、时变矩形观测、identity observation 与冻结实现的一致性、零 action/observation，以及完整八分支三步噪声树。加入 complex 输入拒绝和 effort product 边界后，共 9 项测试通过。

独立 review runner 没有用局部 Riccati 公式构造第二个参考递推。它保留所有状态和所有控制变量，把动力学作为等式约束，一次求解完整 KKT 块系统，并以全部初始状态的 r+1 个 RHS 直接得到策略和值函数。每个剩余 horizon 都重新建立这个整体约束问题。

5 个预定种子问题覆盖 r=1、2、3、4，p 小于或大于 r，奇异 action map、逐步 h/λ、时变 E/target、非零 drift 和变动 owner 数。80 个 P/ell/constant/K/v 组件比较全部通过，最大绝对差 6.394884621840902e-14，最大预定容差占比 3.246862231718615e-5。

额外使用非对角 noise factor 的六分支三步完整树，共 216 条叶路径。值函数对完整树误差为 1.1102230246251565e-16；对独立各尾 horizon KKT 曲率构成的协方差常数和误差为 8.326672684688674e-17。这里是有限离散分布的直接枚举，没有蒙特卡洛误差或统计显著性解释。

### 由存档新构造的四维模型

运行前写入 OBSERVED_RICCATI_CHECK_PROTOCOL.json，冻结源码、输入摘要、容差、owner 数和 target 轨迹。输入是已知存档，冻结发生在这次新数值计算之前；它不是未见数据上的预注册模型评估。

使用原版 momentum_core.augment 的明示公式

\[
S_k=J_{k+1}\operatorname{pinv}(J_k),\qquad
F^{(4)}_k=
\begin{bmatrix}
F^{(2)}_k&\rho S_k\\
F^{(2)}_k-S_k&\rho S_k
\end{bmatrix},
\]
\[
D^{(4)}_k=\begin{bmatrix}hJ_{k+1}\\0\end{bmatrix},\qquad
Q^{(4)}_k=\begin{bmatrix}Q_k&Q_k\\Q_k&Q_k\end{bmatrix},\qquad
E=[I_2,0].
\]

原输入给出 h=0.01、λ=0.03、ρ=0.9、n=5、m=116。drift 固定为零。两条事前固定的 target 分别为原 target 的常数轨迹，以及

\[
t_k=(-0.1,-0.1)+\frac{k}{5}(0.025,-0.015).
\]

两个数据集、两条 target、1/2/4/8 个 owner 得到 16 种配置。固定原版 momentum_core.riccati 每种 dataset/target 使用完整 116 维 action Hessian，所有输出分量与新 adapter 比较。原版 dense oracle 共求解 20 个阶段，新 adapter 共求解 80 个阶段。

容差在运行前固定为逐元素 \(|a-b|\le10^{-10}+10^{-9}|b|\)。20 个原始 float64 数组先逐一核对 shape 和 C-order byte hash。运行前后所有源码和输入摘要完全一致。

| 完整输出分量 | 16 种配置中的最大绝对差 |
| --- | ---: |
| P | 5.329070518200751e-15 |
| ell | 1.1102230246251565e-16 |
| constant | 3.469446951953614e-18 |
| K | 7.105427357601002e-15 |
| v | 6.661338147750939e-16 |

全部原始 action 接受检查通过。最大相对梯度为 5.070786257154129e-16，最大相对 action-error bound 为 5.106144766470506e-16。四维状态中的动作约化维度最大仍为 2。

本地 Python 3.12.16 / NumPy 2.3.5、Linux x86-64，BLAS 单线程；完整验证 runner 报告 4.607533893999971 秒。该时间不是训练或通信性能比较。

## 精确来源与交付

固定原版来源是 hepta-papers 提交 9c214f2933d48e2bddb15534040437ea9d6b1990 内的 scale_control/momentum_core.py，以及同一提交的 exact_tree 存档。审阅使用恢复后的原版源码字节，SHA256 为 26dac8ded0d6eeacd187dca4844b374a703d83319667ca83250625da393ff2f2。

来源与本次证据：[固定原版 momentum_core.py](https://github.com/TrillionniumFoundation/hepta-papers/blob/9c214f2933d48e2bddb15534040437ea9d6b1990/papers/LLM_theory/experiments/scale_control/momentum_core.py)、[新 adapter](observed_riccati.py)、[冻结检查协议](OBSERVED_RICCATI_CHECK_PROTOCOL.json)、[完整聚合结果](OBSERVED_RICCATI_CHECK_RESULT.json)、[独立检查实现](review_observed_riccati.py)。

| 文件/角色 | SHA256 |
| --- | --- |
| observed_riccati.py，审阅前 | 62b6e92e1861e48bc98b81237b4551198ac6f87b2b93f510f171ff425fc483b3 |
| observed_riccati.py，修复后 | f768204d52f8d552100dce23a00014313d0c901ce63b8c8c1bd8646c0ffaa058 |
| test_observed_riccati.py，修复后 | dcd750ab56ea8c1a9bee5817b042c57e0e2cdcec3adb70756f3fdbd7939b9311 |
| 冻结 field_spd.py | 8560bc632667061bf0fcd309a0179568d7c5809496a7f33def31f46a1c8a7bcc |
| review_observed_riccati.py | c747b81c67ccec98455a6b4190be5a8da7883bd4b2cb2d0fb164397bdc113f65 |
| 运行前冻结协议 | afe82a39e758c3fbecf1eb5c06fa66162ab1a5aa39e18fba63b1aaa21aaf7925 |
| sanitized 完整结果 | 38d170a93fa5394d4e8475f183e42ffbeddeed46921eb2254e8011fee27afc78 |

OBSERVED_RICCATI_REVIEW.json 给出机器可读结论；OBSERVED_RICCATI_CHECK_RESULT.json 保存各配置和各组件的聚合误差及输入/源码摘要。没有输出私有原始矩阵、派生 F4/D4/Q4 数值或任何账号/主机身份。

## 结论范围

这次完成的是新 observed-state adapter 对给定有限 LQ 模型的公式和数值验收，并补上真实存档数组与四维 momentum 增广之间的明确代数连接。四维模型是本次从已有数组新构造的线性模型，不能称为原来的真实 field4 训练重放。

没有加载新模型、没有调用模型 forward/gradient、没有重新分配云资源，没有执行物理多 peer 网络训练，也没有据此证明 nonlinear field closure、语言质量提升或全模型参数可由一个 endpoint 对唯一恢复。
