# 资格准备实际状态与运行入口

本文件封存时 numerical qualification 未启动，execution-v1 尚不存在。唯一 metadata-only 作业 1a29e86e943-d253-b70b 已 exit 0：CPU 0.247676901 s / wall 0.25636571389622986 s，0 kernel/driver import、0 solver/模型调用。完整 stdlib CLI 初始化与 dataclass 路径已走过，并 AST/compile-only 检查 kernel/driver/launcher/probe 四源。

实际 ROG Python /usr/bin/python3.14，7,477,160 B，SHA 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，3.14.4 (GCC 15.2.0)。85 个唯一外部文件由实际 78 模块记录/15 native maps 与 Python/ld.so.cache 合并得出；这是实际运行时闭包，不是宽泛 allowlist。RUNTIME_PINNED_V1.json 18,886 B，SHA e05f6ea80cc946570848cd6e2b1328d059e4ab54c72426758636363ec7a10e44。

H 实际 cgroup 为 cpu.max=100000 100000、memory.max=536870912，selected CPU=0，metadata 时 load average 2.166/1.044/1.318，空盘 298872127488 B。正式事件必须再次 fresh admission；这不是预约容量。原 ROG Rust target 均未访问。

ROG 源根：/home/qian-qi/hepta-online-schur-qualification-d01ae8c518bc-v1/execution-bundle-v1
Main 同字节审阅根：/private/tmp/hepta-online-schur-qualification-preparation-d01ae8c518bc-v1
源与 launcher 在 source-v1/；原12文件在 kernel-candidate/。预备 tar 4,267,218 B SHA 0edfb58fee6aacdb88f958e726ec6e3d4b680f24c88e7e61cf6be916cdeff600，经正常 main→rog-ts scp exit0。ROG receiver 102 files /7,500,880 B 逐件匹配。后加本三份 runtime 原件与本说明后重新完整 freeze；没有覆写任何 V1 源。

正式命令必须使用 /usr/bin/python3.14 -I -S -B -X pycache_prefix=/dev/null <ROG根>/source-v1/run_once_v1.py --execute-frozen-once --expected-freeze-sha256 <EXECUTION_FREEZE实际SHA>，H timeout265 / CPUQuota100 / MemoryMax536870912 / nice19。此命令只供 root 全文审阅后授权一次执行，现在未调用。

原 12 文件是数值候选；PREPARATION_FILES 的 101 输入/源、后续 metadata 与 EXECUTION_FREEZE 分层保存。不把 metadata CPU 与科学计算成本混在一起。正常/拒绝、所有活动面和失败前缀都保留；后续若失败不自动重试。固定数据上的本资格不能证明机器速度优势、BP优势、外部用户价值或模型授权。
