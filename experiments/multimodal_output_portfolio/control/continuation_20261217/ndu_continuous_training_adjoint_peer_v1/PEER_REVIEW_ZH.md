# 连续时间 NDU / 固定参数训练伴随：独立静态复核

**结论：在原稿明确列出的共同值域、有限活动跳跃、可微经典解族和有界性假设下，未发现实质代数或测度论错误。** 可保留为条件性的 local consistency、固定策略线性敏感度与伴随表示；不能据此关闭实际连续 kernel、非线性解族、离散训练梯度收敛或全模态 encoder 训练的工程缺口。本复核没有执行模型、数学程序、项目测试、H/HIA 或 Git refs。

## 1. 全文范围与固定身份

全文阅读了 THEORY_ZH.md 352 行（Git 01b47dbc9d22e13a306c2c2788db104e94237c2f）、ASSUMPTIONS_ZH.md 68 行（815307905f5ea80bce379b7623c7af31069c26fd），另读实现映射 114 行及 SCOPE 85 行。六个完整可见区间，共 619 行；原四件及 DELIVERY 均正常 Git 全文读取并与本地文本逐字相等。完整 bytes/SHA256、范围和工具边界见 INPUTS.json、READ_LEDGER.json。

本次是全文复核，与原 SCOPE 中明确标为“非全文”的早先短消息意见分开。原文全部冻结不改；不增加固定 main 仓库的源码覆盖数。文献记录和先前实验源码未在本次重新独立验收，本意见不把原论文摘要当作全文证明。

## 2. Jump source：三项不能混同

以未补偿 jump map 表示，设 \(\Delta=V(t,R)-V(t,x)\)、\(K(d)=d-\alpha d^2\)、\(w=K'(\Delta)\)。固定当前 \(x\) 和 marks 的变分为

\[
\delta\!\int K(\Delta)\nu
=\int w[W(R)-W(x)]\nu
+\int w\nabla V(R)\cdot\delta R\,\nu
+\int K(\Delta)\,\delta\nu .
\]

原稿第 8 节（230–265 行）的 continuation、moving-map、intensity 三通道正确。强度项是 \(K(\Delta)\delta\nu\)，不能改成 \(w\Delta\delta\nu\)；临界 \(w=0\) 也不使强度项自动消失。未补偿形式下，改变 jump compensator 已通过非局部生成元体现，不应再额外加一次 jump mean drift。

A12 与正文 232、257 行已经给出所需条件：同一 mark 空间、可微且有界方向的 \(R\)、在 \(R\) 像上光滑的 \(V\)、有限 signed TV 导数及统一支配；零基准强度的方向必须来自合法单侧/双侧参数路径。运动 Dirac 不能冒充这里的 TV 导数。没有发现遗漏的 score-ratio 前提，也没有依据将 \(\delta\nu/\nu\) 强加给该表示。

## 3. 零 \(w\) 的密度与正占用

第 9 节（267–300 行）的有限活动论证成立。局部化后的平方公式中，有限变差项为

\[
L_{s-}^2\left(|\zeta_s|^2+\int(w_s-1)^2\nu_s\right)ds.
\]

可预测、有界 \(\zeta,w\)、逐时统一有限强度和无同时多重原子的假设给统一 \(L^2\) 界；解除局部化后 \(E L_s=1\)。\(w=0\) 时密度跳到零后保持零，这不破坏该有限时域真 martingale 结论。正文使用的 \(C=K_\zeta^2+\Lambda\max(1,B_w-1)^2\) 是有效上界。

一般仅有 \(Q\ll P\)。发生清零 jump 的路径在 \(Q\) 下为零测集；补偿 \(w\nu\) 和 Brownian 变换按 \(Q\)-a.s. 陈述，不在 \(L=0\) 处逐点除密度。不需要重新归一 marks，也没有把分析测度当作 actor 实施策略。这里的正占用表示的是 \(W=\delta V\)，不是原非线性 \(V\) 在一个固定风险测度下的普通期望。

## 4. 连续 source、步长极限与 encoder 项

Diffusion 线性化的风险 drift、discount、source 分别为

\[
\widetilde b=b-2\alpha A\nabla V,\quad c=\beta+3\eta V^2,
\]
\[
s_\delta=\delta r+\delta b\cdot\nabla V+
\tfrac12\delta A:(D^2V-2\alpha\nabla V\nabla V^\top).
\]

第 4–5 节的符号、系数与 Feynman–Kac 正号一致；\(\delta A\) 已包括两个 \(\delta\sigma\) 乘积项。Girsanov 在固定基点构造 adjoint，并没有假定不同 \(\theta\) 的物理过程之间必须等价。

第 3/7 节只声称一致 \(o(h)\)，没有误升为 \(O(h^2)\)。第 10 节固定 law 的导数核权重非负且总量恰为 1，covariance 生成项给出上述 drift 与 \(w\nu\)，inverse derivative 给 \(c\)。这支持一步导数的局部对应；**不等于已证明参数微分与 \(h\to0\) 可交换。** 若以后主张多步梯度一致收敛，还须另外控制参数方向的一致局部余项及导数传播稳定性。A09 的解族可微性本身不能替代这项新定理；当前原稿已明确未作该主张。

固定输入 \(z\) 下，第 6 节的
\[
\delta J=W(t_0,x_0)+\nabla V(t_0,x_0)\cdot\delta E_\theta(z)
\]
正确，未来 policy/generator/rate/terminal 影响已在 \(W\) 中。该外层项要求共同坐标和可微 encoder 初值；若 encoder 改变状态语义、维度或离散 mode，A02/A09 不自动成立。原质量评估继续使用原物理 law，不能换成 NDU 风险占用。

## 5. 两处非阻断的记号澄清

- ASSUMPTIONS 表 A10 的“Q 与 P 等价”建议在后续附录明确写成“无 jump 情形，或仅 Brownian 密度对应的测度”。原正文第 5 节与 A13/A14、第 9 节已正确区分合成密度允许零 \(w\) 时仅绝对连续；这里是统一记号的清晰度问题，不是主证明的遗漏。
- 第 10 节可显式定义 \(u_h={\cal T}_h V\)。实现映射第 3 节可补明 \(p_i=w_i/Z,\ Z=\sum_iw_i>0\)，区分 raw weights \(w_i\) 与 jump tilt \(w\)。相应有限步 raw-weight 导数式本身正确。

没有要求改动原冻结件或增添实验。本次不提供非线性 PDE 存在/比较、首达或移动边界导数、共享参数全局最优性、数值解误差证书、实际 encoder 充分性或 HIA 可执行性的通过结论。
