# NDU 多模态输出组合：资源时钟、共同噪声与可辨识的局部控制

日期：2026-12-18。本文在既有 NDU 研究上补充一个具体问题：模态资源份额改变 forward law 时，共同噪声究竟在什么时钟上演化？下面给出明确模型、命题证明和已固定的合成实验。采样结果由独立运行记录提供；本文中的数值表是解析值。

## 1. 与现有研究的衔接

本文使用以下已读来源；表中结论属于先前工作，本轮不重复认领。

| 固定版本 | 现有文档 | 已有基础 |
|---|---|---|
| `hepta-private-ci@9a87046655d881b34b52817bd753d9cffdc3b17a` | `experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/CONTINUOUS_CONTROL_DERIVATION.md` | 独立资源时钟的扩散系数为 `sqrt(u)`；固定风险 CE 的连续 HJB；成本、持续时间与状态的联合 law |
| `hepta-private-ci@f430cbd333d46f53f505372a935e78e062937b0c` | `experiments/multimodal_output_portfolio/control/continuation_20261217/MERTON_PHYSICAL_PORTFOLIO_NDU_ZH.md` | 同时持有的物理组合与动作抽签不同；线性 Gaussian 组合的精确 CE 与约束 KKT |
| 同上 | `GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md` | 一般 driver 的 `g_y`、`g_z`、受控 diffusion 变化项；可解析的非 entropic Merton 型特例 |
| 同上 | `ENCODER_OPERATOR_SUFFICIENCY_AND_INNOVATION_ZH.md` | 编码需保留合法动作、终端与条件 continuation 算子；一般 `g_z` 还需保持 innovation 的联合配对 |
| 同上 | `BILEVEL_ENCODER_CONTROL_ENVELOPE_ZH.md` | encoder 与控制的双层梯度及 envelope 的实际条件 |
| 同上 | `ndu_canonical_source_review/NDU_CANONICAL_BRIDGE_ZH.md` | canonical NDU、monetary entropic 子类与当前有限实验的对应范围 |

主线 `docs/learning/NDU_FBSDE_SPEC.md` 已明确联合状态、外部目标、终端质量、鞅表示与中心化条件协方差。本轮新增的是：异步共享 Brownian 的过滤反例；同一物理时钟上的混合模型；同时增益与时间切换的协方差差值；其 CE Hamiltonian 的可解局部问题；以及固定状态的协方差辨识实验。这里的新增指相对上述实读材料的补充，不主张外部文献首创。

### 1.1 原始 NDU 中可以变化的偏好与需要固定的评价语义

[Neural Foundations 原始定义](https://github.com/TrillionniumFoundation/hepta-papers/blob/3ddf2f71bd0feb1100519ac10fa270805ed5ffb0/papers/Neural_foundations__ECTA_/source/ECTA.tex) 的 `NDU_def` 明确允许适应控制 `theta_t` 同时影响偏好状态动态和效用聚合器，并对偏好调整收费；初值映射产生的是内部偏好状态。当前 canonical bridge 进一步区分轨迹内 formation control、持久配置及其调整速率、离线学得的全局权重。

[当前 canonical NDU 原文](https://github.com/TrillionniumFoundation/NDU/blob/f44cdee08c20f5883f1bd8588245f11301326dd5/papers/Neural_foundations__ECTA_/source/ECTA.tex) 同样区分 prescribed formation policy 的效用与 theta 优化，并允许一般终端 zeta。固定外部质量目标、运行 bundle 和候选副本选择属于 Hepta 的工程约束。

因此，本实现使用分开的符号：`X` 表示输出与任务状态，`P` 表示内部偏好状态，`Y` 表示递归效用，`u` 表示资源分配，`theta` 表示允许控制的偏好形成规则，`omega/phi` 表示 encoder、模型、policy、critic 的学习参数。固定的是外部目标、共同效用尺度、费用规则和已选定模型族的解释；`P_t` 与有界、收费的 `theta_t` 可以在此解释内变化。把所有偏好变化禁止掉只得到一个较窄基线；允许随意重写评价尺度则改变了优化问题。

输入 encoder 可以产生联合初值及信息状态 `(X_0,P_0,H_0)`。后续缓存、已提交输出、剩余预算、可行动作和不确定性仍须进入状态或由该状态充分决定；这一点直接使用既有编码算子充分性结论。本文不新增 encoder 充分性定理。

## 2. 同一 Brownian 路径不能随意置于两个本地时钟

**命题 1（自然联合过滤的反例）。** 设 `W` 为标准 Brownian，定义

\[
X_t=W_t,\qquad Y_t=W_{2t},\qquad
\mathcal F_t=\sigma(X_s,Y_s:0\le s\le t)
             =\mathcal F^W_{2t},
\]

并取通常增广。虽然每个分量分别在自身自然时钟下具有 Brownian 性质，`X` 并不是联合过滤 `F_t` 下的鞅。

**证明。** `Y_s` 的整条过去包含 `W_r,0<=r<=2t`，故上式过滤相等。固定 `t>0` 和 `0<h<=t`，则 `t+h<=2t`，从而

\[
\mathbb E[X_{t+h}-X_t\mid\mathcal F_t]
 = W_{t+h}-W_t.
\]

右侧具有非退化 `N(0,h)` 分布，几乎必然不为零，违反鞅增量的条件均值要求。证毕。

所以，直接把同一路径分别写成 `W(tau_m(t))`，再把它们当成统一信息下的一组普通相关 Brownian 驱动，会遗漏过滤条件。这个反例仅否定该无条件步骤。它没有从“同 seed”推断任何黑箱生成器的真实时钟 law，也没有证明所有异步耦合均不可建模。实验中的共同随机数可以降低比较方差；部署中的共同物理冲击则是模型假设，两者应分别记录。

## 3. 一个定义完整的混合模型

在同一物理时钟 `t` 与同一过滤下，令 `W^0,W^1,...,W^M` 为相互独立的标准 Brownian。给定可预测分配 `u_m>=0,sum_m u_m<=1`，考虑

\[
\begin{aligned}
dX_t={}&\sum_m u_m b_m\,dt
 +\sum_m\sqrt{u_m}\,\Sigma_m\,dW_t^m
 +\bar C(u)\,dW_t^0,\\
\bar C(u)={}&\sum_m u_m C_m,\qquad
dB_t=-\bigl(d_0+\sum_m d_m u_m\bigr)dt.
\end{aligned}\tag{1}
\]

系数可以依赖当前完整状态与时间；本文在计算局部 generator 时冻结它们。`X` 应包含所有受随机冲击的联合状态坐标。`B` 是剩余物理资源，`d_m` 是该资源的消耗率。对于给定控制，采用足以保证相关积分存在的可预测性和平方可积性条件；若讨论完整 SDE 解，再要求适用的状态正则性与增长条件。

私有资源时钟的速率为 `d tau_m=u_m dt`，因此其局部扩散幅度是 `sqrt(u_m)`。共同因子按照物理时间前进；假设其**增益**对份额线性，才得到 `bar C(u)=sum u_m C_m`。后者是本模型的额外技术假设。若真实增益是 `sqrt(u_m) C_m` 或其他函数，必须使用相应的共同因子 law。

**命题 2（混合协方差）。** 记 `Q_m=Sigma_m Sigma_m^T`，则 (1) 的条件瞬时协方差率为

\[
A_{\rm sim}(u)=\sum_m u_m Q_m+\bar C(u)\bar C(u)^\top.\tag{2}
\]

**证明。** 不同私有 Brownian 及其与 `W^0` 的交叉二次变差均为零。私有项各贡献 `u_m Q_m dt`；共同项贡献 `bar C bar C^T dt`。相加即得。状态常系数且固定 `u` 时，该式也是任意长度 `h` 的增量协方差除以 `h` 的精确值。证毕。

## 4. 时间切换的 generator 与同时增益不同

固定一个状态、一个物理时间段 `h` 和确定分配 `sum_m u_m=1`。顺序执行通道 `m` 的时间为 `u_m h`，该通道启用完整私有系数 `Sigma_m` 与共同系数 `C_m`。共同 Brownian 在互不重叠的执行区间上产生独立增量，因此总增量协方差率为

\[
A_{\rm switch}(u)=\sum_m u_m(Q_m+C_m C_m^\top).\tag{3}
\]

这也是冻结状态下按占用份额平均各通道 generator 的结果。这里先平均 generator/协方差，不能先平均扩散矩阵再平方。对于 `sum u_m<1`，加入份额为 `1-sum u_m`、零增益的 idle 通道即可使用同一公式。状态随执行演化的任意自适应切换，另需其实际转移或适用的弱收敛条件；(3) 的精确增量结论在这里限于冻结常系数模型。

**命题 3（协方差差值）。** 令 `bar C=sum_m u_m C_m`。则

\[
A_{\rm switch}-A_{\rm sim}
 =\sum_m u_m(C_m-\bar C)(C_m-\bar C)^\top\succeq0.\tag{4}
\]

**证明。** 展开右侧。两个交叉项各为 `-bar C bar C^T`，最后一项为 `bar C bar C^T`；结果等于 `sum u_m C_m C_m^T-bar C bar C^T`。每个被加矩阵半正定，故差值半正定。证毕。

这一差值具有实际控制含义：顺序调度不能取得只存在于同时增益模型中的噪声抵消。例如 `C_1=1,C_2=-1,u_1=u_2=1/2` 时，同时模型的共同因子方差为零，切换模型仍为 1。Merton 的资产持有比例对应同时暴露于回报的组合；CPU/GPU 执行时间份额需要先声明实际 forward 技术，才有资格使用对应的组合公式。

协方差下降本身不保证任意递归效用都上升。下节的风险调整曲率矩阵半负定时，在相同漂移、成本和状态导数下，(4) 才给出同时模型较高的局部 Hamiltonian。

## 5. 固定风险 CE 下可精确求解的局部组合

本节采用既有 monetary entropic 子类：固定 `rho>0`，driver 的 innovation 项为 `-rho*||z||^2/2`，终端为外部定义的联合质量 `G`。假设值函数在当前点可微到所需阶数，且相应 DPP 与解条件成立。记

\[
p=D_x V,\qquad K=D^2_{xx}V-\rho pp^\top.
\]

扩散与风险惩罚合并为 `tr(A K)/2`。取局部流收益

\[
r(u)=r_0+r^\top u-\frac\kappa2\|u-\bar u\|^2,\qquad\kappa>0.
\]

在 (1) 的模型下，与 `u` 有关的 Hamiltonian 为

\[
H(u)=a^\top u-\tfrac12u^\top\Gamma u
      -\tfrac\kappa2\|u-\bar u\|^2+\text{constant},\tag{5}
\]
\[
a_m=b_m^\top p-d_m V_B+r_m+\tfrac12\operatorname{tr}(Q_m K),
\qquad\Gamma_{mn}=-\operatorname{tr}(C_m C_n^\top K).\tag{6}
\]

此处 `d_m V_B` 来自物理预算动态；`r_m` 在效用单位中定义，二者的单位与各自收费含义需分别登记。`Gamma` 对称。

**命题 4（唯一局部解与稳定性）。** 若当前合法集合 `C` 为非空紧凸集，`Gamma` 半正定，则 (5) 有唯一全局最大点。设

\[
L=\Gamma+\kappa I,\qquad
Lz=a+\kappa\bar u.
\]

唯一解为

\[
u^*=\operatorname*{argmin}_{u\in\mathcal C}
                (u-z)^\top L(u-z).\tag{7}
\]

实际计算用线性方程与约束二次规划；一般不能通过逐坐标截断后归一化得到该解。如果 `L,C,bar u` 保持相同，只将 `a` 改为 `a'`，则

\[
\|u^*(a)-u^*(a')\|
 \le\frac{\|a-a'\|}{\lambda_{\min}(L)}
 \le\frac{\|a-a'\|}{\kappa}.\tag{8}
\]

**证明。** 完成平方把最大化 (5) 化为 (7)。`L` 正定，故目标严格凸且紧集上极小值存在、唯一。两个极小点的变分不等式相加，令差为 `delta u`，得到 `delta u^T L delta u <= (a-a')^T delta u`；用 Cauchy--Schwarz 与最小特征值下界即得 (8)。证毕。

`K` 半负定是 `Gamma` 半正定的充分条件，因为对任意 `v`，

\[
v^\top\Gamma v=-\operatorname{tr}(C(v)C(v)^\top K)\ge0,
\qquad C(v)=\sum_m v_m C_m.
\]

只要求该不等式在共同因子张成方向上成立也足够。若曲率不满足条件，不能把 (5) 自动当成凹优化。该命题求解的是**给定状态、模型和值函数导数的 Hamiltonian 子问题**；原始生成网络的共享参数训练、完整 HJB 求解和一般 `g_y/g_z` 的最优控制仍使用各自的条件。它延伸了既有 Merton 型特例，不替代已有 solver。

## 6. 怎样观察到真正的共同因子

令 `D` 记录输入、完整执行前状态、选定参数版本、动作与持续时间。全协方差公式给出

\[
\operatorname{Cov}(\Delta X)
 =\mathbb E[\operatorname{Cov}(\Delta X\mid D)]
  +\operatorname{Cov}(\mathbb E[\Delta X\mid D]).\tag{9}
\]

例如输入 `C` 取值 `-1,+1`，两个通道都确定输出 `Delta X_1=Delta X_2=C`。跨输入合并样本的相关性为 1，但固定输入后的条件噪声协方差为零。跨 prompt 的 embedding 相关性不能直接当作 Brownian 共同因子协方差；要重复同一冻结状态及动作，或使用经验证的条件估计。

**命题 5（固定状态的中点诊断）。** 比较两个端点 `e_i,e_j` 及其半份组合。对同时模型，

\[
A_{\rm sim}\!\left(\frac{e_i+e_j}{2}\right)
 -\frac{A_{\rm sim}(e_i)+A_{\rm sim}(e_j)}2
 =-\frac14(C_i-C_j)(C_i-C_j)^\top.\tag{10}
\]

对 (3) 的时间切换或纯独立时钟模型，左侧为零。

**证明。** 私有协方差对份额线性，在差分中消失；展开共同因子的平方得到 (10)。切换协方差本身对份额线性，故差分为零。证毕。

显著的非零中点差值可以否定该局部仿射协方差模型，但不能独自识别所有可能的非线性 forward 技术。真实非冻结过程还需控制有限时间漂移、状态变化和估计误差；后面的合成试验选常系数，使该差分精确可知。

### 6.1 Forward 协方差与 BSDE driver 协方差的接线

主线的回归规范为 `Z Sigma_M = B_cross`。这里至少有两个合法且不同的坐标选择：

- 若 innovation `m` 是固定标准 Brownian 向量的增量，则 `Sigma_M=h I` 可以在不同 allocation 下保持不变；变化的是 forward diffusion `sigma(u)` 以及值函数对该驱动的敏感度 `Z`。
- 若 `m` 取观测到的中心化输出增量，则冻结模型中 `Sigma_M=h A(u)`。此时需要登记状态、allocation、时钟和持续时间，且核验是否有足够的鞅表示、支持子空间与正交残差。

二者不能只靠矩阵形状相同就互换。一般 `g_z` 对 innovation 坐标的使用必须随同变换，参见既有 `ENCODER_OPERATOR_SUFFICIENCY_AND_INNOVATION_ZH.md`。改变份额不必改变标准 Brownian 的单位协方差；它会改变 forward state covariance。这个区分直接决定现有 covariance 回归接口应接收哪一种矩阵。

## 7. 已固定的有限 Gaussian 对照

脚本为 `ndu_common_noise_calibration.py`，SHA-256 为 `896df468af140f2b319a0986246c1c7658ea49c9e99b4aa02144411d3366f01e`；完整执行与留存规则见 `PROTOCOL.md`。这里给出采样前即可检查的解析基准。

两个通道的漂移为 `(0.3,0.2)`，私有标准差为 `(0.2,0.3)`，共同因子增益为 `(1,-1)`，效用成本率为 `(0.01,0.02)`。取 `u=(w,1-w)`、`0<=w<=1`、`rho=1`、终端时刻 1 和调整惩罚 `0.15(w-0.5)^2`。终端质量是 scalar state，系数已知且恒定。

两种模型有相同净均值

\[
m(w)=0.18+0.11w-0.15(w-0.5)^2,
\]

方差分别为 `A_sim(w)=0.04w+0.09(1-w)+(2w-1)^2` 与 `A_switch(w)=0.04w+0.09(1-w)+1`。Gaussian 的指数矩给出精确 CE：`J=m-A/2`。所以

\[
J_{\rm sim}=0.135+0.135w-2.15(w-0.5)^2,
\qquad
J_{\rm switch}=-0.365+0.135w-0.15(w-0.5)^2.\tag{11}
\]

对 `[0,1]` 上的全部常数分配求导，得到唯一最优值：

| 实际模型 | 精确最优 `w` | 最优 CE | 使用另一模型最优 `w` 的 CE 损失 |
|---|---:|---:|---:|
| 同时增益 | `457/860`，约 `0.5313953488` | `70389/344000`，约 `0.2046191860` | `81/215`，约 `0.3767441860` |
| 时间切换 | `19/20 = 0.95` | `-2137/8000 = -0.267125` | `243/9245`，约 `0.0262844781` |

表内分数已用本地 `fractions.Fraction` 独立计算，源码已通过 Python AST 语法解析。这些数值是**已知 Gaussian law 的常数控制全集的精确解**。它们不表示未知媒体模型的动态策略优化已完成。

采样协议固定 seed `20261218`，对两模型及 `w=0,0.5,1` 共六个条件，各取 `65536` 个长度 `h=0.05` 的 Gaussian 增量。使用无偏样本方差估计协方差率。令 `nu=65535`、`x=log(1200)`，Laurent--Massart 上下尾界的反演区间为

\[
\left[
 \frac{\nu\widehat A}{\nu+2\sqrt{\nu x}+2x},
 \frac{\nu\widehat A}{\nu-2\sqrt{\nu x}}
\right].\tag{12}
\]

对六个方差的十二个尾事件使用 union bound，联合覆盖率至少为 `0.99`；由这些区间传播获得两个中点差值的保守区间。统计依据为 [Laurent 与 Massart (2000), §4.1, (4.3)–(4.4)](https://doi.org/10.1214/aos/1015957395)。采样条件要求各冻结条件内部为独立 Gaussian，六个区间之间不必独立。

真实中点差值分别为 `-1` 和 `0`。脚本报告实际区间、是否覆盖解析真值及是否排除零，同时核对固定网格误差界和一个二维矩阵版本的 (4)。任一采样检查为假也保留结果、完成收件，不换 seed、不重复到通过。采样结果以运行方生成的 `results.json` 为准；本文不预填统计结论。

## 8. 落到现有 Hepta 实现的下一步

应在现有 forward adapter 与 covariance/innovation 记录中增加明确的 `clock model` 与 `factor basis` 语义，然后把真实重复调用的条件增量接到现有 NDU 求值器。decoder 的共同质量与终端完成费用继续使用既有联合完成 law；encoder 的状态压缩误差继续使用已定义的算子误差界。

HIA 可以承载带类型的状态、合法控制、时钟/成本元数据及现有求值器调用，使训练与推理采用同一条已声明过程。语言或编译本身不会证明真实模型采用 (1)，也不会使未知 encoder 自动充分。是否增加专用原语，应由 runtime 能否提供相应条件增量与资源计量决定。

这条补充不另建 DP 控制器。它为现有控制链提供一个具体可验证的模型选择问题：先区分同时增益、时间切换或其他实测 law，再使用匹配的 generator、条件 covariance 和 portfolio 求解。当前小试验闭合的是这些声明模型之间的代数及采样诊断协议；自然媒体条件校准、learnable decoder 的真实训练效应与完整动态控制，需要各自的运行证据。

## 9. 本轮执行结果

普通 hepta-runtime Colab 的 v2 执行已完成，完整数值与首次序列化失败记录见 [RESULTS_ZH.md](RESULTS_ZH.md)。原样结果见 [results.json](results.json)，58 项独立标准库复核见 [INDEPENDENT_VERIFICATION.json](INDEPENDENT_VERIFICATION.json)，源码为 [verify_common_clock_result.py](verify_common_clock_result.py)。

同时共同因子中点 contrast 为 −0.999950020990，联合区间排除 0；时间平均切换 contrast 为 0.000876145294，联合区间包含 0。六个方差区间均覆盖声明模型的解析真值。科学执行 wall 为 0.275023 秒；本次没有训练自然媒体模型。

![固定 Gaussian law 的控制与条件方差诊断](figures/Hepta_NDU_Common_Clock_20261218.svg)
