# §9C.1 第二版：取消安全与 Memory 实例绑定独立静审

## 结论与证据边界

对下表四份实际源码、实施者的修订记录及第一版差异逐项审阅后，第一版发现的两项缺口在这些第二版源码中已经修复：新入口在异步取消时关闭父句柄；父对象、后代 host 和已经准备的输入绑定同一进程内 Memory 实例。这里的结论是源码静审结论。本审阅没有编译、运行 Rust 测试、签发 grant、执行模型或安装任何 Cell。真实授权、取消回归和 §9C.2 的持久 readout owner 仍需由实施者的后续门槛证明。

冻结协议为 `PROTOCOL_9C1_9C2_V1.md`，9,857 字节，SHA256 `28acfc5cc00ef97eace0e4a65f179b86a98f168754b8184bb13066cd6899df73`。第一版七文件快照与两项发现保留在相邻 `core-v1/`，本目录不覆盖它们。

## 精确读取身份

源码原路径均在 main 的 `/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/source/codex-rs/hepta-agentd/src/`。本目录 `source/` 保存独立读取的原字副本；`READ_PINS.json` 记录读取身份。以下字节数和 SHA256 也在本地再次核对，读取没有被视为多文件原子快照。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `shared_ridge_parent.rs` | 6,204 | `d0ae809e73f59958732158b222f766bab35b186ec63e981c2efa27ffc80fd2e9` |
| `shared_ridge_descendant_target.rs` | 5,627 | `a4362bd21a98b0b095e6d5648507eb18a2384b79115720fcc7e64c8c05314f2e` |
| `shared_ridge_descendant_sources.rs` | 12,860 | `53544708ca1bf0741f36be29e88b6464dd78a03400cdab35892ad39d157b8bdb` |
| `shared_terminal_cell.rs` | 21,355 | `5fb2fd1498b7f4ca22f6644e45fd57bc8bab169166b0fe5d4bcbc9d149e556a5` |

实施者修订记录的原字副本是 `APPLIED_9C1_REVIEW_REVISION_V2.original.json`，1,329 字节，SHA256 `1c5909d7ee9ec0804107407264b6e82336922773ab2df38684cf4bc4c67cda62`。四项前后身份与实际差异相符。

## 一、异步取消修复

第一版仅在 `.await` 返回 `Err` 后执行 `parent.loaded.take()`。内部旧闭包核查成功时会把真实 loaded consumer 放回父对象；后续 Memory 读取若停在 `Pending`，丢弃外层 future 不会运行该 `Err` 分支。这正是第一版不能满足取消后关闭承诺的路径。

第二版新增 `RidgeParentUseGuardV2`，持有父对象的独占借用。两个公开准备／复验入口都在消费旧状态以及任何 `await` 之前构造 guard。其 `Drop` 在尚未提交时取走 `parent.loaded`，只有完整成功路径最后才 `commit()`。因此普通错误、`?` 提前返回以及已启动 future 的取消都会执行同一关闭动作。内部帮助函数临时恢复 loaded consumer 不再越过这一外围保护。Prepared 输入仍先 `take()`，因此失败或取消不会留下可再次直接使用的旧输入。

目标工厂原有 take-before-await 结构继续保留：先取走父对象的 loaded consumer，成功末尾才恢复。新的 Memory 身份不匹配错误发生在取走之后，同样关闭父对象。

这一论证适用于 future 已经被 poll、进入新入口之后的取消；从未 poll 的 Rust async future 尚未执行函数体，不能据此宣称它已经消费任何状态。进程突然终止也不会执行 Rust `Drop`；跨进程恢复资格必须由 §9C.2 的实际持久 owner 重新建立。

## 二、Memory 组合绑定修复

`CurrentPublishedRidgeParent` 新增私有 `Arc<CognitiveStore>`，只在真实 `read_current_published_ridge_parent` 成功后从当前 host 取得。目标工厂和后代 `collect_descendant` 入口都对父对象与原 host 执行 `Arc::ptr_eq`。这样，仅具有相同 policy、receipt、row 内容和 owner 名称的另一个 Memory 实例，不能被装配成该进程内父对象的替代 owner。

`AuthorizedDescendantInnerV2` 同时保存创建时的 Memory Arc；公开 Prepared 复验在执行闭包读取之前核对它与当前原 host 的 Arc。此检查和 collector 对 parent 的检查一起覆盖了 parent／host／Prepared 三者的组合，而非只证明新旧两个 purpose host 互相共享某个 Arc。

这些 Arc 检查是进程内组装约束，不是持久授权、文件身份或跨进程 capability。正常重开必须从真实 Memory、Ledger 和 artifact owners 创建新的父对象与当前资格；不会把指针数值序列化进 sidecar。修改不扩展旧 V1 scope 或原 Generator 权限，也不以 receipt 值相等替代新入口所要求的 owner 实例相同。

## 三、未改变的检查与待验证边界

本修订没有改变第一版已经读取的完整 row/member 对比、固定 g1 数值目标、实际 g2 父模型绑定、新 exact-scope 授权、原 Generator 核验和旧／新闭包当前读取。它没有新增 g3 fit、publish、install、adopt 或外部效果权限。

取消回归应明确实际测试到哪个阶段。现有 Memory `pool` 和读事务构造器是 crate-private；检索命中的 retrieval test hook 也在 Memory crate 的 `cfg(test)` 域，且不是 shared-experience 读取入口。固定 poll 次数、外部文件锁或 SQLite 写事务存在本身，都不能证明已经越过旧闭包复验。可以分别保留真实 owner 的 guard 取消机制检查和公开 future 的实际取消检查；若没有阶段可观测证据，不应把二者合称为确定覆盖后续所有 await。

第一版摘要中的 `new_authorization_count` 当前计数对象仍是唯一新 row-source entry；它不能被报告为独立 Decision 签名数量。此点为统计口径限定，不影响上述两项修复。

## 审阅状态

已把两项修复静态成立的结论直接反馈给实施者与 root。后续源码若改变上述文件，须以新身份复核；本报告不为尚未读取的 §9C.2 实现、未运行的测试或任何完整系统能力背书。
