# 同一 live owner 的 parameter producer 接线

本阶段连接显式嵌入配置中的 `AgentdState → LearningPlasticityProducer → SharedTerminalRuntimeOwner`。`with_parameter_plasticity` 接收原 proposal writer、独立 anchor 与 owner resolver；现有 RuntimeTasks 启动同一 owner 后才安装 producer。旧构造器和默认路径保留，legacy/shared parameter 两种配置互斥。

提案在原 `LedgerWriter` 同步锁内读取当前快照与 witness，使用锁后取得的 Unix 毫秒时钟、原 activated verifier 和当前 artifact owner，再调用已发布的 snapshot admission core。原 artifact / NDU / Cell / dataset / coverage / 独立签名 / anchor 检查没有被替换。队列前检查向量边界；共享路线仅支持参数提案，topology 返回 Unavailable。

## 实际资格

原 190-member 工作区、原 manifests/lock、Rust 1.96.0；Agentd library 指定范围 `just test`：**44 passed / 246 skipped / 1 binary**。随后 scoped `just fix` 成功；11 个候选源、已有阶段源及 manifests 均未变。无关 clippy 两行另存并恢复。首次 Send/Sync 编译失败和第二轮 43 passed / 1 failed 的原始记录均保留；第二轮修正的是测试对原 witness Poisoned 错误的精确预期。

新增用例实际启动 owner，经 State producer 验证当前 artifact 拒绝和真实 witness 写失败后的 typed error，并核验 proposal registry / anchor 字节不变；另验证超大请求在未启动的队列前拒绝。测试使用独立角色的合成凭据，不代表外部任务结果或有效的新权重。

## 尚未闭合

普通 worker 触发、CLI shared bootstrap、成功的 native 参数提案、真实 Model/Parameters 与新候选身份接通、artifact 前沿推进后的 resolver 刷新、历史参数只读查询，均未在本阶段完成。现有 JSON plasticity descriptor 仍选择旧 owner。

proposal admission、materialize、独立 evaluate、activate、下一次实际使用和有益 outcome 必须分别验证。这里没有新模型采纳、多模态能力或 RSI 收益声明。源 SHA、命令、失败记录与资格边界见 `SHARED_PARAMETER_QUALIFICATION.json`。
