# Exec drain R1：实际前缀握手的窄修订

SOURCE_ONLY。固定父 commit 1c67c0345046be28b5b5142fa5954ea510959950 / tree 7327b23eb80a14d8d9f1feb4a2de09e17bff0a8f。父源码两件已从该 commit 完整读取，逐字等于 V2 packet 6dba67f2ef798752a070fe8f2937879545f7b2ac 的 final。原包和已发布提交均保留。

本候选只修改 codex-rs/core/src/exec_tests.rs 中 R1，一件源码 33 增/5 删，总 38 changed lines。生产 exec.rs、两 armed drop_guard、主错优先、原期限、R2 满 send 握手以及其余回归全部原字不变。无依赖/权限/普通 refs 变化。

## 修订内容

旧 R1 的一次 yield_now 不能证明两个 reader 已进入特定 read-wait。新 R1 先向两真实 pipe 各写 13 字节前缀，经真实 consume_output/read_output 收集 stdout/stderr 的全部 ExecCommandOutputDelta；以流身份与逐字前缀验证，允许任意合法分块。收齐后才 drop 真实 consume_output Future，外部 writers 保持到观察 channel 关闭之后，因此不能由测试主动 EOF 获得假阳性。

测试名称改为 consume_output_drop_cancels_readers_after_both_prefixes_are_delivered，明确只证明双方读取并交付前缀后 owner 取消会使 senders 退休。它不声称每个 task 已 poll 下一次空 pipe read，不依赖 yield_now 的调度次序。R2 保留满队列 send 的独立观察。

此测试用开放事件队列排除容量等待；没有额外生产队列。固定可写数据总量仅 26 字节，writer 在握手后不再写入；每个 delta 对应非零已读 chunk，正常源码下总事件数量至多 26。该局部 fixture 不变更生产容量合同。

## 辨别力与限制

去掉生产两 guard 时，在 writers 保持、owner Future 已被 drop 且不再被 poll 的情况下，两 reader 仍持有 sender 并继续等数据，最后 recv 无法由 EOF 或 owner drain timeout 正常完成；新增握手同时排除了“尚未观察任何 reader 工作”这一前件缺口。这是源码资格设计，尚未实际运行对照。

不承诺 OS 异常、runtime 完全停止或非合作调度下硬实时收口；正常 gate 必须实际确认编译与执行。1 秒仅为原 fixture 的有限 watchdog，没有延长/更改生产 drain/expiration。

## 文件与验证

before/after 为完整 57,903 / 59,364 B 原测试文件；unchanged/exec.rs 是完整生产源。COMPLETE.patch 只含 R1 差分；TEXT_STATIC_CHECKS.json 是 11 项字符串/身份检查，不是 Rust/AST/测试通过。

根 AGENTS 本次按固定父全文回读，与父 V2 规则原字一致。原 V2 的更深 AGENTS 发现、完整 just/runner/nextest/toolchain/lock 支持闭包仍按该包自身时点保留；本候选没有执行或冒认新 normal source closure。

正常门保持 just test -p codex-core → just test → just fix -p codex-core → just fmt，FIX/FMT 后不自行复测。完整执行 source/lock/资源由 Root 的新实际准入核验；当前全部 UNRUN。禁止拿 11 项文本检查或文献读取替代这些门。
