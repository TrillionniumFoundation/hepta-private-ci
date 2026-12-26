# Native → Memory recovery-v2 独立审查

## 结论与审查身份

本次只读审阅未发现需要阻止原生验证的 P0/P1 正确性或权限缺陷。审查对象是灾后新写的 recovery-v2，而不是旧临时目录中不可恢复的实现。新模块把实际私有 Native observation 显式保存为有界的 Memory 历史材料，并要求现有 Memory owner 的精确 Replay policy 才能通过新接口再次读取；冷读始终返回 Stored 类型，不恢复现场观察能力。

本审查没有执行 Rust 编译、Clippy、格式化、四项新增测试或原实际 App Server 测试。已执行的 Bazel 依赖锁命令只证明依赖锁门完成。原生源码资格仍须由后续相同字节的独立 gate 给出，不能借用本审阅者同时负责的 strict SourceSet/Agentd 组合测试。

审阅基线为权威 commit `61361a05ab7e5f57e301d2472ac258a83ff66c62`，完整 tree `56200b8084bbf7c3db77c147102a39553fc69ccb`。desktop 对应完整基线的本地 commit 是 `80f312f6a7861fb322c48a112d1450eaa3b7c8f0`；两个 commit 不混称。源清单 SHA256 为 `ef45d9dbda68c8cc646a9878b5999d0cb59e66e33773d85d1d9c2cde02259cee`，完整恢复包 SHA256 为 `8fd8a058b54a7c563fd2847f86fc33816b499d6f3ff81c0dfb029a46c26c3184`。

## 固定的八个源文件

以下路径相对仓库根；新 Rust 源尚未经过 formatter，因此后续格式化仍须留下前后清单。

| 路径 | SHA256 |
|---|---|
| codex-rs/Cargo.lock | e70cac377a215c76d0442dfde0db0c5cff0ace1069a35fbb2ebf3aeef55285c7 |
| codex-rs/hepta-infer-worker-host/Cargo.toml | 358009d91b7ad322500cf655f715e1aba39553c9ca76026e4b9ce107a419185b |
| codex-rs/hepta-infer-worker-host/src/native_app_server.rs | 48fda27557c0480f5bd5ca95ac2ed89b1ba00ae4ff3a72e0fd307ad02dcf1f60 |
| codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs | 22fadacfd31fd7069beb6955ee7b331f6c35a25965a658de8f30d246513c90e8 |
| codex-rs/hepta-infer-worker-host/src/native_turn_capture_tests.rs | a305b93ab54eaebae0492519d87de367bb475381c4642efcda5eb14bd8e6979a |
| codex-rs/hepta-infer-worker-host/src/native_turn_memory.rs | 8f66bf0eb0597e00d177e0cfc1b0dc627c32d1a003ac7feb9c459f9dd7d29da1 |
| codex-rs/hepta-infer-worker-host/src/native_turn_memory_document.rs | 38dc8d65508a868d8589a66ee5220273e224e1380d9e60da5e3b9362eaccd5c3 |
| codex-rs/hepta-infer-worker-host/src/native_turn_memory_tests.rs | bf23741052a0406edec928944cd6462eeb7f3059847024134328f226ec876223 |

逐字审读三个新模块及旧文件接线，同时对照原 CognitiveStore/SharedExperience 实现。原接口的关键固定 Git blob 包括：

| 原接口 | 基线 Git blob |
|---|---|
| hepta-memory/src/shared_experience.rs | 1f366b67081391288a25ab5ea7173e80b25a8414 |
| hepta-memory/src/cognitive_store.rs | 84cb3b452c8f017131e2049320a13808b1a28b93 |
| hepta-memory/src/cognitive_memory_store.rs | 3232f892002d51b80a2dd18b080129bc68ad7e0d |
| hepta-memory/src/cognitive_retrieval.rs | c87425f1bd0dcaab7df50bfeb67e572e374cfd14 |
| hepta-infer-worker-host/src/native_turn_capture.rs | a09659a2811107415306935ea6bb054d839289a2 |
| hepta-codex-adapter/src/lib.rs | 30c74cd64174248c651d6497126c5354bcfac201 |

## 1. 现场对象到持久材料没有省略输入或 product binding

`save_for_replay` 是实际 `NativeObservedTurnV1` 上的显式方法。默认 driver 没有安装新保存行为或自动签发分享 policy。保存先检查 actual store owner、传入 access owner、AgentPrivate scope 和正保存时间；没有从 payload 中的字符串推导 source owner。

Document 保存完整三段 request/terminal/output bytes，并穷尽映射 CodexOperationIntent 与 AppServerRequestBinding 全部现有字段。解构没有 `..`，未来增加字段会使此映射需要更新。保存包括 source admission digest、generation、session、client user message、user input digest、protocol/version、codex-home digest、connection ID，以及 operation/thread/method、payload/lease payload digest 和 deadline。它没有借旧 intent wire profile 忽略 App Server binding。

document 私有且拒绝未知字段。冷读要求重新编码结果与原字符串逐字节相同，重新计算 request digest 和 observation digest，并检查输入、thread/message、generation、成功 terminal/output 与完整 citation 的关系。上述是内容与历史声明一致性，不是对自洽 JSON 的物理执行认证。

`adapt_request(0, …)` 仅复用历史静态元数据校验。结果既未被用于新的 consumer lease，也没有制造 RemoteAppServerObservedEvent。历史 deadline 不因此变成当前有效许可。完整三段 bytes 指当前 owner 实际捕获并冻结的结构；不能把它扩大为全部 token、工具增量、上游上下文来源或教师内部推理轨迹。

## 2. 64 KiB 上限约束完整编码，并先于两次写入

raw 三段长度之和先做 cheap pre-clone 上限，但它并未冒充最终文档上限。实际 `BoundedDocument` 对 serde 写入的完整 canonical JSON 做 65,536 bytes 限界；元数据、JSON 标点和字节数组十进制展开均计入。写入条件是剩余容量比较，恰等于上限允许，超过则在 append 前返回 MemoryBound。

完整 encode 和 validate 在 `append_source` 与 `remember_memory` 之前。超限不会先写 source 再报错，也不会截断材料。第四项测试采用 raw 总量小于 64 KiB、JSON 展开后超限的实际 fixture；随后用完全相同的 source/Memory key 写入不同 probe，能识别错误实现是否提前留下任一持久记录。

**覆盖边界：**当前没有分别构造最终文档恰为 65,536 和 65,537 bytes 的正负成对测试。静态条件没有发现 off-by-one；现有区分性测试已覆盖容易漏算的 JSON 展开与“检查晚于写入”风险。本点作为测试覆盖说明，不要求为此重开源码或扩大当前 native gate。

该 ceiling 是完整 document payload 上限，不是进程 RSS 或持久化引擎所有临时分配的总预算。SQLite 读取、字符串/数组副本和 serde 解码暂态不能被报告成仅占 64 KiB 内存。

## 3. Memory identity、当前 revision 和原 citation 被实际 owner 绑定

保存走原 `CognitiveStore::append_source` / `remember_memory`，拿回实际 SourceRevisionId 和 MemoryRevisionRecord；没有用 public caller record 代替 owner readback。source kind 是 PersistedToolResult、scope 是 AgentPrivate，Memory 是显式 Verified/Active，引用恰好一个实际 source。

`read_owner` 调用原 `explain_memory_head`。原实现把当前 Memory 与引用 source 放在同一事务中读取；source reader 本身核 scope、source owner、内容 SHA。桥接再要求：

- actual access/store owner 相同，workspace 为 None；
- exact Memory ID/revision、AgentPrivate、Verified/Active、当前时间窗；
- Memory 和 explanation 都恰有一个 citation；
- citation ID、kind、scope、完整 bytes、SHA 与 Memory 一致；
- citation observed time 与 Memory valid-from 一致；
- 私有 Document 中合法解析的 owner 等于 actual store owner。

因此等内容但不同 Memory identity、错 revision、错 store、错 citation 以及已 correction/tombstone 的旧 revision 都不能由该路径替代当前对象。测试的 wrong-owner 负例会保持 canonical 字段顺序并重算 public observation hash，明确期望 `document source owner` 错误，避免只撞到哈希错误而误称已经验证 owner 边界。

保存仍由两次原 durable 操作组成，没有新增跨二者的原子事务。第一次成功、第二次失败可以留下未分享的 source；该状态不会产生 Replay grant。Memory stable-key 是 create-only，错误/丢失 ACK 的恢复不能简单改 key、时间或默认重复保存。此切片没有提供完整二阶段 UNKNOWN 恢复协议。

## 4. Replay 是当前 owner policy 的读取许可

生产桥接不调用 grant API。宿主另行取得精确 Replay purpose 的原 owner grant 后，`admit_replay` 才可能成功。Recall、不同 parameter scope、consumer agent/workspace 或 source Memory revision 均不是替代物。

新对象携带私有 SharedExperienceUseV1；admission 先调用真实 `read_shared_experience`，比较 owner、完整 Memory record 与精确编码内容，再调用原 `revalidate_shared_experience`。binding digest 同时包含 observation、source support、policy ID 与 policy revision。source-support digest 本身只证明 source revision/content，不能单独推导 consumer/purpose；实际权限由 private receipt 与 owner 方法处理。

后续每次 `read_stored_turn` 都再次调用原 revalidate。虽然桥接方法没有重复写 owner 条件，原 revalidate 的第一条检查正是 receipt.owner_id 等于 actual store owner；随后按 receipt consumer/purpose 读取当前 policy 与当前 Memory，并比较整个 receipt。该复用不存在“换一个 store 却通过缓存 receipt”的绕过。测试实际包含 wrong store 与撤销后新读拒绝。

每次检查是读取边界的一致性保证，不能等同于把 source owner 的锁一直持有到未来训练完成。已经合法导出的 Stored bytes 可以复制；撤销不能收回先前导出的字节或自动撤销已训练参数。当前 profile 没有承诺这两点。

## 5. 冷读不能制造新的现场能力

Document decoder 只构造私有 document，再由 owner 读路径产生 NativeStoredTurnV1。NativeReplayTurnV1 也只返回 Stored，authority 始终 DENY_ALL。源码没有从 JSON、Memory 或 grant 构造 NativeObservedTurnV1 的路径。

合法 source owner 可以自行写入自洽历史 JSON；被读出时仍只是 owner 存储的历史声明。public observation hash 的一致性不使其成为真正的物理观察证明，Stored 类型也不应被未来适配器偷偷升级为 live capture。真实首次 Decision 预约、Generator relation、执行 permit 与 FinalUse 没有在此闭合。

此外，source owner 拥有这份存储并不自动拥有请求 additional context 中全部上游材料的再分享或训练权。宿主必须分别处理这些权限。Replay 也不授予 Cell/model 参数的 ModelUpdate、adoption、发布、费用或链上 PoUW；本切片不能直接填平 strict SourceSet 真实 source-grant owner 接线的剩余距离。

## 6. 四项测试和原实际入口的边界

四项新增 test 函数分别覆盖完整字节/冷读/Replay、owner/consumer/scope/revision/grant、可区分 cold 负例及撤回、完整编码上限先于写入。它们复用原 capture authored fixture 的 private publish/take 入口，确实取得现有私有类型，但不因此成为真实用户轨迹或跨用户效益实验。

原 `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone` 增加一个 round-trip helper 调用，使用该原测试已经获得的同一个 captured 对象。helper 不启动另一个 turn，也不请求 provider；原 request-count==1 的断言仍在调用之后。这个分支后续必须实际运行。真实 Agentd/App Server/source-built CLI 加上 mock Responses provider 的测试边界必须明确保留。

测试中的 SQLite close/open 证明池重开后的精确读回，不等同于整机崩溃恢复。它使用原明确标注的 legacy `CognitiveStore::open`，没有独立 current-cut witness；内部一致旧库的整体回滚不由此切片检测。生产宿主要求更强 rollback 保证时，必须提供原受保护 recovery/writer 路径。

## 7. API、依赖和已完成的 Bazel 门

静态检查未见新增依赖环、缺失可见 API、私有字段构造或明显借用/所有权错误。worker 原已依赖 Agentd，Agentd 已可达 Memory；本次显式增加 worker→Memory 依赖，以及仅测试用 Paths。Cargo.lock 只在已存在的 worker dependency 列表加入二者，没有新增第三方版本。标准 assert 宏没有引入新的 assertion 依赖。

单次实际 Bazel gate 的原 job 为 `1a243ce4ab9-e37d-ca11`，幂等键 `native-memory-recovery-v2-bazel-lock-5362-once-v1`。实际 `just bazel-lock-update` 退出码 0，用时 33.071 秒；外层 1 CPU / 4 GiB / 600 秒。MODULE.bazel.lock 前后均为 1,756,429 bytes、SHA256 `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`。原结果 JSON SHA256 `8e3b750f24d41886ea291e79d69440bc300ec7e7a4a5f777abe739c5fcd0f8bb`。

这项实际证据只消除“尚未运行所需依赖锁命令”的缺口；不证明 Rust 编译、test 或 physical helper 通过。scope Clippy/format、四项新测试和原 physical test 的新分支仍是合理的后续资格门。本审阅者未额外运行这些命令，也未编辑八个候选源文件。

## 后续接线的具体限制

可继续把此 bounded Stored profile 作为显式 source-owner 历史材料输入，进一步设计完整 labeling、source slice/row ownership 与真实训练许可适配。接线必须逐项绑定 Memory owner、精确 revision、Replay purpose、使用时当前 policy，以及上游 context 许可；另外取得独立 ModelUpdate consumer lease。source readback 或 Stored hash 都不能替代上述能力。

对于第一 Decision 的因果证明，仍需原 Learning writer 的预约和新私有 live permit。对于有用性，仍需独立需求/heldout、学生自身 rollout、实际成本与可信 baseline。当前材料保存与读取的源码正确性不证明这些目标已经实现。
