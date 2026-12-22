# §9C.1 六项测试源码静审范围

读取原件为 main `/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/source/codex-rs/hepta-agentd/tests/support/shared_ridge_descendant.rs`：13,956 字节，SHA256 `02f813e7d0e1f77803265dce0d9240b8ad136cc6bf89b1d7ffb1731fb007c6cb`。本目录保留该读取快照。它是编写过程中的独立读取身份；并未假定将来冻结候选仍为相同字节。

本次仅静读，没有启动任何测试。文件包含六个 `#[tokio::test]`，它们的预期覆盖分别是：双目标授权后固定原始 anchor 的完整成员与数值不变；旧 policy／旧 relation 和错误 recipient 被拒绝；不同包装去重、顺序无关、缺成员及改坐标被拒绝；旧 grant 和新 grant 各自保持独立的当前义务；另一个真实 Memory 克隆不能用等值 receipt 替换当前组合；已进入新来源读取后的 Future 取消关闭 parent 和 Prepared。

## 取消观测的实际结构

测试没有修改生产读取，也没有把真实 owner 换成 mock。它在同一 fixture 和原始空附加 batch 上，先给真实 `prepare_fixed_anchor_ridge_state_v1` Future 安装局部 tracing subscriber，测得包含 `SELECT` 和 `shared_experience_use_events` 的 SQLx 完成事件数 N。第二步对新公开入口设置 N+1 通知，再在通知后丢弃 Future。该 fixture 的 `FixedAnchorStateInnerV1.batches` 为空；新入口在第一个 `collect_fixed_anchor_state` 前没有其他 Memory 查询，因此在已读源码顺序下，第 N+1 个匹配查询来自后续新来源读取。原始 helper 已在此前返回并恢复父 loaded consumer，正好针对第一版的取消窗口。

`Notify` 分支被优先轮询，但通知本身不强迫被测 Future 立刻暂停；实际 Future 仍须再次返回 `Pending`。如果它提前完成、SQLx 日志不可见或没有观察到 N>0，测试明确失败。只读审阅不能预报该测试在当前构建日志配置下会通过。通知不是授权条件，也没有改变生产控制流。

## Memory 替换负例

`cloned_store` 通过真实 SQLite `VACUUM ... INTO` 创建独立数据库，重新打开真实 CognitiveStore，并先要求原 receipt 完整相等。随后分别检查 host B 不能使用 parent A，以及独立读入 parent B 后即使目标 descriptor 等值，也不能复验 Prepared A。两处都是实际组合替换负例，没有通过篡改生产 owner 或伪造当前 capability 达到测试条件。

## 限定

这六个函数均尚未由本审阅者执行；此文件不是 PASS 台账。取消事件计数与阶段对应关系只论及已读的这个 fixture／源码布局，未来插入新的匹配查询或修改原始 batches 时须重新评估。它也不证明进程终止会执行 Drop，或证明 §9C.2 的文件 journal、跨进程恢复、安装和 readout 已实现。
