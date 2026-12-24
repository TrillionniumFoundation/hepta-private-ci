# NDU 输出组合：指数矩、物理预算与动态控制

日期：2026-12-22（America/New_York）。本文给出本轮推导、实现接口和已取得的有限参考结果；整体目标仍是 Hepta Neuron 的多模态训练与推理。

## 1. 结论与优化对象

encoder → 初值 → 受控 forward generation → 全局效用这一结构可以成立。应优化的是完整生成策略的联合输出分布与物理资源使用；文字、声音、图像、视频之间的配合、生成顺序、延续、停止和重置都进入同一个控制问题。

本轮已经得到一个精确子问题：固定生成器和联合物理核、有限合法信息历史与行动、固定风险参数的 entropic utility、有限维物理期望预算，以及允许根随机混合的完整策略类。先优化指数矩，可以把根组合问题写成有限线性规划，并恢复预算可行的最优混合。

这给“类 Merton”构想提供了明确的状态、行动、预算和求解器。任意递归 Neural Differential Utility、共享神经权重类和连续控制仍需分别建立闭合条件；不能仅从名称或形式相似推出同一最优公式。

## 2. 多模态状态与合法信息

设输入 \(x=(x^{text},x^{audio},x^{image},x^{video})\)，允许缺失模态。编码器输出 \(s_0=E_\phi(x,m)\)，其中 \(m\) 是可观察缺失掩码。生成状态可写为
\[
S_k=(s_0,h_k,p_k,b_k,\tau_k,q_k).
\]
\(h_k\) 保存合法信息历史或充分统计量，\(p_k\) 保存各模态前缀与同步状态，\(b_k\) 是资源账本，\(\tau_k\) 是时钟，\(q_k\) 是神经元/电路及终止状态。

行动包含路由、分支延续、计算分配、算子调用、候选提出、停止和重置。Hepta Neuron 的 first-passage/reset、Call/Put 双通道、belief、continuation Q 应进入实际状态转移或价值近似。

用同一个物理联合核
\[
K_k(ds',dr,dc\mid h,a)
\]
描述后继、奖励增量与成本。模态相关性、共享计算和共同失败都属于这个核；独立相乘边缘分布需要另证条件独立。

任务奖励由完整输出质量、语义一致性、任务完成与可靠性等确定。计算、时间、显存等成本可形成向量。非加性指标需扩充状态或加入终端成本。压缩 encoder 状态只有保留控制所需条件分布时才是充分状态，否则需保留历史或 belief。参考答案、未来质量和未揭示奖励不能作为推理时已知状态。

## 3. 固定 entropic 子类

固定 \(\eta>0\)，总奖励 \(R^\pi\) 有界，成本 \(C^\pi\in\mathbb R^d\) 可积，根预算为 \(b\)。定义
\[
J(\pi)=-\eta^{-1}\log m(\pi),\quad
m(\pi)=\mathbb E_\pi[e^{-\eta R^\pi}],\quad
\mathbb E_\pi[C^\pi]\le b.
\]
最大化 \(J\) 等价于最小化正数 \(m\)。成本始终使用物理概率下的期望。

固定 \(\eta\) 的条件指数矩允许相邻奖励因子相乘。一般递归 NDU 的聚合器可能另依赖效用、风险过程、神经状态和时钟，不能自动使用这一变换。

根目标在约定的输入揭示时刻之前定义。若预算在任务总体共享，应使用同一总体预算；给每个输入各施加一份相同预算通常改变原问题。

## 4. 完整策略的根混合表示

在有限时域、有限信息历史和行动、perfect recall 下，列举所有合法确定性 contingent policies 为 \(\pi_1,\ldots,\pi_N\)。每张表仅对可观察历史指定行动，不能区分控制器无法观察的环境分支。定义
\[
m_j=\mathbb E_{\pi_j}[e^{-\eta R}],\qquad c_j=\mathbb E_{\pi_j}[C].
\]
根节点以 \(x_j\) 选择完整策略，得到
\[
m(x)=\sum_jx_jm_j,\qquad c(x)=\sum_jx_jc_j.
\]

**表示引理。** 在上述完整策略类中，行为随机策略与根随机策略表给出相同的可实现轨迹分布集合。

**证明。** 对行为策略，预先为每个合法决策历史抽取所需随机数，整张随机表确定一个纯策略；有限性使它成为有限根混合。反向地，在每个实际信息历史按纯策略表的条件后验选择行动；零概率历史任意补全。perfect recall 保留已观察历史与行动，逐步归纳恢复同一联合轨迹分布。根随机性与未来环境随机性独立。证毕。

重复列可以合并。对任意参数共享的神经策略族，根混合未必还在原族中，不能省略策略类条件。实际选择/编码混合的成本也须计入 \(C\)；若其对混合权重有额外非线性依赖，需重新建模。

## 5. 有限物理预算组合定理

令 \(C=[c_1,\ldots,c_N]\)，可行集非空。根优化为
\[
m^\star=\min_{x\ge0}\{m^\top x:\mathbf1^\top x=1,\ Cx\le b\}. \tag{P}
\]
其对偶为
\[
m^\star=\max_{\lambda\ge0}
\{\min_j(m_j+\lambda^\top c_j)-\lambda^\top b\}. \tag{D}
\]

**定理。** 有限、可行时两问题同值且均取到最优解；不需要严格可行点。存在支持大小至多 \(d+1\) 的最优根混合。

**证明。** 可行集是有限单纯形与闭半空间的交，紧且非空，线性最小值可取。增加非负松弛变量 \(s\) 使 \(Cx+s=b\)，得到可行且有界的有限标准形式线性规划。有限 LP 强对偶和最优解存在性适用；消去归一化约束的自由乘子得到 (D)。

取一个最优极点。若其正分量数超过活跃预算等式与归一化等式的联合秩，存在非零方向同时保持这些等式。足够小的正、负扰动保持非负及原来严格的预算不等式，产生两个不同可行点而原点是其中点，矛盾。活跃预算至多 \(d\) 条，故存在支持不超过 \(d+1\) 的最优点。证毕。

互补条件为
\[
\lambda_\ell^\star((Cx^\star)_\ell-b_\ell)=0,
\]
且正权重列均最小化同一个 \(m_j+\lambda^{\star\top}c_j\)。

存在稀疏最优点不表示每个最优点都稀疏。完整列枚举可随时域指数增长，强对偶不是大模型训练时间优势或多项式复杂度的证明。不可行时必须返回不可行，不能把内层纯策略当作预算可行结果。

## 6. 直接给 CE 加成本乘子的严格反例

取 \(\eta=5\)，两确定性结果
\[
R_0=0,\quad R_1=\log4/5,\quad c_0=0,\quad c_1=2,\quad b=1.
\]
高成本策略的根权重为 \(q\)，则
\[
m(q)=1-\tfrac34q,\quad q\le\tfrac12,\quad
q^\star=\tfrac12,\ m^\star=\tfrac58,\ J^\star=\log(8/5)/5.
\]
moment 对偶在 \(\lambda^\star=3/8\) 同值，两列 priced moment 均为1。

若改为
\[
\inf_{\nu\ge0}\{\nu b+\sup_{0\le q\le1}[J(q)-2\nu q]\},
\]
由于 \(J(q)\) 对根混合权重是凸函数，内层最大值在端点取得，故上式为
\[
\inf_{\nu\ge0}\{\nu+\max(0,\log4/5-2\nu)\}=\log2/5.
\]
严格间隙是 \(\log(5/4)/5>0\)，并非数值误差。因此先在 moment 空间完成原／对偶和混合恢复，再变换回 CE。即使找到最优 moment 乘子，内层的一条纯最小化策略也可能成本超限。

## 7. 内层动态规划与物理成本

假设累计奖励属于合法可观察历史，令 \(z_k=\exp(-\eta\sum_{i<k}r_i)>0\)。固定根乘子 \(\lambda\)，定义
\[
W_k(h,z;\lambda)=\inf_\pi\mathbb E^\pi[
z e^{-\eta(\sum_{i=k}^{T-1}r_i+g)}
+\lambda^\top(\sum_{i=k}^{T-1}c_i+c_T)\mid h].
\]
终端与递推为
\[
W_T(h,z;\lambda)=z e^{-\eta g(h)}+\lambda^\top c_T(h),
\]
\[
W_k(h,z;\lambda)=\min_{a\in A(h)}
\mathbb E[\lambda^\top c+W_{k+1}(h',z e^{-\eta r};\lambda)\mid h,a]. \tag{B}
\]
后继 \(h',r,c\) 来自同一个物理联合核；未揭示终端量使用合法信息下的条件期望。

**证明。** 分离首步物理成本，将首步奖励指数因子乘入 \(z\)，再按合法观察拼接后继策略；有限行动与历史保证逐节点最小值可取。根值 \(W_0(h_0,1;\lambda)\) 即 (D) 内层 oracle。共享参数子类未必允许逐状态独立拼接。根随机输入需在条件根值外取同一物理期望，使用同一 \(\lambda\)。

在固定完整物理历史 \(h\) 下，若合法行动集、后继核与剩余奖励/成本不额外依赖作为效用权重的 \(z,\lambda\)，可令 \(\xi=\lambda/z,\ W=z\,w\)，得到
\[
w_k(h,\xi)=\min_a\mathbb E[
\xi^\top c+e^{-\eta r}w_{k+1}(h',\xi e^{\eta r})\mid h,a],
\quad w_T=e^{-\eta g}+\xi^\top c_T.
\]
若真实行动许可或转移仍依赖未保留的 \(z\)，归一后必须继续保存 \(z\)，不能只靠 \(\xi\) 删掉状态。归一不改变物理概率；实现可以保留 \(W\)，避免小 \(z\) 的除法误差。

## 8. 隐藏累计奖励反例

未揭示的 \(z\in\{1,4\}\) 各半；两个行动的 priced continuation 为 \(z\) 和 \(z/2+1\)。合法控制器先选行动，值为
\[
\min\{\mathbb Ez,\mathbb E(z/2+1)\}=9/4.
\]
错误地揭示 \(z\) 后逐状态选择，值为
\[
\mathbb E[\min(z,z/2+1)]=2.
\]
这是假信息造成的改善。隐藏奖励需用合法历史上的 belief/风险信息状态处理；不能把真实隐藏 \(z\) 拼进 encoder。最终答案质量通常在完成后才能评估，推理时 critic 应估计条件分布而非读参考答案。

## 9. 上下界与效用损失

对已有合法策略列，令 \(u_j\) 为真实 moment 有效上界、\(v_j\) 为逐分量物理成本上界。若
\[
x\ge0,\ \mathbf1^\top x=1,\ \sum_jx_jv_j\le b,
\]
则真实可行且 \(m(x)\le U=\sum_jx_ju_j\)。

另需覆盖**全部合法策略**的 oracle 下界
\[
\ell(\lambda)\le\inf_\pi[m(\pi)+\lambda^\top c(\pi)].
\]
由此
\[
L=\ell(\lambda)-\lambda^\top b\le m^\star\le m(x)\le U.
\]
证明：每个可行 \(\pi\) 满足
\(L\le m(\pi)+\lambda^\top(c(\pi)-b)\le m(\pi)\)，再取下确界。只用弱对偶，不需 Slater、强对偶或最优策略取得。

当 \(0<L\le U<\infty\)，有
\[
-\log U/\eta\le J^\star\le-\log L/\eta,\qquad
0\le J^\star-J(x)\le\log(U/L)/\eta\le(U-L)/(\eta L).
\]
若 \(L\le0\)，当前下界不能给有限对数区间，不能任意截成正数；可另用经证明并向外界定的奖励上界推导正 moment 下界。若 \(L>U\)，应排查身份、可行性或边界错误，不能裁剪。

部分列库的内层最小值通常是全策略最小值的上界，不能充当 \(\ell\)。例：两策略 moment 为1、1/4，成本同为0；部分库只有第一列，会错误报告 \(L=U=1\) 的零间隙，实际效用差为 \(\log4/\eta\)。

数值实现让 \(U\) 向上、\(\ell\) 向下，计算 \(L\) 时减去 \(\lambda^\top b\) 的上包。统计边界须有明确同时覆盖概率，训练集点估计不自动构成全局界。混合随机数不能关联未揭示未来环境。

## 10. 未归一 Bellman 残差

记 (B) 算子为 \(T_k\)，终端为 \(G\)。若全部合法策略的全部可达信息状态上
\[
\|\widehat W_T-G\|_\infty\le\varepsilon_T,\qquad
\|\widehat W_k-T_k\widehat W_{k+1}\|_\infty\le\varepsilon_k,
\]
且算子使用全部合法行动和完整后继支持，则
\[
\|\widehat W_k-W_k\|_\infty\le\sum_{i=k}^T\varepsilon_i.
\]
**证明。** 每个行动的物理条件概率质量为1，期望不放大统一误差；取最小值也不放大它。\(T_k\) 是 sup 范数下的1-Lipschitz算子。从终端反向归纳，每步加本步残差即得。

因此可取
\[
\ell(\lambda)=\widehat W_0(h_0,1;\lambda)-\sum_{i=0}^T\varepsilon_i.
\]
根随机输入需正确物理根期望和覆盖全部根状态的误差界。仅需下界时，一侧条件 \(\widehat W_T\le G+\varepsilon_T\)、\(\widehat W_k\le T_k\widehat W_{k+1}+\varepsilon_k\) 已足够：对任意策略逐步取条件期望并望远镜相加，再取策略下确界。

归一残差不能原样累加。合法使用 \(W=z\,w\) 时残差也乘 \(z\)，须
\[
\varepsilon_k\ge\sup_{\text{可达 }(h,z)}z\,\delta_k(h,\lambda/z),
\]
或另证加权传播界。例：一步唯一行动因子 \(q=2\)，真实终端归一值1；近似终端2、近似根4。归一内部残差0、终端残差1；错误相减得下界3，高于真实根值2。正确未归一终端误差为2。

采样状态、当前轨迹或部分行动上的小残差不支持全域结论；近似求最小值的有向优化误差也需单列。

## 11. 连续 NDU/HJB 的生成元连接

以下给出连续模型连接，不把有限 LP 强对偶外推为连续定理。设
\[
dS_t=b\,dt+\sigma\,dB_t,\quad dA_t=r\,dt+\kappa^\top dB_t,\quad Z_t=e^{-\eta A_t}.
\]
同一个 Brownian motion 允许状态与奖励噪声相关。Itô 公式给出
\[
dZ_t=Z_t(-\eta r+\tfrac12\eta^2\|\kappa\|^2)\,dt-\eta Z_t\kappa^\top dB_t.
\]
对于平滑 \(W(t,s,z;\lambda)\)，连续空间生成元为
\[
\begin{aligned}
\mathcal L^aW={}&b\cdot W_s+\tfrac12\operatorname{tr}(\sigma\sigma^\top W_{ss})
+z(-\eta r+\tfrac12\eta^2\|\kappa\|^2)W_z\\
&+\tfrac12\eta^2z^2\|\kappa\|^2W_{zz}
-\eta z(\sigma\kappa)\cdot W_{sz}.
\end{aligned}
\]
交叉项负号来自共同噪声，没有额外的 \(1/2\)。指数表达式本身不意味着 \(Z\) 是 martingale，不能删去漂移。

对未补偿有限活动共同跳变核，同时更新 \((s',z e^{-\eta\rho})\)，添加
\[
\mathcal J^aW=\int[W(t,s',z e^{-\eta\rho};\lambda)-W(t,s,z;\lambda)]\,
\nu^a(t,s,ds',d\rho).
\]
不能独立化边缘核：共同两结果 \((s',e^{-\eta\rho})=(1,2),(2,1)\) 各半，测试函数 \(W=sz,z=1\) 的期望为2，独立化后为 \(9/4\)。

形式 HJB 为
\[
0=\partial_tW+\inf_a\{\mathcal L^aW+\mathcal J^aW+\lambda^\top c\},
\quad W(T,s,z)=z e^{-\eta g(s)}+\lambda^\top c_T(s).
\]
物理终端成本不乘 \(z\)。jump 实际费用 \(c_J\) 要在同一积分内另加 \(\lambda^\top c_J\)，恰记一次。过去成本不属于剩余价值，根预算只在对偶中扣一次。

这里 \(b,r\) 属于未补偿表示。若原方程使用 \(\bar b\,dt+\int\gamma(N-\nu dt)\)、\(\bar r\,dt+\int\rho(N-\nu dt)\)，需换成 \(b=\bar b-\int\gamma\nu,\ r=\bar r-\int\rho\nu\)，或保留相应线性补偿项，不能混用。

验证定理还需合法可预测控制、充分信息状态、过程适定非爆炸、moment/成本可积、随机积分零均值或统一可积，以及 DPP 与光滑解/适当 viscosity 解的比较和验证条件。有限活动不保证指数矩有限；重尾 jump 和 Brownian 累计奖励不能被说成路径上一致有界。

在可用 Itô/Dynkin 的条件下，满足 HJB 的候选 \(v\) 对每个行动有
\(\partial_tv+\mathcal L^av+\mathcal J^av+\lambda^\top c\ge0\)，积分取期望给出全策略 oracle 下界。存在合法可测选择使括号为0时才得到 value 等式。first-passage/reset 还需触发边界、重置核与非爆炸条件。

连续策略强对偶需另证策略/占用测度的紧性、闭性、积分连续性与对偶可达性。

## 12. 训练与推理的实现顺序

一次迭代先冻结 encoder、生成器、神经元状态规则、联合核、奖励和成本，形成可追踪 epoch。控制器在该 epoch 内优化；生成器权重更新后，原 moment/cost 列须重核。

1. 建立模态前缀、神经状态、停止和资源账本的合法信息状态。
2. 从物理联合轨迹估计，或在有限模型中精确计算 \(m_j,c_j\)，保留完整策略与来源。
3. 固定 \(\lambda\) 求内层 \(W\)，提出完整策略列；候选 oracle 与全策略下界分别记录。
4. 在 moment 主问题恢复可行根混合，核实际权重和物理预算。
5. 维护可行上界与有效下界，以有效间隙报告停止条件。
6. 推理时执行完整策略，维护状态、成本、完成/失败/未完成的终端处理。
7. 外层更新生成器、encoder 或神经元参数，重建受影响列/模型界，重做同任务同预算比较。

根混合选择整条多模态策略，不是对声音、图像或不同长度视频做数值平均；内部仍可动态路由和调整顺序。

固定生成核且只训练随机控制策略 \(\pi_\theta\) 时，在可交换微分与期望等条件下，
\[
\nabla_\theta[m(\theta)+\lambda^\top c(\theta)]
=\mathbb E_\theta[(e^{-\eta R}+\lambda^\top C)
\sum_k\nabla_\theta\log\pi_\theta(a_k\mid h_k)].
\]
此处固定 \(\lambda\)，假设 \(\theta\) 只通过策略概率进入轨迹律，奖励和成本没有额外的 \(\theta\) 直接依赖；策略族满足共同支持、可微及相应积分控制条件。求和包括全部依赖 \(\theta\) 的随机决策；若根混合权重也参数化，则包括根选择。

这是策略梯度起点；指数矩方差、探索与覆盖仍需处理。encoder/生成器变化还改变轨迹核、奖励或成本，需要相应导数或合法重新估计。

权重编辑可作为外层候选，按固定奖励、成本、数据和完成规则验证并回滚。本轮未证明其普遍替代 BP 或训练必然更快。有限控制器最优性与神经参数全局最优性是不同问题。

期望预算不等于每请求硬上限。硬上限需把剩余资源写入状态，只开放可行动作，再对这个合法策略类求解。

## 13. HIA 的实际作用

HIA 可承载状态转移、预算扣减、有限调度、停止/重置、数值内核和来源可追踪接口；价值取决于实现与数学、数值行为及运行库相接。

本轮 Fraction 参考是算法检查，不是 HIA 原生执行。移植至少需要：

- 明确 moment/cost/权重的数值表示、溢出行为和向外误差界。
- 有理混合权重量化成有限随机位或固定精度后，重新核质量、非负和物理预算。
- 保留联合状态与成本账，避免共享计算重复计费或漏计。
- 接通控制器、原生算子、内存边界、实际运行库和物理端点，保留各层失败。
- 用同一输入、完成规则、数据和预算评估收益。

现有 Buffer 检查限固定 Core/x86 模型、显式假设和特定函数体，不自动证明整个硬件 ISA、全部 affine lowering 或所有 HIA 程序。

## 14. 已执行的精确参考实验

仓库路径：entropic_physical_budget_reference_20261222/v1/。
实际 H：1a2aa2b2d8c-d253-20cd1；digest：
8db0c17b4bb269dc83e8f66f8f4bd973f70aac5693565aeaa7ed26d224d0a1a3。
实际整数0退出、完整/持久/终态、双EOF均已核；14项全部通过。两原件64908 B全文读回并接合来源，实际发布提交 c929781ff81fc6aedc6d27c8ab32472810e69f8f。

| 内容 | 实际结果 |
|---|---|
| 两策略预算组合 | \(x=(1/2,1/2),m^\star=5/8,\lambda^\star=3/8\) |
| 两步树，终端因子1 | 32张完整表；\(m^\star=3/8,\lambda^\star=1/7\) |
| 终端因子1/2 | 另32张表；\(m^\star=3/16,\lambda^\star=1/14\) |
| 两种动态递推 | 与完整枚举及预定有理值一致，共96行动值 |
| 隐藏信息 | 合法值9/4；非法揭示后为2 |
| 退化/无Slater/不可行/松预算 | 均符合预声明结果 |
| 非正moment | 两项明确拒绝 |
| 实际算术 | 3986个显式Fraction返回，最大10位；12次LP入口含两次拒绝 |
| 实际规模 | 64完整树表、128枚举边；无外部LP库、无数值exp/log |
| 实测时间 | stdout前约0.0297秒 |

这些结果验证给定有限实现并补强推导，不覆盖开放域四模态生成器性能或一般 NDU。运行环境恢复不替代端到端收益；原科学门须保留。

## 15. 后续科学问题与一手资料

需继续闭合一般递归 NDU 的组合表示、控制充分状态、连续预算对偶、可计算全局 oracle 下界、共享神经参数训练及四模态共同质量。固定模型/数据/运行库上的物理端点，应比较完整输出质量、成本、失败率和终止行为。

Huang, Lian and Guo (2018), “Risk-sensitive semi-Markov decision processes with general utilities and multiple criteria”, Advances in Applied Probability 50(3), 783–804，DOI 10.1017/apr.2018.36。已核官方摘要讨论有限时域多准则风险敏感问题、占用测度/LP与强对偶；未据摘要声称完整定理覆盖当前 Hepta 模型。
https://www.cambridge.org/core/journals/advances-in-applied-probability/article/abs/risksensitive-semimarkov-decision-processes-with-general-utilities-and-multiple-criteria/EC574AF62541158A57864D84F2A1C281

Ermon, Gomes, Selman and Vladimirsky (2012), “Probabilistic Planning with Non-Linear Utility Functions and Worst-Case Guarantees”, AAMAS，作者公开原文。其效用/历史扩充背景与这里的物理期望预算根混合并不等同。
https://cs.stanford.edu/~ermon/papers/aamas2012_final.pdf

本文给出实际使用的推导与反例；有限 LP 强对偶等基础事实不作为新颖性主张。源码、原始结果及独立审阅均在同一研究分支保存。
