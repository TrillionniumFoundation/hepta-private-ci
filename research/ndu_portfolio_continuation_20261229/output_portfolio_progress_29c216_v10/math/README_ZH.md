# Q4 gamma1 联合策略—参数有限参考实验（SOURCE ONLY）

在固定父gamma1物理/费用目标上，对13θ完整计算最优包围与展示策略的独立own值，不沿用原fixed策略排序。每点全部状态、动作、风险见证、own children、冻结策略moment JVP及q/ψ reverse均保存。参数门比较candidate feasible lower与baseline optimal upper；没有参数证书时允许独立严格的基点policy-only改善，否则HOLD。

入口jp_suite.produce+jp_negatives.produce；独立保存jpr_main.verify+jpr_negatives.verify。执行由独立新owner提供，作者不运行。THEORY、IMPLEMENTATION_CONTRACT、RESOURCE_CONTRACT、NEGATIVE_RELATIONS给完整声明域。PARENT_BYTE_MAP和provenance保全父原字；16继承件不改，两个direction适配仅接受完整已重评可行策略并绑定身份。

STATE_BEFORE是本次参考比较θ0/原fixed策略，不是项目部署状态。提交只改变本次reference state文件，不写权重。全部actual=null/root flags=false。固定13点最优不是连续θ全局最优；历史查表不是神经actor表示性证明；梯度只对每点冻结policy，除非全状态strict margin另外成立。
