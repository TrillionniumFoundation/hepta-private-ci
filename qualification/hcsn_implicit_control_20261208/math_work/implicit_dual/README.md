# 同一控制与双价值相互定义的 HCSN 局部隐式控制器

本模块补上已有 `reset_value_operators` 明确列出的一个接口：让神经元在
控制量 \(u\) 下的真实 reset/age 价值 \(C(u),J(u)\)，反过来参与决定这个
**同一个** \(u\)。构造在整个声明控制区间具有唯一解，并提供不展开
根求解迭代的精确隐式梯度。跨细胞仍可仅传入 boundary 所产生的 external
drive；两条价值只读取本细胞完整概率状态。

旧的局部价值求解器保持字节一致。`UPSTREAM_MANIFEST.json` 记录原路径、
新路径、字节数和 SHA-256。新的实现是 `controller.py`，独立验证实现在
`dense_oracle.py` 与 `qualify.py`。旧价格公式、旧网络训练结果均未改写。

## 1. 使用的真实一步过程

令 \(Q(u)\) 是有下侧吸收、上侧反射的 backward birth–death generator，
\(k(u)=-Q(u)\mathbf 1\)，\(S(u)=(I-\Delta Q(u))^{-1}\)，
\(e(u)=\Delta S(u)k(u)\)。完整状态包含 \(N=26\) 个 active 节点和
\(L=.05/\Delta\) 个 refractory-age 节点。

完整一步转移矩阵 \(P(u)\) 的 active 行分别以 \(S(u)\) 进入 active，
以 \(e(u)\) 进入最后一个 age 节点；第一个 age 节点按既定 reset law
释放到 active，其他 age 节点前移一格。该 \(P(u)\) 非负且行和为一。

设 \(z=e^{-r\Delta}\)，\(r>0\)。从 active step start 开始支付
\(\Delta g\) 的 call-like reward，以及在 step end 支付的 event count，
分别有完整 Bellman 解

\[
C(u)=(I-zP(u))^{-1}b_C,\qquad
J(u)=(I-zP(u))^{-1}b_J(u),
\]

其中 active 部分 \(b_C=\Delta g\)、\(b_J=z e(u)\)，age 部分均为零。
这是旧 \(O(N+L)\) resolvent/renewal 解的等价完整状态写法；本模块调用
旧解，而 dense oracle 独立建立上述矩阵求解。

\(C\) 与 \(J\) 各有明确 payoff。\(J\) 是重复重置后的折现事件数，
可大于一。它与原金融论文的单次违约风险不同。

为便于给出全域控制界，使用

\[
\bar C=\frac{1-z}{\Delta g_{\max}}C,\qquad
\bar J=\frac{1-z}{z}J.
\]

每个完整状态都有 \(0\leq\bar C,\bar J\leq1\)。证明直接来自每步
reward 不超过 \(\Delta g_{\max}\)、每步最多一个事件及几何折现和。

## 2. 全域导数界：无需把有限网格采样当作证明

原模型固定 \(\beta=.004/1.3\)，空间间隔 \(h=.05\)，扩散
\(D=.004\)。除反射端外，Scharfetter–Gummel rates 为

\[
u_i=\frac D{h^2}\mathcal B(-p_i),\quad
d_i=\frac D{h^2}\mathcal B(p_i),\quad
p_i=\frac hD(a_i-\beta u),\qquad
\mathcal B(x)=\frac{x}{e^x-1}.
\]

这里 \(u_i\) 是 upward rate，\(u\) 是 scalar control，含义不同。
Bernoulli 函数满足

\[
-1\leq\mathcal B'(x)\leq0,
\qquad \mathcal B'(-x)+\mathcal B'(x)=-1.
\]

于是 \(u_{i,u}\leq0\)、\(d_{i,u}\geq0\)，且
\(|u_{i,u}|+|d_{i,u}|=\beta/h\)。反射端把 upward rate 与其导数都
置零，只会减小此界。

将吸收出口补成一个 absorbing state，记其保守 generator 为
\(\widetilde Q\)。逐行有

\[
\|\widetilde Q_u\|_\infty\leq2\beta/h.
\]

\(T=(I-\Delta\widetilde Q)^{-1}\) 是 stochastic matrix，故

\[
T_u=\Delta T\widetilde Q_uT,
\qquad \|T_u\|_\infty\leq2\Delta\beta/h.
\]

将吸收出口映射到最后一个 age 节点，再附上与控制无关的 queue 行，
得到同样的完整一步界

\[
\boxed{\|P_u\|_\infty\leq K=2\Delta\beta/h.}
\]

折现 resolvent 由 Neumann 级数满足
\(\|(I-zP)^{-1}\|_\infty=1/(1-z)\)。微分两条 Bellman 方程，
结合 \(\|e_u\|_\infty\leq K\)，便得

\[
\boxed{
\|\bar C_u\|_\infty\leq H_C=\frac{zK}{1-z},
\qquad
\|\bar J_u\|_\infty\leq H_J=\frac K{1-z}.}
\]

这些不等式对任意有限 \(u\) 和任意完整状态成立。数值实现仍需在其
浮点可表示的 admitted domain 执行；上游在率、resolvent 与 renewal
分母不可表示时会明确拒绝。有限精度分支的误差由独立数值核验评估。

## 3. 唯一隐式控制及输入稳定性

对完整本细胞概率行向量 \(\rho\)、外部 drive \(a\)、两个反馈系数
\(w_C,w_J\)，定义

\[
\Phi(u)=U\tanh\left(
\frac{a+w_C\rho\bar C(u)+w_J\rho\bar J(u)}U\right),
\qquad u=\Phi(u).
\]

\(\Phi\) 将 \([-U,U]\) 映射入自身。选择 \(0<\kappa<1\)，并要求

\[
\boxed{|w_C|H_C+|w_J|H_J\leq\kappa.}
\]

由于 \(\rho\) 非负且总质量为一，\(|\Phi'(u)|\leq\kappa\)。Banach
定理给出唯一定点，普通 fixed-point iteration 也从任意初始点收敛。
实现使用单调 root residual \(F(u)=u-\Phi(u)\) 的 bracket 求解；
其导数 \(F'(u)\geq1-\kappa\)。任意候选 \(\widehat u\) 有后验界

\[
|\widehat u-u^*|\leq
\frac{|\widehat u-\Phi(\widehat u)|}{1-\kappa}.
\]

相同反馈系数下两个输入、状态的解满足

\[
|u(a,\rho)-u(a',\rho')|
\leq\frac{|a-a'|+\tfrac12(|w_C|+|w_J|)\|\rho-\rho'\|_1}{1-\kappa}.
\]

这里使用两条 law 质量相同和 \(0\leq\bar C,\bar J\leq1\)：对零和
\(\eta\)，\(|\eta f|\leq\frac12\operatorname{osc}(f)\|\eta\|_1\)。

这是局部代数反馈的输入稳定性。整个循环神经网络还包含 active/age
演化、boundary 运动和跨细胞耦合，须另行证明时间稳定性。

API 同时接受受约束的实际 gains 和方便优化的 raw coordinates：

\[
w_C=\frac\kappa{2H_C}\tanh\theta_C,
\qquad
w_J=\frac\kappa{2H_J}\tanh\theta_J.
\]

直接权重编译器可以在该加权 \(\ell_1\) gain 域内解线性约束，不必
使用 raw 参数化。

源码 raw-coordinate 注释中的“strictly inside”描述实数算术；浮点
\(\tanh\) 会在大输入处取到 \(\pm1\)。实际接收域允许预算边界，且
其 \(\kappa<1\)，故这一饱和不破坏所述收缩结论。已运行源码的字节
保持不变，避免改写结果绑定的版本。

## 4. 完整隐式梯度

记 \(v=(\rho\bar C,\rho\bar J)^T\)，
\(v_u=(\rho\bar C_u,\rho\bar J_u)^T\)，
\(s=1-(u/U)^2\)，\(D_*=1-s(w^Tv_u)\)。有
\(D_*\geq1-\kappa\)，并且

\[
\frac{\partial u}{\partial a}=\frac{s}{D_*},\quad
\frac{\partial u}{\partial w}=\frac{s\,v}{D_*},\quad
\frac{\partial u}{\partial\rho}
=\frac{s(w_C\bar C+w_J\bar J)}{D_*}.
\]

对于输出 observables，继续 chain rule：

\[
\frac{\partial v}{\partial a}=v_u\frac{\partial u}{\partial a},
\quad
\frac{\partial v}{\partial w}=v_u\left(\frac{\partial u}{\partial w}\right)^T,
\]

\[
\frac{\partial v}{\partial\rho}
=\begin{bmatrix}\bar C^T\\\bar J^T\end{bmatrix}
+v_u\left(\frac{\partial u}{\partial\rho}\right)^T.
\]

在实际概率状态上使用总和为零的 simplex tangent；返回的 ambient
gradient 便于标准 VJP 组合。raw-gain 梯度再乘其 \(\tanh\) 导数。
这些公式含同一控制对自身价值的反馈项；固定求值控制或 detach 价值
都遗漏 \(D_*\)。

## 5. 本轮独立验证结果

`PROTOCOL.md` 在运行前固定 54 个合同、有限差分步长及验收阈值。
`RESULTS.json` 保存全部数据，运行脚本拒绝覆盖旧结果。

| 检验 | 本次结果 |
|---|---:|
| 合同 | 54 |
| 方向 × 差分步检查 | 972 |
| 三输出标量导数比较 | 2,916 |
| 与独立 dense primal 最大绝对误差 | 6.7113e−14 |
| 梯度最大绝对误差，差分步 1e−3 | 1.2996e−7 |
| 梯度最大绝对误差，差分步 3e−4 | 1.1694e−8 |
| 梯度最大绝对误差，差分步 1e−4 | 1.3575e−9 |
| dense transition 行质量最大误差 | 4.4409e−16 |
| 去掉隐式分母后的 drive 导数最大错误 | .003646893 |
| bracket root 价格求值次数 | 5–7 |
| 该 CPU 验证脚本 wall time | 7.33 秒 |

四个 pure active/age 角点均从正、负两端迭代至同一定点。七类非法输入
按协议拒绝。验证 time 是这项小型数值检查的成本，不是模型训练提速。

独立 dense oracle 用自己的 Bernoulli 计算、完整 transition 矩阵和
Bellman solve；有限差分也只调用这个 dense primal/root。它没有引用
旧价格模块或旧导数。约束和导数的数学证明不依赖这些有限点。

## 6. 与直接权重编译的连接

给定目标控制 \(u_j^*\in(-U,U)\) 与完整状态 \(\rho_j\)，先算目标下
的真实价值，再写

\[
U\operatorname{atanh}(u_j^*/U)
=a(x_j;\theta)+w_C\rho_j\bar C(u_j^*)+w_J\rho_j\bar J(u_j^*).
\]

若 \(a\) 对参数线性，这对 \(\theta,w_C,w_J\) 是线性方程；加上全域
gain 域即可做受约束线性代数编译。零残差使目标恰为唯一自主闭环解。
有 preactivation 残差 \(\epsilon_j\) 时，本状态控制误差不超过
\(|\epsilon_j|/(1-\kappa)\)。目标轨迹从相同 \(\rho_0\) 开始且每一步
都精确满足这些方程时，可由状态递推归纳证明完整有限轨迹一致。

对于非零轨迹残差，令 \(G=|w_C|+|w_J|\)、状态误差
\(e_t=\|\rho_t-\rho_t^*\|_1\)，一个保守递推是

\[
e_{t+1}\leq\left(1+\frac{KG}{2(1-\kappa)}\right)e_t
+\frac{K\epsilon_t}{1-\kappa}.
\]

这明确区分单步实现、已给定轨迹实现和长期任意输入上的任务能力。
目标控制场如何从原始文本、视觉或音频以及全局 NDU 自动产生，仍然
是学习与控制问题。

## 7. 语义与后续接入

控制器中的 \(C(u),J(u)\) 评估的是**当前冻结控制**下的完整未来
reset/age 过程。根求解使当前选择与这些局部价格相容，尚不把它们变成
未来任意变化反馈策略的全局价值。后者须写明全状态 policy、奖励及
对应 Bellman/HJB/QVI。

原 [He–Xiong, Journal of Finance 2012](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf)
提供有限期限债务、equity 与内生违约边界的结构；它的 default 是终止。
这里使用的 repeated-event payoff 和 refractory clock 属于神经过程
的新增建模。详细金融方程映射已有上游 `SOURCE_MODEL_MAPPING.md`。

在 strict 2+2 网络中，该控制器适合读取本细胞的完整 \(\rho_i\) 并将
允许的 raw input/boundary message 聚合为 \(a_i\)。如此不会新增跨层
价格传输。实际整网接入仍要把这里的 law derivative 组合进原生状态
adjoint，并重新测量训练质量和全部 solver 成本。

复现：在本目录运行 `python qualify.py`。已有 `RESULTS.json` 时，请先
另建隔离结果目录保留现有记录。所需依赖只有 NumPy 与 SciPy。
