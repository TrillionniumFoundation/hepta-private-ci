# Pocket4 配置引用 metadata 投影：待审独立事件

**状态：源码与协议草案已准备，未执行。原 A 失败不重跑。** 本事件只回答当前 unit 是否仍引用已经保存的 8 个已知配置路径，以及这些普通文件的大小和身份；不读取任何文件正文，不恢复服务，不判定 catchup INVALID 内部分支。

## 1. 从已保存引用得到的确定信息

旧原字 `NARROW_SOURCE_OBSERVATION.jsonl` 为 18,513 B，SHA `d3e7b5b863f8844a43f1d8b2483eea398ada48c2351be40e26a4d748ff057884`。其中 2026-12-21 22:17:33 America/New_York 的完整 systemctl stdout 为 1,556 B，SHA `def28ae67ae76d817230b9bebdcb0b8bbdfd43a502b6598063eb41cc0c6e04c1`。从 execution 的独立 block 读取到 1 个 fragment 与 6 个 drop-in。加上原 A 已越过精确绑定检查的 execution.env，共 8 个互异引用。这个解析只读取旧保存字节，没有新的 Pocket4 命令。

8 个引用以固定顺序写入 `REFERENCE_SEED.json`（1,986 B，SHA `602414fc516edca3adb34895bcc558363df7b38a7c65f605f47a1c6f2d63fed4`）：

| role | 已保存普通配置文件 |
|---|---|
| fragment | /home/alex/.config/systemd/user/heptatrader-execution.service |
| dropin_0 | /home/alex/.config/systemd/user.control/heptatrader-execution.service.d/50-CPUWeight.conf |
| dropin_1 | /home/alex/.config/systemd/user.control/heptatrader-execution.service.d/50-MemoryLow.conf |
| dropin_2 | /home/alex/.config/systemd/user/heptatrader-execution.service.d/95-paper-hold-rearm-20261014.conf |
| dropin_3 | /home/alex/.config/systemd/user/heptatrader-execution.service.d/95-risk-stop-continuity.conf |
| dropin_4 | /home/alex/.config/systemd/user/heptatrader-execution.service.d/99-r14-current-main-native.conf |
| dropin_5 | /home/alex/.config/systemd/user/heptatrader-execution.service.d/zz-progress-observer-startup-guard.conf |
| execution_environment | /home/alex/.config/heptatrader/execution.env |

原 A 在 23:19:21 的 `CONFIG_FILE_COUNT_LIMIT` 同时包含“最多 4 引用”和“不得重复”两个条件；它未保存当时引用清单。因此本旧清单只解释既有调查为什么需要重新设计只读范围，不反填原 A 的实际路径数量、重复情况或配置内容结论。

## 2. 新事件的固定顺序

1. `/usr/bin/python3 -I -S` 在 Pocket4、原 uid 1000、一核/nice 15 下读取小型控制 stdin，核 exact source/protocol/seed pins。探针不创建远端普通文件，只有 H 的持久 stdout/stderr。
2. 仅一次安全 `systemctl --user show heptatrader-execution.service`，明确 8 属性：MainPID、ActiveState、SubState、InvocationID、ExecMainStatus、FragmentPath、DropInPaths、EnvironmentFiles。单次输出 stdout+stderr 合计帽 8 KiB，流式 cap+1 拒绝。不给 Environment、ExecStart 或 credential 内容属性。
3. 内存解析当前引用，输出 fragment/dropin/env 数量、总数、unique 数、duplicate 标志、与固定种子的有序/集合相等、各固定项出现次数、新未知项数量。未知路径原文不输出。
4. **只有当前有序清单完全等于上述 8 个引用才继续。** 否则记录 `REFERENCE_LIST_CHANGED_OR_UNBOUND` 并停；不根据现场新路径扩展任务。
5. 对 8 个固定路径各做逐组件 `O_PATH|O_NOFOLLOW` 与 `fstat`；必须 regular file。按 role 输出 dev/inode/size/mtime_ns/ctime_ns/mode/uid/gid/nlink。全部 fd 保持到第二次 `fstat`，任何描述符身份变化拒绝。没有 `read`/`pread` 配置文件，没有目录枚举或内容 hash。
6. 输出完整脱敏结果、实际 profile 与成本快照；结合同一 H durable exit 0 才能称 metadata 完整。失败与 UNKNOWN 均原样留存；UNKNOWN 只核原 job，不另起。

本事件不读 `/proc/PID/environ`，无论 MainPID 是否新出现都只报告该一次属性观察。它不计算 effective environment。一次 unit 引用快照后路径仍可能变化；fd 稳定不是路径稳定、原子多文件快照或早期失败输入的身份保证。

## 3. 读取、资源与输出帽

| 项目 | 固定上限 |
|---|---:|
| systemctl 直接子进程 | 1 |
| 其 stdout+stderr | 8,192 B；最多再接收 1 B 哨兵后拒绝 |
| 配置/HFX/OMS/journal/proc 正文 | 全部 0 B |
| journal magic / journalctl | 0 B / 0 次 |
| 元数据普通文件 | 固定 8 项，未知引用不打开 |
| 路径组件 | 每路径 12、总 open 256 上限，不递归 |
| 父 CPU / 子 CPU | 2 s / 1 s，最终 SELF+waited CHILDREN <=3 s |
| 父 AS / 子 AS | 各 128 MiB，最多一子进程，覆盖 fork/preexec 窗口 |
| 一核 / nice | 1 / 至少 15 |
| Python guard / H supervisor | 6 s / 8 s |
| NOFILE / 单文件 FSIZE | 32 / 16 KiB |
| 全部脱敏 stdout | 16 KiB，写前总额检查 |

子进程 NPROC=1、禁用 pager 和 ask-password，保留原固定 systemctl 内部本地系统 IPC。没有应用/broker socket 探测。捕获字节上限不等于 systemd 后台文件物理 I/O 上限；SELF+CHILDREN 不覆盖 systemd daemon CPU。H CPUQuota100%/MemoryMax256MiB 是请求值，实际 cgroup 未独立确认。内部计时在 stdlib 导入后开始，CPU 硬限制覆盖进程累计 CPU；原 H supervisor 覆盖整个进程。alarm 保留至 stdout flush 及退出路径，不把快照当完整退出成本。

## 4. 明确不包含的后续 B

此处只有普通配置文件的引用/大小/身份。HFX1 的原 credential 来源、STATE_DIRECTORY 的 effective 值、OMS journal 的大小/格式均仍未取得。即使 8 文件 metadata 全过，也不能立即运行 catchup parser。后续需根据真实大小提出受限配置投影和纯解析源码闭包；任何配置正文/HFX/OMS 读取均须另行明确审阅。

不执行 Replay、Init、PreparePrivateState，不解除 hold，不启动服务或训练，不访问 broker，不动当前权重。原 A、552 CPU/NOOP 失败与独立 WATCH226 数据边界保留；新 WATCH226 不进入训练、选择、调参或本诊断。

## 5. 当前准备状态

源 `probe_refs.DRAFT.py` 继承已审 A 的流式命令接收/固定错误码和逐组件 O_PATH helper，移除了配置/proc/HFX/journal读取路径，只新增引用分项投影和固定 8 项元数据环。已做 AST 语法解析和源字绑定，未导入或执行目标模块。`STATIC_IDENTITY.json` 与 `PROTOCOL_DRAFT.json` 记录最终草案长度/SHA；等待根审后才能冻结并执行这一独立事件。
