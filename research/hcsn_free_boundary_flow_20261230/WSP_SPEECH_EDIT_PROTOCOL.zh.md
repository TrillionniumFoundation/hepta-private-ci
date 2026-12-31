# WSP speech 固定特征末层编辑协议 v1

日期：2026-12-30。状态：**ROOT_APPROVED_PROTOCOL_ONLY**。本文件冻结执行规则；写入时尚未拟合或编辑 checkpoint。它规定真实的数据拟合／训练实验，不沿用此前只读诊断的 training_calls=0。任何预算或超参数修改都形成另一个协议，不在看到结果后悄然更改 v1。

## 1. 唯一父模型与固定数据

唯一主分支为 CURRENT.original_ndu.pt。固定所有上游参数、状态、第一 decoder 层及图像模型，只动 speech 两个最终仿射参数：models.speech.model.decoder.2.weight [4096,64] 与 decoder.2.bias [4096]。原 decoder 为 Linear(128,64) → tanh → Linear(64,4096) → tanh。H 必须是最终 Linear 的 64 维输入，不是上游 128 维 latent。

固定训练语音是原四个 64 行块各前 16 行，共 64 行；H 为 [64,64]，targets/Z 为 [64,4096]，Z 为最后 tanh 前的预激活。保持原 atom IDs、lengths、mask 及 8×8 batch_offsets。mask_ij=1[j<length_i]；目标保留原 s16le→float32/32768→float64 数值，padding 不参与拟合或 MSE。

producer 已提供缓存，执行器须重新核验字节身份：

| 工件 | 固定身份 |
|---|---|
| 缓存公开别名 | NDU_SPEECH_CACHE_V1（操作员另行绑定执行环境路径） |
| cache.npz SHA-256 | 107cdf99d7271091256b23d65f25c85cd44422311078da270e82d5f079552a5c |
| manifest.json SHA-256 | 9b986220869f21e3cbdda99636c55c928f42d582808f363cda7a1883c6c3b9da |
| 原源 commit | 82655405824dbd8bd56d55fd86ae0d11ae35d849 |

manifest 中的完整父 checkpoint、参数与来源摘要也必须一致，不能仅以文件名代替身份。producer 回执报告 validation/test 输出重放最大差 0、三 split speech MSE 重放差 0；训练 Z 范围约 [-0.08277403163747206,0.09483002401529587]。这些是现有缓存回执，不是本协议新增运行。

原同一 generation 的 64 个训练 image MSE/continuation 固定复用，不删掉 image 原子。原 validation/test 已暴露；不得参与方向构造、lambda、alpha、步数或方法选择。两条拟合臂全部冻结后才评价，其结果仅作 development evidence。

## 2. 原 MSE 与原 128 原子 NDU

令 q 为原目标、m_i=length_i>0，保留

\[
\ell_i=\frac1{m_i}\sum_{j<m_i}(\tanh z_{ij}-q_{ij})^2,\qquad
Y_i^{speech}=-1/4-\ell_i/2.
\]

另 64 个固定 image 原子为 $Y_i^{image}=-1/4-MSE_i$。全体 128 个原子各概率 1/128。固定 delta=1、rho=.02、lambda_NDU=.005、beta=.1、bound=4、rate_bound=.02；实际 rate=0、logits 全零。没有新增温度、tail 修正、标签平滑或真实目标裁剪。

\[
\mu=\sum p_iY_i,\quad v=\sum p_i(Y_i-\mu)^2,\quad
F=\mu-.1(\sqrt{1+v}-1),\quad
1.02U+.005\log\cosh U=F.
\]

F 是原 NDU 的严格单调等价评分。试探使用冻结 training_law.moments 的 rhs，不另写 F/h 求值器；父点、选中结果及无状态基线使用冻结 training_implicit_ndu.ndu_backup 复核 U。其原 80 次二分、[-4,0] 根区间及残差门保持不变。记录 F 调用与 implicit root 调用，不能把二者混成一个数，也不能把残差诊断当作严格舍入证书。

producer 报告父训练 F=-0.2845433806996506、U=-0.27915266410169925；这些用于复现核对，不是拟合后的成绩。

## 3. 已批准的固定数值设定

| 项目 | v1 |
|---|---|
| ridge 参数 | 唯一 lambda_R=2^-10；无 lambda 网格 |
| proxy target 截断 | eps_proxy=2^-15；只用于 atanh 方向构造 |
| bias 正则 | 与 weight 相同 |
| 实数 tanh 凸域 | b=(log 2)/2 |
| 内缩训练 slab | b_safe=b−2^-20 |
| 方向数值零门 | max 有效 logit 方向≤2^-40，停止该方法，不归一放大 |
| 统一方向尺度 | max_train_valid_abs(XD)=1 |
| ray 上限 | alpha_max=min(1,0.99×slab_radius) |
| 函数值网格 | alpha_max×({0,1/16,...,1}∪{2^-5,...,2^-12})，最多 25 点 |
| 训练接受裕量 | Delta F≥8e-12；独立于数学证明记录 |
| GD 上限 | 8 次梯度、每次最多 25 个 trial 点；无原 6 档 Armijo |
| 比较与并列 | 保留零步；同分选最小 alpha，优先零步 |

数值零门是计算停止规则，不是证明真实梯度为零或达到最优。父点若不在 b_safe 内，两个编辑臂共同停止，保留父模型；不得投影父点、扩大 slab 或把该情况当成功拟合。

## 4. 唯一 ridge 方向：真实拟合，但不是原目标闭式解

令 $X=[H,\mathbf1]$ 为 64×65 矩阵，$\Theta_0=[W_0,b_0]$ 为 4096×65。proxy 构造使用这些缓存数值转 float64 后的 $z_0=X\Theta_0^\top$，同时保存它与原 hook Z 的数值差。对有效点定义

\[
c_{ij}=\frac{mask_{ij}}{64m_i},\quad
t_{ij}=\operatorname{atanh}(\operatorname{clip}(q_{ij},-1+2^{-15},1-2^{-15})),
\quad r_{ij}=t_{ij}-(z_0)_{ij}.
\]

只求一次固定参数的 parent-centered ridge：

\[
\min_D\ \frac12\sum_{i,j}c_{ij}(x_i^\top d_j-r_{ij})^2
+\frac{\lambda_R}{2\cdot4096}\|D\|_F^2,\qquad \lambda_R=2^{-10}.
\]

权重和 bias 一并正则。每列等价解

\[
d_j=\left(X^\top C_jX+2^{-22}I_{65}\right)^{-1}X^\top C_jr_j.
\]

实际用 weighted-design SVD 解，不显式形成逆矩阵；同一 valid mask/权重的输出可以复用分解，逐项记录分解与求解费用。无任何有效训练观测的输出列设 $d_j=0$。不改 lambda，不借 development 结果挑方向。SVD 的全部 target 访问、计算、分解和求解属于真实训练／数据拟合。

这个 proxy 对 atanh 后的目标做最小二乘，**不是原 tanh MSE 或原 NDU 的闭式最优解**。归一化、有限 ray 搜索和最终原目标重评都是方法的一部分。

## 5. 两臂共用的方向归一化、可行区间和搜索

对当前参数 $\Theta$ 与一条原始方向 D，计算有效坐标上的 $d_z=XD^\top$ 和 $r=\max_{mask=1}|d_z|$。任一输入或方向非有限即停止该方法。若 $r\le2^{-40}$，记 NUMERICALLY_ZERO_DIRECTION，保留当前参数；不得用极小分母继续放大。否则用 $D/r$，使有效 logit 方向最大绝对值为一。记录归一前后参数范数、r 和实际参数改变量。

以实数仿射预激活 $z_{ij}+\alpha d_{z,ij}$ 计算正向 slab 半径

\[
a_{\rm slab}=
\min_{\substack{mask_{ij}=1\\d_{z,ij}\ne0}}
\frac{b_{\rm safe}-\operatorname{sgn}(d_{z,ij})z_{ij}}{|d_{z,ij}|}.
\]

父点可行时各项非负。使用 $\alpha_{\max}=\min(1,.99a_{\rm slab})$；若半径非正，仅保留零步。所有训练有效坐标都参与，不能只检查抽样点或只看最终 tanh 输出范围。

枚举固定 25 点网格，候选必须从同一当前参数构造，不累积被拒绝步。alpha=0 使用当前参数原字节。每个非零候选转换回原 checkpoint dtype 后，按原 8×8 layout 运行缓存 H 对应的最终 Linear+tanh；再检查实际预激活位于 b_safe。未通过 post-cast slab 的点直接拒绝，不追加缩步。以原目标、原 mask 和全部 128 原子计算 F。

所有可行点包括零步一起排序，同分优先最小 alpha。只有最佳点相对当前点的观察 Delta F≥8e-12 才接受；否则保留零步并停止该臂。网格中的重复浮点 alpha 去重，日志保留原因和实际调用次数。该有限网格不保证连续 ray 的全局最优。

## 6. 同特征、同支持的 GD 对照

GD 也从同一父参数开始，只求原 $F(Y(\Theta))$ 对两个 speech 末层张量的梯度，等价于对 -F 做梯度下降。固定 H、mask、目标、image 原子、profile、dtype、batch layout 和域约束与 ridge 臂完全相同；不加 weight decay、momentum、额外正则或 proxy 目标。

八个 speech batch 的终端量先与固定 image 项合成完整 128 原子 F，再求一次梯度；不能每 batch 另算 NDU 或在 batch 之间更新。因 $\nabla U=\nabla F/h'(U)$ 且 $h'(U)>0$，理想实数中两者经过本协议的方向归一后相同。

最多 8 次梯度计算。每次以原 F 的梯度为 D，再执行第 5 节完全相同的有效 logit 归一化、alpha_max、25 点函数值搜索及接受规则。任一步零方向、无非零可行步或未达训练裕量，就保留当前点并停止。最多考虑 200 个 trial 点；零步分数缓存命中与真正重新求值分别记录。8 步上限不等于与单次 ridge 等算力。

不得用未规范化的 2^-6...2^-11 固定学习率替代本条。不得根据 ridge 的成绩重新调 GD 步数、归一方式或网格。两臂各保存自己的零步和最佳训练候选，不根据 development 排名选择一个写回父 checkpoint。

## 7. 两个预声明无状态基线

1. 全零 speech：所有输出为 0，无数据拟合。
2. 训练 masked coordinate mean：$\bar q_j=\sum_i mask_{ij}q_{ij}/\sum_i mask_{ij}$，使用普通有效样本计数均值，无 length 权重；无有效训练点的坐标为 0。将均值投到闭区间 [-1/3,1/3] 后，对所有 utterance 使用同一个 4096 维输出。

mean 是外部无状态预测基线，不是可采用的 head 候选；允许等于 ±1/3，不受 b_safe 内缩约束，也不写入 checkpoint。其均值估计属于有监督数据拟合，须记录一次 fit 及真实成本。两个基线都按原有效长度 MSE、固定 64 image 原子和完整 128 原子 NDU 评分，用于检查改进是否主要来自近静音或坐标均值。不得因某基线较强而事后删除。

## 8. 可以证明什么

对 $q\in[-1,1]$，原逐点 MSE 满足

\[
\frac{d^2}{dz^2}(\tanh z-q)^2
=2(1-\tanh^2z)(1-3\tanh^2z+2q\tanh z)\ge0
\]

当 $|z|\le(\log2)/2$。固定 H 的有效点 slab 是凸约束，各 speech 终端量 Y_i 因而凹，image 终端量是常数。固定概率下，$\sqrt{1+Var(Y)}$ 是仿射向量的欧氏范数，故 F 对 Y 凹；其导数

\[
\partial_{Y_i}F=p_i\left(1-\frac{\beta(Y_i-\mu)}{\sqrt{1+v}}\right)
\]

在原支持与 beta×bound≤1 条件下非负。所以 F(Y(Theta)) 在该 slab 域内凹。又因 $h'>0,h''=.005\operatorname{sech}^2U\ge0$，$h^{-1}$ 递增且凹，原 U 也凹。图像参数方向的负曲率不进入本实验，因为图像端不随可调参数变化。

归一化只乘正标量，保持同一 ray；第 5 节半径保证实数线段可行。在精确算术中，从含零步的有限可行集合按原 F 选最大值，必有 $F_{\rm selected}\ge F_{\rm parent}$，且 $U_{\rm selected}\ge U_{\rm parent}$。GD 每步保留当前点可归纳得到相对最初父点的不劣。

零步保留与原目标选取才是不劣结论的直接来源，甚至不需要凹性；凹性说明这里确实是受限凸问题的可行线段。它不把 atanh ridge 变成原目标闭式解，不证明有限网格达到连续 ray 最优、全部末层最优或全模型最优，也不推出无监督学习或泛化。

## 9. 浮点、最终确认与 development

原 dtype 的量化使实际 alpha→参数映射不再是精确实数线段，不能声称浮点曲线严格凹。网格搜索不依赖此假设：每个实测候选单独验证 post-cast slab 和原 F，保留父点。数学不劣与实际浮点接受分栏报告。

8e-12 是预声明数值接受裕量，不是向外舍入证明或显著性水平。只有在独立严格误差界下，候选的目标下界高于父点上界，才可升级为严格数值不劣；此轮不假装已有这种误差界。

缓存头部重建须复现 producer 保存的父 Z/prediction，绝对差≤1e-12；父 F/U 重算差≤2e-12，否则停止，不调大门槛。最终两臂分别重算原训练 F、U 和逐例 MSE。非零编辑必须仍满足 Delta F≥8e-12，且观察到的 U 不低于最初父点；序列化或复算破坏条件时，保留父参数并记 RECHECK_FAILED。

两臂及两个无状态基线的训练结果冻结后，再评价既有 validation/test；不得因 development 退步重选 alpha、lambda、GD 迭代点或父分支。报告每模态均值、p50/p90/p95/最大 MSE、完整逐例 MSE、F/U 和有效域余量。已有数据只构成 development evidence，无新确认集或全模态优势声明。

原 CURRENT 不覆写。通过的实验候选另存，绑定两个可变键、完整父身份、变化元素数、训练接受证据及 development 结果。训练接受不自动意味着进入生产部署。

## 10. 费用与停止规则

每臂记录实际 training/data-fit 运行、target 访问、closed_form_fit_calls、SVD/linear_solve 次数、方向归一、函数值评价及 cache hits、implicit root 调用和迭代、gradient evaluations、backward calls、接受更新数、候选参数集合构造数、序列化候选数和变化参数元素数。backward calls 包含 autograd.grad 等实际反向执行。ridge 的 backward/GD 次数可为 0，但其数据拟合与训练不能记为 0；最终选零步也不能抹去已发生的拟合成本。

同时记录缓存构造／重放、加载与传输、fit/search、原 NDU 复核及 development 的 wall/CPU 时间、可获得的设备时间和峰值内存。共享缓存费用单列，并提供含共同准备成本的总费用；只比较编辑阶段时明确标注。不同调用预算不等于等算力或训练优势。

以下状态按指定粒度停止或拒绝，保存负结果，不自动调参重试：

- 缓存、来源、父参数、mask/length、atom 顺序或完整 128 原子不符；有效目标超出 [-1,1]；父重放未过门。
- 父点出 b_safe、缺少有效训练样本、非有限数据／方向、非正可行半径或数值零方向。
- ridge/SVD 失败或返回非有限值；不得扩大 lambda、改 rank cutoff 或用 development 选择替代解。
- post-cast slab 失败只拒绝该点，继续剩余的预声明网格，不新增缩步或试探。NDU 支持／根残差门失败或预算耗尽则停止该方法。
- 固定网格无足够训练改进：记 NO_TRAIN_IMPROVEMENT，保留零步，作为真实实验结果。
- 最终原目标重算或参数身份确认失败：不采用候选，不覆盖父工件。

输出必须包含协议与源码身份、cache manifest、每个 trial 的 alpha/状态/F/拒绝原因、全部梯度／拟合／费用计数、最终参数摘要、原目标指标及失败日志。本协议没有声明实验已经执行成功。

## 11. 固定来源

原模型与真实目标的来源绑定见 [BASE_DELTA_REVIEW.zh.md](BASE_DELTA_REVIEW.zh.md)。本次另直接读取 commit 82655405824dbd8bd56d55fd86ae0d11ae35d849 中冻结副本的 training_law.py、training_implicit_ndu.py、training_cotangents.py 及 METHOD_AND_PROOFS_V1_ZH.md。

SOURCE_FREEZE 中的 SHA-256：

- training_law.py：ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f。
- training_implicit_ndu.py：b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f。
- training_cotangents.py：5b34805ecb0f59b5dff313c3ac183d7a8d51b65c53b425848ad47bef8f18b205。

[固定来源清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/metadata/SOURCE_FREEZE.json)；[原方法与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/METHOD_AND_PROOFS_V1_ZH.md)。
