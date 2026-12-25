# 双角色核心 v2：失败计数门之前保存逐 copy 证据

原 endpoint_runtime_core_review_v1 保持原字节，未执行。独立静读确认：v1 先检查完整2069/1045及2倍copy/poison/phase，后写MODEL_ROLES；该成功门自身拒绝会跳过角色事件文件。它不是错误接受，但不满足声明的失败证据范围。

本版唯一运行源码变化：edit.report() 成功返回后立即保存MODEL_ROLES，再检查完整成功计数。若计数门拒绝，已经保存的报告保留所有已发生的attempt/return/validated事件；原primary不覆盖，trial仍失败。若报告读取或写入自身失败，按原cleanup错误保存，不能宣称事件文件完成。

e96_bias_edit.py 与 e96_staged_decision.py逐字保持；full96斜率、五门、两角色恢复/poison、原10witness/512行、预算、结果文件集合均不变。完整上游差异更新RUNTIME_DIFF，父版→本版只有REVISION_02.patch所示一行移动。没有新测试、导入、模型、AD或端点评价。

本版仍SOURCE ONLY/执行闭包未齐；Root独占发布与实际派发。
