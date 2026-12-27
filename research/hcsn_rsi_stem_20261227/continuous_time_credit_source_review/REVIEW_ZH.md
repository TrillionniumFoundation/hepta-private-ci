# 连续时间信用分配文献补核

**结论：已取得全文，且官方 2026 Sydney Spotlights 清单确有此文。它提供输入端的因果预加重方法，仍用梯度与反传；不能据此宣布当前 HCSN 的无跨层反传编辑器已获得时序信用保证。**

## 身份、年份与证据范围

[官方年度目录](https://neurips.cc/Downloads/2026)、[独立 poster 记录](https://neurips.cc/virtual/2026/loc/sydney/poster/153925)及 [Sydney Spotlights](https://neurips.cc/virtual/2026/loc/sydney/events/spotlights-2026)均对应同一题名和作者。因此，这不是仅凭年度索引推定的旧论文重挂。

本次固定 [arXiv:2609.04134v2 全文](https://arxiv.org/pdf/2609.04134v2)：26 页、751,246 字节，SHA256 `3f41cdd1304475f5336a2358b340492f94c0d341383411e9a061455c018c8eb6`。首次提交为纽约时间 **2026-09-03 13:30:11**；v2 修订为 **2026-11-06 23:03:35**（arXiv 的 UTC 日期为 11 月 7 日）。会议年为 **2026**。提交／修订日与会议活动日分别记录，未把它们冒充最终 proceedings 的发布日期。核读层级为全文相关正文、公式、实验表及附录 B/C/E/F；没有混用 v1 摘要的数值。[版本记录](https://arxiv.org/abs/2609.04134)

## 算法与实验边界

论文把层输入改成 \(x+\tau\dot x\)，离散后只需当前与前次输入。对固定线性 SSM，附录 B.7 为：

\[
\tilde y_{t+1}=\bar A\tilde y_t+
(\bar B+\tau\bar A B)x_{t+1}-\tau\bar A Bx_t.
\]

这里 \(x_{t+1}\) 是该步已经到达的输入；不是读取未来样本。输入端改动保留原 \(\bar A\) 与 scan。训练使用 Adam/AdamW：完整 BPTT 或截断旧状态的 spatial-only BP；后者仍依赖跨层 Jacobian 和转置／共轭权重。其小步证明只消除 \((h/\tau)^{L-\ell}\) 离散前因子，不能保证完整梯度不衰减；输入条件化 sRQF 实验仍全用 BPTT，不在该证明范围内。

平滑信号的“提前”是首阶近似；固定 RQF 在 \(\tau>0,0<\gamma<1\) 时极点实部负，ZOH 的齐次状态稳定。它没有给出任意深网、噪声输入或控制闭环稳定性。S5 对照还改变输入缩放与极点裁剪，不能把全部收益归于第二输入项。

实际模型为 2/4/6 层、宽 32/64，明确列示的参数量为数万至约 19 万；任务是 Speech Commands、Path-X 和合成 Selective Copying。31.9k 参数语音模型的 96.09% 来自 BPTT；部分 spatial-only 配置反而退化。没有 0.1B–1B foundation 预训练实证。以上依据 [v2 正文与附录](https://arxiv.org/html/2609.04134v2)，不是本轮复现实验。

## 对冻结 HCSN 的适用性：源码对照推断

当前 [model.py](../../../tools/hcsn/rsi_stem_20261227/model.py) 的每层是输入条件化三角仿射流；[weight_edit_train.py](../../../tools/hcsn/rsi_stem_20261227/weight_edit_train.py) 的 drive/time 有限差分固定 `previous_b/previous_ready`，每个被选 block 通过共享读出构造自身目标，没有论文的精确跨层反向误差链。两者都能讨论固定入射状态，却不是同一信用算法。

直接可借鉴的是**显式保存前次合法输入、区分时间传播与空间传播、分别检查深度衰减**。但 HCSN 的输入同时改变速率、时间步和仿射系数；不能直接套用“固定线性输入矩阵 B、保持 A 不变”的两项公式。对有界 c/p/f 直接加导数可能破坏原区域条件；在前激活处加入差分也会改变现有系数与数据合同。内部时间 Δ 亦不等于墙钟秒。

可以明确区分一种后继数学对象：保持同层下层输入序列、参数版本和初态合同固定，对

\[
s_t=A_t(\theta)s_{t-1}+r_t(\theta)
\]

的条件前向敏感度 \(E_t=\partial s_t/\partial\theta\) 满足

\[
E_t=A_tE_{t-1}+(\partial_\theta A_t)s_{t-1}
     +\partial_\theta r_t.
\]

这是本次按链式法则作出的 **HCSN 条件 forward eligibility 对照**，不是上述论文替当前代码证明的新算法。若初态独立于参数则 \(E_0=0\)，否则须包含初态导数。现有一步有限差分不传播 \(A_tE_{t-1}\)；即使补齐该项，冻结下层输入仍排除了跨层导数，且需要合法学习信号和可承受的敏感度存储，不能称为全局时序信用。参数更新或代际切换后也不能无条件沿用旧资格状态。

本次仅关闭该文献来源与适用范围的核查缺口，未修改算法、权重、旧协议或总报告，未运行新训练，未读取／使用未来评分。[结构化来源与定位](SOURCES_V1.json)记录官方页面、PDF 身份和冻结源码 SHA。
