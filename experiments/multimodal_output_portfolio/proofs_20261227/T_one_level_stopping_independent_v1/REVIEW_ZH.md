# T 保存树停止界独立审阅

结论：所审范围内没有数学阻断。完整读取根证明、脚本、RESULT及真实 `tb2_objective/tb2_ce/actor` 接线；另外以独立的 IEEE 位译码和 Fraction 脚本，只读原保存目标词，122项全部通过。0模型、LP、codec、评分、native、新目标源或候选函数调用。

## 标量证明与费用

固定 F(y)=(1+rho)y+kappa y³，rho>0、kappa≥0，F严格递增且满射。对 A≥0 和任意有限 Z，F(y)=mu−A tanh²(Z)≤mu。若 y≤0，y≤max(0,mu/(1+rho))；若 y>0，(1+rho)y≤F(y)≤mu，仍得同一上界。因此继续净值满足

\[
Q_R\le\max(0,\mu/(1+\rho))-c_R.
\]

事件均值使用保存正权重的精确归一化：mu=(w0 v0+w1 v1)/(w0+w1)，没有等权假设，也不需要假设 Z=0 或方差1。

独立检查逐八处把实际 `current_fees[0]` 绑定到小端 F64 词 `3cdf4f8d976e823f`，用该词的精确 Fraction，而不把它等同9/1000。根的另一套参考明确使用原精确gross与规范费用：Emit9+T1=10/2000，refine18/2000。两套参考分别成立，不能混作整个机器执行图的实数外包。根外 base/setup/copy/extra 共同费没有再进入 cubic 重复扣除。

## 有限控制域

该数据只有根与四个paid终端，深度1强制输出，故子值不再包含可调整的后续actor。八处上界可覆盖zero/shared两owner×两输入×两继续动作。在更深树中，旧策略的mu不能直接当作改变后续策略后的统一上界，必须重新逆深度评价或包围子值。

归一化自由动作simplex满足 CE_pi(Q)≤max Q，Emit严格最大时唯一最优分布为纯Emit；共同正上下文权重的CE严格单调，故给出所声明有限问题的全局解。原actor仍是1/16+(13/16)softmax，纯Emit不在其有限logit可达集内。根已明确“无强制探索”的条件，没有冒称原actor参数已经可达最优。

若保留闭集floor simplex，最优取Emit7/8、其它各1/16。两继续动作至少落后delta>0时，其CE相对Emit至少损失

\[
\tfrac14\log(\tfrac78+\tfrac18e^{4\delta})>0.
\]

对应static规范入口再省1/2000；要实际选择该入口，需显式Stop/bypass在费用发生前决策，不能静默放开旧floor或计费。

## 必须保留的边界

根文稿已将原保存raw log-mass与归一化动作law分开；本审没有把原F64 actor改写或重算。既不把action CE当均值，也不把外部路径CE等同recursive NDU。

这是目标派生的开发oracle，不是已部署的无标签critic。`deployment_uses_targets=false`不能读成该oracle从未用过目标派生信息；正文已明确其用途。未来critic只能消费可见输入、状态、预算。

生成器、初值、readout或模态actuator改变后必须重新保全并评分全部实际可达输出，旧表的停止界不得继承。Direct投影的新正margin也不能倒改旧Directzero或这份表。新同信息/同模块/同容量Direct与完整费用比较仍是必要门，规范价不当作实测硬件成本。

来源见SOURCE_PINS.json；122项原值核对见SAVED_VALUE_REVIEW.json。这是事后只读独审，stage460原件完全不改。
