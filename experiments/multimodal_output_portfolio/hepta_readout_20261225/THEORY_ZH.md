# 八边界读出与零步模型的显式权重映射

本节给出一个同为八维读出的独立 profile，用来定位已观察到的生成能力差距。
它保留真实 HCSNQ001 的八 cell、400 个状态存储量、ResetDeposit 初态和后续动力学。
旧八组训练及新的受控树实验均继续使用各自冻结读出，旧结果不被重新解释。

## 1. 旧零步读出的结构限制

令输入 encoder 输出 x∈R⁵，初始 raw 边界 u=θ₀+A x+b，归一化边界

\[
r(x)=2\sigma(u)-1\in\mathbb R^8.
\]

旧读出由上层四个边界的时间均值和末值组成。零步时二者相同，因此
φ_old(x)=(r_upper(x),r_upper(x))。在每个可微点

\[
\operatorname{rank}D_x\phi_{old}\le4.
\]

接上线性双输出头及逐输出 smooth link 不会增大这个局部秩。它并不说明四维特征
无法区分有限个数字类别，也不是准确率上界；它说明一般局部秩五的输入到输出映射
不能由这一零步参数化逐点精确表示。正步读出的均值与末值不再恒等，故不能把该
零步秩界套用到全部深度。

## 2. 新读出与直接模型的构造性等价

新 profile 取 φ_new(x)=r(x)，仍然八维、仍接相同 8→42 双输出头。
由 2σ(z)−1=tanh(z/2)，对任一直接模型 h(x)=tanh(xW+c)，令

\[
A=2W^\top,\qquad b=2c-\theta_0.
\]

则对所有实输入 x 有 φ_new(x)=h(x)。保留相同 encoder、head_w、head_b，
得到完全相同的实数输出 logits、token 律和图像函数。映射只读取权重，既不读取标签
也不调用梯度训练。初始 active probability 仍由实际 ResetDeposit 生成；它在零步
读出中不参与投影，但为后续真实演化提供合法完整状态。

若 W 秩为五且各 raw 有限，Dφ_new=2 diag(σ'(u))A 也可达秩五。
资格实验保存一个明确的秩五例子、旧读出的一维局部零方向，以及新读出沿该方向
非零的响应。构造性等价给出一个可检验的 baseline 包含关系，不证明深度演化改善。

## 3. 参数盒、浮点与成本

在无界实参数族中上式普遍成立。若各存储参数限制在 [−16,16]，则还须逐项检查
2W 与 2c−θ₀ 是否落入该盒，且 encoder/head/body 本身合法。`transfer_direct`
明确拒绝超界，绝不裁剪后宣称等价。这也不是通过重复初态 bias 更新获得的效果：
迁移只写 adapter 一次，base body 保留。

两种八维读出有相同存储宽度和相同总参数数目，但零步旧读出的有效独立参数较少。
因此本实验旨在检验这个表达限制，不能把它宣称为有效容量完全匹配的比较。
sigmoid、tanh、边界平移与反归一化的浮点次序不同，数学等价不等于全部 bitwise
相等；输出数值误差与实际量化像素须分别检验，近量化边界保留其变化。

旧研究 tariff 对 HCSN 立即 Emit 记3单位、直接隐层模型记4单位。这个差异来自
抽象记账，不构成加速。等价性比较固定相同费用，另列旧 tariff；QVI 初态生成还
包含 sigmoid 与 B3 deposit 的实际成本。没有新增 MAC、wall-time 或训练效率收益声明。

## 4. 真正的 readout VJP

对深度 d 的新读出 cotangent g_d，直接向该深度全部八个 boundary 累加
2g_d/SPAN，然后使用既有完整 law pullback。active/age/escape 的反向传播、每步
held-input 梯度及一次初态 deposition 链仍由原 QVI VJP 负责。多个出口先累加各自
边界 cotangent，只作一次完整 trajectory reverse sweep。新读出没有时间均值通路；
旧 profile 的时间均值通路原样保留，不能混用。

本轮资格冻结两个 profile、零步和四出口组合、所有参数组与可见输入的两步长方向
检查。输入导数针对这里明确给定的 missing-pixel 训练目标，visible-copy 在训练
参数导数中不变化；它不是对任意完整图像评价器的导数声明。

## 来源与交付界面

物理核沿用 [已冻结 QVI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/170b3a48fc84a7d570e2bb6a00ad967a1efab9f6/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/qvi_batch.py)，
直接模型和旧读出沿用 [joint_model](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/170b3a48fc84a7d570e2bb6a00ad967a1efab9f6/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/joint_model.py)。
模块启动时验证两份依赖 SHA。新 profile 目前只有明确的 Python 数值接口，不能
装入假定旧 upper-mean/last8 语义的 HCSNO001 或 HCSNC001 envelope。原生接入必须
另行声明版本、复核 decoder/readout 与 critic 特征，再进行真实资格执行。
