# F49 原生依赖 V6 fresh rebuild：作者静态交付

## 结论与实际状态

本包提供可由 ROOT 全文审核的新 V6 源码、具体 INPUT 和具体 REQUEST。它从已经实际运行过的 V4 构建器产生，使用新的独占 target `f49_native_build_cache_v6` 和新的输出目录 `f49_native_dependency_build_v6`。六条 Cargo 菜单、七项二进制、27 条源码针、V8 配对、MODULE.bazel.lock、原成功前置、资源参数及工件验收正文均保留。作者没有执行 H、Python、Cargo、Rust、测试、科学脚本，也没有修改工作树或 refs。

V4 的完整原生 exit 是取消：`exit_code=-15, cancelled=true, timed_out=false`，且日志完整、持久化。它不是正常构建成功。stdout 保存了六条 starting 和前五条 completed，末项 zsh_wrapper 只有开始记录。这里不推断谁取消、为何取消，也不由这份 exit 单独证明所有子进程静默。

V5 的既有缓存恢复三件已正常不可变保存，但 ROOT 未派发。后续正常只读观察发现整个旧 target 已缺席，V5 的“现存私有目录”前提不成立，因此保留为未执行历史：DEL `b400df6122c8f1cc204e9a3ee8477fb487216d18`。V5 三件没有被改写成 V6。

## 原件身份及其语义

- 原 V4 源：`74d2a985dc35e4f0876a7c3682978724c26e963d`，8070 B、112 行。
- 发布请求：`ecf8770129d7bdac5a91851e666bbc0ba421d290`。实际 request.json：`b5682efc692b96daf2d6f44b6f09ca9ebafc83d4`；实际 stdin.bin：`f20fde9ace66b99d59ec8f326dc6925d5496363e`。发布 stdin 与实际 7831 B stdin 完全相同；源、argv、四个显式 env、CPU、memory、nice、timeout 全部对齐。
- 实际 V4 job：`1a298ac45ac-d253-38da`。exit `8ff1b331634b3e2aad34f260dc978a4a4e15551e`，witness `4a85b453d1e96708859dc2f64d1c4c5f0ee5bca2`，stdout `a018c39272d3236c034465aff37842915b7f8a69`，stderr 是正常空原件 `e69de29bb2d1d6434b8b29ae775ad8c2e48c5391`。
- 后续只读 job：`1a299095df1-d253-3fff`，其 REQUEST `63b215357fc2383172f97229c3f6cdab5e574870`、stdout `7a73a2d33d91c0bdfa811ee93d97466d737394b8`、正常 STATUS `daf97328903f4915f738ba200cb6e74d20e545d0` 已完整读取。三个旧路径在那次观察中缺席，free_bytes=219762778112；原 unit 当时 MainPID=0、inactive/dead、ControlGroup 空。unit 的 `Result=success` 是本次 systemctl 观察字段，不能覆盖前述原生 cancelled exit。

旧 target 消失原因仍未知。换独立目录只消除了对缺席缓存的依赖，不代表已经查明或修复任何清理问题。文件缺席事实来自这次实际 lstat，不来自先前 INVALID_ARGUMENT 工具错误。

## 最小变更

完整标准差分为 4 个 hunk、35 行新增、5 行删除；旧 112 行到新 142 行。正向应用得到当前完整 source，反向恢复旧完整 source。SOURCE_RELATION 保存七项精确文本替换，便于独立全文核对。

新增 recovery_gate 只读旧原生 exit 并核完整 bytes/SHA、job、nonce、protocol、cancelled/-15、非 timeout、完整持久化日志标志及日志长度。witness、旧完整 stdout/stderr、发布及实际 request/stdin 都作为不可变来源绑定在 INPUT；本次源码不冒称重新读取这些旧日志全文，也不从旧 stdout 直接接纳任何工件。

开始时还实际 lstat 旧 V4 RESULT、旧 target、旧 zsh 工件，并在新目录保存 RECOVERY_PREFLIGHT.json。任一旧路径重新出现则保全观察并在 Cargo 前拒绝；旧 RESULT 若是至多 8 MiB 的普通文件，会额外完整 pin。其它大文件或目录只保存元数据后拒绝，不删除它们。若 helper 写完前缀后才触发拒绝，RESULT 内 recovery_observation 可为 null，ROOT 应一并接收独立前缀，不能只取 RESULT。

新的 target 必须实际不存在且不是符号链接，沿用原 exclusive target 谓词；新输出目录通过 exist_ok=False 独占创建。filesystem free gate 仍为 137438953472 B。之后原 prior_terminal 成功守卫仍原字执行；它是原有另一项成功前置，不是把 V4 取消改写成成功。

## 原六菜单与七工件保持

| 次序 | Cargo package | 当前必须返回的二进制 |
|---|---|---|
| 1 | codex-cli | codex |
| 2 | codex-code-mode-host | codex-code-mode-host |
| 3 | codex-rmcp-client | test_stdio_server、test_streamable_http_server |
| 4 | codex-linux-sandbox | codex-linux-sandbox |
| 5 | codex-bwrap | bwrap |
| 6 | codex-shell-escalation | codex-execve-wrapper |

所有命令保留 `cargo build --locked --message-format=json-render-diagnostics` 及原 package/bin 选择，仍完整执行六次。没有用 V4 前五项结果跳过菜单，也没有仅执行 zsh。

整个六项循环逐字未变：每次必须正常 returncode 0；从该次 Cargo JSON 精确按 manifest、bin kind、name 和 executable 选工件；路径必须在新的 CARGO_TARGET_DIR 内且为普通可执行文件；完整读 bytes/SHA，保留 fresh/profile；已有 CARGO_BIN_EXE 绑定若存在必须解析到同一个新工件。linux_bwrap 的 bwrap_available 仍必需。七项全部完成后才沿原规则检查或独占复制 codex-resources/bwrap，再做完整 post-source gate。

使用新 target 不禁止 Cargo 自身的标准共享 registry/download 缓存，亦不增加缓存清理、锁覆盖或手工复制旧二进制。既有 pin_file 的文件观察语义没有扩写成跨进程原子性证明。ROOT 仍需保持这份工作树的唯一授权操作安排。

## 请求、资源及后续测试边界

REQUEST 相对原发布请求只改四类内容：args[3] 源码、stdin 加 recovery 对象、CARGO_TARGET_DIR 新路径，以及独立 idempotency_key。原 INPUT 的 pins/builds/v8_pair/module_lock/prior_terminal 五个完整对象逐字段相同，含各行原附加字段和顺序。

原资源保持：`/usr/bin/python3 -I -B -c`；CARGO_BUILD_JOBS=1；CPU quota 400%；memory 12884901888 B；nice 15；H timeout 7200 秒。单次 Cargo timeout 仍是原表达式 `max(1,6900-elapsed)`，这不是本包新增的精确绝对截止证明。原 V4 实际 carrier 的 cwd=null/default_cwd=/home/qian-qi、operator、allow_detached_fallback=true、allow_job_network=true 已记录；新请求保留原字段集，ROOT 调度时不能静默改变这些语义。

这个构建包没有测试请求。后续仍须正常收到 V6 RESULT、完整七工件及真实链接元数据、bwrap resource、V6 原生 exit 0，才能另行绑定原三 crate 的 scoped gate：
`just test -p codex-state -p codex-goal-extension -p codex-agent-extension --test-threads=2`。
原 timeout/retry/skip/config、全部 crate、27 源码守卫均不改。不得把旧 pending V4 测试模板填入取消证据，也不得猜新工件 link count。

普通 Python 错误在原 handler 可达时写 normal=false 的新 RESULT；输入解析、已存在输出目录或外部终止可以只留下前缀或没有 RESULT，必须保留真实 native status。V6 目前没有 job、RESULT 或测试成功身份。

## 静态核对和有限性

本作者完成 171 项纯 JS 文本、JSON 和身份核对，另以标准差分逐字正反重建 source。范围包括原发布/实际请求对齐、全部原五对象、六个完整菜单、27 条完整输入记录、V4 exit/witness/log 长度和菜单前缀、三件只读观察，以及 V6 source/request/input 的完整绑定。没有重新审计这 27 个 Rust 文件的全部语义，也没有把本作者自查称作 independent peer。

准备期间一次纯 JS 草稿构造因环境没有 structuredClone 而失败，发生在任何 Git create 之前；改用普通对象复制完成构造。该记录保存在 AUTHOR_METADATA_HISTORY，候选 Python 从未因此执行。入站消息导致的 aborted-before-dispatch 工具调用没有被计作执行。

所有本包文件采用正常不可变 Git create/full-fetch 保存；没有声称已在 Library 本地物化或已提交到分支。ROOT 负责后续全文独立审阅、唯一实际调度和发布。
