# 权重编辑能否取代 Hepta 的 BP：核验结论与可执行边界

核验日期：2026-12-07（America/New_York）。本文件补充此前研究，不把已有
ridge、保护子空间或静态 hitting-kernel 反演重新计为新成果。

## 结论

可以把明确的局部子问题改造成无 BP 学习：冻结解析动力学后的线性读出、
固定特征上的受保护局部修改、可辨识核参数的拟合，以及显式凸可行域内的
参数投影。解析神经元本身不提供所有隐层所需的训练目标，也不解决跨层的
误差归因。因此不能据此推出全模态 encoder 或语言模型从零训练的一次闭式解，
也不能把现有知识编辑方法的末端矩阵解当成整个流程没有反向传播。

本次正式执行的 raw-cap variable-projection pilot 属于混合训练：每次求解
最优线性头，随后用 envelope gradient 更新动力学参数。它减少一个条件优化
子问题的迭代，却仍使用网络导数。其质量、开销和适用范围应由独立封存的
VarPro / joint 对照结果决定，不能由“解析解”三个字决定。

## 最新原始来源揭示了什么

| 来源 | 可以支持的判断 | 不能推出的判断 |
| --- | --- | --- |
| [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)（2026-11-02，作者博客） | 程序可以诊断并改写已有模型中的具体计算；循环行为修复可能显著改变任务得分。 | 该案例不是任意基础模型从零训练的通用替代方案。 |
| [WeightCode](https://arxiv.org/html/2611.25476v1)；[官方代码](https://github.com/Gen-Verse/WeightCode)（2026-11） | 在已有网络中安装特定计算；换模型后重新运行程序与直接复制 delta 的效果不同。 | 其严格主协议排除基于标签的目标求解及有限差分优化，不能把我们的 ridge 直接算进同一协议。 |
| [FWSP v3](https://arxiv.org/html/2611.34612v3)；[官方代码](https://github.com/synsis/weight_space_programming)（2026-12-02） | 前向统计可以编译成若干闭式修改，冻结表示的仿射更新有精确的可达子空间限制。 | 线性子问题闭式可解不证明未知表示学习或全部层的更新也闭式可解。 |
| [Inference-configuration preregistration](https://arxiv.org/abs/2612.05890)（2026-12-03） | 对该 Qwen 案例，82% 的 thinking-on 编辑增益由推理配置变化恢复；编辑 thinking-on 比基线 thinking-off 多 7.85 个百分点，但平均生成约 5.9 倍 token。 | 该比例不能与[另一项研究的 93%](https://arxiv.org/abs/2611.38097)混用，也不能外推所有 WSP。 |
| [CoreTab / CoreWSP](https://arxiv.org/html/2612.01168v1)（2026-12） | 小型稀疏表格模型可以直接构造并在指定部署条件下快速推理。 | 文中 238 倍是特定推理比较，不是全模态大模型训练加速。 |
| [Biological foundation-model controlled study](https://arxiv.org/html/2612.02470v1)（2026-12） | 简单 marker-list 对照可以超过编辑后的模型；必须设置简单规则、输出偏置和配置对照。 | “编辑后分数增加”本身不足以证明新表示或新推理能力。 |
| [RV-WSP](https://arxiv.org/html/2612.07010v1)（2026-12-04） | 缓存激活可监督拟合十个 VLM 输出行；MNIST 的编辑构建为 40.0 秒，保护缓存复用时低于 LoRA 的 109.3 秒。 | 首次构建加 129.6 秒缓存后为 169.6 秒；8 个主表比较中 LoRA 精度都更高。其 CIFAR 变体用 L-BFGS 优化局部缓存目标，不能叫完全无梯度。 |

[ROME](https://rome.baulab.info/)、[MEMIT](https://memit.baulab.info/)、
[EMMET](https://aclanthology.org/2024.findings-emnlp.903/) 和
[AlphaEdit](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)
主要针对已有模型中的关联编辑。对官方代码的核验发现，
[ROME compute_v](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)、
[MEMIT compute_z](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py) 和
[AlphaEdit compute_z](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)
用 Adam 和 `loss.backward()` 优化目标隐向量。它们的最终参数修正可以是闭式的，
完整目标构造流程却不是无 BP。

[REA 官方 model-artifacts 说明](https://github.com/morluto/rea/blob/main/docs/model-artifacts.md)
区分文件身份/元数据检查与权重解释、加载、推理。可复用其 artifact identity 和
回读证据设计；不能据此声称已经具备 Hepta 动力学语义编译器。

### 2026-12-05 科学动力学编辑预印本的代码核验

[LLM Weight Editing of Scientific Surrogates](https://www.alphaxiv.org/abs/2612.llm-weight-editing-scientific-surrogates)
研究了约 4,482 / 4,740 参数的预训练微型动力学网络，在少量噪声测量下修改已知或
未知系统变化；这与 Hepta 的局部动力学编辑比语言知识修订更接近。其
[作者论文源码与复现包](https://github.com/smurali12/llm-weight-editing-surrogates)
明确采用已有网络和合成数据，并承认充分数据下稀疏最小二乘的适配时间更低。

不过，该文讨论中“编辑后的 standalone surrogate 避免每次查询运行 ODE solver”
的成本叙述没有得到其所公开评估代码支持。独立源码核验发现：

- [nets.py](https://github.com/smurali12/llm-weight-editing-surrogates/blob/main/anc/src/nets.py)
  的 `predict` 给出状态导数，`rollout` 对这个神经导数模型继续作 RK4 积分。
- [metrics.py](https://github.com/smurali12/llm-weight-editing-surrogates/blob/main/anc/src/metrics.py)
  对编辑网络与机制模型采用共同的 `systems.rk4_rollout` 轨迹评估。

这是成本主张与实现之间的差异，不是对其适配精度结果的复现实验。故本轮不使用
该文支持“免积分”或 Hepta 推理加速；其有用启发是将机制辨识与权重编译分开。
`EXTERNAL_SOURCE_AUDIT.json` 记录所核验公开源码的 UTF-8 哈希和具体调用关系。

## 固定特征编辑的准确数学范围

令输出模块为 \(W\in\mathbb R^{m\times d}\)，保护特征为 \(K_0\)，目标特征为
\(K\)，残差为 \(R=Y-WK\)。令 \(Q\) 的列是
\(\ker K_0^\top\) 的正交基，\(A=Q^\top K\)。

\[
\Delta W K_0=0,\qquad \Delta W K=R
\]

有解当且仅当 \(R=RA^\dagger A\)。可解时，唯一最小 Frobenius 范数解为
\(\Delta W_*=RA^\dagger Q^\top\)。这个结论已经在此前仓库研究中建立。

对单个目标 \(k,r\)，令 \(P=QQ^\top\)，则

\[
\Delta W_*=\frac{r(Pk)^\top}{\|Pk\|^2},\qquad
\|\Delta W_*\|_F=\frac{\|r\|}{\|Pk\|}.
\]

目标特征接近保护 span 时，最小修改量本身就可能极大。若 \(K_0\) 满行秩，
全部保护方向之外没有空间，任何非零精确保持编辑都不可行。此前仓库对 54 个
冻结设计已证明精确秩为 25；这条结论不能靠放宽浮点 rank 阈值消除。

对冻结特征矩阵 \(\Phi\) 及可调 bias，任意仿射读出的最小平方残差是

\[
\|(I-\Pi_{[\Phi,\mathbf 1]})Y\|_F^2.
\]

超过这个下界需要改变表示、模型或损失问题。这并不证明只有 BP 能改变表示，
但要求另一个实际可执行的表示构造/学习算法及其独立证据。

## 本次新增的数值闭合

`FINDINGS.md` 与 `NUMERICS_REPORT.json` 保留完整复现及哈希。本次没有修改旧 seal。

1. **近零投影被误当可编辑方向。** 旧代码对数学上为零的投影按它自身尺度截断，
   造成约 36,029 的无必要更新。新实现以原始 K 的尺度截断，并对已在目标容差内的
   情形显式返回 `approximate_no_op`。
2. **逆矩阵递推有限但失效。** 特征 \(10^8\) 的第一次 inverse-RLS 更新把逆 Gram
   舍入到零，第二个样本完全不能学习。新实现采用 Givens square-root information
   updates；联合 ridge 读出与批量 augmented-SVD 参考的绝对差为
   \(3.31\times10^{-24}\)。
3. **候选权重安装后的舍入。** 独立审查发现，代数 delta 可以保持保护输出，实际
   `W+delta` 却违约。新代码验证已舍入候选的实际保护输出与目标，并同时限制代数
   和实际存储增量范数。两个 \(2^{53}\) 反例已加入回归。

8 项针对性回归覆盖这些失效、相关目标的相容性、近保护方向预算、信息矩阵恒等式、
乱序处理与批量 SVD 一致性，以及非有限输入/有限溢出时的原子回滚。

对 d 维特征、m 个输出，Givens 纳入一行数据的成本是 \(O(d^2+dm)\)，每次调用
末尾恢复全部读出需要额外 \(O(d^2m)\)，状态存储 \(O(d^2+dm)\)。没有把普通
QR 的每次立方成本误报成二次，也没有把算法复杂度冒充实测训练速度。

## 训练时间优势的实际判据

应在同一质量目标下比较总墙钟，而非只比较矩阵更新本身：表示提取、统计收集、
线性代数、Agent 提议、候选失败、验证、读写、推理长度都需计入。至少需要同一
初始化、相同样本/视图、相同验证选择与未参与选择的测试集，并保留所有尝试。

对于 Hepta，最有依据的近期路径是稳定的闭式读出与受约束模块编辑，配合需要时的
表示学习。能否进一步替代动力学参数的 BP，要由可辨识观测、可构造的中间目标、
验证过的控制/算子目标与跨任务泛化证明决定。现有数学和这些小规模校验没有给出
从零训练全模态大模型的时间优势，更没有给出相对 Transformer 的普遍优势。
