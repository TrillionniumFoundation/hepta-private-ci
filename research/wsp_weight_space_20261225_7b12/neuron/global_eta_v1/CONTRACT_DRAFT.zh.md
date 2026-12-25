# 后继真实世界 global-eta oracle 草案

本草案不改变正在执行的full-horizon v3。先等其12例全部验收或明确失败，再冻结新任务和源码。禁止读取新256/外部512或更换E6参数。只使用原第一开发世界、其实际初始prior和完整费用增广396节点；不把单世界结果推广到177世界pooled目标。

## 去除与eta无关的重复工作

在已导出的完整控制DAG上从root0实际prior传播一次归一化belief。对每个节点调用同一exact T及原branch emission，保存每条边的精确条件概率；相同后继从任意父路径进入时，其完整33维posterior必须严格相等，否则拒绝这一Markov闭包。所有节点/边沿原完整state+fee身份，不能只按scalar p合并。相同tick和完整belief的预测可缓存；failure和reset仍按原branch定义，不额外推测观测时刻。

终止节点的deadline正类概率亦保存。此后每个eta仅运行scalar max/sum Bellman，无须再做33x33矩阵乘法。概率为零的分支保留零质量语义，不除以零；不能把不可达节点的任意posterior冒称已验证。全部闭包仍是原learned checkpoint字精确归一化参考，不声称与旧F64路径逐字同law。

## 单世界全eta目标

原396费用节点有92种精确fee，其合法STOP/PUT/CALL损失原子并集至多276个。以精确Fraction排序和去重，验证每个终止收益都由该集合覆盖，不能按显示小数合并。对每个eta执行完整scalar DP，使用gamma=1/4、alpha=19/20、lambda=5、含终止调用c=1/100；固定严格tie次序0至5。

取最大 F_eta-gamma*eta。选择必须在全部预先固定eta求完后发生；失败只能给已完成候选的下界，不能称全局最优。对最后选定策略枚举root精确PMF，直接重算mean、pooled CVaR、calls、J，验证J等于所报全eta最大值。固定旧eta的策略、原E6保存动作策略和全STOP是事先固定比较项，不据结果追加其他候选或参数。

复用v3 root0实际历史prior的全部5个动作Fraction hash作为固定eta回归；新的概率闭包/DP工作量与缓存构建全部计账。参数/图/参考PMF保留私有，发表源码、完整hash和聚合结果。

## 三硬预算、NDU接受门与结论限制

当前四项验收明确为mean不降、CVaR不升、calls不增、J严格提高，即三硬预算加NDU接受门。oracle直接接受非负拉格朗日乘子并编辑全部终止效用和即时动作费用：mean权重1+u、hinge权重(γ+v)/(1−α)、调用成本c+w。Continuation始终保持同一效用单位。标量最优定价不代表预算LP已解；任意不符合mean/risk/calls硬预算的无约束最优策略不能晋升。

代码保留可选资源项z*k(node,action)，仅供未来显式定义了成本的额外研究，不加入本次验收。它必须有明确执行profile与可复核成本单位；生产价格仍unknown。若使用静态算术上界作为代理，必须明说优化的是这个代理，不把它的对偶界直接当实际物理费用问题上界。下一占用LP需要另冻结三硬预算、相同历史策略、完整eta覆盖和可复核原始/对偶证书。当前草案不授权凭空填价格或把额外资源预算自动标为已闭合。
