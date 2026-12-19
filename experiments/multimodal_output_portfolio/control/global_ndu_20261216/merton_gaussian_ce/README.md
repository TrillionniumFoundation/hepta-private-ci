# Merton 类输出组合：条件高斯特例与同矩分布反例

本补遗给出 Merton 类比可以精确成立的一个终端子问题，并验证均值、协方差相同仍可产生不同最优控制。这里固定采用 entropic certainty equivalent（CE）；项目一般 NDU 递归仍沿用原定义，本补遗没有把 NDU 改成 CE。

## 1. 从多模态输出到可优化的质量增量

文字、声音、图片、视频先进入各自 encoder 和生成过程；终端输出由明确的联合质量函数
`q(y_text,y_audio,y_image,y_video; input)` 或 continuation critic 评价。这个标量可以包含跨模态一致性和任务完成度。原始 token、波形、像素与视频帧本身没有共同的加法单位。

固定 encoder/历史给出的条件状态 `s`。下面的 `α` 是经校准的质量增量暴露或控制坐标，选择发生在未来噪声实现之前。其可行集可以表达计算预算、非负资源与 idle；不要求花完全部预算。真实算力分配是否对质量呈线性，需要另外验证。

## 2. 条件高斯下的精确 CE 与凹优化

**条件。** 给定 `s`，`μ、Σ` 和风险厌恶 `η>0` 均固定，`Σ≽0`；噪声的条件 law
`ε∼N(0,Σ)` 不随 `α` 改变；终端质量增量为
\[
R_\alpha=\mu^\top\alpha+\alpha^\top\varepsilon-c(\alpha).
\]
成本 `c` 是确定性的凸函数，可行集 `A` 非空且凸。则
\[
J(\alpha)=-\eta^{-1}\log E e^{-\eta R_\alpha}
=\mu^\top\alpha-c(\alpha)-\frac\eta2\alpha^\top\Sigma\alpha. \tag{1}
\]

**证明。** 高斯矩母函数给出
`E exp(-η αᵀε)=exp(η² αᵀΣα/2)`，将确定性均值与成本提出指数后取对数即得 (1)。奇异 PSD 协方差也成立，不需要逆矩阵。

因此 `J` 在凸可行域上凹。若 `A` 紧且 `c` 连续，则存在全局最优；若 `c` 严格凸，或 `Σ` 在非零可行差向量上正定，则全局最优唯一。仅有 PSD 与凸性不保证无界可行域上的有限最大值；无界域需另有 coercivity 等存在条件。

当
\[
c(\alpha)=c_0+k^\top\alpha+\tfrac12\alpha^\top K\alpha,\qquad K\succeq0,
\]
令 `H=K+ηΣ`，便得到真实的凹二次规划
\[
\max_{\alpha\in A}\; (\mu-k)^\top\alpha-\tfrac12\alpha^\top H\alpha-c_0. \tag{2}
\]
这与最小化一个凸二次函数等价，属于精确目标。无约束且 `H≻0` 时，
`α*=H⁻¹(μ-k)`；一般凸约束下，若 c 在 α* 可微，则充要最优条件为
`μ-∇c(α*)-ηΣα* ∈ N_A(α*)`，其中
`N_A(a)={v: vᵀ(b-a)≤0, ∀b∈A}`。

这里是固定条件 law、固定风险厌恶和仿射终端增量的结论。若 `μ、Σ` 随动作变化、质量响应非线性、成本不凸或控制包含离散切换，(2) 的全局 QP 保证不能直接沿用。高斯增量通常无界，亦不能同时套用要求奖励处于固定有限区间的 CE 多项式误差界；截断或裁剪会改变目标。

## 3. 一般固定噪声仍可凹，但需要其 Laplace 变换

在相同仿射增量模型中，若成本二阶可微、对应指数矩及导数存在，定义
\[
\Lambda(u)=\log E e^{u^\top\varepsilon},\qquad
J(\alpha)=\mu^\top\alpha-c(\alpha)-\eta^{-1}\Lambda(-\eta\alpha).
\]
对倾斜分布 `dQ_α/dP ∝ exp(-η αᵀε)`，
\[
\nabla J=\mu-\nabla c+E_{Q_\alpha}\varepsilon,\qquad
\nabla^2J=-\nabla^2c-\eta\operatorname{Cov}_{Q_\alpha}(\varepsilon). \tag{3}
\]
因此固定非高斯 law 并不必然破坏凹性；一般情况下风险项由整个 log-Laplace 函数决定，不能仅由原分布的协方差确定。下例在一维严格凹问题中已经展示这个区别。

## 4. 预声明的同均值、同方差反例

固定 `μ=3/5、η=1、c=0、α∈[0,1]`。两种噪声为
\[
\varepsilon_A\in\{-1,+1\},\quad P=(1/2,1/2),
\]
\[
\varepsilon_B\in\{-\sqrt3,0,+\sqrt3\},\quad P=(1/6,2/3,1/6).
\]
两者均满足 `Eε=0、Var ε=1`，所以对每个动作，
`E R_α=.6α、Var R_α=α²` 都一致。高斯均值—方差模型给出
`J_G=.6α-α²/2`，建议 `α_G*=.6`。

真实目标的完整有限期望却分别是
\[
J_A(\alpha)=.6\alpha-\log\cosh\alpha,\qquad
J_B(\alpha)=.6\alpha-\log\frac{2+\cosh(\sqrt3\alpha)}3.
\]
倾斜分布在有限动作下始终给两个以上不同支持点正概率，故 (3) 的方差严格正；两目标在 `[0,1]` 上严格凹。两端导数一正一负，因此内部驻点就是唯一全局最优。

A 的导数为 `.6-tanh α`，故
\[
\alpha_A^*=\operatorname{atanh}(.6)=\log2,\qquad
J_A^*=.6\log2-\log(5/4).
\]
B 令 `x=√3α、k=.6/√3=√3/5、y=eˣ`。驻点条件
`sinh x=k(2+cosh x)` 化为
`(1-k)y²-4ky-(1+k)=0`，取正根得
\[
\alpha_B^*=\frac1{\sqrt3}\log
 \frac{2\sqrt3+\sqrt{34}}{5-\sqrt3}. \tag{4}
\]

实际高精度运行结果如下，损失定义为各自真实目标
`J(α*)-J(.6)`：

| 固定 law | 真实最优 α | 真实最优 CE | α=.6 的真实 CE | α=.6 的真实损失 |
| --- | ---: | ---: | ---: | ---: |
| A | 0.693147180559945 | 0.192744757021757 | 0.189864713221914 | 0.00288004379984331 |
| B | 0.603515637971129 | 0.180359207956079 | 0.180353197583839 | 0.00000601037224043388 |

在 `α=.6`，两者真实梯度分别约为 `0.062950433002` 与 `0.003419561487`，均未达到驻点。它们的唯一最优动作不同，所以仅使用相同均值和方差输入的选择器无法同时对两者最优。A 与 B 的四阶矩分别为 1 和 3，说明即便 B 的四阶矩也等于标准高斯，仍不构成完整高斯 law 的认证。

## 5. Merton 类比与 Hepta 实现边界

Merton 原问题对消费和资产组合进行连续时间随机控制，并通过预算动态和动态规划求解；其二次 Hamiltonian 与本补遗的均值/风险权衡有明确联系。经典文献的 CRRA/CARA、状态过程与边界条件必须与具体问题相符；这里证明的是独立声明的条件高斯终端 CE 特例。[1–3]

这个有限时域反例不否定扩散 HJB 的二阶生成元：满足相应条件的扩散极限由局部漂移和协方差决定，而有限终端分布、Hepta first-passage/reset、跳跃以及停止动作需要各自的算子和 law。一次终端 QP 也不自动解决完整 NDU 的多阶段 Bellman 问题。

可实现路径是：encoder 提供条件状态，联合生成器/critic 给出明确定义的质量增量 law；经验证满足本节高斯仿射条件时采用精确 QP。一般 law 可使用其 log-Laplace/倾斜矩或已有条件采样梯度接口求解，并对条件近似另行保留误差界。模型参数训练仍在外层改变 encoder、law 和质量评价；推理控制是在当前模型下选择动作。这些层次不能用一个固定 `Σ⁻¹μ` 公式全部替代。

## 6. 可复现验证与来源

运行 `python -B verify_merton_gaussian_ce.py --output verification.json`。
协议预先固定上述 2 个 law、5 个检查动作 `0,1/4,3/5,3/4,1`、各自闭式最优点、80 位 Decimal、256 次二分与 `1e-70` 容限。概率、均值和二阶矩用 Fraction 精确运算；有限支持上的 exp/log/sqrt 期望使用高精度 Decimal。全局最优性来自解析严格凹性，检查动作集合不充当全域证明。

JSON 的 `gaussian_profile.mean_exact/variance_exact` 描述噪声 ε 的均值与方差。

运行履历分为两次。首次 Python 3.12.16 使用旧命名源码 SHA `fa0ca3757ff96a00713654b32ea1025026c5152125a6ea472cb209ae26837d53`，实际 stdout 和已读摘要报告通过、约 0.208 秒；本交付只保留这份 observed summary，没有据此重建原完整 JSON。

主要完整证据来自后续一次明确授权的 ROG Python 3.14.4 标准库工程运行。函数和 JSON 字段已经改为 `moment_identity`；新源码 SHA 为 `ee703e07d8792181372444988d299e88ea441324898963929c11e3bf5e849312`，只改变这三处命名，不改变数学、检查动作、精度或二分次数。实际 oracle 用时 0.061670413 秒，整个 bounded runner 用时 0.116403639 秒；h 原任务终态 succeeded、exit 0、未超时、输出完整且持久化。

运行的 supervisor 请求上限为 10 秒、100% 单 CPU 配额和 256 MiB。runner 实测 CPU affinity 为单个 CPU，另显式设置 256 MiB 地址空间上限和 9 秒 CPU 时间上限，oracle 子进程 wall timeout 为 8 秒；子进程峰值 RSS 为 21,816 KiB。`engineering_run_receipt.json`、`runtime_status.json` 和原始 stdout 分别保留这些运行层证据。

完整 `verification.json` 为 12,682 字节，SHA `f61704afde36279b509eb9b0d58933a03ad7616322dab75e1435a02e39400a55`。该新版本两例全部通过；有限期望与双曲表达式最大差为 `1e-79`，闭式根与二分中点差均小于 `4e-78`。JSON 保留最终括区间、端点导数、所有检查值、真实损失与新源码 SHA，并已通过完整文件读取的 EOF/大小/哈希核验。

两次都没有随机采样、训练、GPU 计算或真实多模态质量验证；Decimal 数字也不是向外舍入的区间算术证明。

[1] Merton (1969), *Lifetime Portfolio Selection under Uncertainty: The Continuous-Time Case*, [原刊索引](https://www.jstor.org/stable/1926560), DOI [10.2307/1926560](https://doi.org/10.2307/1926560)。

[2] Merton (1971), *Optimum Consumption and Portfolio Rules in a Continuous-Time Model*, [出版方](https://www.sciencedirect.com/science/article/abs/pii/002205317190038X), DOI [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。[原论文 PDF 镜像](https://www.sfu.ca/~kkasa/Merton_71.pdf)。

[3] 同题 [MIT 作者工作论文存档](https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484) 的发行年份为 1970，须与 1971 正式出版版区分。本文 (1)–(4) 由上述明确模型直接推导，不声称发明一般 CE 或 Merton 理论。
