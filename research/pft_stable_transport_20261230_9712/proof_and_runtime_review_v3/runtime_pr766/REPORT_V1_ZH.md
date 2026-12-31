# PR 766 正常合并门与原始 Worker 失败只读审阅

## 结论

**本轮观察不足以接受合并。** 固定 head `e7507cab3c2e054e54bfec79c7d2d18edfac698a` 的 push CI 已成功，但 PR 的六项正常工作流中，Worker 原始执行资格已经失败，三项仍在进行。GitHub raw PR 返回 `mergeable=true` 与 `mergeable_state=unstable`；前者只表示可形成合并，不能替代正常工作流通过。此次没有取消、重跑、跳过、合并、改分支或修改服务。[PR 766](https://github.com/TrillionniumFoundation/hepta-runtime/pull/766)

失败证据指向同一原始 Worker 的 sealed `memfd` 执行受到当前内层安全上下文拒绝。原回执的 `permission_cause_determined=false`、`execution_proved=false`、`lease_release_authorized=false` 均保持不变。下文的 AppArmor 关联是对原记录的有界分析，不是对这些权限或执行状态的升级。

## 1. 固定对象及观察范围

- 仓库：`TrillionniumFoundation/hepta-runtime`。
- head：`e7507cab3c2e054e54bfec79c7d2d18edfac698a`。
- raw PR 的 base：`22e35749ffb1a9b6aeb21297436c955c4b05958e`。
- raw PR 的 prospective merge：`0b3634394495a960bf4e160652683018a85fdc88`，其两父提交恰为上述 base、head，tree 为 `db204998bd60b1dd702a38edb90c821ec12a7709`。
- 独立读取的 `main` 已为 `b882c2c2a5c0c2705dfae0cd4608bb994ecf4442`，其父为上述 base；raw PR 后续仍报告旧 base。两项观察分别保留，不将旧 prospective 任务当成新 main 的资格。
- raw branch 返回 `protected=false`、status checks enforcement off，rulesets 返回空数组。这些是所见配置，不构成跳过用户要求的正常合并门的依据。

本报告只核原始 CI 状态、固定源码、原日志和已上传工件。没有导入或运行被审 Python/Rust/HIA 源码，没有启动原生程序、模型、科学或旧资格。远端只使用 GitHub 的正常读取与工件下载；一个不受 connector 支持的 artifact metadata endpoint 返回 400 后保留，随后使用专门的 artifact 下载入口，未以该 400 推断文件缺失。

## 2. 六项 PR 工作流

下表是已保存 API 快照。进行中任务不是通过，也不是失败。原 GitHub 时间戳在原件中保留为 UTC，不以查询进程的本地时钟替代。

| Run | 工作流 | 本轮最后观察 | 已知细节 |
|---|---|---|---|
| [52986074839](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986074839) | Hepta Runtime CI | in_progress | exact-head job 164056818492、prospective-merge job 164056818981 均在 Install pinned nextest |
| [52986075371](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986075371) | HIA audited candidate native integration | in_progress | complete-pipeline 在实际 MCP/原 SSH owners 步骤；native 在 Typed Agent/installed worker 步骤；末尾 Require both original audited routes 尚无终态 |
| [52986074850](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986074850) | HIA original Worker terminal qualification | **failure** | job 164056816942 的 Execute the original Worker custody route 失败 |
| [52986075356](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986075356) | Repository Hygiene | success | 原完成状态保留 |
| [52986074905](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986074905) | HIA explicit product integration | in_progress | complete-pipeline job 164056818696 已 success；scalar-call job 164056819125 仍在实际 MCP/原 owners/重新打开 lease 步骤 |
| [52986074856](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52986074856) | Public documentary evidence provenance | success | 仅其声明的 documentary 范围 |

push run [52977107901](https://github.com/TrillionniumFoundation/hepta-runtime/actions/runs/52977107901) 的 exact-head job 164026970545 已成功；它的 prospective-merge job 164026972729 是 **skipped**。因此 push 成功不能抵消 PR prospective-merge 的未完成状态。

固定 `.github/workflows/ci.yml` 分别 checkout head 和 `github.sha` 的 prospective merge，并核对实际 checkout。六工作流的 head SHA 都与所审 head 一致。merge SHA 下直接查询 check-runs 为零、combined status 为 pending/空列表，与 PR checks 归属 head 的现象分别保留；不据此声称 prospective job 不存在。其他 CodeQL 检查也出现在 head 快照中，本报告没有把它们默认为通过。

## 3. 原 Worker 失败发生在哪里

原 job 164056816942 从 GitHub 记录的 15:53:27Z 到 15:54:01Z，约 34 秒任务生命周期。原日志中 hosted admission 41 项、sealed-exec diagnostic 15 项、kernel window 17 项均通过；这些是原 CI 的执行结果，本轮没有重跑。

原源核对报告记录 Runtime 11,713 blobs / 457,935,409 B，Hepta 3,564 blobs / 97,641,072 B。它们是原 CI 的源码检查量，不是本轮人工通读量。

原 stage 结果为：

| Stage | Exit / status | 原报告 wall 秒 |
|---|---|---:|
| terminal-build | 0 / PASS | 0.8156309809999982 |
| ledger-build | 0 / PASS | 0.2144177429999985 |
| formal-worker | 1 / FAILED | 0.5649631420000105 |

三个 stage 的时间不包含整个 bootstrap、Git checkout、前置测试、上传和队列等待，不能当总成本。原 CPU、RSS 和完整逻辑/物理 I/O 计量未给出，本报告不填造数值。

formal 的第一项 `failed` case 在 `qualify_worker.py` 的原 loaded-unit 检查拒绝，报：
`ValueError: original loaded unit invocation was not observed`。
该函数要求 unit 仍 loaded、InvocationID 与原 origin 相等、Description 绑定 job 和 nonce。异常后，现有 `observe_failed_case` 仍保存原 exit、entry、launch diagnostic 和 kernel window；`failure_evidence.formal_index` 将其 hash 及摘要递交到顶层。没有丢失本次 launch exception。[qualify_worker.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e7507cab3c2e054e54bfec79c7d2d18edfac698a/hia/authoring/worker_terminal_failure_v1/qualify_worker.py)

正式 8 项要求没有完成：首项失败后停止，报告 `cases=[]`。已失败的启动与其诊断不能算作已完成的 Worker 资格；不能把“8 项零通过”写成“本次 CI 无任何原生计算”，因为前面的编译阶段确实执行了。

## 4. 执行拒绝的具体证据与边界

原 sealed entry 为 976 B、mode 0500、image seals=15，前后同一 inode/device；`vm.memfd_noexec=0`。Popen 的原异常是对 `/proc/self/fd/20` 的 PermissionError 13。原异常栈观察到 child PID 2626、constructor 未返回、原 wait 已完成；child 的 birth identity 未获观察，不能由 PID 获得后续控制权。

原外层环境观察为 `unconfined`；实际 supervisor 内层观察为 `unprivileged_userns (enforce)`，NoNewPrivs=1，Seccomp=0，uid/gid 映射为单个同 UID。原窗口的三个 kernel journal records 中有：

1. userns_create 导致从 unconfined 向 unprivileged_userns 的 profile transition；
2. supervisor PID 2624 的 sys_admin capability denial；
3. PID 2626、相同 fd path 的 AppArmor exec denial，文字为 disconnected path 的 name lookup 失败，error=-13。

这些记录与原 child PID、目标 path、boot/window 一致，足以把“该内层上下文缺乏完成此 sealed-exec 路径的已证明能力”作为具体阻断方向。它不证明完整 audit history，也不补出 per-event syscall 与进程 birth 的独立绑定。原 kernel window 的 `audit_history_complete=false`、`kernel_events_attributed_to_worker=false`、`permission_cause_determined=false` 及所有执行/lease false 字段均保留。没有仅因 mode=0500 或 memfd_noexec=0 就声称权限一定允许。

## 5. 现存正常合约是否有可用备用路径

在本 gate 的固定同 UID systemd 用户管理器合约内，没有发现一个已经支持且可证明适用于本次拒绝环境的备用启动路线：

- `prepare_hia_worker_entry` 只接受固定 Linux/operator lane，逐项绑定 subject、profile、请求 digest、原 argv、完整安装 inventory 和关键文件；image 与 stdin 都先复制到 sealed memfd，完成完整 readback；可执行入口固定返回 `/proc/self/fd/<image>`。[hia_worker_entry.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e7507cab3c2e054e54bfec79c7d2d18edfac698a/src/mcp/runtime/hia_worker_entry.py)
- `START_CODE` 使用 `systemd-run --user --collect`；选中 Worker 时保留 RemainAfterExit=yes、Restart=no、ProtectControlGroups=yes、NoNewPrivileges=yes、Delegate=no。systemd 启动失败时，选中 Worker 显式禁止 detached fallback。源码没有一个可通过配置启用、仍保持本 gate 身份与约束的另一条 fd 执行策略。[jobs.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e7507cab3c2e054e54bfec79c7d2d18edfac698a/src/mcp/runtime/jobs.rs)
- `environment_probe` 检查的是外层同 UID user manager、bus、cgroup v2、memfd/pidfd API 是否存在，并读取外层 security metadata；其状态叫 EXISTING_USER_MANAGER_READY，且明确 `sealed_worker_execution_proved=false`。它没有把该环境准备状态定义成内层 sealed-exec 能力证明。[qualify_ci.py](https://github.com/TrillionniumFoundation/hepta-runtime/blob/e7507cab3c2e054e54bfec79c7d2d18edfac698a/hia/authoring/worker_terminal_failure_v1/qualify_ci.py)
- `assess_formal` 必须看到完整有序 8 项、每项真实 sealed Worker exec 与原 loaded unit；它明确拒绝用 `exec_refused` 控制替代实际执行。当前拒绝是正常门保留能力缺口的正确行为。

这不是对所有 Runtime 部署方式的全局不可能性结论。它只说明：当前已读的固定 Worker lane 与该 CI 原运行没有一条已获支持/已资格的替代路线可直接沿用。

## 6. 与本 PR 改动的关系：按字节核对，不猜原因

base 22e35749 与 head e750 的下列实际启动材料逐字相同：

| 对象 | Bytes | 两端共同 SHA-256 |
|---|---:|---|
| qualify_ci.py | 22,201 | 4c1afd9c84aaac201f162174f78db78d1f264460190ffb1a0a4fa4972dc0fb9c |
| qualify_worker.py | 32,037 | be59b0fd127dff4338bdaae5ec763a8d18c5551bac5fd62d78515872ac4ffd5a |
| hia_worker_entry.py | 31,498 | 332a77e0bd53e81b1095971c0f90d29a47b8b069cf35223a67fc48c420b9baea |
| jobs.rs 的 START_CODE | 52,923 | e7553bc03e50bef586c6d21e3a67640312b768f1cda9f6224decdf5ee64ca167 |
| jobs.rs 的 PRIVATE_DIRECTORY_CODE | 4,671 | 0444e9700e0bb9e44b8cd1e1b904e27a78c6b1f7008924e4080b99ebc7e81964 |

`source_closure` 直接从 jobs.rs 提取这两段 Python 常量并拼接固定 entry/terminal helpers；本 formal gate 不调用 Rust process_start、SSH 分类或新增诊断函数。完整 PR 改动列表也没有 Worker Python helpers。jobs.rs 的实际差异是 Rust 诊断投影、状态保留/审计与测试接线，已另存完整 diff。

因此，现有证据不支持把本次 sealed-exec 失败归因于 PR 新改动了这条启动链；不能为该失败回退新的诊断分类。另一方面，本轮没有在相同机器执行 base/head 对照，也没有研究所有系统条件，故不作不受限的因果排除。

## 7. 可接受的最小修复范围

**当前没有一个经证据支持的“一行业务代码修改”能把这次失败合法变成通过。** 不建议修改 seals、改走未封存文件、关闭 AppArmor/userns/NoNewPrivileges、放宽 gate、把环境拒绝当成功，或忽略原 loaded unit。

可以准备的最小改进是让 CI 的读者直接看见已有的两层状态：外层 manager ready 与内层 sealed exec refused。新增说明/受限诊断投影应复用现有失败索引及其 source digest，仅输出有界的 errno、观察范围、既有 kernel metadata 身份，不改原 status、deadline、流程或 authority。现有原件已足以说明这些，诊断改进本身也不能关闭运行能力 blocker。

真正闭合需要在**原 namespace、descriptor、source/artifact 身份与安全策略均保持的、经授权且本来支持该能力的 runner**上获得完整正常资格。现有资料尚未给出这样的 runner 身份；选择或新增环境必须另行形成可审的环境契约和正常资格计划，不能把更换 profile、临时安全例外或一次预检当原 gate 通过。没有运行许可时只能保持 blocker。之后还需让 exact-head、prospective-merge、两条 audited routes 与两个 product slices 的正常终态完整闭合；当前 main 已变化时需明确实际受检的 merge pair。

## 8. 保存、成本与复核范围

原 artifact 18341457966 的 111 成员 ZIP 为 1,714,419 B，SHA-256：
`2cfd2cbd12ba9825d4fa45a539cc9101eb134f92d142da26f501201c4b1c4e8f`。
下载所得原字节与原上传日志摘要一致。完整 ZIP 保存在私包；本报告不公开原 private state、请求正文、完整 unit trace 或带临时下载凭据的传输响应。

本轮保存了原 API/tool responses、固定源码快照、完整 job log、原 ZIP、七个针对性提取的 JSON/日志成员，以及 base/head 字节对照。完整获取不等于逐文件全面人工审计：四个 Worker Python 文件与 AGENTS/release 已全文阅读；entry 与 jobs 只读已登记的准入/执行/诊断相关区段；六 workflow 重点核触发、checkout、末端 gate 和本失败入口。SOURCE_REVIEW_IDENTITIES 记录精确来源与范围。

原 API 内容在私包中以返回的字符串 UTF-8 原字节另存；方便阅读的 `read_snapshots` 中，部分 JSON 展示副本只追加了末尾换行，源代码文件均与原返回内容逐字相同。保存这一区别，不把展示格式的 hash 冒充原响应 hash。

此次只读审阅自身没有独立全过程 CPU/RSS/I/O 仪表；未把 GitHub 执行费用、下载费用和本地 JSON/hash 读取混为一个成本。未运行任何旧 suite，也未触发下一次 CI。

