# 实际 Parent Profile 约束内的输出行修复诊断

实际 checkpoint 实验已完成，四个候选通过落盘后的完整 profile 复核。每个固定目标下，解析信赖域解与 4,096 步投影梯度产生逐字节相同的 safetensors。两种方法均未改变 935 条旧缓存中的任何 raw PRICE argmax；C/F 的 NLL 小幅下降，但命中数仍为 5/208 与 17/426。它说明当前固定表示、仅 A3 的实际预算限制，不能据此宣称 Hepta Neuron 的端到端收益改善。

## 已固定的实验

沿用已打开的 R18 935 条历史隐藏状态和原标签列，只用原 B 的 200 个有效标签拟合；C/F 均是旧诊断，不能称为新 holdout。固定 m=1、4，各自对比 SVD 信赖域解和原来的 4,096 步全批量加速投影梯度。四项全部报告，没有利用 C/F 选择方法。没有读取 October 数据。

预算参照 actual configured-parent 的完整 F32 merged 权重矩阵。固定其他层后，输出行半径取每层 .005 与全局 .0025 剩余预算的交集。不可把 source 当球心，也不可把 LoRA BA 的范数当完整父矩阵的分母。本例每层限制生效，半径为 0.0020821878778443555；全局剩余半径为 0.04860812160162112。求解只用预先锁定的 1e-4 内缩；落盘一次后通过精确 dyadic 整数检查及独立进程的实际 pinned Torch norm_report，没有事后调整阈值。

几何证明的预算集合另有明确边界：冻结 LOCK.serialization 要求精确有理 1/200、1/400 的整数检查。实际 trainer 使用 F64 归约、除法、平方根和 Python 浮点阈值，其纯浮点接受边界可能略不同，本轮未证明该集合被精确球覆盖。因此 804/802 计数和 30/32 上界仅针对附加精确准入族；四个实测候选同时通过两套检查。详见 BUDGET_BOUNDARY_SCOPE.md。

只改源 safetensors 中 model.scorer.3.A 的 768 个 F32 元素，B3、其他参数、header 和 offsets 不变。预定 analytic m=1 作为后续私有 native apply/reverse 对象，不按 C/F 结果选择。完整 profile 通过、私有预览通过和生产准入是不同结论；本实验的 production_eligible 仍为 false。

## 证据文件

- LOCK.json：冻结目标、旧数据范围、预算、算法、停止预算及回滚边界。
- profile_capture.py：从已 pin 源码 AST 提取实际 RowLoRA、ACT wrapper 和 norm_report；捕获完整父矩阵，并独立复核候选 F32 输出词及三层 n/d。
- solve.py：两种固定求解器、一次 F32 落盘、完整 profile 守卫、935×21 类对 Cauchy 诊断。
- execute.py：独立输出目录中的串行 capture → solve → verify，没有修改训练或交易。
- MATHEMATICS.md：球心修正、名义球与内缩球 gap、精确整数几何及有限精度条件。
- test_math.py / test_math.txt：原先通过的 5 个小型数学测试，与本次真实 checkpoint 结果分别保存。
- actual_result.json：82,639 字节正式聚合，SHA256 dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55；包含真实质量、两求解器对照、exact norms 与独立 pinned profile 复核。
- DERIVED_GEOMETRY.json：由已有聚合和集合包含推导的 804/804 与 802/804 两种不可修复计数，没有追加拟合或 forward。
- RESULTS_ZH.md：结果解释、时间口径及适用范围。
- COMPLETION_RECEIPT.json / execution_status.json / EXECUTION_RECOVERY.json：唯一幂等身份、四次历史响应超时、第五次同身份成功调和与完整 artifact readback。

Cauchy 结论只涉及固定 source H 和 A3 这一族中的 raw PRICE logit argmax，不表示 softmax 概率完全不变，不覆盖 ACT/ESCALATE、NDU、全模型校准或实盘收益。有限精度扩展明确条件于 RN-even、渐进下溢及防 overflow 的锁定 CPU 八 lane 算术；underflow 探测没有证明舍入模式，也不能外推未验证的 GPU/FMA/TF32 路径。

## 执行恢复历史

前四次正式响应超时的历史保留，它们不代表四次已确认的计算执行。第五次逐字复用同一 key、argv、stdin 与资源字段的调和返回 reused=true、retried_launch=false；既有作业为 succeeded、exit_code=0，输出完整且持久。正式 job 为 1a2784d229d-10ced-1c97f，request digest 为 67d32aa6d379bb8b8e156b3946d416399f399632c7b30fd721d445de350bff05。

原私有请求继续保留，公开仓库只保存其 SHA 与去路径回执。无需重新启动任何实验。候选和逐行几何留在私有目录；公开文件不含原始权重、activation 或 actual_output_bits。
