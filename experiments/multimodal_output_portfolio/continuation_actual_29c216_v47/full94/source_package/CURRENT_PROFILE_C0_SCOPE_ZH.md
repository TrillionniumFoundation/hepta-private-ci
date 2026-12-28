# 当前父 profile 的 C0 正性范围

本页把冻结理论 snapshot 中的一般固定两原子公式，与本 full94 实际继承的合法 profile 分开；不修改五份 snapshot 原字，不增加未执行的科学门，也不宣称本包已有实际端点。

## 已有源码门

原 `ndu_weighted_driver.Coefficients` 限制 rho∈[.05,.125]、kappa∈[.02,.0625]、A∈[.10,.25]。`ContinuationBox.check` 对原 binary64 端点和 A 作精确 Fraction 比较，要求 `1−2*A*(upper−lower)>0`。原 native adapter 强制 continuation box 是(-.35,1.0)，概率p∈[1/16,15/16]、q为实际`1.0−p`词，increments为实际两次sqrt所产生的词；forward保持原完整native算子，未强制C=1。

`modal_native_adapter.pullback` 对每个已返回的实际 child 检查有限性：bar非零时每个child/bar必须严格为正，bar为零时children必须严格为零。此门失败就拒绝完整反向。因而不能把一般扩展域的负child敏感度反例写成当前已准入八个C0的实际现象，也不能在full94失败前预填其发生。

另外，原 `modal_error_contract.whole_box` 提供固定law/increments、共同child盒的精确有理充分门 `min(w)*dx²−2*A*width>0`，通过时返回整个盒的收缩界 `1/(1+rho_min)`。这里明确它是现成的条件证明接口；本新outer没有额外调用它，不把“源码中存在函数”当成本次实际已评估全部输入。任何严格whole-box证据须绑定该次实际词或另一个真实有效证明。

## 实数模型与实际词的区别

若在理想实数标准化Bernoulli模型中q=1−p，increments=(-sqrt(p/q),sqrt(q/p))，则dx²=1/(pq)，`min(p,q)*dx²=1/max(p,q)≥1`。原A≤1/4且box宽度小于11/8，故`2*A*width<11/16<1`，从而上述共同盒充分门严格成立。此解析计算不把实际binary64 sqrt/归一/反向的全部舍入误差当作已封闭；现有runtime的原词/正性/残差检查仍必须保留。

## 对非零方向论证的影响

本受限bias族的状态、outer policy/law、固定偏好及费用不随bias改变，由结构性不变证明约束。context/action CE的payoff伴随非负；当前成功反向还通过上述原child正性门。因此一般公式中“C0未满足单调条件时可能负伴随”只用于另行扩展的参数/域，不能用来解释当前profile的未观测结果。

非负伴随仍不消除共享bias的跨叶抵消、零terminal信号、box投影或有限F64落点。两个互补94类叶、同正伴随的零总梯度反例完全在非负伴随范围内；本包保留完整before/after及一次固定提案来判定其实际情况，不新增“当前存在非单调C0”的blocker。

实际源码的完整pin在 `metadata/CURRENT_PROFILE_C0_SOURCE_PINS.json`。本页仅源审与手工证明，0函数/区间/native调用。
