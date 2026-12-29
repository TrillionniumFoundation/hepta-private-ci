# theta-theory main 增量核对：HCSN 相关范围

日期：2026-12-29。原审计锚点为 `787f82f0da061dcf0d4fec34ce8143e9784610d1`；本轮查询到的 main 为 `1c59a8abd79bb15aca9ca67fa77937a5d9a1306f`。GitHub compare 返回 ahead 19、behind 0、19 个提交、82 个变更路径。本说明只核对 HCSN 已使用依赖的身份及明确相关的记忆近似增量；没有把 82 个路径全部作语义审计，也没有再次执行这些新文稿对应的实验。

来源：[固定区间 compare](https://github.com/TrillionniumFoundation/theta-theory/compare/787f82f0da061dcf0d4fec34ce8143e9784610d1...1c59a8abd79bb15aca9ca67fa77937a5d9a1306f)。以下新结果均指作者在这个固定提交的文稿中提出的结果，不等同于本轮独立证明复核或浮点资格认证。后续 main 如继续前进，不改变本说明的锚点。

## 1. 当前实现直接依赖未变

在新旧提交核对下列 blob 身份，四者相同。没有因此修改当前 HCSN 记忆实现、已运行资格结果或原 theta/PFT 报告。

| 仓库内路径 | 两端相同的 Git blob SHA |
|---|---|
| `program/clock-audit-20261228-1173/geometry/reciprocal-mode-count.zh.md` | `17421aa1315e6f5e8e05d8263c1574e5f0bae2c9` |
| `program/clock-audit-20261228-1173/geometry/check_reciprocal_modes.py` | `a4423448cd94ab2749ef59713330540ffea92dfa` |
| `program/clock-and-generator-20261219/reciprocal-history-range-and-minimal-realization.md` | `ac947121c60e50357a510a6f30263399b23a4e21` |
| `program/clock-audit-20261228-1173/doob-clock.zh.md` | `56af85e0826bc7fba9e77869443f8f5c1441d8b6` |

这支持保留旧实现的来源标识；它不能单独证明新增文稿全部正确。该比较没有显示原有上述时钟/正谱依赖被更改，本轮也没有由新增文稿获得新的神经元首达/重置定理。

## 2. 与正谱记忆最直接相关的新结论

以下文稿共用核

\[
r_\rho(t)=e^{\rho^2t}\operatorname{erfc}(\rho\sqrt t),\qquad \rho>0.
\]

**非均匀正谱求积。** [`reciprocal-variable-step.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-variable-step.zh.md)（blob `180c5fc7815fbaa21fc2d86000c1e7e138367d51`）把自主常系数线性/正模态类的渐近模态数细化为

\[
N_{\mathrm{lin},+}(\epsilon)
=\frac{2}{\pi^2}(L^2-L\log L)+O(L),\quad L=\log(1/\epsilon).
\]

其正权重、正衰减率的非均匀谱节点构造是后续减少状态数的候选。本标题的 variable-step 指**谱求积节点间距**，不能解读成已提供新的神经网络时间积分步长控制器。证明中的大参数范围与常数尚不是显式的有限精度容差界；本轮没有移植该新构造，原保守构造的明确误差预算与浮点验收仍须保留。

**连续状态的下界适用合同。** [`reciprocal-continuous-state.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-continuous-state.zh.md)（blob `a4d3741df05c2d67809f1d2f658b7e62483601dd`）针对停止输入后的一次历史编码：历史是质量为 1 的非负测度，需对所有未来日期保持一致绝对误差，有限维编码在指定历史拓扑下连续。这个合同不能直接替换为一条已知衰减曲线、固定有限观察窗或不受限的无限精度不连续编码。

**离线自适应编码优于固定线性谱库的第二项。** 后续 [`reciprocal-phase-space.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-phase-space.zh.md)（blob `043f52a050a38b54cf8f22247ae99eefdeb03a08`）与 [`reciprocal-adaptive-history.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-adaptive-history.zh.md)（blob `a75f02034dd9a7d140cc7e56e3798f59b6c4a027`）给出该连续非线性、停止输入合同下

\[
N_{\mathrm{cont}}(\epsilon)
=\frac{2}{\pi^2}(L^2-4L\log L)+O(L).
\]

后者使用整段历史计算分箱质量，再让谱采样位置依赖这些质量。作者明确保留一个关键限制：尚未构造仅凭同维旧状态、在任意持续输入下自主更新新采样状态的在线算法。因此可把该结果用于离线历史检查点压缩研究，或作为在线连续状态系统的必要下界；不能宣称同样小的在线 HCSN 记忆库已经获得。较早 phase-space 稿留下的离线第二项间隙，须按后续 adaptive 稿更新，不能仍把它报告为该离线合同的待解问题。

[`review-reciprocal-adaptive.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/review-reciprocal-adaptive.zh.md)（blob `be880bf5ec238027396abb187d26eee989cbfc69`）进一步使用弱连续编码和一致范数连续解码，解码输出可选为合法历史未来曲线的凸组合。文稿也明确：解码表长度没有计入状态维数，任意时间分割下精确相容的在线更新仍未获得。这两项成本不可省略。

## 3. 有限比特与时钟范围：只读取了相关引言

[`reciprocal-cover-entropy.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-cover-entropy.zh.md)（blob `76fe1f8d54b48c2f797c698f94d3ee0779f0ada0`，读取前 28 行）和 [`reciprocal-entropy-second.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/geometry/reciprocal-entropy-second.zh.md)（blob `4869848fa4b2f34825089e11943be7b30726333a`，读取前 34 行）区分一次性历史压缩的覆盖熵与无限精度状态维数。本文不审计这两份全文的证明，也不把其离线比特预算用作在线每步量化误差或 HCSN 实测显存的结论。

[`control/clock-posterior-hjb.zh.md`](https://github.com/TrillionniumFoundation/theta-theory/blob/1c59a8abd79bb15aca9ca67fa77937a5d9a1306f/program/clock-audit-20261228-1173/control/clock-posterior-hjb.zh.md)（blob `0aa64ff9ab48409859dc0677ef8f86c73c84d3d8`，只读取前 28 行的合同）使用对控制外生的时钟，且风险聚合参数是另行选择的偏好。其引言不能支持“时间变换自动唯一选定风险聚合器”。若 HCSN 输入或可学习参数影响时钟，仍须显式保留这种依赖并求导；本文没有把其原机械观测设定移植成神经元识别算法。

## 4. 对本次 HCSN 结论的影响

当前实测正指数库仍有用途：每个模态可精确步进，正性可检查，给定的误差和参数域可独立验证。新文稿没有使原核卷积自动变成单位 DC 增益的低通。`dq_j=-ω_j q_j dt+u dt` 对应原指数核；`dq_j=ω_j(u-q_j)dt` 的单位增益低通对应另一脉冲响应。尤其原 `rρ(t)` 尾部不属于 L1，有限时域/输入质量合同仍不可删除。

新增结果提升了可研究的压缩精度，未改变本轮 renewal、边界可微性、保存集合可识别性、测试集验收或 HIA 数值语义的门槛；也没有新增基础模型预训练胜出、免监督知识写入或完全替代梯度训练的证据。下一项合理实现工作是给非均匀正谱构造补有限常数与独立参考积分验证；离线 adaptive 构造必须先补在线状态更新与精度成本，才能作为同等合同的循环神经状态替代物。
