# V82 原生 3072 生命周期：真实拒绝与描述器类型缺陷

## 实际结果

V82 是独立的新隔离生命周期，使用已通过六项审计名称资格的 V81 二进制，保留 V80 原失败。唯一控制器 `1a29c66d5c6-d253-83d9` 权威终态为 `failed / exit 1`；完整 stdout 163 字节、stderr 0 字节，输出持久化完成。此次调用没有形成已验证的编辑工件或逆工件。

原 `RESULT.json` 为 1,882 字节，SHA-256 `8d14dc5eac97eb0a90f7a358f11910ad59bc266fcf03a9c849a9c1093fce3c54`。计数为 inspect 1、patch 1、status 0、restore 0；patch 状态保留为 `SENT_OUTCOME_NOT_YET_VERIFIED`，restore 为 `NOT_SENT`。失败位于 `native_patch`，代码为 `MCP_TOOL_REJECTION_weight_cohort3072_patch_v1`。MCP 服务正常退出，exit 0，没有强制信号。

实际第 4 个 JSON-RPC 响应为 `isError=true`，其完整错误文本是：

> cohort3072 tensor name, F32 dtype, exact shape or storage admission differs

客户端整数存储预算检查包含 3,072 项平方累加；客户端 CPU 681,911,305 ns、wall 2,326,446,857 ns。此次没有模型 forward、训练、HIA evaluate、实际父权重范数重算或生产模型采用。这里的客户端成本是原 RESULT 的计量范围，不能当成设备整体总成本。

## 具体根因与资格缺口

固定源 `rea_model_parser.rs` 的 `Tensor.shape` 类型为 `Vec<String>`；safetensors 解析器将每个 u64 维度用 `u64::to_string` 输出，目的是保留超出 JavaScript 精确整数范围的维度。这是正式描述器格式。

原实际 `INSPECT_RECEIPT.json` 中，`model.scorer.1.A` 为 F32、形状 `["4","768"]`、元素数 `"3072"`、存储长度 12,288 字节，`storage_length_verified=true`。新接口的请求类型则是 `Vec<u64>`，值为 `[4,768]`。V81 编入的 `weight_tensor_cohort3072_v1::prepare` 直接用 `serde_json::to_value(expected_shape)` 与描述器 shape 比较，因 JSON 字符串与 JSON 数字不相等而拒绝。

该拒绝发生在 `apply_with_roots` 调用真实 `inspect_tensor_descriptor` 后，且早于本地存储范数计算、字节变换、`store_root`、发布日志和发布工件。此判断来自固定编译源中的调用顺序，另有只读目录证据支持；不把目录缺席读数改写成一般历史未执行证明。

V77 的 12 项测试确实通过，但其 `report()` 手写了数字数组作为描述器，未覆盖正式输出的字符串数组。这个缺陷说明原测试通过的覆盖范围不足，不能把通过计数解释为真实描述器端到端可用。原 12 项结果和源码完整保留；V83 将修正测试输入并增加实际描述器接合测试。

## 审计和历史状态

V81 的审计名称修复在本次实际生效。`weight_cohort3072_patch_v1` 已留下完整 archive 和 hot audit 记录；两份原件相同，264 字节，SHA-256 `49b29691a90d633db980be144f99297deba970911d5aa6478407d4b681e622f3`，其中 `state` 为 `unknown`。本次保留该原值，没有把业务拒绝改写成审计成功，也没有再次派发 patch。

只读原件导出控制器 `1a29c6c0eec-d253-8478` 权威 exit 0。该次观察记录 `weight-artifacts-v1` 和 `weight-cohort-journal-v1` 均不存在。导出只写新的证据目录，原源码、配置、审计及输入都未修改，runtime/native 调用为 0。

## 原件回收

`actual_retention/ORIGINAL_NATIVE_FAILURE.private.zip` 为 636,611 字节，SHA-256 `359e9cb068d94db5829b7fff95a73b1c2d690bcdf2ac84aa5eac5256f7409c31`。包含 39 件原文件及独立索引，原文件合计 3,200,225 字节；ZIP CRC、逐件尺寸和 SHA-256 全部匹配。导出摘要中的 `source_bytes=2,860,798` 仅统计原执行目录，未含随后追加的六件编译源码；完整索引和回收摘要明确区分两者。

原执行目录包含源码、输入、完整 catalogue、完整 MCP stdout/transcript、原请求、意图、结果及审计；六件编译源码额外固定实际 parser、descriptor、cohort 和审计接合。私有包包含权重字节，不属于公共发布白名单。

## 最小正式修复提案

V83 只将请求中的正 u64 维度规范编码为 `Vec<String>`，再与完整描述器 shape 严格相等比较。该方法拒绝数字数组、混合类型、前导零、空白、正号、指数或小数表达、Unicode 数字、维度顺序/数量不符。它保留原 shape、dtype、storage、index、范数和累计上限检查；旧 1024 API 不变。

四项新增检查通过实际 `inspect_tensor_descriptor` 接合真实 parser、header/extent/probe 验证，再调用 `prepare`；使用小型合成 safetensors，文件字节保持不变。测试构建中的 `cfg(test)` 路径在进程内调用真实 parser，并不覆盖生产隔离 worker 的进程派发。后续独立生命周期仍须实际验证该生产链，当前仅提出源码和有界构建请求。

### 证据定位

- `actual_execute/STATUS_01.json`、`READ_01.json`、`retained/RESULT.json`：原执行终态及结果。
- `actual_execute/PATCH_REJECTION_FROM_TRANSCRIPT.json`：原完整错误响应的无损解析。
- `actual_retention/retained/original_scope/MCP_TRANSCRIPT.jsonl`：完整请求与响应原件。
- `actual_retention/EVIDENCE_INDEX.json`、`EVIDENCE_VERIFIED.json`：39 件原件身份与本地完整复核。
- `actual_retention/retained/compiled_source/src/mcp/rea_model_parser.rs`：正式字符串维度格式。
- `../descriptor_shape_compat_v83/weight_tensor_cohort3072_v1.rs.diff`：唯一生产逻辑差异。

以上是失败诊断与接口修复证据，不是模型质量提升、HIA owner 认证或生产回滚成功证明。
