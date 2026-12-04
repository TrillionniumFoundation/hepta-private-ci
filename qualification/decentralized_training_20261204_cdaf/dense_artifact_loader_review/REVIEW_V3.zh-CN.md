# Ordinary dense artifact loader：v3 差分复核

**v3 源码修订通过本次独立只读复核，可以进入既定的一次同源 native 资格。DENSE-R1 在源码层已修复。** 本人没有编译、运行测试、修改产品源码或创建缓存；下面对测试的描述是已检查的测试设计，不是本人执行结果。实际通过数、编译结果和最终格式化后的 source identity 由唯一资格负责人记录。

## 固定身份

- base commit：`113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`。
- base tree：`1d135473c81fadf42ea8617b2fc6ce8c7de28783`。
- packet：`neuron-audit/dense_artifact_packet_v3.json`。
- packet SHA-256：`bb7a7cf6d4905d27d8ed75aa5506ec1c247868d5ebcc0e2450ec18288cc505c8`。
- 7/7 packet 内容、自带 SHA 与本次观察的 worktree 文件逐字一致；具体 identity 见 `REVIEW_V3_RECEIPT.json`。

首稿 `REVIEW_INITIAL.zh-CN.md` 与其 receipt 原样保留。这里审的是 v1 到 v3 的差分，不把首稿缺陷从历史中删除，也不把随后的 native 资格结果提前写为通过。

## DENSE-R1 修复核对

`current_registry` 现在接收私有 `FnMut` 时钟，在读取真实 CURRENT 前采样一次，完成 head-chain/snapshot I/O 和 registry pin 检查后再采样一次。第二次时间用于以下全部原有效性条件：

1. source 的 policy 与 Memory 时间窗口；
2. parent 与 candidate 的 V2 manifest 时间窗口及 owner 当前已安装的 dataset withdrawal frontier；
3. 实际 owner readiness，包括 writer lease 和 writer signer 的时间条件；
4. 原 opaque current view 的 service binding/head/record 数与当前 head signer/witness 有效性。

已回查原 owner 的 `revalidate_current_registry_view`：这一步只比较已持有的 service 与 opaque view 状态并检查 immutable trust 中的时间条件，不再执行 CURRENT 文件 I/O。所有生产调用点传入 `SharedTerminalClockV1::NativeMilliseconds.now()`；可注入时钟没有成为 public loader 参数。

load 在 payload I/O 后仍重新向原 Memory owner 读 source，随后走修复后的 current 检查。predict 的 `model.state.take()` 仍位于 source await 之前，所有失败和取消路径仍在恢复 `Some(state)` 之前退出；修复没有引入旧 cache 回退。

这个边界是“最后一次真实 I/O 之后、同步有界数值使用之前检查实际时间”。它不构成跨 Memory/artifact owner 的原子撤权锁，不保证 wall clock 在所有后续指令之间不变化，也不允许把预测结果当作未来 FinalUse 的永久许可。

## 有区分力的时间控制

新增一个 unit test，循环五个窗口：source、parent manifest、candidate manifest、writer lease、head signer。各窗口实际生成并读取 signed CURRENT 与真实 registry snapshot：

- 固定旧时间的 control 两次返回 `before_io`，同一组真实文件和签名有效，普通 dense 数值结果为预期值。
- 变化时间的 control 第一次返回 `before_io`，第二次返回 `expiry + 1`，要求恰好两次采样、`numeric_entries == 0`，并检查各原拒绝分支。

这是同一个生产 helper 的私有时钟控制，不需要 sleep 或换用假 owner。固定旧时间的 control 展示旧时钟语义为何区分不了跨期，但没有执行旧首稿二进制；不得写为已重现一次真实磁盘阻塞时序。

unit 不复制 `PublishedDenseCellHeadV1` 的完整状态机。错误后 permanent Unavailable 的组合结论来自公共 predict 的 `state.take()` 路径与已有 integration 控制；11 个 integration 覆盖真实 source revoke/revision、dataset withdrawal、generation/owner 错误后的再次使用等。共同资格应包含这 11 个 integration 和新增 unit，而不只运行 packet 中单独的 integration 命令。

writer-lease 窗口 fixture 的 CURRENT witness 也使用 lease 的截止时刻；新时间先命中 owner readiness 拒绝。它足以覆盖该检查分支，但不是“仅 lease 过期且其它所有窗口保持不变”的独立隔离实验。head signer 窗口则保留单独的原 signer 拒绝分支。源码中的 witness expiry 检查另外保留，不能把五个分支写成对所有时间字段的穷举。

## parent Replay 绑定及其进展限制

v3 除了 candidate，还要求 parent lineage 包含当前 exact source-use digest、parent head digest、encoder digest 和 source profile。新增 integration 构造真实已签名登记的 parent，删除其当前 source-use commitment 并一致更新 child 的 parent manifest digest；loader 必须拒绝 `parent Replay lineage`。这排除了“签名仍合法，所以任意旧父模型来源也继续获许”的错误推断。

这里的 source-use digest 包含 source owner、policy、消费者与 workspace、Replay parameter scope/recipient、policy revision、expiry 和原 source support。因而这是**同一个 exact current Replay use** 的窄适配：

- grant revision 或 expiry 被合法更新，原 parent/candidate 中的旧 commitment 也不能被当作当前 grant；原缓存会关闭，重新加载不能仅靠保留旧 manifest 恢复权限。
- 不能把 source frontier 变化、换来源、多人来源集合或旧父模型中的其它影响改写成同一个 grant。
- 它没有证明 parent 的所有历史训练来源仍允许继续学习。要实现跨来源或长期在线更新，必须由各个原来源 owner 提供完整撤权闭包与继续使用语义，而不是删除 digest 等值检查。

dataset withdrawal 的继承并集和 Memory Replay 的当前读取依然是两类独立条件；一个通过不能替代另一个。签名绑定的 lineage 是发布者承诺的内容，也不凭自身证明原训练实际读取了哪些来源。

## 其余边界保持

v3 未改变首稿已核对的 Ed25519 CURRENT 验签、全 V2 manifest/support pin、ordinary payload 长度/hash/canonical codec、cell/encoder/shape/generation、非 action 参数保持和 DENY_ALL 输出。`training_use_digest` 仍只是已登记 commitment，没有转为训练授权、原始 fit 执行证明或 utility proof。

共享 fixture 移到 `src/dense_cell_head_test_support.rs`，通过 test-only module 和 integration 的 path 使用；其签名 key 暴露仅用于 test fixture。BUILD 将它加入 integration compile data，未新增生产签名来源。旧 support 文件的移除限定为已知 v1/v2 SHA，避免覆盖未知并行内容。

本次差分没有发现新的独立阻断。发布描述应保持为“真实签名 artifact owner 下的 ordinary dense artifact 冷加载与当前只读预测适配”，并继续列出生产训练授权 adapter、跨 source/frontier 进展、独立效用验证、adoption/FinalUse 和全部原来源撤权闭包等未完成条件。
