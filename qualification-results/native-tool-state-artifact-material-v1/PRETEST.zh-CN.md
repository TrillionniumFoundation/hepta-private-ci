# Tool 更新产物：完整原件与真实前代

状态：PRETEST。本阶段没有执行 Rust 编译、测试、Python worker 或工具调用。根代理负责隔离源码快照的 `just test` 和 `just fmt`；不能将静态检查称为实际通过。

`CapturedPolicyToolStateAttemptV1::prepare_artifact` 只消费原真实 ModelUpdate capture 与新的 opaque Frozen Dataset entry。原 capture 的 ModelUpdate、角色、Dataset、Artifact、Memory 后置检查必须全部通过；完整 descriptor、proposal、scope 必须与本次当前来源一致。

Policy 的前代 ID、generation、完整 payload SHA 与字节数来自独立签名 proposal 里实际读取的 prior pin。拒绝 restore 冒充新 candidate、同 bytes 无变化、重复 Artifact ID。新候选固定为 DatasetDerived，绑定原 Frozen digest；不使用 GoalError/readout 标签，也不把外部历史工具执行升级成 native execution custody。

完整原 Dataset、请求、准备、终态、stdout、stderr、ModelUpdate admission、实际租约及所有原返回/后置检查被保留到 proof。后续发布须单独实际 Artifact writer 权限和新 live source 校验；本阶段没有 publish 或采用动作。

下一实际门复用同一原有 owner：显式 Tool 配置、真实 migrate、完整 Artifact 发布与冷恢复，以及原 Replay grant 撤回后的拒绝和原执行记录保留。科学样本数保持 0。
