# gen3 普通 CLI 接线（PRETEST）

新增明确命令 `continue_publish_readout`，schema 为 `hepta.research-continued-readout-command.v2`。它要求原 `expected_pin`、原 data/custody 路径和原 clock policy，只调用既有 namespace 的正常打开与新封闭 continuation API，不初始化或重置任何 owner。

任务为 `{training, parent, next_source_session, model_use_lease_id}`。`training` 沿用原普通训练字段；其中 `model_lease_id` 在此明确为新 ModelUpdate。`parent` 给出实际 gen2 的 payload/readout/full_manifest/native_dataset 四个 SHA，以及原 NEXT session 的 session_id/source_intent_sha256/source_return_sha256。新 source session 必须另一个 ID；实际 Host/SQL 校验原成功 rev2 后才能 append rev3。

解码从整个原始请求 bytes 直接进入 plain `Continued` struct，保留 duplicate、unknown、数值类型拒绝；没有 `serde_json::Value` 往返，也没有 internally tagged enum 缓冲浮点值。两项新测试覆盖实际 decimal/exponent 路径及重复字段、假 private-number map、字符串、overflow 和父来源 override，均为纯 decoder 夹具，尚未执行。

命令把完整 continuation receipt 写入用户指定 create-only 公共结果之后，才根据完成状态返回失败。实际 source/grant/fit/ACK 的错误不自动重试。完整 runtime/hash、参数继承、累计 Dataset、发布与冷恢复的实际门仍在闭合 API 内；JSON 本身不声明 CURRENT、独立收益或 adoption。

后续真实协议应在完整新源码 gate 后，用一个新的 namespace 执行 `CREATE → PROGRAM1 → TRAIN/PUBLISH(gen2) → COLD → NEXT(program2, source rev2) → CONTINUE/PUBLISH(gen3, source rev3)`，所有原五命令成本与第六命令成本分别保留。此次提交没有运行任何 CLI、程序、forward 或拟合。
