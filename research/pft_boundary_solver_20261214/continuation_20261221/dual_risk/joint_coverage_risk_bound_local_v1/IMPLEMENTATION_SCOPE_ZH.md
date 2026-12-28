# 本轮实现范围与字段解释

`path_loss_gradient` 在本轮只用于已冻结的 `.95`、`.951` 高概率锚点，不提供任意大有限 logits 的通用 CE API 保证。它对目标相对 logits 直接取 exp，再用 log1p 保留高概率端精度。当前两个锚点的完整路径概率至少为 `.95`，每个条件概率也至少为 `.95`，所以非目标相对项均为负值，不存在正向 exp 溢出。若以后扩展到一般 logits，应增加稳定的 max-shift 分支并重新验证；本轮不作该扩展。

结果中的 `geometry.covariance_objective_changed=false` 表示“已指定的联合风险矩阵没有被修改”，等价于更明确的名称 `specified_joint_risk_metric_changed=false`。本轮新研究目标在协议中明确是 `J=Rold+Rexposed64`；该字段不表示仍在优化上一轮的参数能量 `E=0.5||U||²`。没有加 ridge/jitter，没有对联合风险矩阵作替换。

本说明追加于已结束运行之后，保留三份执行源码、原协议、结果、验证日志及其散列不变。当前切面下界远超必要联合预算，独立小维验证已完成，不再扩大 API、追加候选拟合或扩展可选测试。
