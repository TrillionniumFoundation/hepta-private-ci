# 首批原生 Hepta 会话训练任务：调用前冻结

这里保存 8 个操作方编写的代码审计场景，固定为 5 个 training、3 个 retention；本次封存尚未调用教师。场景来自本轮实际审阅的生命周期、Memory 恢复、Observer 和 journal 条件。文内条件是完整的题目，不冒充这些拟议操作已经发生。

`TASK_INPUTS.json` 只包含实际配置所需的公共任务部分：候选语义、统一规则、分数解释、profile 和完整 canonical request。实际的机器路径、Agentd UUID、generation、socket、model、run/custody 目录，必须从真正 Supervisor 启动结果取得，随后仅在私有宿主上形成完整 config。这里不填写虚假 endpoint。

`OPERATOR_RUBRIC_NOT_TEACHER_INPUT.json` 是同一操作方在调用前写下的判定理由，用于事后比较；它不发给教师，也不是独立评估者。`prepare_tasks.py` 按既有 `predecision_input_wire.rs::request_bytes` 的数组格式输出数据，并按 `calibrated.rs` 原有大端字段布局计算候选集合和顺序散列。原生 decoder 和 encoder 仍须在任何 provider 调用前检查这些输入。

## 明确的能力边界

- 真实教师将看到完整上下文并作出自己的选择；即使与操作方先验不同也保留原结果，不删除、不改标签、不换请求重采。
- 两个 action 仅表示只读判断，不执行题目中的操作。legal、risk 和 veto 控制值描述这两个只读判断。
- 数值 utility 是操作方的临时判断先验。confidence、OOD 及既有字段名中的 calibration / completeness 不是外部实测或外部证明。两项误差 ppm 字段与其上限均取最坏概率界 1,000,000；OOD score 与上限均取 1。所有这些含义已写入实际教师 prompt 的 score semantics。
- 14 维编码器只接收结构化数值，不接收题目全文。仅 request ID 或文字不同不足以产生新特征；这里预先保证 8 对 utility 的 Q24 投影不同。即使得到候选，也仅证明此有限结构化读出的训练链路，不证明它学会了通用代码审阅。
- 初始 parent 是明确新建的零权重 Cell，训练只产生保持 DENY_ALL 的候选；不自动采用，也不由完成次数产生 useful-work 或 Chain 奖励。

冻结 split、条件、先验和全部原请求后，运行失败只记录该原始 attempt 的实际状态；不会为得到成功结论重复采样。本包不含凭据或原始用户会话。
