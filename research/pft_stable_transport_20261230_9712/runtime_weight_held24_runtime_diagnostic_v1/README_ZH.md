# Held24 解释器文件身份诊断 V1

状态：SOURCE_ONLY。此包未运行控制、helper、ELF 或模型；原 held 61 文件及原 24 项控制保持原字节。

## 已观察的失败

公开提交 `5c05db83de550bbea9207669127c59698c7175a4` 的唯一 run `53217020192`、job `164798683067` 完成失败。checkout 和官方 CPython 3.13.18 setup 成功；原 entry 在 `pin(read_exact(exe, system=True))` 抛 `REGULAR_FILE_IDENTITY`，尚未到唯一 os.execv。因此原 owner、控制 child 和控制 API 均未启动，artifact_count=0。

五项复合条件是 regular、nlink=1、uid 为 root/当前 euid、group/other 不可写、size 在 0..64MiB。旧日志没有具体 stat 值，不把其中任何一项写成已证实根因。

## 新入口

只读当前 Actions 解释器的 supplied/resolved lstat、全部五个布尔谓词、至多16层父目录 stat、可用的 /proc/self/exe link/stat。对有界 regular 文件做一次 O_NOFOLLOW SHA256，保留前置路径、打开 fd、终止 fd、后置路径身份。最多读64MiB，不保存解释器原二进制。旧 uid/nlink/mode 失败仍原样记录；这一读操作不授予控制执行许可。

记录源码前后 SHA、Root 准入/新 push、有限 I/O/时间前缀；不遍历其他解释器、不读取凭据、不输出完整环境、不导入模型。新 run 的观察不能补写旧 run 未记录的 stat；正常 exit0 仅表示诊断完成，interpreter_admitted_for_controls 恒 false。

## 早失败留存

workflow 在 setup 前 create-only 写 WORKFLOW_INTENT.json；shell 在 Python 前打开原 stdout/stderr。诊断先写 ENTERED.json，再读 admission/source/exe；内容哈希前写 EXECUTABLE_STAT.json。最终结果只编码一次，文件与 stdout 独立尝试；失败不覆盖部分文件，另写 stderr 并非零退出。upload always + include-hidden-files。

持久化成功必须实际下载校验，不能从预编码字段推断。磁盘/硬终止/runner/服务故障不保证全量留存。完整进程 wait4 不可得则 null。

## 固定范围

wall15s +5s硬终止宽限，CPU5/10s，AS128MiB，单文件1MiB，结果256KiB，exe读取64MiB。workflow10min分配 checkout/setup/观察/upload。process_time 与 monotonic 仅 main 到最终编码前的前缀，不含导入和自身最后写入；setup成本由 Actions step记录。控制、helper、ELF、模型、子进程和诊断内网络调用均0。

ADMISSION_TEMPLATE 所有授权false。Root须填 fresh before、freeze/admission SHA、唯一 diagnostic-only 授权并替换workflow两SHA。仅新目录 ADMISSION path触发；原workflow/admission/source均不改，也不rerun。此交付未 import、AST、编译或调用诊断；未来解释器合同修复及152验收仍须新审阅准入。
