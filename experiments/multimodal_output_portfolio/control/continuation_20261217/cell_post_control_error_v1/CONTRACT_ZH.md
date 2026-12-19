# Cell 控制调用返回后的 owner 双错误保全

## 固定范围与实际缺口

基线 843c1a7a592d7a612f7f903666ffc9a3bb44d9dc：六个前像本次正常 Git 重取，与 3ff 原字相同；新测试路径正常 404。本包独立于已应用的 F32-word Cell 接线和 Agentd scope/as_str 修复，不修改它们的文件。
真实 infer_cell_with_clock 在持久 admission 后调用 control.execute_feature_view；旧后续 queue-write、pending-read 的 ? 可丢弃原 control Err 或 Ok。batch 也存在，而且处理前成员时 remove receipt，后成员出错时已没有完整原 batch。

## 实际代码与兼容边界

新增 CellExecutionError::OwnerAfterControl，保留原 owner_error、完整原 control Result、scope/operation/model_request、原两个 clock 样本和 host queue。单次 Ok 仅变为一元素 Vec，Err 原样；batch 用 Arc 共享原完整 Vec/Err。这只能证明控制方法被调用并返回，不普遍证明 native kernel 已执行或未执行。
私有 record_returned_queue 保持原 queue-write → pending-read → operation/request/queue 一致性顺序，覆盖写 Err、读 Err、None 和不一致。该 helper 失败才包装；正常路径仍执行原 receipt/tuple/状态/membership/deadline/decide/commit 检查。
batch 对不可变原 Result 检查 membership，再克隆所选原 receipt 交旧验证器；后成员错误保留包含前成员的完整结果。多个失败成员共享同一原 Result，不拼造其他调用的观察。
CellStateOwnerV1/control traits、函数签名、journal codec/header/witness 状态机不变；compatibility infer_cell 和 recover_cell_inference 函数原字不变。仅相关原裸 owner error 改为含上下文的错误；正常路径和原 Backend 错误不变。公开 enum 增项可能要求外部 exhaustive match 更新，不声明所有外部调用者无需重编译。

## 恢复、时间与费用

错误 payload 没有 adopt/commit/recover/重派或权限入口。原 Ok receipt 可能尚未校验，不能作为可直接应用的 CellDecisionReceipt。scope/request 字段和摘要也不产生认证。
原 journal 在不确定写后仍 unhealthy/CommitUncertain；恢复必须读原 journal/witness。缺 queue 仍 None/UnmeasuredQueueCost/HOLD，拒绝 readback 和第二次执行；恢复原 queue 后只走原同请求 readback、校验与 commit。payload 不代替 owner 恢复证据。
新增内容只是同步返回值，不是独立耐久 native-result/cost journal。崩溃、OOM、进程杀死或 caller 丢弃 Err 可失去此观察；原 inference.control owner 的持久结果义务不变。
clock 仍是原 admission/dispatch 样本；single queue 是二者差，batch queue 包含原 enqueue 等待。没有新增 elapsed/CPU/RSS/模型费用量测，未知成本不补零。Arc、request 克隆和正常 batch receipt 克隆属于新增 host bookkeeping，未声称已计入真实资源费用。
不改变 fsync/ACK 后时间语义：本包不证明效果使用时仍未过期，也不把恢复时钟代替原调用成本。

## 必要未执行 fixture

新增 post_control_owner_failures_preserve_both_results_without_resolving_missing_cost：真实文件 journal 上分别注入写前拒绝与写后 pending-read 错误，各与原 Ok/Indeterminate 组合；核完整请求/两个原结果、同 request 不重派，重开后有无原 queue 分别走 readback/HOLD。
新增 later_batch_owner_failure_keeps_the_complete_original_return_without_redispatch：两个真实 scope，第四次 witness CAS 故障；第一成员已处理，第二成员仍保全完整两 receipt。重开恢复原 queue、只读两个原请求，batch 执行计数保持一次。
原 single_queue_cost_and_policy_survive_errors_and_lost_measurement_ack 与 batch_queue_cost_and_policy_survive_native_errors_and_lost_measurement_ack 各增 LostCostAckAndNativeError 组合，保留原所有情况/断言；前者保留写后未 ACK 的恢复，后者保留实际 witness ACK 后丢返回的恢复。
原两个 admission/rollback/deadline 叶保持原字；新测试沿原 cfg(test) 父模块和已有 pretty_assertions，无新增依赖。它们使用已有 deterministic control/receipt fixture 和真实 journal/FileAnchorWitnessStore，不冒称真实模型或生产成本已执行。

## 交付状态

七 Rust +366/−34，共 400 改动行；生产三个既有模块 +88/−30，新生产模块零，新测试 226 行。三个生产后像 392/291/258 行；合同加入后仍小于 800 非机械行。
只做原文阅读、正常 Git、SHA/Git 校验、精确文本正逆重放与 create_blob/readback；0 AST/import/候选执行/编译/测试/fmt/H/ref。用例尚未运行，需 ROOT 固定新 source 的 whole Neuron 工程门；旧 gate 不外推覆盖。
