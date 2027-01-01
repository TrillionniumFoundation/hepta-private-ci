# 可调用接口与接线范围（V1）

新包：science_repo/fixed_law_probability_optimizer_v1。设置其science_repo为独立导入根时，旁边的finite_census_interval_v2三件为逐字依赖。reference/independent_decimal.py放在候选导入路径之外，须全部候选封存后才加载。当前没有运行这些导入。

## 输入

Problem(task_id, law_id, fee_catalog_id, label_ids, model_ids, predictions, nodes, supports)是不可变typed结构；predictions按context/model/label三轴排列。所有概率和费用使用精确Fraction，容器严格tuple。LogLeaf(context,outcome)与ChanceNode(children,probabilities)组成有序DAG。PaidSupport(mask,fees)列完整、确定、已声明可行的付费集合与逐节点费用。

输入源/真实模型/checkpoint/条件历史/收费真实性的外部身份仍由调用方绑定。代码检查轴和数学合同，不能只凭字符串ID认证物理law或恢复运行权限。默认information_scope仅为OFFLINE_FIXED_MATRIX；本版本不接收未观察的在线预测。

## 两个实际公开入口

optimize(problem, *, tolerance, max_evaluations=64, operation_limit=80000000, deadline_ns)执行有限完整支持集轮转搜索。tolerance为正Fraction且分子分母至多64bit；evaluation cap为0至64；reservation最大100000000；deadline用实际monotonic_ns域，未来最长300秒。

evaluate_at(problem, *, mask, weights, operation_limit=80000000, deadline_ns)返回给定声明face上一个真实可行点的值/梯度外包和该face的切平面上界。它不自动覆盖目录中其他face，不调用optimize。底层enclose是私有prepared-input入口，不是可绕过validate的公开权限。

optimize正常状态为GAP_REACHED、EVALUATION_LIMIT或RESERVATION_LIMIT。后两者仍给最佳已证结果；无完成点时selected/global_lower/gap为null，所有声明face仍保留0上界。过期或其他异常抛原首错，可尽力附optimizer_work及optimizer_partial。准入预算耗尽没有有效任务界，直接抛BudgetStop。

## 返回与比较

返回保存完整declared_input、profile_words、每个完成点的完整节点值/梯度、对应精确权重、每face上下界、同一点selected及global_lower/global_upper/gap。区间端点为整数除以2^256；Fraction输出用[十进制分子字符串,正分母字符串]。

同点gradient_center和gradient_error_inf只是区间的等价摘要；正式切平面使用每个坐标的有符号上下端。不得把任意float/autograd梯度放入这些字段。调用方应重新核身份、face、权重与全局max/min关系。

Work在一个public调用内跨所有face累计，保守reserved_units与旧库实际library_observed分开。库计数不重置，需隔离单线程。actual_model_invocations=0只说明本源码没有神经模型执行；额外actual_online_planning_fee和natural_calibration_error为null，execution_permission=DENY_ALL。

## 首次有限资格

fixtures.py定义20个固定Case和invoke；不在源码审查阶段调用cases。独立Decimal文件只读有效固定问题和已封存权重：evaluate(problem,mask,weights,check_deadline)及analytic_optimum(case_name,check_deadline)。它不导入候选或P256。最多20完成点参考、5解析锚，具体资源和失败保存见QUALIFICATION_PLAN。

本包交付的是最小可执行求解内核，不是新的权限/训练/运输框架。ROOT源审通过后，Runtime用既有捕获监督器绑定具体环境、输入、目录名单、最终deadline与唯一RUN；当前没有科学执行或Git ref变更。
