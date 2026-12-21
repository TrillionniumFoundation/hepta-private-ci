# B33：多模态产品消费链与数值训练边界

## 版本与证据性质

固定源码为 `9b849ab60cb26677831b3fcac409317093e9585e`，固定树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本文件依赖本批 50 件全文记录及 7 件、9 个显示段的补充上下文；所有源码均只读。完整 Git/SHA256/行数、显示段和逐文件结论见 SOURCE_IDENTITIES.json、FULL_READ_MANIFEST.json、READ_LEDGER.json、COMPLETE_READ_INPUT.json。

本批提供实现及测试源码审阅，未运行模型、项目、测试、远端任务或研究实验。测试中的明确模拟上游、固定图片/PCM、人工资源观测不能计成实际训练或硬件验收；图片文件真正经过解码/尺寸处理的代码路径也不能笼统降为“只有文本标签”。

## 1. 输入载体和真正的本地处理

| 链节 | 本批直接源码证据 | 已实现/源码中可见 | 尚未由本批证实 |
|---|---|---|---|
| 图片 URL 分类 | app-server/src/image_url.rs 1–8 | HTTP/HTTPS 字符串分类 | 未下载、未解码、未调用 encoder |
| 本地图片工具 | core/tests/suite/view_image.rs 1–1727，Git f1237cb21eab689bbcece1500b71f0c482a7c1e5；app-server 对应测试 1–275，Git b83a8ed3a1d9624fc617e0e77101de05581f3588 | 源码测试连接真实工具处理器、文件环境/读取限制、图片 codec/尺寸、返回内容及后续模型请求；local/remote 环境选择和子线程配置继承有消费检查 | 测试未执行；响应模型为脚本上游；没有从像素到可训练 Hepta latent 的数值 forward 或优化 |
| 图片历史恢复 | core/tests/suite/image_rollout.rs 1–517，Git 76b7bc0b9ed123248d10286244d019ac66ab568e | request/rollout 中图片及 resize 注记的持久化和恢复；2304×864→2048×768 的 fixture 预期；注记只在新输入引入 | 前两个图片期望复用了捕获 URL，不能当成独立原图字节比较；这里是会话历史，不是参数 checkpoint |
| 音频工具历史 | core/tests/suite/audio_truncation.rs 1–157，Git 3e24f5939a1467134f7eb020b72c511305a44008 | 固定 8 kHz/单声道/8-bit PCM、AudioModelInfo/估计 token；后续请求将历史 audio 改为省略 marker | 没有声学 encoder 的实际调用/梯度，也没有音质度量 |
| 实时音频/文本 | app-server realtime 1–3718；core realtime 1–5277，Git 分别 d642a8641c7158b000c627ba7e484a7a3652747b、daaf1dbcfd4844c260fb626b4c35ac0e37fca5a7 | WebSocket/HTTP/WebRTC、ExistingCall、会话版本、voice、transcript、音频事件、handoff、主会话 steering 和完成/错误通知的消费路径 | 两套明确 mock 上游返回固定 SDP/音频/转录/文本，不提供真实模型质量、真实模型权重或 NDU 训练证据 |

图片工具里模型的 Text-only 能力确实会决定是否允许图片输入；对应测试明确配置自定义 models 结果，避免公共空目录 fallback 为 Text+Image。这说明“模型元数据”有真实控制流消费者，同时仍不能把目录声明当成模型已具备该模态的数值能力。

## 2. 模型目录、控制面状态和完整生命周期

app-server/src/models.rs（1–79，Git bbdcda8f91b421fdfd829a5cfc3848af7db59ebc）把 ThreadManager 在线/缓存模型目录转成 API 模型。models_refresh_worker.rs（1–72，Git ab785867a6f48ea77000a5447bbae5f23d6df45b）以 Weak manager、立即刷新和后续间隔维护目录；Drop 发出取消信号，但当前 fetch 不是逐次取消 select。它的测试（1–97，Git 989bfd8608b00334f35ee1057deb7ddbd34e15b8）在 drop 后主动释放已经阻塞的 fetch，然后断言没有新调用；不能把该测试转述为正在执行的 fetch 已立即终止。

protocol/src/openai_models.rs（1–1860，Git d4928a8b9e78bb14dadc1954e79307e3d7874e57）是共享目录与配置类型，包含 ModelInfo/ModelPreset、ReasoningEffort、服务层、工具/agent selector、模板和能力。InputModality 在该接口枚举 Text/Image/Audio；本地无 Video 枚举只说明这个 DTO 的范围，不能推断全仓没有视频研究。legacy base instructions 的规范化、默认 Text+Image、模板优先级以及可见模型选择均属兼容/配置逻辑；模型 picker 的 first-visible/default 不等于 NDU 意义下的最优 output portfolio。

实时状态测试明确区别：启动前错误、已启动后 error+closed、单项完成与整个 turn 完成、no-op 不产生 response、实时文本与主 loop 用户文本、取消 pending join 与最终 shutdown、尾缓冲一次 flush、history/fork/workspace-map 的文本启动上下文。这里有实质产品控制链，但没有把这条链接到本批新数值训练。部分测试标题提及 200 ms，而源码只在更宽测试等待窗内验证完成前已 flush；不应声称已测出精确 200 ms 的服务性能。源码中的 skip/TODO 也未在本轮变成执行通过。

## 3. Encoder 初值与全局递归 NDU 尚欠的桥接

core/tests/suite/realtime_initial_items.rs（1–233，Git 06de0356b1d1919cb3dcc35c56466a0354471ad1）验证 V3 的类型化文本种子、128 items、8192 估计 tokens 及顺序；实时上下文还使用近似 bytes/4。它们属于请求预算和可见历史装配，既不是 tokenizer 的精确计数，更不是“encoder 输出已经构成 Markov 充分状态”的证明。

要把用户提出的多模态初值→forward 输出过程→全局 NDU→动态 output portfolio 真正接入产品，仍应由独立实现和实际回执证明：

1. 输入 tensor/特征由哪个真实 encoder 产生，fresh 调用与缓存初始 memory 各占何处；样本、模型参数版本、规范化和 dtype 如何绑定。
2. 状态对未来转移和奖励是否充分；不足时如何增加 history/belief，不能仅凭 encoder 名称推出 HJB/Markov 假设。
3. 哪个真实 action/head/decoder 消费该状态，连续概率、离散分配、停止、机会跳跃与输出质量如何连接；协议上的 objective 字符串不能代替 objective 求值。
4. 哪个训练器把保存 leaf law、质量门与 NDU 的递归梯度真正回传到数值参数，完成 update 并持久保存；恢复时实际 loader 再加载同一数值参数。
5. 运行时执行完成、读取到的参数/产物、质量门/成本门和资源限制的真实证据。会话 rollout/JSON/receipt 与模型 checkpoint 必须区分。

本批没有新增上述数值链的实际实验，不能把 ROOT 其他目录的历史 checkpoint 回收或研究候选重写成本批训练成果。连续时间推导、共享头优化、HIA 后端等研究是否成立，应继续使用它们各自冻结的源码、假设和真实运行回执，本批协议/验收代码不为其补足证明。

## 4. Wire、目标机验收和 provenance 的范围

hepta-wire 的 envelope/frame/schema/stream/version 全文显示：版本、ID、generation、payload 界限、序列化和协商都有实现。V1/V2 采用既有库的内容一致性操作；本审阅只核普通接口/互操作，不开展密码分析。SchemaRegistry 的 registered range 与 payload cap 是传输准入，不授予业务 owner/authority。StrictMessage 的 objective="ndu" 只是类型字段，没有 NDU 求解调用。Stream 缓冲上限和每批输出个数有界，截止时间及断线生命周期仍由消费者承担。

hepta-operator-acceptance/src/cell_split_target_host_runtime.rs（1–213，Git c6ac390de3ac3093e2f068e114101fa4e4e13616）明示 orchestration seam：Owner trait 承担 load/route/restart/power-loss/rollback/tombstone/no-resurrection/measure；runner 调用这些操作并形成待外部签署的证据。其 fake tests 用固定 counters 验顺序，不能计为真实 power loss 或实际 CPU/GPU 测量。cell_split_target_host_evidence.rs（1–716，Git 64ce75f6244e1003cd950a83d56d4d02808039bf）验证外部报告和身份、序号、完整生命周期、资源字段，资源数值本身由外部报告提供。本批未找到可据以把测试资源数字提升为实际设备观测的回执。

model.rs 是验收 DTO，不是 neural model；preflight 是精确环境 pin，不是环境已被使用；main 是 prepare/verify/verify-receipt 命令，不是模型启动器。receipt_store 保留先 claim 后 receipt 的失败关闭和幂等历史；不能因已有一个保存文件就断言一次新科学运行完成。

protocol/src/models/executed_tool_calls.rs（1–431，Git 668b06e11df41a3b7bfb55d62e61a91952ab3f33）中“executed”字段实际是 warehouse-only 的本地 attempted-tool 元数据。其输入反序列化关闭、清理/截断保留字段规则很明确；它不是外部工具真实执行成功回执，也不能直接充当 NDU 奖励或训练 credit。F33-03 的修复只纠正该字段已有字节贡献计量，不升级其 provenance 语义。

## 5. 本批结论的实用边界

本批关闭的是 50 个固定源路径的全文审阅及三个可独立修复的普通契约缺口。修复 F33-01/02/03 可以改善跨平台持久化和既有元数据预算，但不会直接形成全模态模型训练/推理实现。两个未定契约问题（stream 的 partial-prefix 错误语义、consuming runtime runner 的部分执行证据归属）只保留为后续消费者对账项，未升级为生产故障，也不授权重跑未知状态的操作。
