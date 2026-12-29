# 独立后续阶段：输入初态在 HCSN 内保留多久

本页是训练前的理论与配置提案。它不改变已冻结的自然文本六文件，不把尚未执行的后续实验记为完成。当前参考实现的原始身份见 `PRE_RUN_PROTOCOL.md`；以下结论直接针对该实现的单 block、固定未来驱动条件。

## 1. 一个能直接证明的保留界

每个通道在一个 token 内使用常量 `hit=h∈[0,1]`、`λ=0.5+h`、`r=0.75` 和持续时间 `d∈[d_min,d_max]`。两个不同初态在相同后续驱动下的差分满足

\[
\frac{d}{d\tau}\begin{bmatrix}\delta b\\\delta a\end{bmatrix}
=\begin{bmatrix}-r&r h/4\\0&-\lambda\end{bmatrix}
\begin{bmatrix}\delta b\\\delta a\end{bmatrix}.
\]

这正对应源码 `db=exp(-r d)`、`da=exp(-λ d)` 与正的耦合系数 `g`。当 `λ≠r` 时，

\[
\delta a(d)=e^{-\lambda d}\delta a(0),\qquad
\delta b(d)=e^{-r d}\delta b(0)+\frac{r h}{4}
\frac{e^{-r d}-e^{-\lambda d}}{\lambda-r}\delta a(0).
\]

在 `λ=r` 处取连续极限，交叉项为 `(r h/4)d exp(-r d)`。源码在 `|gap|≥1e-4` 用稳定 `expm1` 比值，在 `|gap|<1e-4` 用三阶近似；后者不等于精确积分，见文末实现分支说明。

矩阵的无穷范数对数范数为

\[
\mu_\infty(A)=\max\{-0.75+0.1875h,\,-0.5-h\}\le-0.5.
\]

允许不同 token 的 h、d 改变，只要两个比较轨迹共享同一外生驱动，就有

\[
\|\delta s_n\|_\infty\le
\exp\!\left(-\frac12\sum_{k=1}^n d_k\right)
\|\delta s_0\|_\infty
\le e^{-n d_{\min}/2}\|\delta s_0\|_\infty.
\]

默认 `d_min=0.05` 时，这个单 block 的最慢统一上界在 128、256、1024 token 分别为约 `0.0408`、`0.00166`、`7.62e-12`。这是上界，不是预测实测保留率。如果 time preactivation 恰为零，则 `d=0.525`；对应更强的同驱动界是 `exp(-0.2625 n)`。随机 time 权重下各 token 不必恰好采用此持续时间，不能把零 preactivation 示例当作实际初始化测量。

## 2. 结论的边界

这不是整个堆叠语言模型的全局收缩证明。第一层的未来 token 相同会给出相同驱动；更高层的驱动还依赖下层隐藏状态，两个不同初态的下层输出会改变其上层驱动。必须显式计入跨层 Jacobian 和残差传播，不能把单层指数界直接乘成全网结论。

自由采样时，两个初态也可能生成不同的未来 token；上述同驱动假设不再成立。生成文本自身可以反馈上下文信息，局部 state 衰减不等于自由输出分布立即遗忘语义。另一方面，仅验证 prefix 对短 suffix 的非零梯度，也不能说明模型保留了数百 token 的条件信息。

对用户提出的 encoder→生成初态架构，实际需要同时测量：初态是否由输入影响、这种影响能否到达输出、在目标推理长度上是否仍保留有效任务信息。有限维 state 的存在不能证明它是任意自然输入的充分统计量。

## 3. 预先声明的第二阶段比较

第一阶段只按真实运行耗时确定后续计算预算，不按测试结果选择配置。若执行第二阶段，仍使用固定原文版本、原整章 split、相同训练窗口流和相同验证 checkpoint 规则。比较三种 HCSN 初始化：

| Arm | 时间范围 | time 投影初始化 | 目的 |
|---|---|---|---|
| default | `[0.05,1]` | 原始随机权重与偏置 | 冻结实现对照 |
| range_only | `[0.0001,1]` | 与 default 相同随机权重与偏置 | 单独检查允许更长时间尺度 |
| duration_spectrum | `[0.0001,1]` | time weight=0，按预定谱设置 bias | 单独检查可到达的长记忆初始状态 |

对每层每个通道 j，预先设边界 e-folding horizon `H_j` 为 4..256 token 的对数均匀网格，令 `d_j=1/(0.75 H_j)`，再令

\[
\mathrm{time\_bias}_j=\operatorname{logit}
\frac{d_j-d_{\min}}{d_{\max}-d_{\min}}.
\]

此范围的 `d_j` 约为 `0.3333..0.005208`，严格位于声明范围内。每层同一网格按固定通道偏移循环移动，不使用标签或留出数据设参数。time weight 初始为零但继续可训练；其他权重和所有训练超参数沿用同种子对照。`H_j` 是对 boundary homogeneous 因子的初始化定义；ready 的 λ 依赖输入，不能把 H_j 叫全模型固定记忆长度。

初始长时间尺度会减小部分初态更新与梯度，可能影响优化速度、局部预测和风险训练。更长记忆本身不是性能提升证据。参数数保持一致，但 kernel 时间、有效上下文和数值误差必须实测。

## 4. 独立测量与停止条件

训练质量仍报告自然留出字节 NLL、bigram/GRU 对照、实际时长和所有不利结果。额外在预先固定的训练章 probe 上，对 lag=0、16、32、64、128、256 比较相同 future-byte 驱动的两种 prefix；记录实际初态差、logit 差、suffix loss 对 prefix embedding/初态的梯度范数。所有 lag 共同报告，不挑选最有利窗口。

保留检查、梯度检查和自然语义质量是不同证据。配置若降低 NLL 却未保留指定 prefix 信息，或增加保留却恶化 NLL，两者都需要保留。该阶段也不把 minibatch entropic teacher-forced loss 当作无偏全局 NDU root 梯度。

变更 `d_min` 或初始化后必须创建独立 checkpoint 配置身份，并使独立 reload 推理/图检查使用同一配置；不能仅加载新权重却继续使用旧默认 `d_min=0.05`。该条件是运行门槛，不能用旧六文件的默认推理参数掩盖差异。

## 5. 实际小 gap 分支与舍入

令 `x=(λ-r)d`。真实 blend 为 `∫_0^1 exp(-xu) du`，源码近似为 `P_3(x)=1-x/2+x²/6-x³/24`。实数 Taylor 余项非负，且不超过 `exp(|x|)|x|^4/120`；所以 `0≤g_approx≤g_exact`。实际近似不严格保持连续流半群，但 `db+g_approx≤db+g_exact`，前面的 row-sum 收缩界仍成立。

ready 系数不变；由于 `rb=(1-db)steady-g eq` 且 `eq∈[0,1]`，减小 g 会提高 `b=a=0` 角点的输出下界，并降低 `b=a=1` 角点的输出上界，所以 `[0,1]` 不变性也保留。这是实数算术中实际三阶分支的结论。

F64/F32 的 exp、乘加和消减仍有舍入，须独立测量 row-sum、状态角点与组合偏差。有限网格资格不是对所有浮点输入的形式化证明；不能把理论实数界直接写成已验证的 bitwise 保证。
