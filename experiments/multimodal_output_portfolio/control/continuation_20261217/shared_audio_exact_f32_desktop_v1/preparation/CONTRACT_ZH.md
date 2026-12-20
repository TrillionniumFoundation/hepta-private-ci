# Shared audio exact F32：原 desktop 环境的独立执行准备 V1

1. 本包只准备代码、固定输入和正常请求；作者未导入、解析 AST、运行 runner/core/模型，未调用 H process、CI 或 ref 写入。ROOT 是唯一发布和启动者。原 GHA run 50559105032 的失败不改写。
2. 科学对象仍为 accepted checkpoint `677ddee8…`、functional `c836a1be…`、固定 φ 的 115 个 F32 词、原 64 对完整幅度残差和 8 个训练 context。原 κ 仍来自 `95899eac…` / `6d982f32…` 的 32 个条件 own-law 质量值。
3. 原 1057 行 runner `593a6093…` 经 12 处精确文字替换成为 1084 行。只变 task/unit、环境 provenance 准入和载体范围说明；六个科学依赖全字不变，core 仍 `24d78de9…` 232 行，旧逐发生正 gain 门不恢复。
4. 全 64 个科学输入角色保持原 bytes/SHA，合 20,108,943 B；新环境 lock 是额外的工程 provenance，不能算作新训练数据。输入路径仅改为全新私有任务目录。
5. 普通 desktop 诊断 job `1a291607c19-774e-ab21` 的八根初值与旧 desktop 逐词相等，只支持该初值事实。实际 runtime_resources `9de1360f…` 记录 memory.max=1GiB、cpu.max=100000/100000、memory.swap.max=max；它不能直接通过本 runner 的 swap=0 门，也不证明完整 608 payload/152 audio/law 相等。
6. 固定既有解释器为 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`，完整 8,014,048 B / SHA `665275d9…`。runner 实际核 Linux、CPython 3.12.3、x86_64、小端、Torch 2.14.1+cpu、F32、1/1 线程和 deterministic algorithms；不安装或替换包。
7. 旧 lock 2971 B / SHA `d42873ef…` 只作历史 provenance；它既不是当前所有库二进制闭包，也不是逐 kernel 数值等价证书。新环境报告准确写 `installation_performed=false`，实际 Torch 版本由科学进程重新核。
8. 科学正式查询前仍从完整 677d checkpoint fresh 重构 8 树，与保存的 failed59 `train_candidate` 全 608 payload、152 public pre-innovation states、72 actor nodes、584 leaves、完整 law、interval 输入/结果及质量原字闭合。任何失败都阻止 inverse，不准用八根诊断替代此门。
9. 只有一个 exact-core 查询，最多 5472 head entries/returns；normal UNKNOWN 保留完整回滚 checkpoint，requested-z pair-minimum 不是已实现收益。原 `actual_D_min` 与请求诊断分列不变。
10. 成功方法门仍要求 64 对全幅、2,432,000 PCM 词、152 audio 与 456 non-audio 输出关系、实际 feedback/state/count/law 同构，随后 fresh candidate own-law strict CE 与所有原 32 κ 的交集。R8 只保存全部参数精确位移平方，`parameter_R8_enforced=false`；[-4,4] box 不变。
11. 决策落盘后才解 recovery44 的开发记录并让模型读取 19 个 `dev_*` 原件，fresh 8 retained-dev 树；HOLD 要求完整677d weights/class/开发观测闭合。准备阶段复制原 bank 字节不是开发选参，科学调用顺序不改。
12. fresh 24 树、1824 payload、216 policy、192 advance、24 initial、3 strict batch 均保持；单科学任务 600s、576s work、480/481 CPU、96MiB 输出、单件4MiB、87成功文件及 77,898,596 B caps 保持。

## 正常资源载体

13. 当前可见 H `process_start` schema 只有 `memory_max_bytes` 与 `cpu_quota_percent` 等字段，没有 swap 字段。本包不猜新字段，不更改 H/全局 daemon 配置，不操作旧 job。
14. 准备任务与科学载体是两个明确、顺序的正常 H 请求；原科学源不运行于纯数据 staging 进程中。准备 120s、256MiB、CPU100/nice15，脚本还设 AS256MiB、CPU100/101、100s work/110s alarm。
15. staging 从两条已保存 XZ 原路径、原145件 bank 和19件固定 inline 字节创建新的私有 task。完整解 failed59，recovery44 保持压缩。所有常规文件 NOFOLLOW/regular/nlink1、前后七 stat/fullSHA，create-only/readback；无网络、子进程、pip、torch/codec/model import。
16. staging 记录既有 `/usr/bin/systemd-run` 与 `/usr/bin/systemctl` 的完整本机 bytes/SHA；这两个二进制的当前值尚待 ROOT 正常 staging 取得，不能以在线最新版文档冒称远端已具备相同实现。launcher 复核 staging 的相同二进制后才启动。
17. 外层正常 H PROCESS 运行已有解释器的 `-I -S -B -u launch.py`，请求 660s、MemoryMax128MiB、CPU100、nice15。launcher 实读自己的独立 H cgroup，另设 AS128MiB、CPU20/21、NOFILE64、650s alarm。RLIMIT_CPU 是逐进程，不是所有 systemd 客户端之和。
18. 唯一科学命令为 `systemd-run --user --no-ask-password --wait --pipe --collect --service-type=exec` 的固定新 unit，直接执行已有解释器 `-I -B -u runner.py`，stdin 为固定 INPUT 原字；没有 shell、sudo、SSH、安装、条件重试或第二个候选。
19. unit 保留原 GHA 的 MemoryMax=1073741824、MemorySwapMax=0、CPUQuota=100%、CPUQuotaPeriodSec=100ms、Nice15、RuntimeMaxSec595s、TimeoutStartSec10s、TimeoutStopSec5s、KillMode=control-group、SendSIGKILL=yes、Restart=no、NoNewPrivileges=yes 和 accounting。
20. runner 在导入每个科学依赖前先实读自己的确切 unit cgroup，要求 memory.max≤1GiB、memory.swap.max=0、cpu.max≤1CPU，并在完成时再核相同路径与限额。正常 user manager 若不支持、没有委派或不能满足该门，本版本失败/UNKNOWN；没有较弱替代路线。
21. 外层 H 管理组、systemd-run 客户端和科学 user service 不能合称同一 cgroup，也不能合称整个操作只用1GiB或总共只有一个进程。科学组1GiB与管理组128MiB分别声明；staging 在前一独立任务完成。
22. launcher 只观察固定新 unit；开始前要求不存在，正常 start 只有一次。它保存实际版本、argv、unit properties、stdout/stderr 和完整科学原件 SHA 清单。实际科学核不由 launcher 重算。
23. `--wait/--pipe/--collect` 不是“客户端退出即 unit 已停”的证明。launcher 正常路径要求新 unit 的实际 cgroup 与 inactive/not-found 且 cgroup absent/`populated=0` 闭合；未确认则 `unknown_lifecycle=true`，不报告回收、不重启。
24. 外层收到中断/超时/日志越界时，只在 unit 的 Description 与固定 source+INPUT 相同且 Id 相同后，对此新 unit 正常 `systemctl --user --no-block stop` 一次；5s unit stop 宽限配合 control-group/SIGKILL。操作自身客户端进程组不等于杀掉 manager-owned 科学组。
25. 若外层遭 SIGKILL 或通信/状态不可得，清理可能无 receipt；内层 RuntimeMaxSec595s 与 TimeoutStopSec5s 仍是声明给 user manager 的独立限额，实际终态必须后续正常观察。它不是从 H 请求时间起的跨 manager 原子取消保证，不得据此重派第二次科学。
26. user service 显式去除已列出的 CPU/F32 环境 override 与 LD/Python path override，不设新的数值精度模式。实际完整 fresh baseline 仍是唯一数值准入依据，不能因同版本/同模型 SHA 或此环境清单就推断跨后端一致。

## 输出、失败与审阅边界

27. 正常 carrier 最多30个准入文件，caps合5,472,256 B；每个 systemd 小命令的 stdout/stderr 各32KiB，科学 stdout/stderr 各2MiB，边读边截停并保留已写前缀。超界不能改为成功。
28. staging stdin523,872 B、19 inline原件388,517 B；含源/输入原件和两XZ/59解包/145bank，环境/报告前33,962,790 B。本版 staging 文件总门40MiB；完整任务（含决策后19开发原件、科学输出和carrier）的正常交付静态上界保守列192MiB，这不是额外的磁盘配额或异常全进程写入保证，不用旧16MiB archive假设。
29. caps描述准入/本程序写入边界与成功交付上界；OOM、FS失败、硬终止可能只留下部分文件或没有最终receipt。未完成字段不补0、不把输入意图当原子快照；所有原始错误和旧GHA失败保留。
30. 新包 actual、normal terminal、完整原件验收均仍 null。静态作者只做全文/字面正反/JSON/哈希/预算与函数复用检查；无模型、solver、HIA、AST、编译或新科学执行。
31. ROOT 必须先审本包与同版peer，再正常 create-only staging、阅读其完整终态/环境报告，最后才可能发唯一科学 PROCESS。这里不存在自动派发或未审的参数降级。

## 官方语义依据与可核限制

32. systemd-run 官方文档描述 transient service 由 service manager 作父进程，`--pipe` 传递原stdio、`--wait` 等待deactivation，`--collect` 可卸载失败unit，Type=exec 等待exec成功。本包保存client exit和原stderr，但另核cgroup终态；collect 后属性消失不当作成功退出码。
33. systemd.resource-control 官方文档把 MemoryMax 与 memory.max、MemorySwapMax 与 memory.swap.max 对应；systemd.kill 描述 control-group 在停止时涵盖组内进程，以及 TimeoutStopSec 后的 SIGKILL。实际controller值仍由runner读取，不由文档代替。
34. 文档是当前线上说明，不是远端版本存在性证据：
    https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html
    https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html
    https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html
    https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html

本包名称、路径和预算均为新 desktop 版本；原 GHA 的源码、输出、失败及各peer原件不覆盖。
