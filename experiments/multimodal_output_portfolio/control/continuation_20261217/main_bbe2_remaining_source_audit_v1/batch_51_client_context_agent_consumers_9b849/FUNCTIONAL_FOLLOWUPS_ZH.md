# B51 普通功能修复与窄回归合同

本文件是静态设计，不是已应用补丁或测试回执。固定9b849，真实源身份及精确行段见FINDINGS、CONTEXT_SOURCE_MANIFEST、CROSS_BATCH_CONTEXT_READS。三个设计均保持原权限、所有者身份、deadline、重试和普通错误语义；ROOT唯一启动原门。没有网络/攻击/密码学复现。

## F51-01：公开停机与嵌套runtime责任

目标原件为app-server-client/src/lib.rs、remote.rs，并必须联审B50 app-server/src/in_process.rs。先定清楚唯一总停机deadline与原分段45秒/5秒的兼容关系，不能以“加入send timer”为由延长任何上界。至少最前面的channel.send必须受已经声明的停机计时约束。

保存command/ack结果后走共同join收束，不通过未解释的早退丢失责任；分别处理Ok(Ok)、Ok(Err JoinError)、timeout。正常remote worker已退出的原测试合同必须保留。当前raw shutdown始终Ok，不能用一个不可达下层Err设计假回归并把它当真实泄漏修复。

对取消future的设计应说明外层worker与raw runtime handle分别由谁持有。可评估小型私有owner，但Drop只能提出abort/交接，并不自动证明runtime终止。若超时/收束失败，保持可观察错误和未完成owner状态。不要把abort请求当完成，勿新增公共测试专用API。

建议先复用已有worker/channel fixture：普通已退出worker、受控排队send、正常响应、确定性JoinError与调用者取消。最后核原in-process事件顺序/通知消费者不回归。原测试执行通过只由ROOT真实just门与对应日志证明。该项和B50 F50-02应合并排队，不重复计为两个已闭合根问题。

## F51-02：初始化临时pending缓冲数量

只给initializer增加可选capacity，将两处pending push统一为先验入队；无容量参数的unbounded连接保持原行为。不能把安全阈值调大、丢弃合法事件、改变初始化完成顺序或跳过身份检查作为修复。保留调用方的最终len检查作为防回归postcondition。

用正常帧fixture覆盖：0件、恰好capacity、下一件普通notification、下一件合法server request、混合事件保序、unbounded原成功。无需构造流量/OOM，也不要把静态检查当实测资源消费。首次send与末尾initialized send计时边界另由原合同决定，不能悄悄新增无限重试。

## F51-03：清单变化同时更新模型文本与snapshot

最小生产范围优先environment.rs及其既有tests，不改AgentControl列表权限。把subagents纳入触发条件，并设计显式空清单表示，使Some→None能撤回旧显示。保留None表示“原来没有/未注入”与“明确清空”的必要区别；不要全局把每个None都重复渲染成空标签。

窄测试必须同时固定其他字段，单独覆盖None→Some、Some(A)→Some(B)、Some→None、完全相同四种情况。再通过既有WorldState render_diff/merge-patch fixture核文本与snapshot一致。若补一个session正常producer-consumer回归，应复用真实AgentControl/step context fixture，检查下一次采样前的history内容；不以mock render通过冒充底层模型执行。

shell由None到Some的既有特殊差分测试以及legacy单环境兼容是原合同，本项不得顺带重写。已有list_agents工具仍正常，不应扩大成授权/注册修复。

## 门禁与范围

当前没有Cargo依赖或lock变动，也没有生产postimage。实施时先读取目标树适用AGENTS，使用仓库原just fmt、scoped just fix/Clippy和just test，不改为绕过原门的直接cargo test。若实现需要新增依赖，必须同步原锁与Bazel门，不能将本设计中的“无依赖变化”外推为实施保证。

B51所有tests均只静态读取。ROOT其他F49真实gate状态不属于本包执行证据，不合并为B51验证通过。三个问题的合理修复也不会自动接通encoder/全局NDU/数值weights/HIA。
