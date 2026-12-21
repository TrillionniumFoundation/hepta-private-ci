# B60：历史、媒体协议与实际数值状态的边界

## 本批结论与范围

本批完整静态阅读固定 `9b849ab60cb26677831b3fcac409317093e9585e` 的 50 个原始源码文件，共 578,791 字节、16,453 行。168 个完整可见段覆盖每个文件从首行到 EOF；另有 2 个真实截断段保留零信用，由 4 个新完整段精确补回。所有原始源码通过正常 Git 全文读取保全，未运行项目、测试、科学代码、H 或原生程序，未修改源码或 Git refs。

ROOT 已正式接收的前置为 B59 的 2,943 条唯一固定树路径。加入本批后的候选并集为 2,993 / 12,636，剩余 9,643；本批尚未由 ROOT 正式接收。217 项原分类未决继续保留。44 个 implementation_candidate 和 6 个 test_or_test_support_source 是本批有限作者标签，其中仍可能含仅测试编译的实现，不能等同 44 个已部署生产模块。没有将覆盖自动转移到当前 main 或 DD25。

确认一项普通功能正确性问题 F60-01：项目指令内容先按原始字节截断，随后做可能扩张字节长度的 UTF-8 有损解码，但内部仍扣原始字节预算。最小修复应约束最终嵌入文本并按实际发出字节记账，保留原始权限、查找顺序、限制和错误语义。独立设计见 F60_01_MINIMAL_DESIGN_ZH.md；本批没有生产 postimage，也没有复现该问题。

与主目标直接相关的结论是：本批把“协议可携带媒体”“会话历史可恢复”“有工具/环境状态”追到具体类型与转换，尚不能据此证明原始 encoder、数值初值、递归 NDU、权重更新和冷加载已经在这些产品入口连通。已存在研究原型的四种输出、联合 mean/min 评分与至多两次修订属于既有研究事实，本报告保留该事实，不能重新写成只生成单一分类输出。

## 1. 历史恢复恢复的是什么

[codex-rs/history/src/lib.rs:107–169](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/history/src/lib.rs#L107)；blob f519f52822b5aeb371111959b86fcc89d9c02cca 的恢复请求绑定允许读旧版缺失字段，但注释明确区分可读取兼容信息与拥有恢复资格。InitialHistory 的 New、Cleared、Resumed、Forked 描述会话/rollout 历史。265–272 行将 timestamp/ordinal 与 RolloutItem 展平；289–451 行取回 metadata、工具和会话能力字段；460–485 行对 multi-agent 版本单独寻找最新可用信息。

[codex-rs/history/src/rollout_payload.rs:157–231](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/history/src/rollout_payload.rs#L157)；blob 3831d86072083f0f02fafbf3d3ff7262db7262f7 将响应项侧信息保留在与输出项等长的 sidecar 中，并验证不对应任何输出的残留信息。混合 sidecar 情形下 None 与 Some(default) 的规范化有对应原测试。这些字段帮助重建 provider 请求和 UI 历史，不含数值模型的参数张量或优化器状态。

B59 提出的“通用 serde flatten 与专用 rollout 数值解码器是否逐项一致”仍只是待闭合兼容性问题。本批 history 测试以 serde Value 形式覆盖多种结构，没有因此证明直接文本数值、特别是所有 f64 边缘值的端到端一致，也不把未证明项提升成已观察故障。

## 2. 指令缓存与内容预算

[codex-rs/core/src/agents_md_manager.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/agents_md_manager.rs)；blob 7117fd8f6dac68ab7fe68a56339c15eb61f7cb1f 会在异步发现前清理旧缓存，成功后才发布新的缓存键。它缓存的是项目指令内容；本批没有看到它加载数值权重，也不把文件发现成功称为 encoder 训练。

[codex-rs/core/src/agents_md.rs:154–191](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/agents_md.rs#L154)；blob 1cbbc5bfcf1f4d0af5a26661a16cce85e6bc7609 的具体顺序是读取字节、按 remaining 截断、String::from_utf8_lossy、加入非空文本，再按 data.len() 扣预算。UTF-8 编码边界被截断时，替代字符的 UTF-8 字节长度可能大于被保留的原始字节；已有不规范编码也可能经有损转换扩张。外层后来按 contents.len() 扣预算无法撤回已接受的超额内容。

原正常测试给出了限制的确切口径：

- [codex-rs/core/src/agents_md_tests.rs:625–703](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/agents_md_tests.rs#L625)；blob c4c77ff2a504e960ee016a40d138aceaddd4bb34 同时包含无效 UTF-8 的兼容性、ASCII 截断和两份指令共同使用 7 字节预算；连接文档的分隔换行在该内容预算之外。
- 同文件 1261–1291 与 1294–1327 行覆盖跨环境内容预算，并直接断言 entry.contents.len() 的合计；1331–1354 行覆盖较宽预算下的有损 UTF-8。

因此缺口限定为“嵌入的项目指令内容字节预算”。本批没有证明 ReadFileOptions::default 的底层读取是否无界，也没有把它等同整个 prompt 的总上限。F58 的读取资源问题保持独立。

另一个容易被名称掩盖的边界是 [codex-rs/core/src/apps/mod.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/apps/mod.rs)；blob 5a58d22204ed524ae7f149335f8e08214bbad1c9：整个 render 模块受 cfg(test) 限定。[codex-rs/core/src/apps/render.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/src/apps/render.rs)；blob b3d47913f6d7306f64deb385d348fc30a9f24110 中的应用提示渲染 helper 和两项测试不能当作本版本已安装的生产提示路径。

## 3. 媒体输入转换是实际接口，但尚不是数值 encoder

[codex-rs/app-server-protocol/src/protocol/v2/turn.rs:311–391](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/turn.rs#L311)；blob 75bdcb47e305b1b0fb1f192d537bed94042b9564 定义 Text、Image、LocalImage、Audio、LocalAudio、Skill 和 Mention，并把数据转换到 CoreUserInput。URL、本地路径、文字片段和其字节范围会进入下游请求。output_schema 约束最后的助手消息格式，不构成联合输出优化器。

这个特定 UserInput enum 没有独立 Video 变体。不能由此推断整仓没有视频路径：realtime、工具 structured JSON 与研究原型的媒体输出是不同接口，必须分别追实际消费者。已正式接受的 codex-rs/protocol/src/user_input.rs（blob c1e4f239e92c4c017224a321978f14cb10b042df）作为既有上下文保留，不在 B60 再加覆盖。

[codex-rs/app-server-protocol/src/protocol/v2/item.rs:810–990](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/item.rs#L810)；blob 6881d12099d8cd6228530170100184a757825eb5 将 core turn item 转为协议 item，保留具体状态、工具项及图像生成扩展。1578–1618 行的动态工具内容给出 text/image/audio 变体；这也不排除 MCP structured JSON 传送其它媒体信息。AgentMessage 的文字拼接与专用图像生成 item 各有路径，不能把一种表现层结构概括为全部模型输出能力。

真正仍需代码级接线的是：从这些媒体引用得到规范化样本，再由版本绑定的 encoder 返回数值初始状态；由实际模型 forward 返回完整四输出、质量/资源和状态转换；由数值 NDU 后端消费这些状态及真实分支 law。接口字段的存在并没有实现该链路。

## 4. 事件与状态不能相互冒充

[codex-rs/app-server-protocol/src/protocol/event_mapping.rs:25–29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/event_mapping.rs#L25)；blob b32b15272ba4791db5a253ecc50555bf29b4ef14 明确是无状态的一对一映射，状态判断和副作用保留在调用者。等待、关闭、恢复 agent 的映射仍分别保留其 agent 状态；工具调用完成不自动代表相应 agent 已终止。

[codex-rs/app-server-protocol/src/protocol/item_builders.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/item_builders.rs)；blob c71c65fa92d25434061a626a2aeabb99bad9d1fd 构造审批、运行前和旧历史中的表现项。这些构造本身不是实际进程或工具已执行的证据。命令 chunk 在事件映射 436–447 行独立做有损 UTF-8 解码；尚未全文闭合上游 chunk 边界合同，故本批不将潜在跨 chunk 编码问题判为已确认故障。

[codex-rs/app-server-protocol/src/protocol/v2/environment.rs:61–90](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/environment.rs#L61)；blob 43511992241a0de330fd15ec3eb57ff3c7f74031 的状态查询观察已有连接，不隐式启动或恢复环境。该 API 的 Unknown 对应未配置的环境 ID，不能把它替换为 HeptaRuntime 持久作业的 UNKNOWN 生命周期语义。

[codex-rs/app-server-protocol/src/protocol/v2/process.rs:22–24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/process.rs#L22)；blob 11a8d687d43a84ac0cce208f0a27ffc2994b4de5 对 spawn 的确认也不代表退出成功；这套连接范围进程协议、sandbox 命令执行和 HeptaRuntime 的 durable jobs 不是同一合同。报告不提供替代启动方式，也不修改权限或资格边界。

## 5. 配置、Goal 与 usage 的数值含义

[codex-rs/app-server-protocol/src/protocol/v2/config.rs:1057–1061](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/config.rs#L1057)；blob 2e1fe1f564df28ea2c8bbe7290f70722b95b5304 的 reload_user_config 说明排除会话静态 model、reasoning、service、personality 等默认项。名字为“reload”不意味着数值 checkpoint 载入。

[codex-rs/app-server-protocol/src/protocol/v2/thread.rs:318–352](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/thread.rs#L318)；blob 61ea73a23c2f3ccbdde2dabb31e088eadea9eb76 的恢复分别处理已有活动线程和非活动历史来源，并要求有关路径/身份一致。781–829 行的 ThreadGoal 表达文字目标、状态、token 预算和时间/使用记账；1267–1317 行的 rollback/revert 限于对话历史，并不承诺撤回文件系统效果。

[codex-rs/app-server-protocol/src/protocol/v2/thread_usage.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/thread_usage.rs)；blob 249cfa969b2d74e2ef92b99af907e82bddb5230c 的估计 credits/USD/token 分类也不是 NDU 的联合输出权重、协方差或多资源动态控制状态。将其接到组合优化器前，需要明确单位、阶段成本、预算消耗和停止语义，不能只把字段名称对应起来。

[codex-rs/app-server-protocol/src/protocol/v2/thread_data.rs:199–271](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/thread_data.rs#L199)；blob d538c8b7e13ae25e926bd81826459d6cbe8a4311 与 353–386 行区分历史未加载、局部历史、线程/turn 当前状态。ThreadExtra 仍为空结构。本批没有从这些类型发现优化器、权重块或数值冷恢复。

## 6. 数字保真与能力可用性是独立合同

[codex-rs/app-server-protocol/src/protocol/v2/mcp.rs:438–463](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/mcp.rs#L438)；blob adfd8509a392cd31be665c374c331e27ec11c528 对整值浮点与 Rust 整数做兼容转换；[codex-rs/app-server-protocol/src/protocol/v2/mcp_integer_tests.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/mcp_integer_tests.rs)；blob ed4a61f01258a524622a63a72f7ce496bccc90d8 包含大于 JavaScript 安全整数范围的整数及 i64 边界，覆盖 Rust/vendor/core/wire 的序列化转换。这些是源码中的原测试，本批未运行，也不能从中声称任意 JavaScript 客户端的 JSON 数值回环已验证。MCP 能携带结构化数值不等于拥有张量梯度或递归 NDU 实现。

[codex-rs/app-server-protocol/src/protocol/v2/apps.rs:45–56](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server-protocol/src/protocol/v2/apps.rs#L45)；blob 1993c27b759e9e402ba200b89dc1f67984bfd55b 区分 installed/enabled 配置与实际可调用、非合成且对模型可见的工具。plugin 的本地/远程版本、安装、启用、授权状态也有不同含义。模块导出或配置已启用不能被记作产品端 forward 成功。

## 7. 交付与继续范围

本批只新增 50 个完整源码语义记录。覆盖采用 delta-only，引用 ROOT 已接受的 2,693 基础对象与 B55–B59 五个正式增量，不复制此前全部语义正文。READ_LEDGER.actual.json 的 records、RANGE_PLAN.final.json 的 ranges 和 SEMANTIC_NOTES.json 的 files 明确保存各自 schema；拒绝段不能被计入完整段。

NEXT_SCOPE_PLAN.json 固定了下一 50 个未读源码、859,642 字节。优先 actual thread_processor、请求/输入/恢复正常回归、context 构造与 Hepta UI 消费者，以核实本批接口实际调用到哪里。未读 scope 不授予信用。F57 的独立 peer 已单独交付，不是 B60 新覆盖或真实测试成功；所有已知失败、待恢复 UNKNOWN 和科学负结果保持原状。
