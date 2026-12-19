# Terminal 标签量化、ridge 参数与部署预测误差

本补充固定源码为 E `d8a26c1aac33956999375a1846f766b493e242ca`。四个下列文件已逐字节与该 Git 对象核对。这里只做代数证明和源码核对，没有运行训练、采样或新实验。

## 1. 比较对象与标签误差

固定一个**有观测样本的动作**，其样本数为 $N\ge1$，不是所有动作的总样本数。设 $Q=2^{24}$，既有 Q24 特征构成实数设计矩阵 $X\in\mathbb R^{N\times(d+1)}$，每行最后一维为 1；参数向量包含 bias。原 prior $\theta_0$、动作映射、$X$ 与 $\lambda=P/Q>0$ 在两次比较中完全相同。

原 Outcome 标签 $y_i=r_i/2^{32}$。E 先按**原始**整数拒绝 $y_i\notin[-8,8]$，再计算 $q_i=\operatorname{RN}_{\rm even}(r_i/256)$，使用 $\bar y_i=q_i/Q$。因此

\[
\|e\|_\infty\le\Delta:=\frac1{2Q}=2^{-25},\qquad e=\bar y-y.
\]

负数同样成立：Euclidean quotient/remainder 处理负半格，ties-to-even 不改变最近格距离界。原 Q32 Outcome 保留，Q24 标签不是无损替代。[S1]

## 2. 标签扰动到实数 ridge 解

比较**同一固定设计矩阵、同一 prior、同一正则系数**的无参数盒约束实数解：

\[
L_y(\theta)=\frac1{2N}\|X\theta-y\|_2^2+\frac\lambda2\|\theta-\theta_0\|_2^2.
\]

源码对每动作按自己的 $N$ 归一化，并对 bias 同样施加 ridge；缺观测动作不进入此求解。[S2,S3] 正则项保证唯一解，无需假设 $X$ 满秩。两条正规方程相减得

\[
\bar\theta_*-\theta_*=(X^\top X+N\lambda I)^{-1}X^\top e.
\]

以 $X$ 的 SVD 展开，相关算子的奇异值为 $s/(s^2+N\lambda)$。由 $(s-\sqrt{N\lambda})^2\ge0$，

\[
\max_{s\ge0}\frac{s}{s^2+N\lambda}\le\frac1{2\sqrt{N\lambda}},\qquad
\|\bar\theta_*-\theta_*\|_2\le\frac{\|e\|_2}{2\sqrt{N\lambda}}
\le\boxed{\frac\Delta{2\sqrt\lambda}}.
\]

这是确定性扰动界，不依赖量化误差独立、无偏或随机；并不主张每个数据集都达到该最坏界。

## 3. 核对真实部署残差界及单位

令整数增广特征矩阵 $B=QX$、整数标签向量 $q=Q\bar y$，则源码精确累积 $G=B^\top B$、$h=B^\top q$，并包含 bias 特征 $Q$。设 prior word 为 $t_0=Q\theta_0$，实际部署 word 为 $\hat t\in\mathbb Z^{d+1}$。[S2]

实数最优解的 raw 向量 $t_*=Q\bar\theta_*$ 满足

\[
A t_* = Qh+NPQ\,t_0,\qquad A=G+NPQ\,I,\qquad\lambda_{\min}(A)\ge NPQ>0.
\]

因此对源码以 checked i128 计算的 $r=A\hat t-Qh-NPQ\,t_0$，

\[
\|\hat t-t_*\|_2\le\frac{\|r\|_2}{NPQ}\le\frac{\|r\|_1}{NPQ}
\le E_{\rm word}:=\left\lceil\frac{\|r\|_1}{NPQ}\right\rceil.
\]

这正是成功动作诊断 `parameter_error_bound_q24`，单位为**参数向量 L2 的 Q24 raw word**；除以 $Q$ 才是实数参数界。源码还核 $\|r\|_1\le E_{\max}NPQ$，故可以保守地用配置预算 $E_{\max}$ 替代实际 $E_{\rm word}$。[S3]

此残差针对已经部署的整数参数验证，已经覆盖 Cholesky 浮点提案误差及参数 ties-to-even 量化；无需再另加一遍参数半格舍入误差。所有溢出、参数越界、残差超预算均返回错误，本结论只用于成功返回的 fit，不保证一定求解成功。

## 4. `evaluate` 的截断与最终界

对一条正确绑定且 `evaluate` **成功返回**的输入，记 $x_{\rm aug}=(x,1)$，其特征继续固定为既有 Q24 实数值。整数累加器为 $a=Q^2 x_{\rm aug}^\top(\hat t/Q)$。`checked_div(Q)` 对有符号整数向零截断，输出实数为 $\hat f=\operatorname{trunc}_0(a/Q)/Q$，所以

\[
\left|\hat f-x_{\rm aug}^\top(\hat t/Q)\right|<\frac1Q.
\]

这里不是 ties-to-even，也不是每项乘积逐项舍入；源码先以 checked i128 累加，再统一除法，超出输出域或 uncertainty 非法时返回错误。[S4]

结合三角不等式与 Cauchy–Schwarz，相对使用**原 Q32 标签**的实数 ridge 解，

\[
\boxed{\left|\hat f-x_{\rm aug}^\top\theta_*\right|
\le\|x_{\rm aug}\|_2\left(\frac\Delta{2\sqrt\lambda}+\frac{E_{\rm word}}Q\right)+\frac1Q.}
\]

E 当前一次只冻结/拟合一个 Decision 的一条行，所选动作 $N=1$；上述 $N\ge1$ 形式也适用于数值核中合法、互不重复的同合同统计，不额外授权聚合数据。$N=0$ 的动作整行保留 prior，没有除以零或补零标签；value/uncertainty 行也没有学得新的监督。

该界是固定 Q24 特征、固定经验样本与既定正则目标的**数值比较**。它不是原始 encoder 的总体量化误差、有限样本泛化误差、跨新 law 的覆盖保证、策略 regret 或一般全局 NDU 保证；也不替代 E 拟合前后来源复核、后续发布/使用的当前权限检查。

## 源码与 SHA-256

所有链接固定到 E 提交；行号为该提交原文。

| 引用 | 定义/核验位置 | 文件 SHA-256 |
|---|---|---|
| [S1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-agentd/src/cell_terminal_head.rs#L288-L295) | `terminal_q24`；275–281 为 fit 前后检查 | `6ad4c8719d459650dd8d40ed2d5023d42886132cdff78e594edd7eb80dc04077` |
| [S2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/masked_head_learning.rs#L80-L107) | 动作 ID 定位、独立计数、完整增广 Gram/RHS | `e28d239721ec0b80b788973e46e7f5bcf606dc1babdcf8f69abc60a3e907ecce` |
| [S3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/masked_head_ridge.rs#L65-L95) | 65–95 每动作均值 ridge；141–169 整数部署残差界 | `179f6e7dd4d0b3cc6bc07ddc07e0f46a0a40d0bb70f2feb5d75de6d4bded04ee` |
| [S4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d8a26c1aac33956999375a1846f766b493e242ca/codex-rs/hepta-neuron/src/cell_head.rs#L143-L190) | 输入绑定、精确整数累加、统一向零截断及成功输出域 | `1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7` |
