# 从训练 gap 到预测与量化稳定性

小训练 gap 能限制同一凸 surrogate 下的参数误差；它本身不保证生成字节相同。还需要输入特征范数、实际运算误差，以及每一个离散决策距边界的余量。本节使用现有固定特征读出和 writer 的常数，不讨论可训练 encoder 或全模型全局最优。

## 1. 强凸性给出的常数

设

\[
F(W)=H(W)+\lambda\sum_b\|W_b\|_F^2/s_b,
\qquad \|W\|_s^2=\sum_b\|W_b\|_F^2/s_b,
\]

其中 H 是凸的原二次损失 `logmeanexp(sum/8+max/2)` 风险，λ>0、s_b>0，偏置也受同一 ridge 正则。F 对此加权范数是 **2λ 强凸**，不是 λ 强凸；当前正则没有额外的 1/2。
若 W* 是同一数学目标的唯一 minimizer，D 是真正可行对偶点的有效下界，且真 gap `F(Ŵ)−D≤δ`，则

\[
\lambda\|\widehat W-W^*\|_s^2
\le F(\widehat W)-F(W^*)\le\delta.
\]

对固定输入特征 x，固定 input skip 在差值中消去。每块预测误差满足

\[
\|x^\top(\widehat W_b-W_b^*)\|_\infty
\le\|x\|_2\sqrt{s_b\delta/\lambda},\qquad
\sum_b\frac{\|x^\top(\widehat W_b-W_b^*)\|_2^2}{s_b}
\le\|x\|_2^2\delta/\lambda.
\]

两个近似解的 gap 分别为 δ₁、δ₂ 时，三角不等式给出块间预测差界

\[
\varepsilon_b(x)=\|x\|_2\sqrt{s_b/\lambda}
                  (\sqrt{\delta_1}+\sqrt{\delta_2}).
\]

不能直接把单个模型到 W* 的界当成两个模型之间的界。必须使用实际 x 范数；训练集上的平均标准化不自动限制新输入范数。若两次特征或 input skip 不同，还须加入 `‖x₁−x₂‖₂‖W₂,b‖F`、skip 差等项；若训练特征改变了目标本身，则不能先假定共享 W*。

现有 solver 的浮点 gap 是数值诊断。要将上式变成严格数值界，必须另外验证对偶可行性、F 的上界、D 的下界（含内层求解残差修正）和实际运算误差。把负浮点 gap 截为 0、达到某个容差、或跨 NumPy 版本重跑得到接近数值，都不能替代这些条件。

## 2. 文本：margin、UTF-8 状态和 EOS

以下 ε 指两个**实际供 decoder 使用的 logits**之差的无穷范数上界。除了上一节的参数项，还须包含矩阵运算、residual 加法、float64→float32 等误差。
设参考运行在位置 j 的允许集合为 A_j，选择 token t_j，margin 为

\[
m_j=z_{j,t_j}-\max_{k\in A_j\setminus\{t_j\}}z_{j,k}.
\]

若 `m_j>2ε_j`，则扰动后任意竞争 token 仍严格低于 t_j，因为其分数差至多缩小 2ε_j。等号不足：当前最小 token ID 的 tie 规则可以改变赢家。

UTF-8 的 A_j 依赖之前的 prefix，因此必须逐位置归纳：从相同初始状态开始，已经选择相同 prefix 才得到相同 A_j；在该集合上检查 margin，才能证明下一 token 相同。条件需覆盖实际访问的全部 byte 位置与选择 EOS 的位置。第 63 位若由相同有效状态强制为 EOS，则 A_j 是单点，无需分数 margin。由此才推出相同终止长度与文字字节；不能忽略 EOS 或在 prefix 已分叉后继续假定 allowed 集合相同。

## 3. 数值媒体：必须在 round 输入尺度比较

clip 到 `[-1,1]` 是 1-Lipschitz。令原始头值差界为 ε，η 汇总两次 clip 之后仿射变换的实际浮点误差。冻结 writer 的 round 输入及差界是：

| 模态 | round 前的实数 r | round 输入差界 ε_r |
|---|---|---|
| 图像、视频 | `127.5*(clip(z)+1)` | `127.5 ε + η` |
| PCM 音频 | `32767*clip(z)` | `32767 ε + η` |

不能使用图像系数 255，或把音频训练归一化常数 32768、质量分母 65535 当成 writer 系数。η 不应未经验证就写成零；不同导出状态、dtype/cast、运算次序和数值库均须进入实际误差分析。

对参考 r，定义 `d(r)=dist(r, Z+1/2)`。相同 nearest/ties-to-even 规则下，**`d(r)>ε_r`** 保证两个值处于同一个舍入区间，从而输出相同整数。等号不足：r=5/4、扰动1/4 时，输出由1变为在3/2 tie处的2。r 正在半整数上时，任意小的双侧扰动都没有这种统一保证。所有坐标都满足条件，才能推出全部 decoded RGB/PCM 值一致。

相同 decoded 值还不单独保证容器 SHA 一致；必须另固定序列化字段、writer 和涉及的压缩实现。文字输出是原字节，数值模态则还经过 PNG/WAV/AVI 封装。真实质量差很小、字节不同和小优化 gap 可以同时成立。

## 4. 如何使用与已经检查的范围

这些是充分条件，通常保守。未满足 margin 条件只表示该界不能保证相同输出，不表示输出必然不同。margin 可由参考 logits/round 输入计算，不需读取 eval target；但不能仅凭已经量化后的整数反推它离原半整数阈值有多远。

固定 theta 重放、固定原始导出数组重放、重新运行优化器是不同复现层次。有限重放中全部 payload 相同，是该次已观测的事实，不是任意平台、数值库或新输入的统一数值保证。MSE 没有 NDU 对偶迭代轨迹，也仍可能因线性求解、导出和量化边界产生字节差异。

`readout_stability_oracle.py` 用 Fraction 检查强凸/预测界达到等号的一维例、两个模型误差半径相加、argmax 系数2的必要边界及 ties-to-even 严格不等式；另验证49对 clip 值和冻结 codec 的合成多字节 UTF-8 prefix/EOS 稳定性。结果全部通过，记录在 `readout_stability_oracle_results.json`。没有训练、科学银行或 eval target 读取；这些检查核对关键常数，不把现有浮点 gap 升级为严格数值界。
