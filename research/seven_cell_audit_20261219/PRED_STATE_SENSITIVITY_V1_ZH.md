# PRED：有限时域状态敏感性推导与存量模型诊断

日期：2026-12-19（America/New_York）。脚本为 `pred_state_sensitivity.py`，逐 episode 数值在 `results/pred_state_sensitivity_v1.jsonl`。没有修改 v5 冻结实验。

## 研究动机与设计决定

Vock 与 Meisel 于 2026-12-18 在 *Nature Communications* 发表 [Critical dynamics governs deep learning, enhancing performance, enabling continual learning and mitigating model collapse](https://doi.org/10.1038/s41467-026-79645-9)。该文报告临界动力学与学习表现的联系，并测试相关训练约束；作者同时指出，最大奇异值不能概括完整谱，固定时空尺度任务仍有待研究。本实验借此检查已有 GRU 的实际状态传播，没有复现该文训练算法或基准。

**先增加完整谱和有限时域乘积的可观察量，不把单个最大增益自动写成 LEARN 的训练目标。**状态有界、最大增益接近 1、方向信息保留、参数梯度可训练、持续任务质量分别测量。本次改进 PRED 的诊断合同；不触发权重发布或权限授予。

## 精确导数与可证边界

固定 `scripts/hepta_pred1/models.py` 的 SHA256 为 `a6a13b6532a22be0c410cb2728a02be832037912424687811639f764006e925e`。其 GRU 用行向量实现：

\[
z=\sigma(xW_z+hU_z+b_z),\quad r=\sigma(xW_r+hU_r+b_r),
\quad n=\tanh(xW_n+(r\odot h)U_n+b_n),\quad h^+=(1-z)\odot h+z\odot n.
\]

固定当前观测 \(x\)，用列向量表示状态扰动，定义 \(J_{ij}=\partial h_i^+/\partial h_j\)，得

\[
D_z=\operatorname{diag}(z\odot(1-z))U_z^\top,\quad D_r=\operatorname{diag}(r\odot(1-r))U_r^\top,
\]
\[
D_n=\operatorname{diag}(1-n^2)U_n^\top[\operatorname{diag}(r)+\operatorname{diag}(h)D_r],
\quad J=\operatorname{diag}(1-z)+\operatorname{diag}(n-h)D_z+\operatorname{diag}(z)D_n.
\]

推导使用乘积法则：\(r\odot h\) 的导数为 \(\operatorname{diag}(r)+\operatorname{diag}(h)D_r\)，更新门导数的系数为 \(n-h\)。六步轨迹的导数为 \(P_6=J_6J_5\cdots J_1\)，且 \(\|P_6\|_2\le\prod_t\|J_t\|_2\)。本次以实际 `Model.observe` 的中心差分同时核验局部导数和完整乘积。\(\log\sigma_{\max}(P_6)/6\) 只是有限时域状态扰动增益，不是渐近 Lyapunov 指数或全部输入到输出的雅可比。

若初始状态各维在 \([-1,1]\)，则全部后续状态仍在该区间，因为 \(h_i^+\) 是 \(h_i\) 与 \(n_i\in[-1,1]\) 的凸组合。这个归纳结论没有限制循环权重的范数，因而不保证雅可比收缩。实际存量轨迹中的局部最大奇异值超过 2。

若某条轨迹的每个局部范数不超过 \(q<1\)，其时域导数范数不超过 \(q^T\)。若要声称区域内任意两状态一致收缩，还需要整个连接区域上的导数界，不能从有限采样点推出。

三个二维反例同时保存在结果中：\(A=\operatorname{diag}(1,0)\) 的范数为 1 但秩为 1；\(B=\operatorname{diag}(0,1)\) 也有单位范数而 \(BA=0\)；\(C=\left(\begin{smallmatrix}0.5&5\\0&0.5\end{smallmatrix}\right)\) 两特征值均为 0.5 而最大奇异值约 5.04951。因此，局部单位增益不保证时间上的方向对齐，稳定特征值也不排除有限时间放大。

## 固定输入与实际验证

只读取既有开发 case `2026121931-1`：64 条六步 warmup 观测，每步 5 维；17 个 PRED 快照，包括 prewarmup 和四个算法各四个阶段末状态。全部为 hidden dimension 6 的 GRU，不是较早最小 fixture 中 hidden dimension 4 的模型。模型与面板经原 `FIT_EVIDENCE.json` 的大小、SHA 逐项核验。

| 身份 | SHA256 |
| --- | --- |
| 原 fit evidence | `03912c2504238070eb1c85c318b82670105d674e3c95ddfe451d9000ae935d93` |
| 原 warmup NPZ | `6fb9a71db2836089b38c6511a16fa50320af70aeb5b306101db2997f2752f75c` |
| 执行诊断脚本 | `0227f1cc41c22c00cde66f85a02b646ff27ee9bce3ce596b3c08ba4e348554ed` |
| 完整输出 JSONL | `d840e21e4aeee3a3c27582828e8c8c42fd3c2e836dad8e142de5d612c21cdd3e` |

NPZ 只解码 `episodes` 数组；计算完整文件 SHA 会读取其字节，但没有解码 labels。没有 fit、损失计算或确认数据生成。加载保留参数与完整 Adam 状态，所有输入及模型源码前后 SHA 不变。

计算 6528 个状态位置，其中每快照前两条 episode 的局部及完整六步导数以三个尺度 \(10^{-4},10^{-5},10^{-6}\) 做中心差分，共714次矩阵比较；并非6528处全部做差分。最大逐元素误差 **4.283851495756608e-9**，低于脚本预置1e-7阈值。成功执行记录 wall 3.023610055秒、process CPU 3.014440292秒，Python3.12.16、NumPy2.3.5；计时截止于结果对象构造，不包括最终JSONL写出。

首次执行也完成了计算，但输出父目录不存在，最终写出失败。脚本与科学输入保持原字节，改用既有research目录后成功。以上计时不是两次总成本；两次执行都只读。失败详情在 `results/pred_state_sensitivity_attempts.json`。

## 实际观察及解释

下表是在同一64条已见warmup观测上的描述均值。能量熵有效秩为 \(\exp(-\sum_i p_i\log p_i)\)，其中 \(p_i=\sigma_i^2/\sum_j\sigma_j^2\)，不同于数值矩阵秩。

| 快照 | 局部最大奇异值 | 六步最大奇异值 | 六步最小奇异值 | 六步能量熵有效秩 |
| --- | ---: | ---: | ---: | ---: |
| prewarmup | 0.938049 | 0.461084 | 0.0341035 | 3.255330 |
| frozen全部阶段相同 | 1.237972 | 0.953439 | 0.000325789 | 1.463151 |
| 三个自适应臂，阶段1 | 1.225633 | 0.797922 | 0.000280782 | 1.562290 |
| 三个自适应臂，阶段2 | 1.287080 | 0.920494 | 0.000200071 | 1.280744 |
| 三个自适应臂，阶段3 | 1.300653 | 0.959882 | 0.000346736 | 1.242136 |
| 三个自适应臂，阶段4 | 1.306271 | 1.001592 | 0.000295812 | 1.230027 |

**17个文件只有6个不同的完整checkpoint字节内容。**该case中，sequential、joint、enumeration每个对应阶段的PRED文件分别完全相同，包含参数、Adam与步数，不能当作12个独立模型，也不能把策略间损失差异归因于这些相同的阶段末PRED状态。

全部六步矩阵仍为数值满秩6，但末阶段能量熵有效秩约1.23，最差观测条件数约1.11e7，具体呈现了“最大增益接近1仍伴随强各向异性”。这没有证明记忆丢失或可塑性下降：新观测可以继续写入信息，任务也可能只需要少数方向；本诊断没有测量目标相关方向、参数梯度或独立任务质量。

## 下一轮PRED与HIA的实现约束

固定观测窗口与用途，将六步预测灵敏度、长延迟记忆保持、新任务学习速度分别报告。全谱作为离线reference；HIA先实现JVP/VJP与多步向量传播，以同一输入、权重、方向对照此NumPy实现，检验实际数值一致性和误差界。把次数、内存、耗时计入owner实际预算。

之后在新的development partition比较无约束、仅最大增益约束、有限时域多方向约束，并联合报告预测误差、旧任务保留、新任务学习速度与代价。选择后冻结，再使用新确认集。当前v5的参数、种子、评价和主要比较不因本诊断改变。

本次闭合已有PRED的解析状态导数与有限时域存量诊断。HIA JVP/VJP、目标相关可塑性实验、普通启动、真实issuer与Cell/Circuit currentness仍需分别实现与验收。
