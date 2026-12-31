# WSP speech v1：独立数学与实现审查

日期：2026-12-30。审查方式：读取协议、原目标冻结源码与完整 runner，逐项核对数学和执行规则。审查者没有启动真实拟合、访问新的 checkpoint、运行新增训练臂或修改 runner。本文的判断绑定下列字节身份；实际运行是否完成、指标及时间费用必须另由执行结果给出。

## 1. 审查身份与结论

| 文件 | SHA-256 |
|---|---|
| WSP_SPEECH_EDIT_PROTOCOL.zh.md | 45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7 |
| tools/hcsn/wsp_speech_line_20261230/runner.py | 78b8b4df185d36c9b7972cd69befaca5809c6ed3487bfeb9cbb586d083312fd1 |
| tools/hcsn/wsp_speech_line_20261230/PROTOCOL.json | d8e3c5002c889a2c29373edc47b57c5140a3ebba9049f33cd9c0d3347c80cb40 |
| tools/hcsn/wsp_speech_line_20261230/README.md | 03bc8856f081b3ec60ebb0110b850c5e11457fd96bde1636af4ca647eadfef13 |
| WSP_EXACT_SLAB_SOLUTION.zh.md | ecae720deda4d3a7d02d0dc9df70cb0e6fa0e0b98bfff06e5057f67b7eae85c7 |

协议已在首次拟合前的 commit 20d42f8a5346de730c004e6a47c4237538e76e10 发布。上述 runner 实现符合这份预声明协议；本次独立审查发现的两处失败记录问题均已修正，未发现需要阻止按此协议执行的剩余数学或实现问题。这是静态可执行性判断，不是已完成实验、浮点误差证书或模型性能结论。

## 2. 原目标与 masked ridge

runner 校验 cache/manifest、父 checkpoint 摘要、generation、原 commit、每个数组及三份原目标文件的固定身份。固定 CPU float64、64 条语音、64 维末层输入、4096 输出和原 8×8 batch layout。原 head 重放与原 F/U 重放分别使用协议的 1e-12 与 2e-12 门槛。

Engine.score 保留每个样本有效长度归一化的原 tanh MSE，将 64 个语音终端量与 64 个固定 image continuation 合成完整 128 原子，调用原 training_law.moments 的 rhs。没有对 minibatch 分别求 NDU，也没有把 atanh proxy 当作评分目标。确认点使用原 ndu_backup、原 profile、零 logits/rate 和原 80 次求根；trial 不额外求 U。

ridge_direction 按每输出列的有效行集合分组。组内设计矩阵为

\[
A_j=C_j^{1/2}X_j,\qquad (C_j)_{ii}=(64m_i)^{-1},
\]

proxy 残差为原父参数构成的 float64 logits 与裁剪目标的 atanh 之差。对 $A_j=U\Sigma V^\top$，代码使用

\[
d_j=V\operatorname{diag}\!\left(
\frac{\sigma_k}{\sigma_k^2+2^{-22}}\right)U^\top C_j^{1/2}r_j.
\]

因为 $2^{-22}=2^{-10}/4096$，它准确对应协议的目标权重与 ridge 正则尺度；最后一列常数特征和其余特征同罚。thin SVD 的零空间解为零，正正则化下不需要用数值秩截断来改变问题。相同 mask 具有相同有效行与长度权重，故复用分解合法。无有效观测的输出列保持零方向。

这项计算是有监督参数拟合。它只构造候选方向；原 tanh MSE 和原 NDU 的最优性不能由这项 SVD 直接推出。

## 3. 方向、射线、选择与 GD

search 对两臂使用同一个入口。原始方向先在完整有效训练坐标上计算最大 logit 变化；非有限或不大于 $2^{-40}$ 时停止。其余方向除以这个正数，并重新计算实际方向 logits。代码记录归一前后参数范数、归一因子和归一后有效 logit 最大值，不把数值零门解释为精确驻点。

每一有效坐标的正向可行距离为

\[
\frac{b_{\rm safe}-\operatorname{sign}(d_z)z}{|d_z|}.
\]

取非零方向坐标的最小值，再使用 $\alpha_{\max}=\min(1,.99a_{\rm slab})$，与协议一致。父点出域时没有拟合、投影或放宽域。每个非零 trial 都从同一当前参数出发，按原 dtype 形成新参数，再重算实际 logits 并检查 post-cast slab；不合格点直接拒绝。

GRID 包含 17 个步长为 1/16 的网格点与 8 个较小的二进制点，共 25 点；实际浮点 alpha 去重并记录。alpha=0 复用当前参数和评分。代码按升序扫描，仅在 F 严格增大时更新最佳点，因此同分保留较小 alpha，零步优先。非零点只有在观察到的 Delta F≥8e-12 时被接受；不能据此声称连续射线的全局最优或严格浮点不劣。

gradient_direction 只为两个末层参数建立梯度图。先合成全部 128 原子的原 F，再执行一次 autograd.grad；没有代理损失、隐式换目标、按 batch 更新或额外正则。梯度方向与 ridge 使用同一归一和搜索。最多 8 次梯度、200 个 trial；未改进或零方向立即停止。原 F/U 的理想梯度仅差正标量，所以协议选择 F 后再归一的数学说明成立。

最终参数经过独立序列化往返和原训练目标重评。非零编辑再次检查 slab、相对原父点的 Delta F≥8e-12 及观察到的 U 不降低；失败回退父参数。候选另存为私有 head bundle，未覆盖原 CURRENT。

## 4. 训练与 development 时序、费用和失败规则

两条拟合臂和两个无状态基线的训练结果先全部完成，随后记录训练选择的参数／预测向量身份，再运行 validation/test。development 结束后重新核对身份。没有以留出结果重选 lambda、alpha、GD 迭代点或方法。

mean 基线仅用训练有效样本的逐坐标计数均值，没有 length 权重；输出裁剪到闭区间 [-1/3,1/3]。它是外部预测基线，允许触及凸域端点，不受编辑候选的 b_safe 内缩限制，也不写成候选参数。零输出和 mean 都使用同一原 MSE 与联合 NDU 评价。

费用按 shared、ridge、gd、zero、train_mean 分开记录。实际拟合／SVD／右端求解、trial、候选构造、F 调用、根调用／迭代、梯度和 backward、缓存命中、接受更新及序列化均有计数；autograd.grad 被计入 backward。原根函数内部的标量计算由 root 调用和迭代记录，原 moments 的调用另列。阶段计时是嵌套关系，不能相加当总时间；总时间另外包含共同缓存准备，并明确早先网络传输时间未知。

本审查要求并确认两项修改：

1. 原 ndu_backup 可直接抛 ArithmeticError。最终重评必须捕获这个基类，记录 RECHECK_FAILED 并回退；不能只捕获其 FloatingPointError 子类。审查版本已经修正。
2. 方法具备训练性质与本次是否真正执行拟合需要区分。training_data_fit 已改为 training_data_fit_method；实际次数由计数器提供，父点出 slab 时不虚报已执行拟合。

最终冻结版相对初审的 8cb87fd3… 还明确区分了逐 batch 前向及梯度的尝试／完成，加入非有限归一参数和候选 logits 的拒绝，在 finally 中保留失败求根已消耗的迭代数，并解释 original_F_calls 仅计显式 moments 调用。独立复核确认这些变更没有修改原目标、超参数、射线、接受规则或 development 时序。上表已绑定作者确认的最终冻结身份。

有限网格、单次 ridge 和最多八步 GD 的总预算不同；这些记录不支持等算力或全模型训练优势的结论。原 validation/test 已暴露，所得表现只能作为 development evidence。

## 5. 独立复核原目标直接解的条件命题

[WSP_EXACT_SLAB_SOLUTION.zh.md](WSP_EXACT_SLAB_SOLUTION.zh.md) 的上述 SHA 版本成立。对独立 logit 盒约束，令

\[
z^*_{ij}=\operatorname{atanh}
 \bigl(\operatorname{clip}(q_{ij},-\tanh b,\tanh b)\bigr).
\]

若每列的残差 $z_j^*-X_j\theta_{0j}$ 可达 range($X_j$)，伪逆改动使所有有效坐标达到各自盒内最小原平方误差。它同时降低每条语音样本的原 MSE，固定 image 不变。原合法域内 F 对每个原子严格递增，h 也严格递增，故这个可行参数确为该受限固定训练问题的原 F/U 全局最大解。最小参数改动来自 Moore–Penrose 性质，而非一般 NDU 的闭式可解性。

加入保护条件 $K\Delta\theta_j=0$ 时，文中已明确 $Z^\top Z=I$ 且列空间为 ker($K$)。在残差可达 range($X_jZ$) 的条件下，$Z(X_jZ)^+r_j$ 可行且最小 Euclidean 范数。仅有互相正交、未经单位化的列不足以证明这个范数结论；本审查提出的这一处精度要求已纳入最终文档。

例如 $X=[1,1]$、$K=0$、$Z=\operatorname{diag}(2,1)$、$r=1$ 时，该表达式得到 $(.8,.2)$ 而非最小范数的 $(.5,.5)$；标准正交条件排除了此反例。这个控制是解析检查，没有启动新增拟合。

这项命题没有改动已冻结 v1，没有给 v1 增加第三个训练臂，也没有把实数可达性、数值秩或全局训练最优写成已验证的模型性能。新候选仍需另行预声明数值可达性、参数范围、实际 dtype、失败规则和评价设计。

## 6. 可发布范围

可以发布：冻结协议、对应源码、上述条件数学命题及这份静态审查结论。执行后应另附实际源码身份、完整 trial/计数、失败或零步、原目标重评、共同准备费用与 development 结果。

本审查不证明：未运行实验已经成功、实际 FP64 不劣有严格误差界、ridge 是原目标闭式解、整个 HCSN 已经无需 BP、该末层方法优于其他网络，或原数据上的拟合具有新泛化保证。
