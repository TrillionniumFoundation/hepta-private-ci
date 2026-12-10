# 本轮 CE 读出问题的存在性、唯一性与现代对照

2026-12-09。此稿解释本轮固定读出实验；经验结果等待全部实际运行及原生重放后另行填写。

## 1. 实际目标及 bias gauge

固定特征 x_i∈R^d，类别 y_i∈{1,…,c}，读出 W∈R^{d×c}、bias b∈R^c，logit 为 z_i=W^Tx_i+b。实际目标为

\[
J(W,b)=\frac1n\sum_{i=1}^n\left[\log\sum_{k=1}^c e^{z_{ik}}-z_{i,y_i}\right]
+\frac\lambda2\|W\|_F^2,\qquad\lambda>0.
\]

这是标准化特征坐标中的绝对 L2 正则，bias 不惩罚，与旧 CE-BP 比较目标完全一致。特征和原 HCSN 状态过程被冻结。

共同 bias 平移 b→b+t1 不改变概率或目标。因此全参数空间不可能有唯一参数向量。固定 b 的均值为父模型 bias 均值，也就是选择该等价类中的一个 gauge；以下唯一性均指此 gauge 内。

## 2. 严格凸性证明

令 p_i=softmax(z_i)，对任意方向 (U,v)，二阶方向导数是

\[
D^2J[(U,v)]
=\frac1n\sum_i\operatorname{Var}_{k\sim p_i}
\big((U^Tx_i+v)_k\big)+\lambda\|U\|_F^2.
\]

每项非负。若等于零，λ>0 强制 U=0。有限参数的 softmax 每类概率严格正；任一方差为零便意味着 v 的所有类坐标相等。gauge 要求 1^Tv=0，所以 v=0。故 Hessian 在 gauge 的每个非零方向均正，目标在该仿射空间严格凸。

这个结论不要求特征矩阵列满秩：正则补足所有 slope 零方向，bias 的可辨识对比方向由 softmax 曲率补足。它也不等于宣称全网络关于 encoder、自由边界、reset 或 phase 参数凸。

此处证明的是优化问题的几何性质，不是“任何有限预算优化器必定通过门”。本轮 Newton-CG 含固定迭代数、固定墙钟预算、有限精度与允许截断的内层解；普通 LBFGS 也有实际终止规则。即使目标有唯一极小值，某次实现仍可能超时、线搜索失败或在梯度门之前返回，必须按真实状态报告。不能用理论唯一性把未完成的求解自动算作收敛。

## 3. 所有类出现时，有限最优解确实存在

设每类至少有一个 fit 样本，n_min=min_k #{i:y_i=k}>0。考虑任意有限非空 sublevel 集 J≤K。

因为交叉熵非负，`||W||F≤R=sqrt(2K/λ)`。令 M=max_i||x_i||₂。若 b_max、b_min 分别是最大与最小类别 bias，取所有标签等于最小 bias 类的样本：

\[
\ell_i\geq z_{i,\arg\max b}-z_{i,\arg\min b}
\geq b_{\max}-b_{\min}-2MR.
\]

其他损失非负，所以

\[
b_{\max}-b_{\min}\leq nK/n_{\min}+2MR.
\]

固定 bias 均值后，这个 range 界给出 b 有界；W 也有界。连续目标的 sublevel 集闭且有界，因此最小值存在。结合严格凸性，在固定 gauge 中最优参数唯一。十类均出现的前置检查正是为了支持这个存在性结论。

对原 SHA 固定的训练标签按 `i % 5 != 0` 独立复核，5995 个 fit 样本的十类计数为 `[620, 623, 621, 575, 630, 586, 577, 627, 562, 574]`，因此本问题的 `n_min=562`，前置条件实际成立。此检查未读取 public-test 标签。

若某类完全缺席，该类 bias 可能不断趋向负无穷而降低损失，只有有限参数无法达到的下确界。此时“严格凸”本身并不保证有限最优点存在。

## 4. 梯度阈值不等于参数误差门

本轮停止门 `max|∇J|≤1e−8` 是数值驻点门。它不直接给出统一的物理参数误差、F32 字节相同、argmax 相同或泛化误差界。

若已在包含当前点与最优点的凸域上证明 Hessian≥μI，μ>0，则才有

\[
\|\theta-\theta^*\|_2\leq\|\nabla J(\theta)\|_2/\mu,
\qquad
J(\theta)-J(\theta^*)\leq\|\nabla J(\theta)\|_2^2/(2\mu).
\]

在整个无界空间中，未惩罚 bias 的 softmax 曲率可以趋近零，所以不能直接把 μ=λ 代入。λ只覆盖 slope。

可以从上一节的有限 sublevel 集得到一个严格正但通常保守的 μ：有界 logits 保证 p_ik≥η>0；取任意类别对比向量 u（1^Tu=0），

\[
u^T(\operatorname{diag}p_i-p_ip_i^T)u\geq\eta\|u\|_2^2.
\]

令 X̃ 为加上截距列的设计矩阵。对比方向由

\[
A_\eta=\eta X̃^TX̃/n+\lambda\operatorname{diag}(1,\ldots,1,0)
\]

下界控制，A_η 正定；共同类别 slope 方向由 λ 控制。因此可取 `μ=min(λ,λ_min(Aη))`。在很小 λ、巨大参数/feature 尺度下，该界可能极小，无法给出有用的有限精度参数保证。最终仍需保存目标差、实际 F32 字节和原生完整预测。

两个实现的 logit 若逐类误差至多 ε_i，而某样本原 top-1 与 runner-up 的 margin 大于 2ε_i，则该样本 argmax 保持。这个简单充分条件说明哪些样本对数值误差敏感；本轮会直接逐样本比较实际 argmax，不用充分界代替真实执行。

## 5. 解析 Newton-CG 的意义

显式梯度和 Hessian-vector product 来自上述目标，算法仍迭代寻找权重。它可做到零 autograd backward、零 encoder backward，但它使用梯度，不是一次交叉熵闭式解。

匹配 autograd Newton 使用真正 backward 求梯度，并与解析版本共享 HVP、预条件和 line search。这隔离了导数求值实现的成本，不能把它包装为完全独立的神经架构基线。普通 autograd LBFGS 提供不同优化器的强对照。三者都应先满足相同目标和门，然后比较实际头与全成本。

2026-12-10 UTC 的 Colab 原始资格已完成：有限差分 gradient/HVP 误差约3.87e−12/1.91e−12，独立 Torch gradient/HVP 误差均5.55e−17；intercept 已知全局最优、SciPy 数值 BFGS、两种实际 autograd 入口通过。这些是零真实模型/数据读取的小构造。原始依据为 `/workspace/scratch/c3542aaab89c/runtime_execution/colab_summary_v2.json`。

真实 v1 输入暴露了 PyTorch LBFGS 的非连续 stride 入口错误。两次均只执行一次 closure/backward 即抛出 RuntimeError；不能用这些失败宣称 BP 较差。v2 在新目录将参数张量显式 contiguous，保留所有数值/目标/预算，并增加 Fortran 起点回归。v1 已运行成本应计入最终总成本。

## 6. 不能只与传统二次注意力比较

### Mamba-3，ICLR 2026

正式论文已核实：*Mamba-3: Improved Sequence Modeling using State Space Principles*，ICLR 2026。它采用更丰富的 SSM 离散递推、复数状态更新和 MIMO，专门研究固定状态下的状态追踪、检索和解码效率。官方实现已提供 `mamba_ssm/modules/mamba3.py`。这使“连续时间状态＋线性序列复杂度”本身不能作为 HCSN 已超越现有方法的依据；必须比较表征、长程检索、实际 kernel 成本以及训练/解码各自的质量时间曲线。

正式来源：https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html

正文：https://proceedings.iclr.cc/paper_files/paper/2026/file/8abd2043b71a074278d5f687947bff9c-Paper-Conference.pdf

官方实现：https://github.com/state-spaces/mamba

已读 refs：`turn309549300view0`、`turn692731848view2`、`turn692731848view3`。

### Gated DeltaNet，ICLR 2025

正式论文 *Gated Delta Networks: Improving Mamba2 with Delta Rule* 将可控遗忘与针对性 delta 更新结合，并提供适合硬件的并行训练及混合模型。它是 HCSN “恢复/再生双通道＋快权重修改”研究应纳入的实际机制对照，特别是比较 state tracking、在线记忆更新、关联检索与持续保留。公开顶会算法已经在做这些问题，不能把“支持直接更新”单独等同于新训练范式的充分证据。

正式来源：https://proceedings.iclr.cc/paper_files/paper/2025/hash/4904fad153f6434a7bcf04465d4be2cc-Abstract-Conference.html

官方实现：https://github.com/NVlabs/GatedDeltaNet

已读 refs：`turn692731848view0`、`turn692731848view1`。

### 多模态比较仍需要独立任务

已核实的 *SMM Transformer* 为 ICML 2026 正式论文，可作为多模态 SNN 实现方向；其 attention 能量节省是 MAC/AC 成本模型估算，不能直接转译成设备实测能耗。HCSN 应与现代 SSM、线性注意力、优化后的全注意力以及多模态 SNN 分别比较。同 encoder、同数据/训练预算、真实设备测量和精确检索任务都应保留。

正式来源：https://proceedings.mlr.press/v306/liang26i.html （已读 `turn533192229view4`）。

Kimi Linear 的此次检索没有找到可核实的正式顶会发表页，因此不把其预印本列入当前正式参考文献。以上选取均有正式会议主会来源，而非凭年份新就纳入。
