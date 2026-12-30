# θ 记忆与 PFT 的直接编辑实验

**结论。** 对明确写出的三个连续时间判定规则，可以把规则直接变成权重，顺序分化出两个子角色，并证明在冻结的输入特征下另外两个角色的整段读出不变。本次另推得正谱低通对任意有界输入的统一误差界。六个刻意构造的边缘输入揭示了该界的用途。粗模型在六例上全部判错，按界拒答后用更细的记忆重放，六例均恢复。这里的信号和目标来自解析规格，没有真实终端动作、自由文本或真实用户偏好标签。

## 1. 读过哪些原始实现

| 来源 | 可用于干细胞的具体机制 | 不能据此主张的能力 |
| --- | --- | --- |
| [Hepta 的学习契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/learning/NDU_FBSDE_SPEC.md) 与 [R17 报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md) | 区分推理时钟与学习时钟。增益、风险、预算和终端目标须独立评估。 | 报告中 Pythia 读出达成 8/8 个目标，但 64 篇独立评估的平均 ΔNLL 为 +0.01101750、最差四分位 CVaR ΔNLL 为 +0.07173769，两项均未过线。本次未复跑该模型。 |
| [HIA 集成范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_theta_20261229/HIA_INTEGRATION_REQUIREMENTS.md)、[HeptaRuntime 标量执行约定](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/docs/HIA_SCALAR_CALL_EXECUTION_MCP.md)及[固定特征 QR 数值资格](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/qualification/ridge-qr-20261204/README.md) | 匹配明确的版本和数值配置，先验证标量决策和误差，再考虑整个状态更新。 | 已有的整数、GEMM 和 QR 局部资格，不能替代当前新算子的原生执行或真实 Cell 消费。 |

实际调用了 hepta-private-ci 的 [memory.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/theta_memory_20261229/memory.py)、[observable_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/parameter_field/observable_readout.py) 和 [mergeable_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/parameter_field/mergeable_readout.py)。逐个核对两次快照 b5b4cf1f 与 036e737c，这三个文件的 Git blob 一致，分别为 b65e4ad9、da657b41、7325f2fa。这里仅报告针对这些依赖的源码审阅和实验。

## 2. 对低通端口的全时间误差界

设神经时间增量 $\Delta\theta=v\Delta t$，本实验每段速度 $v>0$ 为已知值。输入 $s$ 在每段常值。保持和重放必须沿用相同时间单位。取常数 $\rho>0$，对 $\lambda_j=\rho^2 e^{2jh}$，写入

$$
q_j^+=e^{-\lambda_j\Delta\theta}q_j-
\operatorname{expm1}(-\lambda_j\Delta\theta)s,
\qquad m=\sum_j w_j q_j,\quad
w_j\propto \frac{h}{\pi\cosh(jh)}.
$$

每步为凸组合，所以 $s,q_j\in[0,1]$ 时状态留在区间内。使用的是单位直流增益的 lowpass_step 端口，冲激密度为 $-r'_\rho$。仓库另一个 step 端口的理想核是 $r_\rho$，其长期积分会增长，不能套用下列证明。

**推导。** 令 $p(x)=1/(\pi\cosh x)$、$\lambda(x)=\rho^2 e^{2x}$。理想低通的概率密度与对应生存函数为

$$
g(u)=\int_{\mathbb R}p(x)\lambda(x)e^{-u\lambda(x)}dx,
\qquad r_\rho(u)=e^{\rho^2u}\operatorname{erfc}(\rho\sqrt u),\qquad u>0.
$$

选 $0<a<\pi/4$。对每个 $u>0$，积分函数在 $|\operatorname{Im}x|\le a$ 解析，两端衰减。把梯形求和的每个非零傅里叶项向复平面衰减侧平移 $a$ 后，绝对值不超过该边积分乘 $e^{-2\pi |k|a/h}$。对两边求和后关于 $u$ 积分。由非负上界可交换积分次序，且

$$
\int_0^\infty |\lambda(x+ia)e^{-u\lambda(x+ia)}|du=\sec(2a),
\qquad \int_{\mathbb R}|p(x+ia)|dx\le\sec a.
$$

因此无限正梯形和近似 **密度的积分绝对误差** 至多 $T$。截断为 $|j|\le N$ 后每个指数密度的积分为一，缺失尾部质量至多 $D$，其中

$$
T=\frac{2\sec a\sec(2a)}{e^{2\pi a/h}-1},
\qquad D=\frac{4h}{\pi}\frac{e^{-(N+1)h}}{1-e^{-h}}.
$$

归一化前质量与一相差至多 $T+D$，归一化后 $\|g-g_N\|_1\le2(T+D)$。两个概率密度的差积分为零。因此对任意可测、取值在 $[0,1]$ 的共同输入历史，包括初值对应的共同过去，有

$$
\sup_{\theta} |m_N(\theta)-m(\theta)|\le T+D.
$$

仓库 from_tolerance 取 $a=\pi/6$，有 $T\le\epsilon/2$ 与 $D\le\epsilon/4$。这个推导直接控制冲激密度的积分误差，省去了对输入总变差的依赖。它不要求导数核在零点有界。采用不同预历史、不同观测时间、反馈改变了输入、量化或浮点误差时须另加相应误差项。

**必要状态的反例。** 零初态、单位输入、相同物理时长一，神经速度分别为 0.01 和 10。理想读出为 $1-r_1(v)$。同一基准角色分别给出暂缓与提议。丢弃该速度且只保留物理时长与输入的表示无法同时给出正确判决。使用 θ 时钟需要传递实际时长或速度。

## 3. 写入和顺序分化

父角色和两子角色的向量分别取 $(1,1,0),(1,0,1),(1,-1,-1)$。状态特征为 $h(r,m)=r\otimes(1,m)$。给定手写阈值 $l_r,u_r$，显式规则的三个分数为

$$
s_r(m)=4(l_r-m,0,m-u_r).
$$

三个输出只表示暂缓、复核、提议。对应阈值分别为 (0.30, 0.65)、(0.12, 0.44)、(0.58, 0.90)。父权重只写共享特征前两行，所有角色启动时使用第一对阈值。

令 $W$ 为 $6\times3$ 读出，$C=I-\mathbf1\mathbf1^T/3$。每次编辑时，$K$ 堆叠另外两角色在 $m=0,1$ 的四行，并取 $Q$ 为 $\ker K$ 的正交基。将目标角色在四个规范坐标 $m=0,0.25,0.75,1$ 的特征记为 $H$，所需分数为 $S$。取

$$
D=(S-HW)C,\qquad
\Delta W=Q(HQ)^\dagger D .
$$

用规范化 log-softmax 产生可观测读出接口要求的完整目标概率，其中心化对数恰为 $D$。另一路用两叶 QR 合并并保留正交残差。若 $D$ 不在 $HQ$ 的列空间，拒绝精确写入。该约束下最小 Frobenius 范数解由伪逆给出。这里 $K$ 的秩为 4，两次 $HQ$ 的秩均为 2。对任意受保护角色 $r$ 有

$$
h(r,m)=(1-m)h(r,0)+m h(r,1).
$$

所以 $K\Delta W=0$ 保持该角色**整个连续区间**的分数。保护结论依赖于固定角色向量、时钟、表征和仿射读出。该构造无法自动获得新的语义目标，增加线性无关角色时也要重查可用维数。

决策依赖分数差。最大两两斜率差为 8，令 $B=T+D$。若有限低通输出的首、次分数差严格大于 $8B$，其赢家与理想时钟下的精确规则相同。实验另加 $10^{-11}$ 浮点裕量，仅作本次数值控制，没有宣称严格包围所有机器误差。低间隔时拒绝输出，保留可授权重放的历史时可用更细的模式重算，否则须维持拒答。

## 4. 实测与反例

代码见同目录 [theta_edit.py](theta_edit.py)，数值、最终 18 个读出权重及反例见 [theta_edit_results.json](theta_edit_results.json)。从仓库根目录把 PYTHONPATH 设为当前目录，OPENBLAS_NUM_THREADS 设为 1，运行该脚本。依赖 NumPy 和 SciPy。全程 CPU F64，无梯度、预训练参数或 GPU。阈值与分数由设计者直接给定，生成的历史从未用于设定它们。

2,048 条共享历史，每条有 3 至 31 段，含二值和连续输入、不同持续时间和速度。参考值直接用 erfcx 的连续阶跃响应差求和。角色共享相同历史，不能把三个结果当成相互独立的三批样本。

| 角色 | 初始错误 | 写入弱信号角色后 | 再写入强信号角色后 | 同一终版读出配单指数 | 同一终版读出只看最近值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 基准 | 0 | 0 | 0 | 550 | 1,112 |
| 弱信号敏感 | 991 | 0 | 0 | 469 | 1,011 |
| 强信号要求 | 1,090 | 1,090 | 0 | 546 | 935 |

111 模式的实数界为 $7.1431\times10^{-6}$，实测最大误差 $1.9102\times10^{-6}$。两次编辑的最大保留漂移 $4.45\times10^{-16}$ 以下，QR 与独立 SVD 的最大差低于 $6.53\times10^{-16}$。两次添加相同特征与矛盾目标时，严格求解均拒绝，合并目标保留约 1.2121 的非零平方残差。

**破坏性对照。** 对六个阈值各求一次理想与粗近似阶跃响应的穿越时间，在两穿越时间的中点测试。六例粗判全部错误，六例均被间隔条件挡住。用 313 模式从相同零初值重放，六例均正确并通过更严格的间隔判据。它们是根据模型构造的压力例，不能估计真实边界错误率。

本实验的目标本身使用 θ 核，单指数只匹配半衰期，参数和状态数也不相等。该对照只能说明对这条已声明规则的实现精度。要证明任务优势，仍需冻结外部标签、同预算候选、跨任务迁移、长期反馈及未参与选型的留出集。自编辑模块也必须在外部固定目标下判断新旧版本，避免以自身修改过的标签作为进步证据。

## 5. 对误差界的独立数值核查

在固定年龄分箱上，设差向量为两端生存函数差分得到的精确与离散箱质量之差。其分量和为零，故对每个箱任选 $[0,1]$ 输入时，可达到的最大绝对误差等于差向量绝对值和的一半。取正差箱为一、其余为零即可达到。这是给定分箱的最坏输入，给连续历史最坏值提供下界。它不能替代第 2 节的连续上界证明。

用 $\rho=0.03,1,100$ 和五个容差交叉验证，15 组均低于解析上界。缩放时间后同容差的三组结果一致到下表所列精度。下列计算用 F64，从年龄零至正无穷共 8,192 个区间。

| 容差 | 维数 | 第 2 节上界 | 分箱可达到误差 |
| --- | ---: | ---: | ---: |
| 1e-1 | 11 | 0.0730813 | 0.0219495 |
| 1e-3 | 49 | 6.85777e-4 | 1.85371e-4 |
| 1e-5 | 111 | 7.14309e-6 | 2.14287e-6 |
| 1e-7 | 199 | 7.25630e-8 | 2.25629e-8 |
| 1e-9 | 313 | 7.29104e-10 | 2.29389e-10 |

复核时在同目录导入 theta_edit，并使仓库根目录也可被 Python 导入。

```python
import numpy as np
from scipy.special import erfcx
from theta_edit import bounded_input_error, from_tolerance

for eps in (1e-1, 1e-3, 1e-5, 1e-7, 1e-9):
    for rho in (0.03, 1., 100.):
        mem = from_tolerance(eps, rho=rho)
        bound = bounded_input_error(eps, mem.size)
        edges = np.r_[0., np.logspace(-32, 32, 8191)] / rho**2
        ideal = -np.diff(np.r_[erfcx(rho * np.sqrt(edges)), 0.])
        discrete = -np.diff(np.r_[mem.kernel(edges), 0.])
        attained = np.abs(ideal - discrete).sum() / 2
        print(eps, rho, mem.size, bound, attained)
        assert attained <= bound
```
