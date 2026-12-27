# 固定 hidden 的联合 Belief49 / Q147 曲率内近似

## 范围与固定项

本次只使用已暴露的 33 个设计世界（旧 368 状态世界、16 train、16 validation），共 13,452 个状态、8,202 个相同 hidden49 与合法动作 mask 的组。没有新世界、随机种子、原 32 test 或 Fresh128 的读取。固定 closest_highest 已保存的每组 safe-set witness、完整参考参数及 W1 charge 第 3 列清零。优化变量只有三个 continuation Q 的 147 个头参数和 Belief 的 49 个头参数；固定 W1 编辑的范数单独报告。

目标是原父 head 附近的最小联合平方修改：
\[
 \min_\theta \tfrac12\|\theta-\theta_{\rm parent}\|_2^2.
\]
这是以下固定 witness、正 margin、trust region、保守曲率内近似的凸问题。其最优性不等于所有安全动作并集的最小修改，更不等于 NDU 全局最优。

## 六动作统一式与 tie

令 \(z=h^\top b,\ t(z)=\tanh(z/2)\)。六个理想实数 score 写成
\[
 s_a=A_a+\beta_a t(z),\quad
 (\beta_0,\ldots,\beta_5)=(0,0,0,0,-1,+1).
\]
\(A_0=A_4=A_5=0\)，其余 \(A_j=h^\top q_j\)。

每组安全集合是所有成员状态在两个原转移律下的父策略续接 Q 值不低于父 V 的动作集合之交。固定 witness \(w\) 只与合法的 unsafe \(u\) 比较；其他安全动作可以获胜。若 \(u<w\)，要求正裕量 \(m=2^{-20}\)；否则要求弱非负。这样 first-max tie 规则保证任一实际获胜动作都安全。空 unsafe 集不添加 score 约束，不强迫 Belief 为零。

## 严格 tanh 系数

缓存 binary64 hidden 与参考头参数作为精确有理系数。精确算出 \(z_0=h^\top b_{\rm ref}\)，而不是对浮点 dot 的输出再转 Fraction。

对 \(x=|z_0|\le64\)，选 \(k\) 使 \(y=x/2^k\le1/8\)。整数 scale \(2^{128}\) 上对 \(e^y\) 的第 0 至第 32 项逐步向外取整；余项从第 33 项起，比例上界为 \(y/34\)，因此
\[
 R_{32}(y)\le \frac{y^{33}/33!}{1-y/34}.
\]
有限整数运算、范围缩减以及之后的向外平方构成可复算上、下界。对正 \(z\) 用单调变换 \((e^z-1)/(e^z+1)\)；负 \(z\) 取负并交换端点。结果向外量化到 \(2^{-96}\) 网格。由 \(t'=(1-t^2)/2\) 进一步得到导数区间，跨零的平方区间下界必须为零。

令中心和斜率区间中点为 \(\hat t,\hat g\)，半宽为 \(\epsilon_0,\epsilon_1\)。这些是真实超越函数的严格区间；普通浮点 tanh 转 Fraction 不是其替代品。

## 二次凹下界

在 \(|d|=|h^\top(b-b_{\rm ref})|\le\rho=1\) 内，
\[
 |t(z_0+d)-\hat t-\hat g d|
 \le \epsilon_0+\rho\epsilon_1+\frac1{10}d^2.
\]
因为 \(\sup |t''|=1/(3\sqrt3)\)，Taylor 余项系数为 \(1/(6\sqrt3)<1/10\)；最后的不等式可用整数 \(100<108\) 检查。还逐组要求 \(|z_0|+\rho<700\)，避免 sigmoid 的 clip 改变理想实数关系。

所以对 \(\beta=\beta_w-\beta_u\)，编译的约束是
\[
 g_{wu}(\theta)=A_w-A_u+
 \beta(\hat t+\hat g d)-
 |\beta|(\epsilon_0+\rho\epsilon_1+\tfrac1{10}d^2)
 -m_{wu}\ge0.
\]
终端对相反终端时 \(|\beta|=2\)，中心误差、斜率误差和曲率项全部乘 2。该 \(g\) 是凹二次式；Q-Q 比较仍线性。加上每组两条 trust 线性约束和 \(\|\theta-\theta_{\rm parent}\|^2\le16\)，得到凸 QCQP。

## 求解与证书

只有一次 SciPy SLSQP 求解，显式解析 Jacobian，参考 head 作初值，200 次迭代上限，ftol \(10^{-12}\)。数值 score 行增加 \(2^{-36}\) 的小余量以减少舍入导致的拒绝；精确证书针对原冻结约束，不把这项余量当成原问题定义。优化器使用解析目标/约束导数，因此本方法并非“完全不使用任何梯度算术”；它不对神经网络做反向传播或 SGD 重训。

候选的每个 binary64 参数重新解释为精确有理数，逐条重算原比较约束、trust、head 范数和参考目标差。失败就拒绝，不投影、不调半径、不重新求解。只有 SLSQP 成功且精确可行、目标不超过参考，才允许完整 Actor 回放。

若有数值乘子，按约束顺序取最多 512 个最大的正值（相同值按行号），其余置零。对任意非负 \(\lambda\)，
\[
 L(\theta)=F(\theta)-\sum_i\lambda_i g_i(\theta)
\]
是至少 1 强凸的，因此
\[
 D=L(\theta)-\tfrac12\|\nabla L(\theta)\|^2
\]
是全局对偶下界。精确可行点的目标 gap 上界为
\[
 F(\theta)-D=\sum_i\lambda_i g_i(\theta)+
 \tfrac12\|\nabla L(\theta)\|^2.
\]
所有系数和乘子按 Fraction 重算，不能将 SLSQP 的 QP 乘子直接称为证书。该界可能较松；gap 大不伪称近最优。只有 gap \(\le10^{-8}\) 才使用“该固定 QCQP 的近最优”表述。

## 实数证书与实际执行分开

缓存 hidden 作为精确实数系数的证明，不证明任意 binary64 dot/sigmoid/argmax 的全球行为。候选完整字节先冻结，再用原 NumpyPolicy 的两次 MatMult、原 sigmoid 和 first-max，恰好回放每个设计状态一次。全部合法动作的两个原图固定不变；继续使用精确 Fraction 归一化和完整 DAG 递推。保存全部 forward、动作、状态价值、退步状态。固定父动作基线取已核验缓存，不额外运行父 Actor。

如果实际获胜动作都属于每状态的安全集合，则有限 DAG 上从末端逆向归纳得到 \(V_{\rm new}\ge V_{\rm parent}\)。仍独立递推检查全部状态，以防实现差异。这个有限设计集保证不外推到新分布或线上交易。

求解 worker 由父进程在 180 秒硬终止；科学主进程及所有子进程同属由外部 supervisor 管理的 process group，300 秒硬终止。超时或缺证据只能报告 partial，不自动重试。
