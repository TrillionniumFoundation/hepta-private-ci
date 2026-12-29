# 后续固定树完整 NDU / 控制选择差距：只设计，不求值

状态：**SOURCE_ONLY / NOT_EXECUTED**。本轮只提交下面的输入与计算合同；没有执行新 oracle、max-action 诊断、CE/exp/log/tanh、模型或评分。当前科学负结果保持不变。

## 固定什么

唯一输入是新七行 G/R/S 已成功保存的原件：G source `1c91743e…`、S source `b5d505ca…`，Joint actuator `8b284794c1c8dfa695d65aabf4cf837ec9cb4c802b93410217d0f7a723f394dd`，Direct actuator `ee6bd49d86a8bdc4afcd0d2b44678d0820d1cda443d661fdd7eef1ea6a9c1db8`，旧 physical base/kernel、全部输出、目标评分、四二原子事件 law、条件状态、C0 系数及所有费用均固定。Context alpha 保留 4×1/8 + 3×1/6。

该表的实际结构是每行一个五动作 root：Stop 或四种付费 modality，每个 continuation 有两个已生成条件叶子；每个 physical endpoint 内有 16 微步。它不是旧 21 条路径树，不包含第二次高层观察或任意新生成动作。对未生成的状态、下一轮候选、其他输入没有外推。

## 首先关闭真实缺字段

已有 `SCORING_RETURN.json` 足以完整读取 5 个 actual Q、4 个原 C0 return、9 个 external 净叶子值、完整原 log_policy，以及各项费用。精确原 pi5 和可见 critic 的 Qhat5 应分别来自 G `policy_return` 与 `critic_return`。前者另有 G RESULT `closure.predictions[e].joint.policy_words` 小投影；后者须按 G 已保存 `row_receipt` 取 `new7.complete_candidate_row`。不重新 forward、不从 log 反推后冒称 pi 原字、不把事后 actual Q 当 critic 预测。

应写一个全原件只读提取器，输出每行 `{alpha, original_pi, original_log_pi, allowed, inverse_temperature, Qhat, actual_Q, four_original_C0_steps, fees, exact_leaf_nets}` 及其完整 frame/manifest 身份。若本地缺少原 Qhat，就明确输出 NOT_AVAILABLE 并不做 critic 误差诊断，不能填计算出的代用品。该提取器及执行源仍需根单独冻结后授权；本交接不启动。

## 两种真实目标必须分开

对当前保存的 action 数值 Q 与规范化概率 pi、eta=4，action 风险算子是

\[
 C_4(\pi,Q)=-\tfrac14\log\sum_{a\in A}\pi_a e^{-4Q_a}.
\]

当前递归值是 `C4(pi, Q) - critic_fee`，其中四个 continuation Q 已含原 C0、后置 current/dynamic-root 费用。用新 pi 比较时，不能同时再改变这些 C0 条件分布、系数、子值或价格。

另一个 external CE 直接对九个已扣全费叶子与 pi×event law 求值，没有经过 C0。它是这次预注册跨候选主指标。**九叶的逐点最大值/菜单 external 上界不能替代完整递归 NDU 的最优控制值。** 同样，两个正的 paid leaf 不能直接说明相应 C0 action Q 超过 Stop。

## 固定表的控制放宽上界

若仅放宽 root 控制为相同可行动作上的**闭单纯形**，对所有 eta>0 有

\[
 C_\eta(\pi,Q)\le\max_{a\in A}Q_a.
\]

证明是每个 `exp(-eta Q_a)` 不小于 `exp(-eta max Q)`，取正权和与负对数。闭单纯形允许把质量放在达到最大值的动作，故该放宽可达。若要求所有 active 动作严格正，只能一般说 supremum；若坚持当前 bounded critic、温度≤4 的参数族，更不能把闭单纯形上界写成该族的可达最优。此 theorem 不需要求值，但对当前七行实际的最大动作、差距和最优值，**本轮均未计算**。

七个 root 被允许分别事后选策略时，再由外层 context CE 的坐标单调性得到固定表的乐观 overall 上界。它用了已知评分，属于事后 oracle，而非免费可部署识别器；也不证明共享 NN 能实现七个独立最优动作。

应分别报告：

- 实际冻结 prior 的完整 NDU（原值）；
- 同一 Joint 表上只放宽 root pi 的 NDU oracle，上界仍收该控制路径的 critic 费；
- 同一 Joint checkpoint 的固定 static15 bypass，明确免 critic，并与 routed Stop 分开；
- 独立 Direct checkpoint 的固定 mask15 原值，不能用 Joint 的菜单上界替它；
- 仅固定表可选 menu / leaf 上界，标明与 NDU objective 不同。

上述任一新诊断都不修改实际 checkpoint、训练结果、样本、主指标或目标使用历史。禁止按诊断结果回头把新候选称为目标前冻结。

## raw-log 词与实数 oracle 的比较合同

实际 S 的 `routing_log_words`、context log words 来自保存的 F64。若严格把它们当实数 `ell_a`，对应质量 `W=sum(exp(ell_a))` 未必精确等于 1。写成归一化 prior 时，该局部 action CE 有偏移 `-log(W)/eta`。只有同一局部位置的同一原质量偏移才能直接抵消，不能把它跨过非线性 C0 当全根平移。

因此后续有两种明确口径：一是原 machine F64 行为的诊断，完整保留原 primitive/返回身份、不冒充证明；二是将原 words 解释为实数，采用独立 outward interval 给质量与 C0/CE 误差，用已审同层误差合同给 rigorous bound。当前外部 80 位 Decimal RESULT 只是数值交叉比较，不提供这个 outward certificate。本轮不把它的菜单上界挪用成新 NDU 证书。

## 可能分解与所需证据

有了原 Qhat 与 prior，可以在相同合法支持/同费用下分开检查：预测误差 `Qhat - actual_Q`；固定温度映射对 actual_Q 的选择差距；以及允许全单纯形时的放宽差距。后一项不是训练全局最优，更不是生成器改进收益。

如果所有真实 C0 action Q 在费用后均不优于 Stop，应保留这一**新表、当前风险模型**下的结论，而不是拿旧 N2 结论代替。如果有较好 action 而 prior 没利用，可定位控制选择问题；仍需独立可见信号、容量和训练预算才能提出可部署修复。两种情况均不得省略独立 Direct 对照。

本轮仅建议后续最小只读预算：固定 7 行、4×7 原 C0、5×7 Q、9×7 叶子、两个 checkpoint 与旧冻结 source；先完成全身份与字段校验，再单独预注册所用归一化/误差口径和计算次数。没有建议额外模型或目标调用。
