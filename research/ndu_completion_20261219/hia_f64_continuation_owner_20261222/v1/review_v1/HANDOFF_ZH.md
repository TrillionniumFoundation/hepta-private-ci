# HIA F64 owner 最小实现交付

目录为 /home/qian-qi/.cache/ndu-hia-f64-continuation-owner-282018167c22-v1；18 件拟发布文件已停止修改。
SOURCE_MANIFEST.json：3478 B，SHA256 b6d89c84a212f03e1a31d93b2ce088c03de02747176c5ead3e22a92b673e1ad3。
建议 Git 前缀：research/ndu_completion_20261219/hia_f64_continuation_owner_20261222/v1/；沿相对路径保留 source_v1、references、qualification_v1。
PUBLISH_GROUPS.json 给出 6 组，实际行数 230 / 308 / 265 / 308 / 324 / 3；其中 E 是两件既有源的完整同字节机械引用。

| 接线 | 实际使用的原接口 | 新文件 |
|---|---|---|
| 条件字值提案 | 当前 v8 const/bit.and/compare/bool/select | source_v1/word_proposal.hepta |
| 保留 lease 调用 | HIAAgentService._lease/_native/_context 读取与 invoke_lease 效果 | source_v1/host_backend.py |
| 整批持久 owner | 原 SnapshotOwner FULL/WAL、typed-wire、_begin/_finish/_replay | source_v1/bias_owner.py、owner_lock.py |
| 事前控制预算 | 同一 boot/monotonic 截止；双方向 2n 调用槽；实际 intent/receipt/complete | source_v1/word_ledger.py |
| 真实模型费用口径 | 固定原 forward_ledger.py 保存 report | source_v1/registered_linear_cost.py |
| F64 continuation 字值 | 原 FrozenJointEntropicTargetV1::new；目标随后原样传 JointPortfolioHostV1 | source_v1/continuation_words.rs |

实际 H 1a2a61042c6-d253-17b13 为 source metadata/AST：exit0、396/0 B 双 EOF、complete/durable/confirmed；8 件 Python AST、15 件源首末相同、两引用 Git blob 相等。未 import 候选、未测试、未编译、未运行 HIA/模型。stdout 的 published_files=18 仅指拟发布包文件数，Git 尚未由我写入。
完整 request/start/status/read 在 review_v1/STATIC_METADATA_ACTUAL.private.json；公共终态投影为 review_v1/STATIC_METADATA_ACTUAL.json。

资格源码包括 13 个 Host unittest 方法（subTest 展开计划20情形）、12 个真实 HIA 字值案例和4类 ABI 拒绝、4个 Rust 方法；均未执行，根需先审阅/发布/绑定正常运行时后派发。
本实现没有硬件或跨64字原子 CAS、浮点 continuation 求值、真实模型应用或生产 adoption。新 Core/native/lease 身份仍为空，不能拿旧 UNKNOWN 或 v9 成果补填。
可信完整质量 validator 仍需接入真实保存证据；不能用 inner assess 或 accepted 布尔替代全部 H/Owner/来源闭包。当前 S3 六候选都拒绝，不能发布权重。此次源码提供真实已有接口上的 host 字节协议与明确待闭合的执行边界。
