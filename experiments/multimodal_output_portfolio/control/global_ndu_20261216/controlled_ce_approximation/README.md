# 有界 entropic CE 的固定阶无偏多项式估计与可控剩余误差

本目录给出一个固定目标的近似方法：消除有限样本多项式的嵌套估计偏差，并显式保留其相对真实 entropic CE 的截断误差。它不声称得到任意非多项式函数的有限样本无偏估计，也不替换已冻结的科学实验目标。

源码为 verify_controlled_ce.py；完整工程结果写入 controlled_ce_verification.json。代码和定理提交时不预填执行成功。实际状态以绑定源码 SHA 的执行回执为准。

## 1. 设定、变换与定理

固定常数 \(\eta>0\)、\(L<U\)，且同一问题中的全部奖励满足 \(R_\theta\in[L,U]\)。设

\[
C_\eta(R_\theta)=-\eta^{-1}\log\mathbb E_\theta e^{-\eta R_\theta},\quad
m=(L+U)/2,\quad t=\eta(U-L)/2,
\]
\[
h=e^{-\eta(R_\theta-m)},\quad c=\cosh t,\quad r=\tanh t<1,\quad
Z=h/c-1\in[-r,r],\quad \mu_\theta=\mathbb E_\theta Z.
\]

于是 \(C_\eta=m-\log(c)/\eta-\log(1+\mu_\theta)/\eta\)。对于预先固定的整数 \(d\ge1\)，定义

\[
P_d(\mu)=m-\log(c)/\eta+
  \sum_{k=1}^{d}\frac{(-1)^k}{\eta k}\mu^k .
\]

取 \(M\ge d\) 个条件 IID 的完整样本对 \((Z_i,G_i)\)，其中
\(\mathbb E G_i=\nabla_\theta\mu_\theta\)。同一对内可相关；不同对必须独立。令 \(U_k\) 为不同索引乘积的平均，令 \(D_k\) 为每个乘积中依次用一个 \(G_i\) 替换 \(Z_i\) 的平均。固定系数的估计量

\[
\widehat P_d=c_0+\sum_{k=1}^dc_kU_k,\qquad
\widehat{\nabla P_d}=\sum_{k=1}^dc_kD_k
\]

在精确算术下分别无偏于 \(P_d(\mu_\theta)\) 和
\(\nabla_\theta P_d(\mu_\theta)\)。这是已有 polynomial_moments 内核的直接应用，没有新的求解器，也没有随机分母。

**剩余误差。** 在固定参数、适当可积性和可交换微分/期望的条件下，

\[
|C_\eta-P_d|\le B_d
=\frac{r^{d+1}}{\eta(d+1)(1-r)},
\]
\[
|\partial_\mu C_\eta-P_d'(\mu)|
=\frac{|\mu|^d}{\eta(1+\mu)}
\le A_d=\frac{r^d}{\eta(1-r)},
\]
\[
\|\nabla_\theta C_\eta-\nabla_\theta P_d\|
\le A_d\,\|\nabla_\theta\mu_\theta\|.
\]

第一式来自对数级数尾部的绝对值和；第二式来自有限几何级数，精确带符号余项为
\(-(-\mu)^d/[\eta(1+\mu)]\)；第三式为链式法则。这里的误差界是总体目标的截断界，既不是单次样本误差界，也不是置信区间。一般模型的 \(\|\nabla_\theta\mu_\theta\|\) 需要另外控制，不能用一次观测梯度代替。

对固定观测坐标上的 score \(S_i\)，可用
\(G_i=\partial_\theta Z_i+Z_iS_i\)，其中
\(\partial_\theta Z_i=-\eta(1+Z_i)\partial_\theta R_i\)。
eta、奖励上下界及由其产生的系数在本任务中全部固定；若它们也参与优化，必须加入相应直接导数。带偏差的 child 梯度不能作为无偏 \(G_i\) 输入。

## 2. 总体算子的单调性和稳定性

固定采样 law，并在同一固定奖励区间内改变 payoff。对任意有界方向 \(\delta R\)，

\[
D_R P_d[\delta R]
=\frac{1-(-\mu)^d}{1+\mu}\,
  \mathbb E[(1+Z)\delta R].
\]

因为 \(|\mu|\le r<1\)，这些导数权重为正，总质量为
\(1-(-\mu)^d\)。沿固定区间内两奖励函数之间的线段积分，因此：

- 所有阶数的总体算子都保持奖励的点序。
- 偶数阶的总质量在 \([1-r^d,1]\) 内，故 sup 范数非扩张。
- 奇数阶的总质量在 \([1-r^d,1+r^d]\) 内，得到 Lipschitz 上界 \(1+r^d\)。

如果 Bellman backup 使用固定 transition law、对动作取最大值，并仅通过
\(R=r_0+\beta V'\) 引入后继值，而且全部备份保持在同一个奖励域中，
偶数阶保持不超过 \(\beta\) 的 Lipschitz 常数；奇数阶的充分收缩条件为
\(\beta(1+r^d)<1\)。这不是对改变 law 的参数导数的界，也不自动覆盖其他 NDU 外层非线性。

在总体算子都作用于同一不变函数域、逐 backup 的近似误差不超过 \(B_d\)、且相应 Lipschitz 常数不超过 \(\beta<1\) 的条件下，有限时域累计值误差不超过
\(B_d\sum_{j=0}^{H-1}\beta^j\)；存在相应固定点时其误差不超过
\(B_d/(1-\beta)\)。这些是带明确条件的误差传播结论，未证明完整模型满足这些条件。

**总体非扩张不等于每次估计都非扩张。** 单次 U-statistic 的共同奖励平移导数为

\[
D_{\mathbf 1}\widehat P_d=1-(-1)^dU_d.
\]

例如 \(d=M=2\) 且 \(Z_1Z_2<0\) 时该导数大于 1。工程反例固定
\(\eta=.7,[L,U]=[0,1],R=(.2,.8)\)，并使用仍在域内的
\(\pm10^{-6}\) 平移验证。它反驳的是单次非扩张性，未声称单次估计不单调。

## 3. 预声明有限验证协议

固定 \(\eta=.7,[L,U]=[0,1]\)，\(R=X\sim\mathrm{Bernoulli}(\theta)\)，
\(\theta\in\{1/10,1/4,1/2,3/4,9/10\}\)，
\(d\in\{1,2,3,4,5,6\}\)，\(M=d+2\)。保留全部 30 个组合，
完整枚举共 2520 个样本世界；没有随机种子、训练步或 GPU 请求。

每个世界实际调用冻结的 polynomial_moments.py。其 SHA-256 必须等于
595bf4a3f6d09cef24ec295e36cfeb5197b1177453630bfd537ec04fc26a29aa。
两列 \(G_i\) 分别为 \(Z_i(X_i-\theta)/[\theta(1-\theta)]\) 的 law 梯度，
以及固定 law 下共同平移的 \(-\eta(1+Z_i)\)。先用精确 Fraction 概率累加真实 F64 输出，再与 80 位 Decimal 参考比较。

此例中 \(\mu=(1-2\theta)r,\ \mu'=-2r\)。验证分别保留：

- 真实 CE、真实 law 梯度、固定多项式的价值和梯度，以及全部有限期望；
- 解析截断误差与统一界，以及浮点执行结果相对多项式的误差；
- 总体平移导数、单次平移导数的范围、固定 \(\beta=.9\) 下的收缩充分界；
- 相同 \(M,\theta\) 下，旧 baseline=0 CE ratio 公式的 Decimal 有限期望及其偏差。

最后一项仅解析复现旧 ratio 公式，不执行 Torch。若 \(K\) 为样本中的 1 的数目，
\(q=e^{-\eta}\) 且 \(\bar h=1-K(1-q)/M\)，该 law-gradient ratio 为
\(K(1-q)/(\eta M\theta\bar h)\)。它不是对有限样本 CE forward 期望作普通 score 微分后的梯度，二者不能混用。

解析参考容限固定为 \(10^{-65}\)，执行输出与总体多项式的数值容限固定为
\(2\cdot10^{-12}\)。断言分别核对解析界与数值偏差；执行结果相对真实 CE 的检查显式加上该数值 allowance，不把精确算术无偏性冒充逐位浮点无偏性。
阶数和样本数同时按预声明协议变化，不作等计算成本的优劣声明。

## 4. 执行及剩余限制

从本目录运行：

    python -B verify_controlled_ce.py --output controlled_ce_verification.json

默认相邻引用路径为 ../polynomial_moments/polynomial_moments.py。
完整 JSON 保留所有 30 组结果和反例；stdout 只打印状态、数量、路径和耗时。
执行回执记录 Python/NumPy 版本、线程环境及源文件 SHA，锁定环境的实际结果需另行读取。

在固定奖励域内 \(d\to\infty\) 时，这些总体误差界趋于零；这不自动证明 \(M=d+2\) 下随机估计的方差受控或其样本一致性。梯度方差仍需相应二阶可积条件。扩大 eta 或奖励区间会使 \(r\) 接近 1，要求更高阶数并增加代价。未经证明的截断、裁剪、重采样不能被当作保留无偏性的操作。

若同一可行控制类的所有奖励共享该固定域，且真的把 \(P_d\) 全局优化至误差 \(\varepsilon\)，则真实 CE 的控制次优差不超过 \(2B_d+\varepsilon\)。这来自两个目标之间的统一值误差；它不证明神经网络训练能达到该全局最优。完整 NDU、连续时间极限、编码器充分性与多模态生成质量仍需各自的证明和实验。
