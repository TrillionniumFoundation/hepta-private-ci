# 可见根状态的配对风险优势 critic

本片研究一个限定问题：冻结已有 warm joint Hepta 生成器，用根节点可见的 15 个特征，一次选择七条完整 QVI 路线之一。新增部分是线性 ridge 求解和实际受费路由执行；生成器、原始数据划分和旧实验结果保持冻结。它不需要先重建完整目标 posterior，也不把离线标签变成推理输入。

为区分风险目标与新增监督、容量本身的作用，协议同时拟合同容量的 **mean-loss 优势对照**。两者都用 384 行、相同的 15 特征、96 个回归系数和 30 个标准化数、固定 ridge 系数 0.01、每次推理 4 个抽象单位；最终都按同一个真实 joint root CE 评价。两者使用不同量纲的目标，因此相同数值 ridge 不是一切统计性质完全相同的保证，也不预设风险目标一定获胜。

## 1. 实际奖励和可见信息

令 \(X\) 为 checkerboard 遮挡后真正可见的输入，\(Y=(Y_{\rm digit},Y_{\rm image})\) 为离线评价用完整目标。固定路线为

\[
 \mathcal J=(\mathrm{Emit},A,B,AA,AB,BA,BB).
\]

每次 A/B 沿冻结 QVI 做 16 个真实 ticks。路线 \(j\) 深度为 \(d_j\in\{0,1,2\}\)，静态工作量为 \(u_j=3+16d_j\)，价格固定 \(p=0.0005\)，\(c_j=pu_j\)。路线产生 token 分布 \(p_j(k\mid X)\) 与实际 uint8 PNG 图像 \(\widehat I_j(X)\)。使用解码后的物理像素计算

\[
 G_j(X,Y,k)=\tfrac12\mathbf1\{k=Y_{\rm digit}\}
 +\tfrac12\left(1-\tfrac1{64}\|\widehat I_j(X)-Y_{\rm image}\|_2^2\right)\in[0,1].
\]

token 和 image 的奖励先相加，再进入指数；不能分别算风险分数后平均。全部十个 token 原子精确求和，离线目标不是一次随机 token 的回报。固定 \(\eta=4\)，定义

\[
 M_j(X,Y)=\sum_{k=0}^9p_j(k\mid X)e^{-\eta(G_j(X,Y,k)-c_j)},
\]

\[
 L_j(X,Y)=-\sum_{k=0}^9p_j(k\mid X)(G_j(X,Y,k)-c_j).
\]

训练分别使用六个配对差 \(D^R_j=M_j-M_0\) 和 \(D^L_j=L_j-L_0\)，基线路线 \(0\) 的优势固定为零。每个差的两项来自同一观察、同一目标，保留目标困难程度、图像误差和 token 概率的共同变动。特别是指数矩里的共同图像项一般是一个随样本变化的乘法因子，不能因为它在两条路线上相同就从条件风险目标中删去。

根特征

\[
 Z=\bigl(\text{初始 all8 normalized boundary},\ e_\theta(X),\ 0,\ 37/38\bigr)\in\mathbb R^{15}
\]

仅由固定参数与可见输入产生。最后两项精确保留旧根特征字，用于兼容既有特征定义；它们不是新 cap39 的预算。新预算只由整数账本管理。正常训练中这两列为常数，中心化后精确为零。15 是存储宽度，不是 15 个独立信息维度；冻结初态边界本身也是 encoded input 的函数。

通常不能假定 \(Z\) 可逆地恢复完整 \(X\)。正确人口目标是

\[
 m_j(z)=E[M_j(X,Y)\mid Z=z],\qquad
 A_j(z)=E[D^R_j(X,Y)\mid Z=z]=m_j(z)-m_0(z).
\]

条件期望包含被特征压缩掉的输入变化和未知目标变化，不是把该样本真实 \(Y\) 填入 Q 值后称为可部署 critic。mean-loss 对照对应 \(B_j(z)=E[D^L_j\mid Z=z]\)。标签、完整目标图和七路线反事实回报仅用于离线拟合、选择或评价；推理 API 只接收冻结参数、可见输入、固定均值、critic 和 token uniform。

## 2. 有限可见策略类中的最优选择

本片的策略类是在根选完整路线的可测映射 \(j(Z)\)。它不包括继续演化中再次观察状态并修改路线的全部策略，也不是连续物理 allocation。对任何这样的策略，tower property 给出

\[
 E[M_{j(Z)}(X,Y)]=E[m_{j(Z)}(Z)].
\]

由于 \(-\log(\cdot)/\eta\) 递减，最大化全局 root CE 等价于逐 \(z\) 最小化 \(m_j(z)\)，亦等价于最小化 \(A_j(z)\)。有限集合存在可测最优选择；精确并列使用固定路线顺序。若允许依据 \(Z\) 随机选择路线，条件矩为 \(\sum_j\pi_j(z)m_j(z)\)，其最小值可由确定性顶点取得。这不否定状态适应的价值，也不把动作彩票等同于在 QVI 驱动器内实施连续混合。

mean-loss 的精确条件最小化对应条件平均净奖励最大化，通常不等价于风险矩最小化。对照的用途是实际比较相同表示和监督预算下两种训练目标；不是先验将其中一种宣布为更强方法。

## 3. 控制价值误差到全局 CE 后悔

令 \(\widehat A_0=A_0=0\)，\(\widehat j(z)\in\arg\min_j\widehat A_j(z)\)，\(j^*(z)\in\arg\min_j A_j(z)\)。设

\[
 \epsilon(z)=\max_{j=1,\ldots,6}|\widehat A_j(z)-A_j(z)|.
\]

加入并减去两处预测值，利用 \(\widehat A_{\widehat j}\leq\widehat A_{j^*}\)，得到逐点界

\[
 0\leq m_{\widehat j}(z)-m_{j^*}(z)\leq2\epsilon(z).
\]

令 \(Z^*=E[m_{j^*(Z)}(Z)]>0\)、\(\widehat Z=E[m_{\widehat j(Z)}(Z)]\)。因此

\[
 0\leq C^*-\widehat C
 =\eta^{-1}\log(\widehat Z/Z^*)
 \leq\eta^{-1}\log\left(1+\frac{2E\epsilon(Z)}{Z^*}\right).
\]

这个比较器是具有同样根可见信息、同样根调用费用的理想策略，并非额外知道真实目标的逐样本 oracle，也不是旧研究中跨不同生成器训练的最强静态模型。

如果人口平方误差 \(R_2=E\sum_{j=1}^6(\widehat A_j-A_j)^2\) 已知，则 \(E\epsilon\leq\sqrt{R_2}\)。可以把上述界中的 \(E\epsilon\) 替换为 \(\sqrt{R_2}\)。这里的 **人口误差不是训练集 MSE，也不是一次开发集上的经验误差**。当前实验只报告有限样本诊断；没有额外抽样与统计论证，就不把经验误差代入后宣称获得部署 CE 保证。

## 4. 配对噪声、平方损失和裁剪

固定已拟合函数并对独立部署分布取期望，写 \(D^R_j=A_j(Z)+\xi_j\)，则 \(E[\xi_j\mid Z]=0\)，故

\[
 E\|h(Z)-D^R\|_2^2
 =E\|h(Z)-A(Z)\|_2^2+E\|D^R-A(Z)\|_2^2.
\]

第二项是该可见特征下的不可约噪声。平方损失在不受函数类约束时以条件优势为最优解；有限线性类与 ridge 会有表示及正则偏差，不能由一个训练残差直接推得 Bayes 最优或真实校准。

配对差的条件方差满足

\[
 \operatorname{Var}(M_j-M_0\mid Z)
 =\operatorname{Var}(M_j\mid Z)+\operatorname{Var}(M_0\mid Z)
 -2\operatorname{Cov}(M_j,M_0\mid Z).
\]

共同样本常可能产生正协方差，但没有普遍正协方差定理。负协方差会增加差的方差，不能无条件声称 paired targets 降方差。十 token 完整求和消除了原本可由采样产生的终端 token Monte Carlo 噪声；它不消除有限数据、隐藏目标或输入压缩造成的噪声。

由 \(G\in[0,1]\) 可知风险优势真值位于

\[
 e^{-\eta(1-c_j)}-e^{\eta c_0}
 \leq A_j(z)\leq
 e^{\eta c_j}-e^{-\eta(1-c_0)}.
\]

mean-loss 优势真值位于 \(c_j-c_0-1\leq B_j\leq c_j-c_0+1\)。预测逐坐标投影至对应固定区间，不增加相对真实条件优势的坐标绝对误差或平方误差。该裁剪不使用当前目标，不是依据验证结果截断；风险与均值两种 critic 各使用自己正确量纲的范围。

## 5. Ridge 最优性与数值合同

只在固定 384 个拟合样本上估计每列均值、尺度；常数列使用该常数作为均值、尺度一，并把中心化值显式写零。令标准化设计矩阵为 \(H\in\mathbb R^{n\times15}\)，六目标为 \(D\)。实数中心化下求解

\[
 \min_{W,b}\frac1n\|HW+\mathbf1b^T-D\|_F^2+\lambda\|W\|_F^2,
 \qquad \lambda=0.01.
\]

截距不惩罚，\(b=\overline D\)，

\[
 (H^TH+n\lambda I)W=H^T(D-\mathbf1\overline D^T).
\]

\(\lambda>0\) 令系数方向严格正定，连同截距方向得到唯一实数经验最优解。实现一次 15 阶、6 个右端的线性求解，既不做 BP，也不更新源生成器。F64 中心化后的列均值不必严格为零，因此实现记录系数 normal-equation 残差和截距梯度；它是数值近似，不宣称得到严格机器字问题的全局最优证书。

96 个回归数由 \(15\times6+6\) 构成，30 个额外标准化数仅从相同拟合行获得。风险与均值模型的标准化数据相同。两种目标的拟合时间、训练反事实生成成本和完整来源都需计入，不能只报告线性求解的短耗时。

## 6. 根控制费用、静态旁路与实际推理

根 critic 固定调用一次，费用为 4 个单位，即 \(h=0.002\)。内部所有路线共享此费用，因此真实矩为 \(e^{\eta h}M_j\)，不改变根 critic 内部的路线排序；CE 则整体下降 \(h\)。上节两策略都付同一根费，后悔界中的费用消去；这不允许在与免费静态旁路比较时删掉费用。

| 路线深度 | 静态旁路工作 | 根 critic 工作 | 真实 QVI ticks |
|---|---:|---:|---:|
| 0 | 3 | 7 | 0 |
| 1 | 19 | 23 | 16 |
| 2 | 35 | 39 | 32 |

如理想无根费自适应 CE 超过某静态方案不足 0.002，仅这项毛收益还不足以支付本 critic。新 cap39 是独立 profile；不把旧 cap38 的实验或原生资格重新标成已覆盖它。4 单位是预先声明的抽象 tariff，不是测得的 FLOPs 或延迟。

实际推理先计算输入初态和根特征，选择一条完整路线；只对仍需推进的样本执行选中的 A/B、每段 16 次既有 `q.step`，保存完整 400 维 ambient 状态。全部样本最后各解码一次；旧共享 actor 调用次数为零。路线、实际 tick-examples、cohort step calls、最终状态、token 法则、uint8 输出与费用均保留。标签和完整目标不在此 API 中；它们只能在输出之后供离线评分。

## 7. 固定研究设计与结论范围

两个 source seeds 为 17、71，各自绑定原 warm joint step240 checkpoint 和原 direct240 温启动来源。它们有各自已发生的 480 次源生成器更新；本片不替换为新 direct restart 或开发集上另挑的权重，不新增生成器更新。两个 seed 共用同一数据，不当作两份独立抽样人口证据。

沿原冻结 permutation 的零基半开位置：fit 为 `[512,896)` 共 384，calibration 为 `[896,1024)` 共 128，开发 validation 为 `[1024,1280)` 共 256。calibration 只在九候选中选择一次：七个不付根 critic 费的静态方案，加风险和均值两个受费 critic；统一按真实量化 ten-token law 的 root CE，精确并列按较低固定候选索引。费用已经纳入 CE，不额外以工作量作为并列级别。两个 critic 的候选原件 ID 分别是 `risk_advantage_critic` 和 `mean_loss_advantage_critic`，对应内部 kind `risk` 和 `mean_loss`。随后冻结选择身份，完整报告九候选的 validation，不重选。

这保证同一个 calibration 表里有静态旁路，经验选择分数不会低于该表中的最佳静态分数；它不保证新的样本上也改进。该公开数据和开发 validation 已经被此前研究使用，不能称为历史未见的确认集。完整 NPZ 成员可能解压，因此不能声称从未接触包含确认数据的封装字节；确认 517 行不进入模型 forward、目标构造、评分或选择。

成功或失败均由外层执行包装无条件保存 stdout、stderr、异常或退出状态及全部已产生文件的目录 manifest。内部入口没有写出正常 summary，或仅产生了失败前缀，都不能据此删除原件、重试后覆盖首次失败，或把未完成运行标成已完成资格。

本片不复制另一条并行的 policy-moment calibration 实现。其贡献范围是已冻结真实生成器上的六个配对优势目标、同容量 mean-loss 对照和完整受费根选择接口。即使结果为负，也完整报告；静态旁路获选、风险 critic 未胜 mean-loss、或全部新候选未胜既有强静态/直接基线，都不能藏入平均摘要。独立跨生成器的旧强基线如被展示，须明确来源与比较口径，不能据其已知 validation 分数更改本片 calibration 选择。

## 来源

- [冻结 all8 真实物理控制源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/47f47a91152ccacad4de113a776370326c1e2c13/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225)：复用状态、输入限制、静态 A/B 和输出执行；manifest SHA256 `ed36700788d7ba1d9cd50acbbdae274f11f65abbe9bc934f545ca0da5a8ef154`。
- [已发布条件目标律源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d062b73b645cf53987694813db3e3afd94c9e99c/experiments/multimodal_output_portfolio/hepta_conditional_target_law_20261225)：可见信息与联合奖励的相关工作；本片不把其声明律资格当作已学到了真实 posterior。
- 本文有限策略、条件期望和 ridge 推导是本 profile 的明确命题；纯数学陈述与源码资格、真实开发样本表现分别报告。

## 执行资源记录

首轮冻结前的正式只读资源核查显示：三个 Colab 路由均因凭据 keyring 锁定而不可认证，三个 Kaggle 候选也无已认证路由；原件身份写入协议。因此预先增加显式 `local_cpu_fallback_v1`，使用已声明的 Python 3.12.16、NumPy 2.3.5、Pillow 13.0.0 和单线程。默认仍为 Colab 既有环境。两者使用相同源、输入、生成器、目标、费用、候选和划分；每次实际环境单列，完成的本地科学运行不会为取得云端标签重复执行。该选择不绕过云端凭据锁，也不将不同资源下的 wall time 当作架构速度优势。
