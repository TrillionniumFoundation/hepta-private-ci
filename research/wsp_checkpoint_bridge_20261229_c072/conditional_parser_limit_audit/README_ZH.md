# 条件恢复回放的 parser 限额冲突：固定旧源码只读诊断

本包只读分析已经失败的唯一一次条件恢复回放。它确认一个明确的父子进程资源合同不兼容：回放 harness 把 `RLIMIT_FSIZE` 的 soft 和 hard 同时设为 16 MiB，而该旧 Runtime 的 model parser 要求把二者都设为 64 MiB。对没有 `CAP_SYS_RESOURCE` 的进程，这会请求提高继承的硬限额并产生 `EPERM`。这是足以阻断 parser 启动的静态冲突，不是模型质量失败。

**实际原始错误只记录了通用 `setrlimit` 失败，没有记录资源种类。** 因此，本包不声称已经通过 syscall trace 证明 FSIZE 是本次首先失败的一项。AS、CPU、NOFILE 在循环中更早执行；若其继承 hard 也低于请求值，同样可能先产生该错误。原回执没有这几项的 `getrlimit` 或 worker capabilities 读数。这个剩余不确定性不能由 cgroup 内存峰值替代。

## 已绑定的执行和源码

- 实际旧 binary SHA256：`ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`。
- 原构建记录所绑定 source：`2d6af0fc259986e2a048c1fc783b800fe987805f`。本次没有重建 binary。
- 冻结回放协议：`d51ce5086a9d0b8b04a1befab1567fefc96ac0a1695c242870fadedb0acb5e21`。
- 唯一失败公开结果：`458bd39b2b6d0e07aaa8f1b3d2b27e33204974b30522742d35fbd064816f67f8`。
- 原 patch RPC receipt：`ae51d650b5c0d4bf6cfa66e33d36cd97f2306975feac7bf39308103ef5d13702`；权重和请求仍留在私有目录。

`SOURCE_RETRIEVAL.json` 保存从该固定 commit 读取两份源文件的真实 GitHub 回执，`pinned_source/` 保存其完整字节；重新计算 Git blob SHA1 与回执匹配。`INPUT_BINDINGS.json` 绑定已失败的协议、结果、执行回执、harness 相关源及此前 binary/source 关联记录。此关联继承原构建证据，不把最新 `0d1` 的 CI 或新增 FirstPassage guard 资格赋给旧 binary。

## 冲突发生的路径

1. 冻结 `replay_engine.py:163–164` 先设置 CORE=0 和 FSIZE=(16777216,16777216)。
2. `native_transport.py::Stdio.__init__` 通过普通 `subprocess.Popen` 启动既有 Runtime stdio，没有设置或提升资源限额。
3. 固定旧源 `src/mcp/rea_model_worker.rs::inspect_isolated` 使用 `current_exe()` 启动 `rea-model-worker --request ...`，也没有修改继承限额。
4. `serve_once` 在解析 JSON、读取源文件、调用 `tighten_after_read` 和 `inspect_file` **之前**执行 `apply_limits()`。
5. `apply_limits()` 对下表每一项构造 `rlim_cur=allowed`、`rlim_max=allowed`，直接调用 `setrlimit`。这里没有先读取继承值，也没有将请求值向继承 hard 取最小值。

| 顺序 | parser 请求资源 | soft = hard |
|---|---|---:|
| 1 | RLIMIT_AS | 805306368 B（768 MiB） |
| 2 | RLIMIT_CPU | 25 秒 |
| 3 | RLIMIT_NOFILE | 64 |
| 4 | RLIMIT_CORE | 0 |
| 5 | RLIMIT_FSIZE | 67108864 B（64 MiB） |

最后一项来自固定旧源 `src/mcp/rea_model.rs:40` 的 `MAX_INDEX_RESPONSE_BYTES = 64 * 1024 * 1024`。这不是另一个 16 MiB `MAX_HEADER_BYTES`；混淆两个常数会遗漏冲突。

Linux man-pages 的 [`getrlimit(2)`](https://man7.org/linux/man-pages/man2/getrlimit.2.html) 说明：fork 子进程继承资源限额，execve 保留它们；无相应 capability 的进程提高 hard 会返回 EPERM。本包据此作静态推断，没有尝试提升限额、获得 capability 或运行探测 parser。

## 实际失败阶段与有限结论

唯一原执行报告 `FAIL_OR_BLOCKED`，patch tool RPC 为 1，成功 patch 为 0，HIA ABI 调用为 0，restore RPC 为 0。原 Runtime 在收到 EOF 后以 0 正常退出，无强制清理信号。cgroup 记录峰值 51060736 B，oom/oom_kill 均为 0。原 source、候选输入、config、binary 的前后身份检查通过。

这里的 `exit 0` 仅是 stdio controller 正常关闭；它不能把失败的 patch 或整个回放算作成功。原 RPC 内部 model parser 的 exit status 为 1，原错误精确为：

```text
model parser failed (exit status: 1): Error: cannot establish model parser resource limits

Caused by:
    Operation not permitted (os error 1)
```

原独立源审 `INDEPENDENT_RUNTIME_SOURCE_REVIEW_ZH.md` 未发现该嵌套限额冲突；它没有读到上述 parser 启动源。本新增诊断明确补上这一遗漏，保持原审查、原协议、五份冻结源和原失败回执不变。

## 本次没有执行的动作

本次没有调用模型、parser、HIA、patch、restore 或新构建；没有调整父/子限额、policy、config 或能力；没有重试原失败回放。要完成原生条件恢复链，后续必须先使执行协议与旧 parser 限额兼容并接受独立审查，再由单独的新执行证明。单靠修改本诊断文档、以前成功的无条件工件链、或本轮 9489 次独立 HIA 资格，都不能把这次失败变成成功。
