# 保存点上界收紧：独立数学审阅

## 结论

已全文读取根稿 `root_allocation_gap_tightening_v1/THEORY_ZH.md`，2,384 B，SHA-256 `9da3331e593ed5f56deb8616659ac093e9c0d5be1faba2224596015d63a8a0c5`。在原稿明确假设和原 3dd6 模型条件下，式(1)、式(2)及取最小上界的保存验收规则均成立，**没有必须修改的数学常数或符号**。本报告没有改写原稿，没有执行 producer、checker、任何候选函数、平方根搜索、H 或新的优化。

另外静读原 3dd6 `allocation_core.py::load_model/evaluate`、`check_saved.py` 中同名 bounds/point 关系及原理论强凹部分，核对新稿所用量与保存字段；读取 CASES.json 中原 max-affine 案例。原完整包身份仍是 `3dd6aca0d67a10204e8ee3c2dc7c5b2b218785dd0325964cdcb93a8b622909cf`。本次不是对实际333点/5达标3HOLD或原运行归档的再次准入。

## 式(1)：强凹、切空间和误差

令 Δ₄={x≥0:Σx_i=1}，T={d:Σd_i=0}，所有范数的2指标准确使用通常欧几里得内积。μ>0是对整个Δ₄同一H的强凹常数下界。即便H非光滑、x位于边界，若g是H在x的合法有限超梯度，也有

\[
H(y)\le H(x)+g^T(y-x)-\tfrac\mu2\|y-x\|_2^2.
\]

证明不需要边界梯度为零：对x_t=x+t(y−x)，强凹下界与超梯度上界分别为

\[
H(x_t)\ge(1-t)H(x)+tH(y)+\tfrac\mu2t(1-t)\|y-x\|^2,
\quad H(x_t)\le H(x)+tg^T(y-x).
\]

相减、除t后令t↓0即可。因而普通 max-affine 非光滑成本也可使用同一结论，前提是取实际 active plane 的合法超梯度。

保存u≥H(x)、ĝ和e≥0需同时满足存在同一个合法g使每坐标误差≤e。对d=y−x，

\[
g^Td\le\widehat g^Td+e\|d\|_1\le(P\widehat g)^Td+2e.
\]

这里用了两可行概率向量的L1距离≤2，而P=I−11ᵀ/4是T上的正交投影。误差项是2e，不需要额外乘4，也没有遗漏必须另加的e²项。最后把真实可行差集合Δ₄−x扩大为整个T，完成平方：

\[
\sup_{d\in T}\{(P\widehat g)^Td-\mu\|d\|^2/2\}
=\|P\widehat g\|^2/(2\mu).
\]

因此式(1)是全域上界，边界点同样适用。它可以较松；“不够紧”不影响上界合法。μ为经证明的较小正下界也安全，因为分母变小仅使上界变大；μ=0时必须跳过。

### 与现有保存字段对应

| 新稿符号 | 原字段/来源 | 消费者应保持的关系 |
|---|---|---|
| x | point.alpha | 四维、非负、精确和1 |
| u | point.value[1] | 同一point的合法值区间上端 |
| ĝ | point.approximate_gradient | 原有理dyadic向量，不另选有利梯度 |
| e | point.gradient_error_inf | 原4坐标完整interval端点最大距离，不用仅区间半径替换 |
| μ | bounds.strong_concavity_lower | 同一model的全域下界；原Amax用upper端 |

原evaluate把同一active plane的精确风险梯度包含在逐坐标区间中，ĝ是该区间中点再向下dyadic取整，e包含这种取整偏差。原独立checker检查完整interval、ĝ、e、active planes与μ构造。因此这些现成字段正好适用，不需要新梯度或root搜索。新consumer仍必须绑定原checker实际成功和相同完整point原件，不能只接受一个没有来源的μ或g摘要。

## 式(2)：结构上界

这里的B≼0、C≽0、Q≽0必须是对整个R⁴的对称矩阵半定序，不是逐元素不等式，也不是仅在切空间上的界。原load_model对−B、C、Q保全全部主子式，原checker独立核之；该来源符合条件。

对每个原费用平面j和任意α∈Δ₄，二次项αᵀ(B−C)α/2≤0；Q≽0、c>0、β≥0使 cβ(1−sqrt(1+αᵀQα/c))≤0；且max_k(a_kᵀα+b_k)≥a_jᵀα+b_j。因此

\[
H(\alpha)\le k-b_j+(r-d-a_j)^T\alpha
\le k-b_j+\max_i(r_i-d_i-a_{ji}).
\]

各j都独立给出同一H*的上界，故取min_j合法。这里没有把min与max作错误交换，也不依赖平面j在保存点active。允许任一原平面，不能添加一个原模型中不存在的更有利平面。

实际冻结 `max_affine_nonsmooth` case 原数据是k=0、r=d=0、B=C=0、β=0，且首平面确为a=0,b=0，故该平面给H*≤0。此为只读取原CASE字段后的直接代数结论；没有新算α或把理论上界当成实际新consumer结果。

## 最小上界与退出标签

若原lower=L≤H*，原upper和每个新candidate U_j都≥H*，则U_new=min U_j仍≥H*，于是0≤U_new−L≤U_old−L。root所定“不变lower/最佳点、记录所有candidate及来源、精确检查非负、仅target内报告REFINED_GAP_AT_TARGET”的规则正确。负gap应拒绝并保存诊断，不能用max(0,gap)掩盖来源或算术错误。

新标签只属于该固定state/critic/law/cost的四维conditional allocation问题；它不改变原BUDGET_HOLD退出事实，不表示新优化步、共享W改善、hard codec收益或全NDU全局优化。原实际控制/归档/失败保全与后继consumer的可执行实现尚须根分别审查。

## 文字澄清与剩余范围

可将原稿 `B≤0,C≥0,Q≥0` 排版明确为Loewner `B≼0,C≽0,Q≽0`，避免逐元素误读；可在consumer合同中显式写e≥0和“四坐标属于同一合法g”。这是条件表述的澄清，原数学/源码已满足，无需为数学式另造修订。

未读尚未冻结的新consumer；没有运行保存点上界计算，未给三项HOLD预填新判定，也没有改变原source/轨迹/费用/标签。对未来实现应重点检查：每case identity；每point上界完整列举；有理解析/位长帽；active-plane与模型μ来源；原source/normal/archive闭合；全输出与失败前缀。静态数学审阅不能代替这些实现和实际读回门。
