# HCSN 记忆细胞：直接权重、历史可用性与 theta 近似预算

## 来源与设计修正

本次全文读取 theta-theory 固定提交
[0861c7e2a8384715b422b12a51ae9fee0462e32a](https://github.com/TrillionniumFoundation/theta-theory/commit/0861c7e2a8384715b422b12a51ae9fee0462e32a) 的
[QMS 正文](https://github.com/TrillionniumFoundation/theta-theory/blob/0861c7e2a8384715b422b12a51ae9fee0462e32a/program/audit-20261231-70e4/calculus-control/fixed-quote-memory-state-generator.zh.md)
（blob 659f1205194163ac257cdbfa3218b28b9f1cdbe7）及
[独立审阅](https://github.com/TrillionniumFoundation/theta-theory/blob/0861c7e2a8384715b422b12a51ae9fee0462e32a/program/audit-20261231-70e4/calculus-control/review-fixed-quote-memory-state-generator.zh.md)
（blob b9609d4f7904d066b528b2ddabd8a8d2218eca80）。

其精确对象为同一母 Brownian 的 Z_t(r)=rW(t/r)。多个报价的当前值不能恢复自身公开历史中的全部未来条件信息。加入有限个非零光滑历史积分和最快端点，也不能得到精确 Markov 闭合。完整实现保留端点与一段无限维 OU 记忆。该结果不直接证明一般现实任务、原 KR 机械系统或设备传感器具有同一统计律。

HCSN 干细胞因此分别记录解析动力学、belief 与目标价值，以及实际可读历史、观测源、时钟、单位、事件引用和截断误差。本模块实现一个有限离散历史接口，并给出 QMS 已知对象下的近似预算。有限向量本身不被自动认定为一般任务的充分状态。

## 1. 完整直接填写的权重

每个已编码观测为 y_n∈Z^C，保留 m+1 个格点，按新到旧排列：

\[
s_n=(y_n,y_{n-1},\ldots,y_{n-m})\in\mathbb Z^{(m+1)C}.
\]

直接填写

\[
F_{iC+j,(i-1)C+j}=1\ (1\le i\le m,\ 0\le j<C),
\qquad G_{j,j}=1,
\qquad s_{n+1}=Fs_n+Gy_{n+1}.
\]

其他权重全部为零。F 有 mC 个非零系数，G 有 C 个；完整尺寸、隐式零及每个非零位置和系数都写入 canonical gene。运行时实际读取这些稀疏权重计算更新。0/1 系数复制有符号整数，不经过浮点近似，不使用训练样本、反向传播或 GPU。

每次作用使年龄增加一格，故 F^(m+1)=0。对更新式归纳，已输入的第 n−i 个观测准确位于第 i 块。初始未输入位置的零仅参与矩阵运算，独立 availability 元数据使其不可读取，不能把零填充当作真实观察。

这是有明确观测契约的线性记忆器官，不新增通用感知知识。图像、音频或设备状态须由外部编码器先提供声明的有类型通道；本模块没有制造编码器的语义能力。

## 2. 充分性的准确范围

对仅依赖最后 m+1 个已到达格点的确定函数 q，s_n 保留其计算所需的这些观测。只有外部输入生成过程另满足相应有限阶 Markov 条件，并纳入所需阶段变量时，才据此建立未来条件律的闭合。

离散反例：按年龄 i=0,…,4，取 v=(0,1,−3,3,−1)，s⁺=v，s⁻=−v。两者当前值均为零，且

\[
\sum_i i^k s_i^+=\sum_i i^k s_i^-=0,\quad k=0,1,2.
\]

一格前的读数却分别为 +1 和 −1。当前端点与这三个矩不能同时恢复该任务读数。此有限代数例子仅针对这组摘要；更一般的光滑压缩障碍保持 QMS 的原范围。

## 3. QMS 记忆的有限格点误差

QMS 对数日期中的 OU 满足

\[
\mathbb E(O_u-O_v)^2=2(1-e^{-|u-v|/2})\le |u-v|.
\]

取完整格点区间长度 L=mδ，所有格点已实际获得。I_δ O 是邻接格点间的线性插值。对一格 [a,a+δ]、s=a+tδ，0≤t≤1，

\[
O_s-I_\delta O_s=(1-t)(O_s-O_a)+t(O_s-O_{a+\delta}).
\]

平方范数凸性给

\[
\mathbb E|O_s-I_\delta O_s|^2
\le(1-t)t\delta+t(1-t)\delta
=2\delta t(1-t).
\]

在该格积分为 δ²/3，逐格求和得到

\[
\boxed{\mathbb E\|O-I_\delta O\|_{L^2}^2\le L\delta/3.}
\]

该式也适用于不等格长的完整分割，只要两端为实际节点、最大格长≤δ；使用 Σh²≤δΣh 即可。具体资格取 L=1/2、δ=1/64、33 个端点，覆盖 QMS 的 log(3/2) 记忆。对较短内部区间可沿用整个覆盖窗口的上界。

对固定 φ∈L²，逐路径 Cauchy–Schwarz 给

\[
\mathbb E\left|\int\phi(O-I_\delta O)\right|^2
\le\|\phi\|_2^2L\delta/3.
\]

比较对象始终是同一个母路径与其已观测格点插值，未为不同通道另抽独立创新。

若不截幅量化器的每点误差≤ε，插值的量化误差仍逐点≤ε，因此

\[
\left(\mathbb E\|O-I_\delta\widehat O\|_2^2\right)^{1/2}
\le\sqrt{L\delta/3}+\sqrt L\,\varepsilon.
\]

若当前端点也量化，端点＋片段的均方根误差至多

\[
\sqrt{\varepsilon^2+
  \left(\sqrt{L\delta/3}+\sqrt L\,\varepsilon\right)^2}.
\]

有限 i32 不覆盖无界 OU 的全部样本；实现遇到越界即拒绝。上述无条件概率界要求所述不截幅假设，不能把经过选择的成功前缀视为同一无条件样本。实际已接纳数据的量化部分仍有逐路径界。

对另有已给定连续模 ω 的确定通道，直接得到
\(\|x-I_\delta\widehat x\|_\infty\le\omega(\delta)+\varepsilon\)。
一般设备输入不自动具备一个已知连续模。

## 4. 价值与动作误差

假定动作值 Q_a 对增广记忆为 K_a-Lipschitz，且某次状态有确定误差上界 e，则

\[
|Q_a(y)-Q_a(\widehat y)|\le K_a e.
\]

候选 a 对所有竞争动作 b 的已算间隔若严格大于 (K_a+K_b)e，精确状态下仍选择 a。这要求真实已知的 K 和确定误差上界；均方根误差本身不提供逐次动作保证。

在同一可验证概率模型下可用 Markov 不等式换成事前失败概率预算，再将预算、停止规则和行动费写入 NDU 合同。编码器语义误差、模型错设和未测设备费用不包含在插值误差中。QMS 的 OU 界也不直接移植成二元 Bellman 世界模型的正确性结论。

## 5. 时钟、恢复和容量分化

Gene 绑定 clock 标识、正有理格距、通道数、单位和编码。新输入必须是同 clock 的下一格；重复、跳格、未保留历史、未来读取及越界整数均拒绝。不规则物理采样需要另一份明确 schema，不能将计数器改名成物理日期。

snapshot 保存完整 gene 身份、可用样本和事件引用。恢复额外需要可信的外部最新 state identity 和 cursor。外部锚点若也回退到同一旧前缀，snapshot 无法单独识别联合回退。事件字符串是来源引用，不是事件真实发生的独立认证。

缩容回执列出丢弃的 tick。扩容仅保留实际存在的样本与 availability；已经丢失的历史不会重新出现，新容量由后续真实输入填满。复制不增加知识。daughter 的独立 owner、lineage、资源和任务账本仍由生产层创建。

## 6. 成本与接入

非零系数数为 (m+1)C，可读状态数为 (m+1)C 个 i32 字，另有时钟、身份、引用和实现元数据。当前 CPU 参考实际执行稀疏系数；更新和完整 snapshot 身份计算均为 O((m+1)C)。循环缓冲可能减少写入量，但不能当成现有整条路径的实测成本。

HIA 可将 0/1 稀疏矩阵降低为有界复制与输入写入，同时保留 mask 和 clock 合同；该实现仍须单独资格，不能继承 Bellman 526 次或 finite episode 96 次的覆盖。这里完成的是从最新 theta 记忆结论到直接权重、可读历史和误差预算的接口。多模态编码、实际设备完成判据、真实模型采纳和多轮同目标 RSI 改善继续按各自生产链验收。

