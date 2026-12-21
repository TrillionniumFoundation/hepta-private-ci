# B61：thread/context/UI实际消费者与全模态NDU目标

## 本批能够支持的结论

固定9b849的50件源码把产品会话路径进一步接实：app-server请求进入ThreadManager/Core，选定环境和权限进入同一个StepContext，文本/图片/音频协议内容进入Responses请求，上游事件进入会话历史和UI。这里使用的“初始history”“world state”“model”“goal”具有会话或协议意义，不能直接对应研究模型的数值初值、参数θ或NDU目标。

这一边界不抹去已有研究：ROOT此前387d3d80fa6af462e0374835e2f702d2301377a7已按真实neural_media_tree确认每个研究叶有完整四输出、joint mean/min评分和最多两次refine；bank提供预编码embedding。该结论在本批只作为继承事实引用，没有新运行、更换候选或重新宣告可行θF。

## 逐环节映射

|目标环节|本批真实入口/消费者|已读语义与剩余连接|
|---|---|---|
|原始输入到encoder|core/tests/suite/context_annotations.rs，ba43fd5bf8182f6323721bdf72c68472178604f9；app-server turn_start.rs1–311、2307–2331|有混合输入类型/role/kind和本地PNG准备fixture；mock Responses和固定媒体字符串验证请求构造。这里没有基础encoder参数加载、tensor输出或联合反传。|
|encoder到forward初值|thread_processor.rs1702–1759及4172–4182，2f83785c7482139a77e9b8de823e41d8357ecceb|ThreadManager接收config、环境、工具和New/Cleared/Resumed/Forked history；这是对话恢复输入。数值embedding/mask、维度、归一化、dtype与模型checkpoint身份需要独立backend合同。|
|forward过程与多输出|core/src/tools/context.rs，dafb4a3dccb0bcdfa2993e5cf42e2029ac8e0a10；turn_start.rs；output_schema.rs00176f4d3a6c610ac21f0acfb919a727f7f4832f|ToolOutput/Responses消息具有文本、图像等内容；strict JSON schema按turn传给上游。它们没有调用研究的四输出decode→feedback→refine状态转移。已有四输出研究树仍存在，缺的是这两个消费者之间的明确adapter。|
|递归NDU及动态选择|rollout_budget.rs9b717da2b709a44c23c88c26df7892c3b617bcd4；turn_start.rs1012–1418|token提醒和上游tokens/retry/duration analytics是可观察指标；没有局部utility、条件law/组质量、全局递归聚合或可行策略选择器接线。不能将provider选型或任务Goal当成NDU优化。|
|权重训练与冷恢复|thread_processor的cold resume/fork及turn_recover.rsaf70ab94db0b39ada78811f8d3e1734503b2df52|实际恢复canonical history、workspace roots、turn ID、queue和hooks。这里没有恢复数值θ、优化器状态或训练样本消费者。回话checkpoint与827123参数研究checkpoint保持各自身份。|
|Hepta UI/cell/runtime|apps/hepta-control-ui的chat/controller/projection测试与dom/list实现|UI遵循proposal/commit/reconcile、session generation、principal owner、Indeterminate和observed终态；没有新的cell数值调度或HIA backend调用。协议queued/completed不得当GPU任务或科学样本完成。|

上表前四个Git身份和所有本批范围在SOURCE_IDENTITIES/SEMANTIC_NOTES内；附加实际step上下文源见REUSED_CONTEXT_READSET。此表限定于已读路径，不宣称仓库其他任何位置都不存在对应能力。

## 最小代码级剩余工作

1. 明确模型backend边界：在实际模型forward调用层引入可审的新adapter，接收合法原始模态输入、encoder版本/输出schema、参数checkpoint和初值mask；输出typed数值状态及四输出payload。不能仅向WorldStateContributionInput加入一段指令就算完成模型接入。
2. 将研究的物理叶/反馈/动作law与该backend保持同一实际payload身份，声明成本计量、预算和STOP/refine语义；真正调用递归NDU evaluator与可行性门。保留实际三law、量化codec与原κ/δ/γ合同，不把旧固定类upper直接搬给新fullθ。
3. 为训练建立实际样本→encoder/adapter→forward→NDU adjoint→参数更新→checkpoint保存/冷加载的消费者链。要区分训练adapter、训练基础encoder与冻结bank；每一步用真实权重/optimizer/state标识证明，不以任务history存在替代。
4. 将训练/推理任务接到现有owner、generation、取消与UNKNOWN合同，返回实际终态和资源观测；UI可以消费typed receipt，不能自行推定远端进程已停止。
5. 若使用HIA，需逐个声明支持的数值运算、dtype/溢出/舍入、条件聚合、梯度与跳跃/成本接口，并由实际backend调用证明。语言或类型存在本身不是全模型实现。

以上是接线建议，不是本批已实施或实验通过事项。本批生产postimage、训练、H、测试、ref写入均0。已证明的会话恢复边界、原失败与UNKNOWN不会被这些建议覆盖。
