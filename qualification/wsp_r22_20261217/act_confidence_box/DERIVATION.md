# 任意 PRICE 概率下的 ACT 实数外包

## 研究范围

本诊断继承 [ACT 原图四态捕获](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b57c2228a68c6ca2159d57811926286393048b03/qualification/wsp_r22_20261217/act_capture) 的 configured-parent `52adec4b...`，其 ACT 最后层 B=0。四条输入均为已经反复使用的原训练态；无标签、没有新 holdout、没有收益或正确性评价。该外包是在查看此前约2600的 ACT margin 后设计的探索诊断，不能称为独立预注册效果检验。

目标是更强的**实数算子**结论：即使 PRICE 被任意改变成七类概率单纯形中的任意分布，固定 pooled 表示与 ACT 第一层、并满足附加精确预算的 ACT 末层能否改变两通道 margin 的符号。它放松原 scorer 范围，覆盖原三层实数编辑族的概率投影；没有声称任意概率实际可由共享 scorer 或 rank 约束实现。

## 1. 上下文、球心与量词

固定真实捕获的 pooled 向量 \(x_s\in\mathbb R^{768}\)、ACT 第一层 \(V\in\mathbb R^{256\times772}\)、其 bias \(v\)、完整父模型 ACT 最后层 \(P_a\in\mathbb R^{2\times256}\) 和固定 bias \(b\)。F32 字被解释为精确实数。

前三个 confidence 坐标由任意精确实数 \(p\in\Delta_7\) 生成：

\[
t=\max_i p_i\in[1/7,1],\quad
g=p_{(1)}-p_{(2)}\in[0,1],\quad
e=-\frac{\sum_i p_i\log\max(p_i,10^{-9})}{\log7}\in[0,1].
\]

熵下界来自 \(\max(p_i,c)\le1\)；上界来自 \(-p_i\log\max(p_i,c)\le-p_i\log p_i\) 与通常的七类熵上界，\(p_i=0\) 按连续值0解释。这里的概率是实数单纯形，不自动包含数值 softmax 的归一误差。

第四坐标固定为每条捕获中的**原 F32 字所表示的实数**。它来自七个有效 marker，但计算中不以精确 \(7/255\) 替换该字。三个坐标的相关性被放松为盒；这扩大集合，故安全。

仅允许 ACT 最后层的行0、1，列0…63发生有效矩阵扰动 \(D_a\)。每个原 profile 可行候选都满足下列额外精确准入条件时，必满足边际约束：

\[
\|D_a\|_F^2\le R_a^2
=\min(q_a/40000,\,(q_1+q_3+q_a)/160000).
\]

\(q_\ell\) 是完整 configured-parent merged-F32 矩阵的精确平方范数；来自已发布真实 profile capture 的 dyadic 整数。原 source 的固定消耗没有强加在全部三层候选上；global 耦合与低秩约束也被放松。因此这是外包，而不是精确描述全部可实现策略。纯 trainer F64 边界上额外接受的极小集合未被此精确族证明覆盖。

## 2. 全局 GELU 的粗而严格包络

对 \(G(x)=x\Phi(x)\)：

\[
\operatorname{ReLU}(x)-\tfrac12\le G(x)\le\operatorname{ReLU}(x).
\]

令 \(t\ge0\)。有 \(t\Phi(-t)\le\int_t^\infty s\phi(s)\,ds=\phi(t)<1/2\)。分别取 \(x=t\) 与 \(x=-t\) 得结论。该包络不假定 GELU 单调，因此可以安全使用在跨过其负区间极值的输入区间上；不需要评估 erf、exp 或 log。

把前三维 confidence 盒传播到第 i 个 ACT preactivation，得到精确有理区间 \([a_i^-,a_i^+]\)。由上述包络：

\[
h_i\in [\max(0,a_i^-)-1/2,\ \max(0,a_i^+)]
=[h_i^-,h_i^+].
\]

## 3. 全部 ACT 末层扰动的 margin 外包

令 \(c=P_{a,0}-P_{a,1}\)、\(b_\Delta=b_0-b_1\)。按 \(c_i\) 符号选择端点，得到完整父矩阵对任何盒内隐藏态的 margin：

\[
L=b_\Delta+\sum_i c_i
  \begin{cases}h_i^-&c_i\ge0\\h_i^+&c_i<0,\end{cases}
\quad
U=b_\Delta+\sum_i c_i
  \begin{cases}h_i^+&c_i\ge0\\h_i^-&c_i<0.\end{cases}
\]

记 \(H=\sum_{i<64}\max(|h_i^-|,|h_i^+|)^2\)。任意允许的 \(D_a\) 都有

\[
|(D_{a,0}-D_{a,1})^\top h_{0:64}|
\le\sqrt2 R_a\|h_{0:64}\|
\le\sqrt{2R_a^2H}.
\]

因此整个实数族的 margin 属于
\[
[L-\sqrt{2R_a^2H},\ U+\sqrt{2R_a^2H}].
\]

这里 ACT 权重变化与 confidence 导致的隐藏变化交叉项被一并包含在 \(H\) 中。每个状态的外包是对全部候选的全称命题，故也覆盖四态共享同一候选；区间跨零则只说明界不能排除，不建立某个共同候选存在性。

## 4. 精确实例化

所有 F32 输入用 \(z=I_z2^{-149}\) 无损解码。固定 affine 部分用整数 dot，confidence 端点含 \(1/7\)，统一用 Python Fraction。下上界、半径平方、符号判据不经过 F64。

唯一平方根用80位二进制小数网格的**向上**端点：
\[
r=\lceil2^{80}\sqrt{x}\rceil2^{-80}.
\]
代码以整数平方比较验证 \(r^2\ge x\)，以及前一个网格点的平方严格小于 x。显示字段的 float64 不参与判定。每个输入数组需与原实际捕获 receipt 的 shape/dtype/SHA 全部一致，完整 ACT 父矩阵还必须逐 SHA/精确范数匹配旧 profile。

## 5. 与 physical FP32 的边界

这是上述实数算子族的有理证据，不是 unmerged LoRA 运行图的全部 FP32 证书：

- 原实际前向是 base(x)+B(Ax)，effective norm 不单独限制 factor gauge 或中间值。
- F32 softmax未必精确归一；ACT前层、GELU与末层的舍入也不在本包中。
- 不同 A/B 分解可能有相同 merged矩阵而不同浮点误差；仅有限参数检查不够。
- pooled 与 ACT 第一层保持固定；没有覆盖 encoder、typed head、bias 或第一层改变。
- 实数 margin 的稳定只限 ACT/ESCALATE raw-logit argmax，不表示概率不变，更不表示 ACT正确性、交易决策或NDU不变。

独立的数值尺度表只从缓存计算 pooled、ACT pre/hidden、channel logit，以及第一层 pooled/confidence/bias贡献的F64范数。它不是定向舍入证明，也不能仅凭权重或激活幅值认定因果缺陷或某个动作错误。

## 6. 执行边界

只启动一个有界 CPU 缓存检查器：单线程、256MiB上限、120秒、nice15。不会载入Torch或encoder、执行模型、优化、写候选、读标签或读取October/SCAN/T6。原模型捕获没有重跑。结果无论成功或失败均保存；源码、协议和输入身份在启动前固定。
