# Approximate inner gap V1 API

Python 3.12+，仅标准库；新namespace approximate_inner_gap_v1，无原生产源替换。
主要入口：
    compute_gap(value: GapInput, *, work: GapWork) -> GapResult
    record_bytes(work: GapWork) -> bytes

调用方构造GapWork(deadline_ns=..., operation_limit=128, checkpoint=None)，并在任何调用前保存输入。
有效deadline为调用方绝对monotonic期限和构造时5秒期限的较早者；它是合作式门，不是抢占监督器。
操作预算按METHOD的逻辑步骤，调用者仍负责实际CPU/内存/保存费用，不能将其视为免费操作。

GapInput字段：scope、payoff_range、epsilon、weights、value_lower、model_value_upper、
gradient_lower、gradient_upper。三个向量必须tuple；所有数值必须规范Fraction且各分子/分母<=512bit。
CallerScope为task_id/law_id/model_id/fee_id/point_id五个有界ASCII标签及u64 epoch。
这些标签仅关联调用方声明，不认证来源、不证明P0可行，也不授予执行权限。
不同P0/点/任务的值界和梯度不能拼接；任何真实费用或覆盖未知仍保持None。

成功GapResult保留原typed输入、R、每顶点原坐标/方向/所选梯度/乘积/每步累计、
首个最大顶点、S_G、未截断U0+S_G、截上端U、E=U0-L及Delta=U-L。
末final checkpoint失败时结果仅在work.provisional_result，不返回GapResult。
成功状态RETURNED、public_returns=1；失败状态FAILED、public_returns=0、原primary异常重抛。
WORK_REUSED不清除旧工作；后续调用方应创建新的独立work并显式累计自己的整体预算。

拒绝代码：INPUT_TYPE、SCOPE、SHAPE、FRACTION_TYPE、INPUT_BITS、FRACTION_CANONICAL、
M_POSITIVE、EPSILON、VALUE_RANGE、VALUE_ORDER、WEIGHT_DOMAIN、GRADIENT_ORDER、WEIGHT_SUM；
INTERMEDIATE_BITS、OPERATION_BUDGET、INCONSISTENT_SUPPORT、INCONSISTENT_GAP、WORK_TYPE、WORK_REUSED。
构造门DEADLINE_CONFIG、BUDGET_CONFIG、CHECKPOINT_CONFIG在公共compute_gap前发生。
GapDeadline是TimeoutError，code为DEADLINE；外部checkpoint异常保持原类型/traceback。
源码失败保留没有I/O；外层写入失败必须作为secondary保留，不能用记录失败替换原primary。

record_bytes(work)独立观察，最大4MiB，使用规范JSON+末LF与精确hex有理数。
它不输出任意异常str或traceback，也不收取未准入任意对象；实际封装须另留原输入/异常原件。
记录中完整数学和物理前提仍为None/DENY_ALL。原生F64、Rust count-law和P256生产入口没有自动适配。
本版不计算NDU、不创建最坏律、不求gradient、不执行下游模型。
