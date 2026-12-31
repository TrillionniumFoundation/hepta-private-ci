# 连续时间极限、风险时标与 HCSN 边界 V1

SOURCE_ONLY。以下是条件核满足明确局部矩条件时的推导；不是对当前128个独立任务样本已经取得连续极限的声明。算子记号见 CONDITIONAL_NDU_OPERATOR_V1_ZH.md。

## 1. 局部一致性命题

设对光滑测试函数 \(\phi(t,x)\)，条件核对紧控制集上的a一致满足
\[
K_\delta^a\phi(t+\delta,\cdot)
=\phi+\delta(\partial_t\phi+\mathcal L^a\phi)+o(\delta),
\]
\[
\operatorname{Var}_{K_\delta^a}[\phi(t+\delta,X')]
=\delta\Gamma^a(\phi)+o(\delta).
\]
假设相关值、r和系数在所考察集合上一致有界。则
\[
\frac{T_\delta^a[\phi(t+\delta)]-\phi}{\delta}
\longrightarrow
\partial_t\phi+\mathcal L^a\phi+r
-\beta(\sqrt{1+\Gamma^a(\phi)}-1)
-\rho\phi-\lambda\log\cosh\phi.
\]

证明：方差条件给出
\(\sqrt{1+q_\delta/\delta}=\sqrt{1+\Gamma^a(\phi)}+o(1)\)。
代入F得 \(F_\delta=\phi+\delta A+o(\delta)\)。
由于 \(h'_\delta\ge1+\delta(\rho-\lambda)\)，其逆有一致Lipschitz界，因此 \(U_\delta=\phi+O(\delta)\)。再将此式代入
\(h_\delta(U_\delta)=U_\delta+\delta[\rho U_\delta+\lambda\log\cosh U_\delta]\)
并展开，即得所列极限。余项对a一致时，取sup不改变一致性结论。

对应的候选控制方程是
\[
\partial_tV+\sup_{a\in A(x)}
\left\{\mathcal L^aV+r(x,a)
-\beta(\sqrt{1+\Gamma^a(V)}-1)
-\rho V-\lambda\log\cosh V\right\}=0.
\]
终端、停止及可行资源边界属于方程的一部分。这个式子由项目的有限NDU算子推导，不能替换成未验证的“金融Merton原式”。

## 2. 扩散、跳变和真正的reset

若条件状态是带有限强度跳变的受控过程，
\[
\mathcal L^aV=b^a\cdot\nabla V+
\tfrac12\operatorname{tr}(\sigma^a\sigma^{a\top}D^2V)
+\int[V(R^a(x,\zeta))-V(x)]\,\nu^a_x(d\zeta),
\]
则直接展开 \(\mathcal L^a(V^2)-2V\mathcal L^aV\)，一阶漂移项抵消，得到
\[
\Gamma^a(V)=|\sigma^{a\top}\nabla V|^2+
\int[V(R^a(x,\zeta))-V(x)]^2\,\nu^a_x(d\zeta).
\]
预算漂移 \(-c(x,a)\partial_bV\) 进入L，但自身不产生方差项。多输出相关性存在于同一个条件状态的扩散/跳变结构中，不能从各模态分别评分的边缘分布反推出来。

首次触界导致的内生reset一般不等于有限Poisson强度跳变。此时需要给出触界集合、reset映射与价值传递边界，并证明非爆炸和适定性；不能把一个假定的ν塞进上式就宣称first-passage闭合。当前已测的持久C与固定Erlang块接口不自动证明这些条件。

若在全部给定输入和动作条件下，生成计算完全确定，则该条件核的Γ=0。计算轨迹本身不会凭空产生风险收益；不确定性必须来自有意义的未来观察、环境、信念或明确的随机生成机制。人工注入encoder噪声既不等同真实不确定性，也不能凭此改善信息恢复下界。

## 3. 不满足时标时的明确反例

固定一个非退化law，使均值为常数φ、方差v₀>0，并在所有δ上原样使用它，取有界r。此时
\[
-\beta\delta(\sqrt{1+v_0/\delta}-1)
=-\beta\sqrt{v_0}\sqrt{\delta}+O(\delta).
\]
若β>0，\(U_\delta-\phi=-\beta\sqrt{v_0}\sqrt\delta+O(\delta)\)，故
\((U_\delta-\phi)/\delta\to-\infty\)。
因此，把固定128终端任务law重复标成越来越小的时间步不会产生上述有限生成元。必须实际构造有局部均值/方差时标的条件状态转移。固定δ的离散递归问题仍然合法；两者不能混同。

## 4. 一个可实现的正概率扩散近似

在无reset的紧周期状态域，设b、σ有界，σ有d个噪声列。令ξ以概率1/(2d)取各个 \(\pm\sqrt d\,e_j\)，定义
\[
X'=x+b(x,a)\delta+\sigma(x,a)\sqrt\delta\,\xi
\]
并作周期映射。则Eξ=0、Eξξᵀ=I。Taylor展开对光滑φ给出第1节的均值/方差条件，其中
\(\Gamma^a(\phi)=|\sigma^\top\nabla\phi|^2\)。
在命题1的值域及βM≤1条件下，正概率核的NDU后退单调；空间网格使用非负权重的多线性插值时也保持单调性。对C²测试函数，插值误差O(h²)要求 \(h^2/\delta\to0\)。

命题1、2提供离散单调性和稳定性，第1节提供一致性。若对应终端/边界问题另有比较原则，才可使用单调稳定一致近似的收敛框架；不能仅列出三项词语就宣称任意HCSN/reset系统收敛。跳变、非周期边界、首达reset和状态约束需各自核实，本文没有用局部扩散结论覆盖它们。

参考：Barles–Souganidis（1991），*Convergence of approximation schemes for fully nonlinear second order equations*, Asymptotic Analysis 4,271–283，[论文](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)。引用该文的一般收敛框架；此处具体平方根风险生成元和固定方差反例是对项目算子的直接计算。

## 5. 下一项实际验证要求

新的实验必须在运行前固定条件核、时间单位、δ序列、空间网格、终端/边界、真实资源及参考解误差的含义。验证局部均值与方差缩放、动作选择、累计效用和成本，不将一次终端任务训练或静态梯度资格替代动态控制实验。神经参数学习与HJB动作控制可联动，但任何声称全局最优的部分都须指明策略类、近似误差与比较/取得条件。
