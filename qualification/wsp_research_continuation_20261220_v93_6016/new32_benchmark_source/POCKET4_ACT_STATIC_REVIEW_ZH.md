# ACT 二分类末层与表示漂移：独立静态复核

本复核只读源码和推导，没有运行数值诊断、模型、梯度或新候选。原 exact_act40_radius_v1.py 绑定 SHA1292b734d301cd7aa3ee0d7fa0769053d7fa87568c931b647c7d3f4e876a25c4；原 resident_model_source.py 为4248B / 5d4c0dc65fd5b765f4f01e949220854a352ef5cb2e984e5551d2470ec4f34cdb。

## 1. 二分类 contrast 的最小末层范数

对任意 \(\delta v\in\mathbb R^{64}\)，若两行变化满足
\(\Delta U_0-\Delta U_1=\delta v\)，令
\(a=(\Delta U_0+\Delta U_1)/2\)，则

\[
\|\Delta U\|_F^2
=\|a+\delta v/2\|^2+\|a-\delta v/2\|^2
=2\|a\|^2+\|\delta v\|^2/2.
\]

最小值为 \(\|\delta v\|^2/2\)，由
\(\Delta U=[\delta v/2;-\delta v/2]\) 达到，秩至多1；零向量时秩0。因此理想实数上的二分类 contrast 不需要秩2。这里证明的是围绕既定父参数的**变化矩阵**。把任意最终两行重新中心化到秩1虽保持理想 contrast，却可能额外删除父公共行分量，不能把该删除的成本当成0，也不能直接推广到含舍入的内核等价。

## 2. 固定 hidden 的末层半径证书

令完整父末层 \(W\in\mathbb R^{2\times256}\)、偏置和保存 hidden \(z\) 固定；只允许前64列 \(S\) 发生 \(\Delta W\)，且
\(\|\Delta W\|_F\le\rho=.005\|W\|_F\)。
target-vs-other margin 的变化是

\[
\langle \Delta W,(e_t-e_o)z_S^\top\rangle_F.
\]

其最大值恰为 \(\sqrt2\rho\|z_S\|\)，非零时由沿该 rank1 矩阵的更新达到。若原 target margin \(m<0\) 且
\(m^2>2\rho^2\|z_S\|^2\)，即使放松其他约束也不能把它推到0。等号仅能到达tie；first-index规则可能仍不满足target1。\(z_S=0\) 时改善为0，必须单独处理。

此为单行必要条件；任一行违反即可排除同时修复全部行，但所有单行通过不推出存在共同更新。把支持扩大到256列给更宽的放松；即使这个放松失败，也仍只是相同父中心和固定hidden上的理想实数结论。

源码的有限F32字到 \(2^{-149}\) 整数解码、bias乘相同比例后以 \(2^{-298}\) 表示margin、比较中的 \(2^{-596}\) 消去和所需相对半径平方均一致。完整父层范数用全部2×256字，支持hidden范数按64/256分别处理；不是用2×64父子矩阵范数偷换预算中心。

## 3. ACT 标签与中心语义

ACT target来自另一条七分类 PRICE 任务：answer_targets把 frozen_parent_logits.argmax(-1) 与 true_labels 的不等比较转为二分类 target。PRICE父预测正确对应ACT0，否则对应ACT1/ESCALATE。该映射不依赖当前两分类 action_logits 预测是什么。

我最初的通信把 parent_correct 误读成两分类ACT是否正确，从而错误声称重建target依赖“捕获ACT全0”；根节点纠正后，本说明已以实际 resident_model_source.py 定义复核。全ACT0只是捕获输出事实，不能作为标签映射的必要前提。原数值源码与结果没有因此改动或重跑。

实际诊断的中心是归档 parent/base anchor；hidden来自最新adapter。最新有效末层不必等于anchor。不得把围绕parent的必要半径改称围绕current-effective的不可修证书。捕获分类/标签、anchor在保存hidden上的实数分类以及最新有效参数身份必须分别报告。根节点独立核定的anchor/captured分类一致性是额外固定输入证据，不是代替这一中心区分。

## 4. 上游 hidden 漂移的 after-only 推论

对 \(c=U_1-U_0\)、固定bias、原margin \(m\)，设末层contrast变化为 \(e\)、hidden变化为 \(d\)。在同一父中心预算下 \(\|e\|\le\sqrt2\rho\)，且

\[
m'-m=e^\top z_S+(c+e)^\top d.
\]

因此

\[
|m'-m|\le \sqrt2\rho\|z_S\|
 +(\|c\|+\sqrt2\rho)\|d\|.
\]

只要分母正，为改变anchor在该hidden上的理想分类必须有

\[
\|d\|\ge
\frac{[|m|-\sqrt2\rho\|z_S\|]_+}
{\|c\|+\sqrt2\rho}.
\]

保留了 \(e^\top d\) 交叉项，未把共同改变末层与hidden错误地当成独立一阶项。该界允许任意hidden变化，放松了上游可实现性、其他保护和共同参数约束，所以不是可行编辑方案，也不是上游参数范数下界。

derive_upstream_drift_v1.py 的平方根区间使用
\(n=\lfloor\sqrt{\lfloor q2^{160}\rfloor}\rfloor\)、
\([n/2^{80},(n+1)/2^{80}]\)，遇精确平方收紧上界。逐次验证平方包围关系是正确的。分子减去改善项的上界、分母及full-hidden范数使用上界，得到保守的非负有理下界。显示float不参与判定。

其40行输出针对“改变anchor分类”的下界，不能把本来target已正确的20行也说成需要修复；修复错误行仍依赖绑定的anchor/target关系。5秒检查位于逐行循环内，最后重读/序列化/fsync不被同一检查完全覆盖；这是合作门，外层7秒和kill grace另计。根节点已明确会按真实through-fsync和CPU结果验收，未把合作门冒称全程硬墙钟。

## 5. 结论范围

以上静态复核支持固定输入、固定bias、原parent半径和理想实数条件下的必要界。它们不证明机器F32所有内核不可能、不构造联合可行修复、不证明未见数据或真实市场收益，也没有恢复或修改Pocket4正在运行的有效参数。

