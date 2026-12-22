# 风险增广物理时钟：固定源与一次资格合同

本次补充承接端到端SPEC与独立物理时钟理论；先发布源，再执行一次小型精确资格。没有新增模型训练或云任务。

## 已固定内容

- THEORY_ZH.md：条件有界鞅提升、完整混合生成元、光滑验证、熵型消元及可行域边界。
- INDEPENDENT_REVIEW_ZH.md：独立手工推导、具体反例及范围核对。
- check_physical_clock_risk.py：仅使用Python标准库Fraction；解释器固定Python 3.14.4。
- 预声明22个案例、预计152项检查、12个反例/明确拒绝、51个平方分配网格点。结果及实际数量须待原作业完整退出后读取。

## 资格解释

有限树的物理概率、终端支配、鞅条件、完整二次配方和有限网格边界使用精确有理数。没有模拟Brownian、求解PDE或评测真实多模态质量。
initial-D与非零下边界案例用于揭示无条件均值或恒定预算的不足；A>=0的局部消元被明确拒绝，包括平坦非唯一情形。
above_bound案例是构造函数输入域拒绝；真实z>M固定hinge约束仍为冗余。STOP反例显式采用(cost-0)+损失，不把所有任务的费用自动等同风险。
理论中校准世界改变eta的7/5混合反例和连续边界公式为手工推导，不计入本次Python资格案例。

## 唯一执行与留存

经Git固定提交全文回读后，用ROG既有Python的-I -S -B -直接执行已发布完整stdin。H原作业使用稳定idempotency_key、15秒上限、128MiB、100%单核配额、nice10。
不安装、不下载、不创建云作业。必须保存权威退出状态、全部stdout/stderr、工具原始身份；内部passed不替代OS退出。
失败、超时或未知按原身份留存，不修改案例后自动重跑；执行结果单独提交并引用此源提交。主工作环境离线，代码与文稿通过GitHub源对象发布。

此前固定来源：[端到端SPEC](../end_to_end_portfolio_contract_20261221/SPECIFICATION_ZH.md)、[物理时钟理论](../physical_clock_allocation_20261221/THEORY_ZH.md)、[时钟集成附录](../physical_clock_integration_20261221/APPENDIX_ZH.md)。

## 后继实际结果

该固定源的一次实际执行已经完成：22案例、152检查、12反例/预期拒绝全部通过，OS退出0。完整输出15,265 B、stderr为空，双EOF已核对。[实际结果与范围](RESULTS_ZH.md)；[原stdout](ACTUAL_STDOUT.json)；[执行收据](EXECUTION_RECEIPT.json)。上面的预声明文字作为执行前合同原样保留。
