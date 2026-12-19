# Cell 控制返回后双错误保全：独立静态审阅

## 结论与固定身份

结论：PASS_STATIC_WITH_EXPLICIT_SCOPE；在下述已读范围内未发现须阻止进入正常工程门的源码问题。未编译、未执行测试，未验证模型或生产成本。
审阅包：1fb32bf73be1e821bac446e6fb4aaad595bd33db；固定基线：843c1a7a592d7a612f7f903666ffc9a3bb44d9dc。
三生产后像：cell_types.rs 0debddfe0de6c80a7112ef95c605fca9be869d5d；cell_inference.rs a4dc3d0947cd6ea1101ce6cf2d37df3d28d64f8a；cell_batch.rs d47cc06e2e35ae1ebdc63c82674b6fc70e07c004。
三个测试后像：clock d9b117d6af3a9ad95856fddd50b6533d78e218df；batch-cost daf4a051561bba21b1c1c8abd5192af9f59ea479；新增 post-control 97acf098ebd5398a859dbfd5dd49846e0813c34f；父模块 2a0d5c4d02e91c45d42bf1dbf98ac295d3b5c51d。
合同：07e2306e7cb9da474149f70883e11be284930bd8；精确差分：4a36e1a312caa8a642218b6ec11ae80137432cc9；完整 patch：250d5bc46c8665e86c86387cfb13d1d48a7ebebb。
七后像合计 91,301 B；+366/−34。身份与正逆重放原件：0dfcbd55b55c45612c9bb7fd6ed453deb1d97c0f（7,332 B，SHA256 5b99fa0d2edadea43aa97e7fec007755fb5a034e865210194591b18242e45320）。

## 实际阅读与原文核对

完整读改后 inference 291 行、batch 258 行、新测试 226 行、clock tests 329 行、batch-cost tests 251 行、合同 33 行及全部精确差分；对 types 核新增 import/enum 与既有相关类型，对父 journal tests 核模块声明及真实 Fixture/specs/witness/队列支架。
另实际读取既有 Receipt 的 Clone/Eq、request ID 的 scope 绑定、journal 的 queue/pending/persist/recovery，以及真实 cell_test_support.rs 中的输入、RecordedControl 和原 receipt 构造；这些不是全仓审计。
本轮正常 Git 重新读取固定基线六个前像，正文/实际 SHA 均与候选所列一致；新增测试路径返回正常 NOT_FOUND。support 原件为 c80938fd9c5d3cef972cb1d44ed56b8da99b3926。
六条文件差分共 19 个指定替换，逐条唯一匹配，正向得到全部后像、反向恢复全部前像。十三份前后像字节数和 SHA256 全部独立相同。
infer_cell、recover_cell_inference、ReceiptPort/feature_request/原测试模块尾部均做纯文本逐字相等核对；未调用 AST、Rust 或候选函数。

## 单次控制返回后的路径

新增 OwnerAfterControl 用 Box 保原 owner error 与上下文，用 Arc 保原控制 Result；现有相关类型具备所需 Clone/Eq，Box 打断递归尺寸，新增枚举项没有构造权限或重派入口。
record_returned_queue 原样保持 queue-write → pending-read → operation/request/queue 检查次序；写错误、读错误、None 和不一致均进入同一保全分支。
单次调用先取得原 control.execute_feature_view 返回值；仅在上述 owner 步失败时把 Ok 放进一元素 Vec，Err 原样保留，并记录 prepared 的原请求及两个原时钟样本。
原调用前 admission、倒退/queue/deadline 门不变。owner 步成功后仍走原 ReceiptPort、runtime tuple/output 校验及 queue 的 checked_add；原 Backend 错误不被成功包装。
新增 payload 只证明接口被调用并返回。原 Ok 可能尚未经后续验证，不能直接用作 CellDecisionReceipt、成本结算或执行许可。

## Batch 的完整结果与失败顺序

一次 execute_feature_batch 的完整 Result 先置于 Arc；membership 仍要求长度对应且每个请求恰有一个 receipt，随后每成员沿原 owner 检查次序处理。
成功成员只克隆自身原 receipt 交旧验证器，不再从原 Vec remove；后成员失败时仍保留包含前成员的完整原 Vec，多个错误共享同一次结果。
Some(n) 绑定本批实际请求数；scope、operation、model_request 仍逐成员保存。host queue 为原 enqueue→dispatch 差，不能误写成仅 admission→dispatch。
此变更未把无效 membership 或后来 output 校验失败全部改成双错误，也未宣称覆盖任意 post-control 异常；它闭合的是合同列明的 owner queue/pending 步。
Arc、请求克隆与成功路径 receipt 克隆有额外 host 开销；源码没有实际 CPU/RSS 计量，合同没有将这些开销填零或冒称已计入模型费用。

## 实际 fixture 的有效覆盖

新增单次叶在真实文件 journal 上组合两种 owner 故障与 Ok/Indeterminate 两种返回；核原模型请求、两个结果及 11/18/7 样本，重复 prepared 请求不得再次调用控制。
写前拒绝后，重开仍缺 queue，恢复返回 UnmeasuredQueueCost 且 readback 次数为零；写成功而 pending-read 失败后，重开从原 queue=7 只读原请求并完成旧 decide/commit，执行次数保持一。
原 RecordedControl 在返回 Indeterminate 前已经保存同请求 receipt，因此此处后来 readback 成功具有真实 fixture 依据，不是通过改故障返回伪造。
新增 batch 叶使用两个实际 scope、第四次 witness CAS 的真实失败：前成员已处理，后成员仍持有完整两 receipt；journal 变 unhealthy，重开恢复原队列记录后只读两请求，batch 调用次数保持一。
原 single 与 batch lost-ACK 叶各增加 NativeError 同时发生的情况，保留原其余情况及重开/成本/decision/checkpoint/receipt 断言；分别覆盖 journal 写后 witness 未确认、以及 witness 已确认而返回丢失。
None/不一致由复制的原 helper 分支覆盖静态语义，本包没有为它们新增单独直接 fixture；不把计划测试当作已经执行。

## 恢复、兼容性及剩余边界

journal/witness codec 和原恢复状态机均未变。不确定写仍维持 unhealthy/CommitUncertain；缺失 queue 不得用新 elapsed 或零代替，不得依据错误 payload 自动重派。
恢复仅沿既有同请求 readback；未测成本仍可能长期 HOLD。错误本身不是额外的 durable result/cost journal，进程崩溃或 caller 丢弃返回仍可能丢失这些同步事实。
控制返回的原 Err 与 owner Err 同时可见，并不推断 native 已执行多少工作；成本未知与控制调用次数是不同事实。
公开 enum 增项可能影响外部 exhaustive match；本审阅不是所有外部 crate 的编译证明。额外 host 克隆、fsync/ACK 后有效期、资源硬界均保持原合同范围。
既有 inference admission、queue journal、readback 的真实能力继续保留；本修复没有新 owner、认证 producer、模型收益或全局 NDU 最优主张。
最终验证须由 ROOT 将这些精确源码纳入新的正常 whole-Neuron 工程门；历史 gate 不覆盖本包。此 peer 的工作仅为 Git/文本/JSON/hash 与静态推理，0 AST/import/编译/测试/模型/RNG/H/ref。
