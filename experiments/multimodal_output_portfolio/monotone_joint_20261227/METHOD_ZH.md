# R4：完整训练指数矩的有界单调改进

本轮修复一个已经存在的优化缺口：R3 中按指数矩训练的 arm，在三个既有生成器 seed 中有两个的训练 root CE 低于按期望净效用训练的 arm。相同初始化、相同 Adam 预算和正确的目标梯度，并不保证有限步优化得到的指数矩更小。R4 因此保留两个已经封存的训练结果，以完整训练指数矩较小者为初值，再进行完整概率律梯度和完整训练集回溯接受。

这是一项新的原训练集诊断。它不改 R2/R3 权重，不修改已经冻结的 21 个新输入比较，不读取旧 validation/test 或新 MNIST，不产生新的泛化显著性声明。这里的模型仍是数字 token 与 8×8 图像的有限路径模型，不是自然文字、声音、图片、视频大模型已经完成的证据。该实现使用 NumPy F64 与普通反向自动微分，不是 HIA 后端训练或替代 BP。

## 1. 对象、输入与冻结边界

固定训练集合为原始 1,078 条输入，文件 SHA256 为 `912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5`。对三个 seed 1103、2207、3301，分别使用 R3 中 `joint_moment` 与 `joint_expected_net` 两个已封存权重，不访问评价数组。

R3 源码来自 commit `8a617596112898a23aaeba0fdc8ff7aa511c61d7`，已发布候选来自 commit `97a738a244b7ff727bf79206e6a5d74c324481b3`。`PROTOCOL.json` 固定五个 R3 源文件、六个初始权重文件和三个候选 seal 的 SHA256。运行前后均检查源、权重与原训练文件未改变；输入数组身份还必须与 R3 seal 一致。目标图像和标签只供离线训练/计分，前向生成图只接受受损输入。

每个输入有 320 个完整终端事件：STOP 10 个、T 100 个、TI 100 个、I 10 个、IT 100 个。模型沿用 14,180 个有效生成器参数与 4,040 个控制参数，共 18,220 个。控制温度固定为 0.05、margin 固定为 0.02；观察输入边界沿用 F32，后续数组计算沿用 R3 F64。这一约定既不等于原 F32 实现逐位相同，也不等于实际 HIA 数值 ABI。

## 2. 完整概率律与训练梯度

令固定数据为 \(x_i,y_i\)，\(N=1078\)，参数为 \(\theta\)，完整路径集合为 \(\Omega\)。路径概率 \(P_\theta(\omega\mid x_i)\) 包含初始 token、控制动作和可能的后续 token 概率。令离线质量为 \(Q_\theta(i,\omega)\)，路径的实际线性 MAC 数为 \(C(\omega)\)，单位成本 \(\lambda=5\times10^{-6}\)。定义

\[
R_\theta(i,\omega)=Q_\theta(i,\omega)-\lambda C(\omega),\qquad
\widehat M(\theta)=\frac1N\sum_{i=1}^N\sum_{\omega\in\Omega}
P_\theta(\omega\mid x_i)e^{-\eta R_\theta(i,\omega)},\quad \eta=2.
\]

训练 root CE 为 \(\widehat J(\theta)=-\log\widehat M(\theta)/\eta\)。最大化该 CE 等价于最小化完整路径指数矩；不是逐输入 conditional CE 的平均，也不是先对路径质量取均值再取指数。

对有限路径和光滑 soft 控制，实数公式的完整导数为

\[
\nabla\widehat M=\frac1N\sum_{i,\omega}e^{-\eta R_\theta}
\left(\nabla P_\theta-\eta P_\theta\nabla R_\theta\right).
\]

当 \(P_\theta>0\) 时也可写作倾斜分布

\[
\widetilde P_\theta(i,\omega)=
\frac{P_\theta(\omega\mid x_i)e^{-\eta R_\theta(i,\omega)}}{N\widehat M(\theta)},\qquad
\nabla\widehat J=
\mathbb E_{\widetilde P_\theta}\!\left[\nabla R_\theta-\eta^{-1}\nabla\log P_\theta\right].
\]

实现直接微分有限和，不需要计算 log-probability 后采样估计。因此离散概率律梯度和连续像素质量梯度都被保留，没有 detach 概率、critic 近似或 Monte Carlo 路径噪声。生成器权重还通过生成状态影响后续控制概率；这部分链式梯度同样保留。

每条路径的 \(C(\omega)\) 是常数，因此固定路径上 \(\nabla R_\theta=\nabla Q_\theta\)。这不意味着成本在训练中失去梯度：指数权重中的 \(-\lambda C(\omega)\) 会改变各路径的权重，且 \(\nabla P_\theta\) 改变各成本路径的使用率。五条 route 的计费沿用 STOP=5992、T=9292、TI=14220、I=11020、IT=14220，包含实际访问的 controller head；不是给所有可达头免费计费，也不是把离线枚举费用伪装成推理费用。

普通 reverse-mode 自动微分就是这一模型的 BP。有限枚举消除的是路径采样方差与 critic 误差，并没有消除反向传播或参数空间的非凸性。

## 3. 完整训练集梯度与内存分块

一次 value 或 gradient 调用必定按照原顺序遍历全部 1,078 行；每块 32 行，最后一块 22 行。块均值为 \(m_b\)、块梯度为 \(g_b\)、块行数为 \(n_b\)，合成为

\[
\widehat M=\frac1N\sum_b n_bm_b,\qquad
g=\sum_b\frac{n_b}{N}g_b.
\]

标量值使用 `math.fsum` 对加权块均值求和；数组梯度按固定块顺序累加。不能把 34 个块均值等权平均，因为最后 22 行会被错误加权。分块仅控制峰值内存；每次更新使用完整训练梯度，没有随机 mini-batch 更新或行重排。

完整训练经验目标仍然只覆盖这 1,078 个输入；路径没有采样误差不等于经验风险没有抽样误差。一般情况下 mini-batch 指数矩估计可以无偏，而取其对数不保持无偏；本轮没有用随机 mini-batch 的 log loss 替代完整 root moment。

## 4. 初始化与严格接受规则

首先用同一个完整训练 value 函数重新评价两个 R3 arm，选取较小指数矩者。精确相等时固定保留 `joint_moment`，不引入随机选择。两次初始评价、源/权重身份和所选初值都保存，两个旧权重不修改。

令当前记录值为 \(M_k\)，完整梯度调用返回 \(\bar M_k,g_k\)。二者差异若超过 \(10^{-12}\) 就失败并保存回执，不继续优化。搜索方向固定为 \(-g_k\)，初始步长 1，依次尝试

\[
\alpha_j=2^{-j},\qquad j=0,\ldots,20.
\]

每个 trial 都由同一当前参数计算 \(\theta_k-\alpha_jg_k\)，并重新遍历全部训练数据。只有有限、正的 trial moment 同时满足

\[
M_{\mathrm{trial}}\le \bar M_k-10^{-4}\alpha_j\|g_k\|_2^2,
\qquad
M_{\mathrm{trial}}<M_k-10^{-12}
\]

才被接受。第二个条件明确约束已记录的完整训练数值目标，不能以 gradient-pass value 的微小漂移代替实际下降。非有限 trial 保存原因后缩小步长；当前点错误、身份不一致或其他异常保留已有进度并使任务失败。

最多进行 16 次完整梯度调用，每次最多 21 个 trial。梯度范数不超过 \(10^{-10}\) 时停止；所有 trial 被拒绝时保留当前权重并返回 `no_acceptable_step`。每次完整梯度、每个 trial 的步长/值/接受状态和每个已接受 checkpoint 都保存。每个 trial 在构造参数或求值前先落盘 `trial_started`，即使发生未知异常，也保留 iteration、回溯指数与步长；未知异常仍使任务失败，不伪装成普通拒绝。任务最后再独立调用一次完整 value，要求结果不超过所选初值，且与记录的保留值之差不超过 \(10^{-12}\)。

## 5. 数学保证及其实际边界

**精确实数版本。** 假设 \(\widehat M\) 在当前参数可微，\(g_k\) 是其精确梯度，\(g_k\ne0\)。由可微性，

\[
\widehat M(\theta_k-\alpha g_k)
=\widehat M(\theta_k)-\alpha\|g_k\|^2+o(\alpha),
\]

所以对任意固定 \(c\in(0,1)\)，充分小的正步长满足 Armijo 不等式。这里的有限 21 个 trial 不保证一定包含这样的步长；额外 \(10^{-12}\) 严格下降阈值也会排除过小的改善。因此本轮不把“未找到可接受步”解释成局部最优。

每个接受步都使经验矩下降，并使经验 CE 上升：

\[
\widehat J_{k+1}-\widehat J_k
=\eta^{-1}\log\frac{\widehat M_k}{\widehat M_{k+1}}>0.
\]

由于初值取两个冻结 arm 的较小经验矩，保留初值或接受若干下降步，都会使最终经验矩不高于这两个候选的经验矩。理想精确 Armijo 条件还给出累计下降账：

\[
\sum_{k\in\mathrm{accepted}} c\alpha_k\|g_k\|^2
\le \widehat M_0-\widehat M_{\mathrm{final}}.
\]

**实际 F64 版本。** 自动微分计算光滑实数公式导数的浮点近似，不是浮点舍入映射的数学导数。运行记录能验证已计算完整训练矩的严格接受、重复评价一致性和最终非劣性；它不是区间算术或定向舍入的实数最优性证书。实际日志中的 Armijo 右端使用 \(\bar M_k\)，因此不能不加说明地把上一条精确累计不等式当作机器数精确恒等式；值一致性误差需要另计。

不承诺 16 步后收敛、不承诺全局参数最优、不承诺新输入 CE 上升、不承诺匹配 R3 总计算预算。这里闭合的是“有限步训练必须保留较好旧候选，并逐步验证完整训练目标非劣”的优化工程缺口。一般 NDU/HJB/BSDE、Merton 类多输出资源配置和全模态长序列的可扩展求解仍需单独研究。

## 6. 离线枚举与训练代价

下表只计算 dense linear MAC；不是总 FLOP，不把指数/激活/reduction、参数副本、序列化或运行时开销忽略后宣称速度优势。

| 完整路径图中的计算 | 每条输入 MAC |
|---|---:|
| 生成器：基础 5792，加 20 次文本细化×3200，加 10 次图像细化×4928 | 119072 |
| 控制器：10 个 root×200，100 个 after-T×100，10 个 after-I×100 | 13000 |
| 完整前向总计 | 132072 |
| 完整反向 dense 部分 | 260048 |
| 一次完整前向与反向 | 392120 |

反向通常每个可微线性层包含输入梯度与权重梯度两项 dense 乘积。第一 encoder 的观察输入不需要梯度，因此从两倍前向 MAC 中扣除第一输入梯度项 4096，得到 \(2\times132072-4096=260048\)。偏置/reduction 等仍不在 dense MAC 计数中。

1,078 行的一次完整 value 为 142,373,616 dense MAC，一次完整 value+gradient 为 422,705,360。协议上限为 16 次 full-gradient、336 次 trial value，加 2 次初值 value 和 1 次最终 value；总上限为每个 seed **55,027,941,584 dense MAC**。实际计数来自完成的分块行数，另报尝试次数、wall/CPU 时间和进程峰值 RSS；异常分块已消耗但未完成的工作单独标注为未计入完成量。不得以这个部分工作账代表全部计算成本。

每个 seed 使用独立、有界 CPU 任务，预期工作目录小于 1 GiB、产物小于 32 MiB。超时保留进度并记录失败，不能把超时 checkpoint 自动变成最终完成候选。该有限预算用于具体优化验证，不以运行时长代替研究进度。

## 7. 文件、核验与运行接口

`monotone_method.py` 实现完整训练 oracle 与 bounded Armijo；`train_monotone.py` 固定输入身份、选择初值、保存梯度/接受权重/逐 trial 进度、最终完整评价和失败回执；`PROTOCOL.json` 固定超参与来源。首次执行前由主审审阅这些源和本说明，再冻结 SHA。

`qualify_monotone.py` 使用独立解析正二次函数、错误梯度反例、非有限 trial、静止点、接受后注入异常、未知 trial 异常定位以及缺少输入的独立 driver 子进程检查行为。另用 35 行、32+3 分块的解析回归目标检查不等长尾块加权与全梯度，故意等权平均两个块作为能够区分的错误对照。资格脚本不读取原训练样本或任何评价数据；成功核验不等于真实 R4 训练已经完成。

主审批准后，先执行资格脚本，随后每个 seed 的真实接口为：

```bash
python3 qualify_monotone.py --output QUALIFICATION.json
python3 train_monotone.py --collections /path/to/collections --train /path/to/train.npz --seed 1103 --output /path/to/fresh_result
```

`collections/r3_seed1103/r3/` 必须含五个冻结 R3 源文件；`collections/r3_seed1103/result/` 必须含原候选 seal 和两个封存训练权重。另两个 seed 使用各自相同布局。输出目录必须不存在；已有结果不会被覆盖。完成结果包含 `INITIAL_COMPARISON.json`、`selected_initial.npz`、逐次梯度与接受权重、`progress.jsonl`、`TRIAL_HISTORY.json`、最终参数和逐输入完整-law 汇总、`CANDIDATE_SEAL.json` 与 `FILE_MANIFEST.json`。异常生成 `FAILED_RUN.json` 并保留已经落盘的结果。

数值结论以实际任务回收产物为准。本文件在执行前说明可证明范围、固定设计与核验方式，不预填“全部成功”或改善数值。
