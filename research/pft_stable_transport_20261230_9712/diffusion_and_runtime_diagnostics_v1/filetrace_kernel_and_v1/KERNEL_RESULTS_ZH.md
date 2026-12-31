# Kernel 生命周期实际结果：固定 toy 通过

## 结果与适用范围

这是一轮真实内核生命周期 toy 实验，原始结果 status=passed，正常任务框架终态 succeeded、exit 0，输出完整且持久。它验证固定 strace、Python 和拥有子进程管理源码在这一条受限进程树上的行为；没有执行正常 hepta-compute plan、SDK/provider、认证或模型，不证明那些流程已经恢复。

进程树为探针 → 固定 strace → 标准库 Python toy → 一次 fork 的子进程。子进程执行 setsid，实际身份元数据通过父子关系与 SID/PGID 检查。探针使用了另行声明的 PDEATHSIG 条件；不能把这项额外条件自动归到生产 normal operator。

## 实际终态

- 真实 strace/Popen 尝试 1 次，返回 handle 1 次。
- ready 后只向自有 tracer 发送 1 次 SIGKILL；signals_attempted=signals_sent=1。
- 被动回收的 3 条 wait4 记录均为 exit_code=-9：1 个 tracer、2 个 adopted descendants。
- exitkill_passively_observed=true，fallback_cleanup_required=false。
- finally 的拥有子进程清理完成，local_terminal_confirmed=true；terminal_unknown=false，无清理错误。
- children_reaped=3。passive_wait4_records 与 owned_cleanup.wait4_records 是同一组三条记录，不能当作六个子进程或两组独立成本。
- 4 个固定身份（probe、owned helper、Python、strace）前后逐项一致；原程序源码未修改。
- SDK/provider import、认证、normal plan、模型均为 0。

这是该次条件下的观察，不是对所有内核、所有 strace 版本、所有脱离进程组拓扑的普遍保证。

## 两层标准流必须区分

toy/tracer 被探针读取的内层标准流为 stdout 114 B、stderr 0 B，EOF 完整。外层正常任务框架捕获的是探针自身：stdout 127 B、stderr **145 B**，均完整、无截断、已同步。

145 B 外层 stderr 的内容是探针第 285 行的 SyntaxWarning：`'return' in a 'finally' block`，下一行为 `return 1`。公开 JSON 仅去除其绝对目录前缀，保留 basename、行号、类型与警告文本；原始 145 B 和完整工具回执保留在私有证据包。不得用内层 stderr=0 写成整个实验“无 stderr”，也不把 warning 隐藏或改写为失败。

## 成本

| 已记录作用域 | user CPU / s | system CPU / s | peak RSS / KiB |
|---|---:|---:|---:|
| tracer 原 wait4 | 0.001304 | 0.005990 | 30772 |
| adopted descendant 记录 1 | 0.045293 | 0.007205 | 15732 |
| adopted descendant 记录 2 | 0 | 0.000609 | 12004 |

这些是原始 wait4 记录，**不盲目相加为整树成本**。整树 CPU、整树峰值 RSS、外层任务完整 CPU/wall、外部服务费用均没有完整观测，公开结果保持 null。

探针自身记录 parent_cpu_seconds=0.029051347999999977、parent_wall_seconds=0.12707987299654633、parent_peak_rss_kib=45624。原声明范围为本体经清理和源回读、终态序列化之前；不是外层框架全生命周期成本。准入资源为单核、256 MiB、nice 15、外层 40 秒。资源上限不当作实际消耗。

## 精确来源

- 原结果：3349 B / 51227e54795ea7aa7581d3554e181d6b56042fab2fe8786b6d55b20f51f5acb7。
- 完整原始工具观察：11635 B / ff6f39b90dec47f917fbedb84c7ebfef54ccb88ec5b89bb2a21c7544efe3f11f。
- 实际 request：762 B / 3b58cce865b7c8a460e175f8b10780ef5abdbfcad4272bf3fc3701def482ec9c。
- probe：13982 B / 3f90a66ba2c738751ac7445747b98fed1b1aee9bcaeb1ed30c9ba552ed66c020。
- owned helper：7137 B / 4cc13f1fb9c0681320f62eb35418b05a0f68a323e5f410389b99ea2aad0d91e7。

本次整理只做原回执、日志字节、JSON 和源身份一致性核对；没有再次运行 probe、旧资格、normal plan、SDK、认证或模型。原准备 freeze 中的未执行状态保留为准备时事实，实际执行信息单独追加，未覆盖原件。
