# 在新版 Worker 中逐个核对原有的 64 个接受前缀

[上游 #8795 的固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/102190b01115d828a8b075a479f8a5fe4fd77313/codex-rs/hepta-infer-worker-host)已经提供从实际所有者截取已接受前缀并构造直接损失输入的接口。本轮在隔离的该版本源码中编译[消费程序](prefix_history.rs)。从研究基座移植对应的 22 处路径变化后按文件核对，额外插入研究示例及其两个适配模块。没有替换工作分支上的正式 Rust 源码，也没有以较早的基座冒充新版。

[上一次](QUARTER_ZH.md)只对最后一个前缀调用了一次真实 HIA 损失核。这次先核对[旧历史清单](after_worker/series.json.gz)和原有的两侧保护区、输入、输出及工作区。新进程只消费已保留证据。[两次独立启动](prefix_history.py)分别从同一内容的副本冷开，逐项检验以下关系。

- `capture_accepted_prefix` 生成 64 个不同的身份，计数从 1 到 64，未发生的下一项被拒绝。`require_accepted_prefix_current` 每次通过。原 MEM 流程的调用下界与上界仍同为 200，待处理项为空。
- 对每个 `MemDirectLossInputV1::from_accepted_prefix`，以真实顺序从原目标和完整候选头逐项重算平方和。与工作进程给出的两个 Q48 整数分子完全一致。最后一个前缀的数值区与旧请求的前 48 字节相同，损失差与旧原生输出相同。
- 用原始请求解码并验证旧返回成功。用新版构造的 64 个不同请求逐个核对同一旧返回，全部拒绝。数值吻合不授予另一个上下文接受旧回执的权力。新调用数为零。两个进程的[结果](prefix_history.json)完全相同。原目录和核对副本各 632 项、原始调用的 9 项保留文件摘要均未改变。

## 第一次有害更新发生在哪里

设 $Q=2^{24}$。实测第 $n$ 个候选的偏置是 $nQ/128$，输出取偏置的四分之一，父偏置为零，所有目标为 $Q/64$。在相同前缀的 $n$ 项上逐项相减，得到

$$
L_{\rm parent}(n)=n/4096,\qquad
L_{\rm child}(n)/L_{\rm parent}(n)=(1-n/8)^2.
$$

偏置累计到第 8 项时误差最小，第 16 项打平，第 17 项开始超过父版本。64 个前缀中改善 15、平手 1、变差 48。末项的 49 倍由全部前缀独立重算支持。目标是协议预先给定的同值反馈。这个反例能排除固定累计步长在所有接受历史上的单调保证，不能据此规定所有任务都在第 8 项停止。后续的候选步应根据曲率、已有信用与未决反馈计算，参见[未决反馈的最坏情形界](PENDING_ZH.md)。

## 复核条件

在指定的上游快照中，将本分支 [owner.rs](../../codex-rs/hepta-agentd/examples/mem_credit_native/owner.rs) 和 [ports.rs](../../codex-rs/hepta-agentd/examples/mem_credit_native/ports.rs) 保持原相对路径，复制 `prefix_history.rs` 到 `codex-rs/hepta-infer-worker-host/examples` 内。在 `codex-rs` 下执行。`HISTORY`、`RETAINED` 要求原始 CJ04 历史与上次已保留的损失调用目录。摘要不足以生成这些私有字节。程序不需要任何原生调用端口。

```sh
cargo build --locked -p codex-hepta-infer-worker-host --example prefix_history
EXE="$CARGO_TARGET_DIR/debug/examples/prefix_history"
python3 -B "$R/prefix_history.py" "$EXE" "$HISTORY" "$R/after_worker/series.json.gz" "$RETAINED"
just test --locked -p codex-hepta-neuron --retries 0 --test-threads 2
just test --locked -p codex-hepta-infer-worker-host --retries 0 --test-threads 2
```

本次默认测试为神经元库 403 项通过、0 跳过，Worker 197 项通过、1 跳过。后者是[另需冻结库配置的双父原生集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/102190b01115d828a8b075a479f8a5fe4fd77313/codex-rs/hepta-infer-worker-host/tests/mem_credit_native.rs)。此处的回放不能计作该测试通过。不同快照的同名测试不累加为独立覆盖。`just fix -p codex-hepta-infer-worker-host` 和 `just fmt` 均正常退出，静态检查仍有多项警告。格式化只改变研究示例。执行时源文件摘要为 `566f1e9bce9fe672c581491d7bd7975d209952541cceb87b3cbf9442932302ad`，提交的格式化版本为 `e191be5e107b8ac431399fe819cca3d6158a47ef0137a4d86010926e367f8ddb`，按仓库流程格式化后没有重跑测试。
