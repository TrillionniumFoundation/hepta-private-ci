# Agentd 七项 fixture 来源锁的精确续审

本阶段审阅实际失败 checkout `64750e79652f310ac1511a7db04e8a90f96bc269` 与根聚合候选 `3636fb37aa1724488ed5922f7e83dbb8107f80c9`。没有运行测试、validator 或模型。原 run 53268590867 的两个 consumer 均在同一来源判等处失败；三份完整日志及所有任务元数据已保全于 [e33fd8cfa2ebc06048ff1d7b4492d00f99931b56](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e33fd8cfa2ebc06048ff1d7b4492d00f99931b56) 的 `ci_703_followup_v1/`。

## 1. 被锁前像已逐字定位

| 被锁文件 | 匹配旧 SHA256 的固定前像 | 当前 Git blob | 完整差异 |
|---|---|---|---|
| `tests/support/native_same_domain_rank_loop.rs` | `da78cabda41d6a52614c0c37e3c89d6b6bc7d6c9`，blob `bf3cf61476691e61528175245bc87990d070a6cd` | `fbe0b3f509d4826f5d4210aada201bb64ee30b6a` | 仅增加 1 行 crate 别名 |
| `tests/terminal_cell_owner.rs` | `03a87690ba42eeaea82d5db907806a641bb57f43`，blob `38e79e5303dc9c776ced610505a412f122ea1b13` | `1b4c0a0f8e6e26cf515efee4a0c24b7246be313b` | 6 行增加、2 行删除，限线程句柄收集写法 |

路径均位于 `codex-rs/hepta-agentd/`。旧摘要不是根据当前源码猜测或重建的：读取这些固定提交的完整原文件后，分别得到政策原值 `9ab6ce86…` 与 `a07855e6…`。完整前后差异保存在同目录的两个 `.diff` 文件。

## 2. Same-domain fixture：同一产品 crate 的名称绑定

新增语句仅为 `use codex_hepta_agentd as rank_product;`。它使已存在的 `evaluation` 子模块可通过 `super::rank_product::…` 引用同一个产品 crate，没有引入替代实现、可伪造的 handle、额外入口或权限。

另核 `native_same_domain_rank_loop_evaluation.rs`：前后完整文件可以仅以 8 个 `use codex_hepta_agentd::` → `use super::rank_product::` 的字面替换互相还原；CognitiveContextItem、holdout provider/source/inputs、evaluation context 和 3 个标识/语义函数仍来自 `codex_hepta_agentd`。`native_capture_ranker_evaluation_owner.rs` 前后 blob 同为 `db9180fa90915aeea08af035ed181ee082299a1b`。这项判断限定在被锁父模块的明确别名绑定，不推及别的包含该 helper 的模块。

完整父 fixture 中的签名角色、源引用、真实 owner 请求、held-out evaluation、`DENY_ALL`、未观察 abstain 拒绝、修改 source revision/query 拒绝、冷进程不重放物理请求，以及原 owner 可写目录与其余文件逐字核对均原样保留。provider 输出与 Observer 标签仍是受控 fixture；不把它们变成真实用户效用证据。父测试和只能由父启动的 ignored cold child 的属性、名字及执行关系未变。

可审核来源：[旧父模块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da78cabda41d6a52614c0c37e3c89d6b6bc7d6c9/codex-rs/hepta-agentd/tests/support/native_same_domain_rank_loop.rs)、[当前父模块](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3636fb37aa1724488ed5922f7e83dbb8107f80c9/codex-rs/hepta-agentd/tests/support/native_same_domain_rank_loop.rs)、[当前 evaluation helper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3636fb37aa1724488ed5922f7e83dbb8107f80c9/codex-rs/hepta-agentd/tests/support/native_same_domain_rank_loop_evaluation.rs)。

## 3. Terminal fixture：并发收集的等价改写

原写法是 `(0..agents).map(|agent| scope.spawn(...)).collect::<Vec<_>>()`，随后才 `jobs.into_iter().map(|job| job.join().unwrap())`。当前写法是先分配 Vec、循环 push `scope.spawn(...)`，循环结束后执行完全相同的 join。**旧 collect 已经在 join 前消费整个 iterator，所以不能把这次改写称为修复旧串行执行，或据此宣称并发性能提高。** 两种写法都只保证先提交所有 spawn 再 join，不保证线程同时到达任何屏障。

审阅范围包括完整线程闭包与其余测试。工作负载仍为 `(agents,pairs)=(1,32),(1,128),(1,512),(4,128)`；每个闭包独立调用 `Fixture::new()`，再调用原 `writer_with_limit(4096)`。原原子 serial 加进程号生成各自 root；原目录/文件 handle、`LedgerWriter::from_durable`、签名角色、witness、acknowledged recovery、payload/registry reload 与每个 owner 的断言未改。容量预分配不是新共享 owner，也不是新的权限或 setup 路径。

被忽略的 history/profile 属性仍明确不是 SLO。其余真实 owner/withdrawal 测试中的 Recall 与 Replay 分离、错误 workspace/scope/source、typed publication owner binding、failed CURRENT 后 handle 不复活、artifact/source withdrawal，以及 acknowledged receipt 与未发布操作的区别完全保留。没有更换 test IDs、添加 ignore、放宽断言或调整 deadline。

可审核来源：[旧 terminal 文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/03a87690ba42eeaea82d5db907806a641bb57f43/codex-rs/hepta-agentd/tests/terminal_cell_owner.rs)、[当前 terminal 文件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3636fb37aa1724488ed5922f7e83dbb8107f80c9/codex-rs/hepta-agentd/tests/terminal_cell_owner.rs)、[原 Fixture 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3636fb37aa1724488ed5922f7e83dbb8107f80c9/codex-rs/hepta-agentd/tests/support/terminal_cell_owner.rs)。

## 4. 接受的代码变化及保护范围

据上述完整前像与上下文，接受这两个既有、有意且保持所审边界的源码变化。候选仅更新 `hia/agentd_fixture_policy.py` 的两项 SHA256 字符串。把这两个新字符串换回旧字符串，整个文件逐字恢复原件；7 个键及顺序、另 5 个摘要、所有函数和拒绝条件均不变。

特别保留：3 个 writer profile 的准确 feature 组合；编译 inventory 的身份/数量/ignore/filter 验证；必须出现的 owner/production/parent 用例；child/provider 排除边界；独占 history override；跨 profile 无遗漏无重复；JUnit 与跳过数量匹配；执行后再次读 inventory 和全部 7 个 source。`whole_product_qualified=False` 与 provider obligations 不变。

这不是对所有传递依赖新增七项以外的覆盖声明。父模块 helper 的审阅记录只解释本次差异，没有增删原七项准入集合。根候选 3636 相对 e518 的完整 70 路径 compare 不含本次 policy、测试、七项 fixture 或已读 helper 变化。

## 5. 定向验证尚未运行

`TARGETED_PROTOCOL.json` 冻结一次 `python3 hia/tests/test_agentd_fixture_policy.py`：原 16 个方法全部执行，不选择子集、不改测试。成功条件为完整日志中的 16 tests / OK、零失败/错误/跳过、退出 0，以及前后来源不变；任何失败保存首轮原件，不因结果重新选择摘要。

原套件有一个真实 Cargo/nextest 的无第三方依赖测试夹具，并沿用其原有明确 engine mocks。它可以核验调度/来源/筛选/记录规则，不构成真实 Agentd 产品或 native HIA owner 运行通过。本提交只具静态等值/来源审阅；动态结果仍为 0。
