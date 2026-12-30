# 固定 pooled 的 ACT 实数区间界与父模型预算界

## 1. 声明与原模型接线

本文件记录在首次导出和解析计算之前已确定、并写入冻结协议 `PROTOCOL.declared.public.json` 的数学设计。协议固定三份执行源码，不包含本 Markdown 的哈希；本文件的整理与措辞更正时间由 `DOCUMENT_HISTORY.public.json` 单独记录。本文不含本阶段结果。使用先前固定索引 0、15、31 各原顺序和左移顺序的六个已保存状态。原 RESULT SHA-256 为 `ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86576511c8678bf`，私有 NPZ SHA-256 为 `7d6f31c7e956e055ae934777945b0062a64b679b60e9902dc17116b273ed42f1`。

预声明六状态 × parent/child 的 12 个固定 ACT 界，以及六状态 × first64/all256 支持的 12 个父模型预算界，共 24 个解析判定。这不是 24 个独立统计样本，不增加行情样本，不执行 encoder、PRICE 或 ACT 模块，不拟合或构造候选。

原 `laya_common.py`（SHA `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`）定义 ACT 为 Linear(772,256) → GELU → Linear(256,2)。记其权重为 \(W_0,b_0,W_2,b_2\)。原 base 中四张量是 F16；F16 到 F32 的值转换精确。这里把存储值解释为精确实数。

固定 \(h\in\mathbb R^{768}\) 为已保存 ACT 输入的前 768 维，位于原 type embedding 和可选 head 之后，不是重新计算的原始 encoder CLS。四标量原顺序为 top1 概率、top1/top2 概率差、按 \(\log k\) 归一化的熵、\(k/255\)。把前三项放宽为独立实数盒 \(s\in[0,1]^3\)，忽略合法七选项统计量之间的相关性，故该盒是数学合法统计量的超集。第四项固定为保存的 F32 位值（小端 `e1e0e03c`），不替换成精确实数 \(7/255\)。

parent 适配器只有四个 scorer 因素，没有 ACT 增量。child 的原 `MaskedActionLinear` 完整源 SHA 为 `5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb`：

\[
W_{2,\mathrm{child}}[:,0:64]=W_2[:,0:64]+BA,
\quad W_{2,\mathrm{child}}[:,64:256]=W_2[:,64:256],
\]

其中 \(A\in\mathbb R^{1\times64}\)、\(B\in\mathbb R^{2\times1}\)，比例恰为 1，无额外 alpha 或 rank 除数。本次使用精确实数 \(BA\)，不先合并成 F32 舍入矩阵；原 forward 在机器上是 base 与增量两分支求和。

## 2. 第一层的精确仿射区间

使用一基数学索引，对隐藏单元 \(i\) 写成

\[
z_i(s)=\beta_i+\sum_{j=1}^3 a_{ij}s_j,
\quad\beta_i=\sum_{r=1}^{768}W_{0,ir}h_r+b_{0,i}+W_{0,i,772}s_4,
\quad a_{ij}=W_{0,i,768+j}.
\]

源码零基切片为 `row[:768]`、`row[768:771]`、`row[771]`。于是

\[
\ell_i=\beta_i+\sum_j\min(a_{ij},0),\qquad
u_i=\beta_i+\sum_j\max(a_{ij},0)
\]

精确包含 \(z_i(s)\) 的所有盒内取值。不同单元的极值不必同时可达，后续逐单元组合仍为保守界。六状态共 1,536 个区间；每个固定 pooled 点积含 768 个乘积，总计 1,536 个此类点积。这些是整数解析运算，不是新模块 forward。

## 3. GELU 全局夹界

本文使用精确实数 \(g(x)=x\Phi(x)\)，\(\Phi\) 为标准正态分布函数，\(\phi(t)=e^{-t^2/2}/\sqrt{2\pi}\)。**GELU 不是全局单调函数**，不能把 \(g(\ell_i),g(u_i)\) 直接当作任意区间的两个极值。

令 \(t=|x|\)。由正态对称性，在正负两侧均有

\[
\operatorname{ReLU}(x)-g(x)=t\Phi(-t)\ge0.
\]

当 \(0\le t\le1\)，\(t\Phi(-t)\le t/2\le1/2\)。当 \(t\ge1\)，由 \(v\ge t\) 和 \(-\phi'(v)=v\phi(v)\) 得 Mills 积分界：

\[
t\Phi(-t)=t\int_t^\infty\phi(v)\,dv
\le\int_t^\infty v\phi(v)\,dv=\phi(t)
\le 1/\sqrt{2\pi}<1/2.
\]

故全局成立

\[
\operatorname{ReLU}(x)-1/2\le g(x)\le\operatorname{ReLU}(x).
\]

利用 ReLU 而非 GELU 的单调性，定义

\[
L_i=\max(\ell_i,0)-1/2,\qquad U_i=\max(u_i,0),
\qquad B_i=\max(|L_i|,|U_i|).
\]

则 \(L_i\le g(z_i(s))\le U_i\)，且 \(|g(z_i(s))|\le B_i\)。本次固定使用有理常数 \(1/2\)，不计算正态积分，不调用 GELU 内核，不在看到结果后紧化界。

## 4. 固定 parent / child 的 ACT 边界

对角色 \(r\in\{\mathrm{parent},\mathrm{child}\}\)，令

\[
d_i^{(r)}=W_{2,r}[0,i]-W_{2,r}[1,i],\qquad c=b_2[0]-b_2[1].
\]

原动作编号 0 是 ACT，1 是 ESCALATE。logit 差为 \(m_r(s)=c+\sum_i d_i^{(r)}g(z_i(s))\)。按系数符号选择区间端点得到

\[
\underline m_r=c+\sum_{d_i^{(r)}\ge0}d_i^{(r)}L_i
 +\sum_{d_i^{(r)}<0}d_i^{(r)}U_i
 \le m_r(s)\quad\forall s\in[0,1]^3.
\]

若精确判定 \(\underline m_r>0\)，该固定状态和 ACT 参数的实数模型在整个盒上保持 ACT logit 严格大于 ESCALATE，仅改变 PRICE 的三个数学统计量不能跨越此边界。若界为零或负，报告 `BOUND_INCONCLUSIVE`：不证明存在翻转点，也不证明模型不稳定。此界不是盒优化的精确最优值。

这不判断 ACT 标签是否正确，不授予交易许可，不证明 NDU 改善。改变 pooled、ACT 第一层、偏置、第四个标量或选项数均超出本命题。

## 5. 父模型末层预算球的充分不可达性条件

### 5.1 原预算来源

原 `model.py` SHA 为 `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`，与原 job 的源绑定相同。`norm_report` 比较各适配层有效权重与保存的 parent effective weight，使用 Frobenius 范数，不是 LoRA 因素范数。原 profile 的 per-layer limit 为 0.005，global limit 为 0.0025，ACT 支持为两行、前 64 列、rank 1。

本分析采用声明预算的实数解释

\[
\|E\|_F\le R_{\mathrm{act}}=\frac1{200}\|W_2\|_F,
\]

其中 \(E\) 是最终 ACT 有效权重相对原 parent 的总改变量。球心不是 child；原 child 已有修改不获得额外预算。

原 executable 先用 F32 运算构造 effective matrix，再用浮点范数判定。因此精确实数 \(1/200\) 球不能冒称覆盖全部 native gate 接受的机器输入。后者还需要处理 effective matrix 构造、阈值和范数的舍入边界。

### 5.2 两个预定支持与 margin 损失

支持固定为 \(S_{64}=\{0,\ldots,63\}\) 和 \(S_{256}=\{0,\ldots,255\}\)。允许 \(E\) 在两行及指定列取任意实数，放宽 rank 限制并忽略全局预算。first64 已是原 rank-one 更新的超集；all256 是更大的超集，不表示当前适配器能编辑全部列。固定 \(W_0,b_0,b_2,h,s_4\)。

设 \(E_0,E_1\) 为两行，则

\[
\|(E_0-E_1)_S\|_2\le\|E_0\|_2+\|E_1\|_2
\le\sqrt2\,\|E\|_F.
\]

由 Cauchy–Schwarz，对任意盒内统计量及任意球内扰动，margin 损失至多

\[
|(E_0-E_1)_S\cdot g(z(s))_S|
\le\sqrt2 R_{\mathrm{act}}\|g(z(s))_S\|_2
\le\sqrt2 R_{\mathrm{act}}\left(\sum_{i\in S}B_i^2\right)^{1/2}.
\]

因此以下是严格保持 ACT 的充分条件：

\[
\underline m_{\mathrm{parent}}>0,\qquad
\underline m_{\mathrm{parent}}^2>2R_{\mathrm{act}}^2\sum_{i\in S}B_i^2.
\]

必须先检查正号，不能把负下界的平方当作证明。条件通过就在固定上游的声明实数预算超集中排除翻转；不通过只有“不确定”。不搜索新支持、调整预算、换样本或紧化界后重跑。

## 6. 二进制精确整数尺度

设 \(Q=149\)。任意有限 F32/F16 存储值均精确表示为 \(v/2^Q\)，其中 \(v\) 为整数。代码解码原始 IEEE 位模式，拒绝 NaN 和无穷值；正负零均对应实数 0。Python 整数无固定字长溢出。

| 量 | 分母 |
| --- | --- |
| 原始 F16/F32 权重、偏置、pooled、\(s_4\) | \(2^Q\) |
| \(z_i,\ell_i,u_i,L_i,U_i,B_i\) | \(2^{2Q}\) |
| parent/child 精确有效末层权重及行差 | \(2^{2Q}\) |
| margin 下界 \(\underline m=M/2^{4Q}\) | \(2^{596}\) |
| parent 范数平方 \(\|W_2\|_F^2=N/2^{2Q}\) | \(2^{298}\) |
| 隐藏上界平方和 \(\sum_{i\in S}B_i^2=H/2^{4Q}\) | \(2^{596}\) |

child 的 \(BA\) 在 \(2^{2Q}\) 尺度精确相乘；parent 权重左移 \(Q\) 位与之相加。末层偏置差左移 \(3Q\) 位进入 margin 的 \(2^{4Q}\) 尺度。第一层偏置与盒宽度的单位系数也明确左移对齐，不做舍入。

预算平方是 \(R_{\mathrm{act}}^2=N/(40000\,2^{2Q})\)。清除正分母后的严格条件恰为

\[
M>0,\qquad 40000M^2>2NH\,2^{2Q}.
\]

代码使用 `40000*M*M > (2*N*H) << (2*Q)` 并独立要求 `M>0`，不使用平方根或浮点容差。公开十进制仅供阅读，向下舍入且不参与判定；决策依赖整数，私有逐单元见证保留全部区间整数。

## 7. 输入、执行和结论边界

四个 base ACT 张量共 396,804 字节，child 两因素共 264 字节，总计 397,068 字节。先流式校验 pocket4 原始 base 完整 SHA，只复制这六张量和少量已绑定源码/元数据，不下载或复制整个 base/tokenizer。解析阶段只读取保存的六个 child ACT 输入，其输入、pooled 与标量位模式逐一绑定原 RESULT 和协议。

两阶段各限制 512 MiB、单 CPU 配额及单核亲和、nice 15、180 秒，使用 Python 3.14.4 标准库并拒绝网络连接，各最多执行一次。输入、资源或计算失败保留原回执，非正界保留原值。

上述数学域不是原生 FP32 的全域误差证明：机器 GELU、矩阵乘法、两分支求和与 softmax/熵可有舍入；数学统计量盒也不自动容纳一切机器边界值。结论只对六个固定 pooled 和声明实数预算成立，不移用旧 32 行历史 h1 的可达性界，不称新 holdout、收益改善或已部署修复。
