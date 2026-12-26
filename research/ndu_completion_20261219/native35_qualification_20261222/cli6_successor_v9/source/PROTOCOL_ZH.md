# CLI9：已资格的同进程组回收 Owner 与原六项 AppServer 资格

## 目的和实际前件

CLI9 是独立的新六例运行候选。它消费已经完整发表的原 artifact 恢复和七例 Owner 资格，保留 CLI8 的完整失败；它不编译、不更换三件 Rust 产物、不重跑 unit29、恢复或七例 Owner 资格。

CLI8 原 H `1a2b0955cde-d253-2c1b8` 已终止失败，实际 publication 为 `df848197c557fc08e152f73c3f1cce202d92eaf5`。两条 Rust 测试断言是 ok，但只有第一条 exact 的 Owner 完整闭合。第二条 exact 的原 receipt 是 returncode 0、wait/ECHILD/双 EOF 真、process_group_absent 假、first_error 为 child_group_not_empty；cleanup_error 为空。这个旧结果不被改写，也不据当前修复推断旧组中究竟是存活子进程还是 zombie。

原三 binary 已在独立恢复 `193700a277ec8c86d48af9619fd306695288af5c` 中逐字恢复。恢复实际是零测试，不能抵扣六例。现役树仍为 unit29_v5 的 10494 个文件 / 110737433 B；CLI9 全量核树、缓存、四旧备份、三现役产物、CLI 和编译器原门，不改变这些目标。

## Owner 变化是明确的源码变化

旧 Owner `add9c9520cfbf54fa8cacab0e5a03dda94cb9120` 被精确已资格的 `f63107c6786ada223029e7ea0a572b5ed796f783` 取代。OWNER_DELTA.patch 是原七 hunk 的完整差分；不能称 Owner 字节不变。

新 Owner 资格 H `1a2b0bcf22a-d253-2c6de`、publication `5dcdc3a2695f03572fd4bc51749ad7dd140c5674` 已有七例完整结果：四次正常 Owner 返回、三次指定失败，所有资格用例要求的关闭状态成立；六个同组 child 被 reap，另一 PGID 的 exit17 child 没有被抢收。CLI9 从固定 inventory 重新读取这次资格的全部 36 件原输出，核完整 RESULT、每项 argv/stdin/流/receipt 与实际结果。inventory 是 Root 收齐后生成并嵌在 OWNER_QUALIFICATION.json 的清单，不要求原资格曾生成一个不存在的 native manifest。

原一次启动、原 returncode、kill/drain/wait/ECHILD/双 EOF/组消失门保持。新增 Linux subreaper 在主线程、单线程、SIGCHLD_DFL 条件下以原进程 flag 为基准设置与恢复；只 wait 原负 PGID。自然等待和 cleanup 分账，恢复失败不能成为测试成功。该机制不证明迁往另一 PGID 的任意后代都已回收。

## 当前运行库与加载边界

资格实际观测中的 15 个运行库原件均固定完整 byte/SHA、version 字符串和 metadata；其中 ctypes 的四 py/pyc、_ctypes.so、libffi 六件在新 Owner 被 import 前先完整读取。这六件也进入通常的 input 前后身份账，因此总计四遍完整读取而非两遍。

cli9_binding.py 另在前后保存有界 /proc/self/maps，并要求 _ctypes、libffi、libc 的可执行映射与同次 full-read 文件的 dev/inode 相符；ctypes、ctypes._endian、_ctypes 三个模块的真实来源路径必须精确匹配。保留 64 位 Linux unsigned-long ABI 条件。其余 relative/任意库没有新增豁免。

此项只认证明确列出的源与映射，不认证整个 Python 进程的所有动态模块、任意恶意 host 或未来文件状态。原 97 路径 compiler profile 与完整当前前后快照门照旧。

## 固定输入和输出路径

|角色|路径|
|---|---|
|源|/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v9|
|结果|/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v9|
|授权|/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/transport_cli6_v9/AUTH.cli6.json|
|新短 TMPDIR|/home/qian-qi/.cache/n35c6-282018167c22-v4|
|旧短目录|/home/qian-qi/.cache/n35c6-282018167c22-v1、/home/qian-qi/.cache/n35c6-282018167c22-v2、/home/qian-qi/.cache/n35c6-282018167c22-v3|

新源 12 payload / 280371 B，加 SOURCE_FREEZE 为 13 件 / 290236 B。Root 另填并物化批准 AUTH。源与 AUTH create-only；新 output 和短目录留给 runner 创建。旧短 v1/v2/v3 保留原 dev/ino/mode/uid/gid 且每次 strict scan 都必须完全空，不主动清空、移动或覆盖。

25 个计量根 = 1 old-assets +21 retained +3 active。新根数仅因为 v3 短目录成为 retained、v4 成为 active；主 namespace 的历史输出和独立 Owner 资格仍在原 namespace 内计量。运行中的 socket 只沿已有三个严格模板，在当前短根的 non-strict scan 允许；准入与收尾 strict scan 必须没有 socket。名字、类型、uid、size、nlink 与原 tempfile 检查未放宽。

## 运行顺序

1. 读取并核批准 AUTH、SOURCE_FREEZE、12 payload、6 件 import 前原库及原五支持源。bootstrap 共 25 次读取，原上限 32 次 / 2 MiB。
2. 读取原静态与 unit29/cache/artifact 恢复前件；读取七例资格和 CLI8 原失败的全部原件；对 15 库实际版本、字节和 metadata 及三项加载映射建立当前 epoch。
3. 原 process observer 同时保留已知 CLI8/资格 unit 与路径范围。未知 cwd 等观察缺口仍保留，不能把 H terminal 或 unit not-found 推成全机无 writer。
4. 同一新 H 运行原两次 inventory 和六个独立 --exact 进程。原 prefix、六完整测试名、每条请求期待值和测试产物完全不改。
5. 任意首错停止后续测试，保留已观测断言、全部尝试 receipt、流与 partial。正常关闭和失败 cleanup 都走同一已资格 Owner。
6. 完成原 source/input/compiler/tree/cache/artifact/CLI 全量收尾，以及新增 runtime metadata/mappings 收尾。按原 output inventory 写 RESULT/MF，失败不覆盖旧原件。

三个计数字段分开：历史 passed_cases 继续是已观测 Rust assertion 数；assertion_passed_cases 显式保留同一计数；fully_closed_exact_cases 只计完整关闭并恢复原 subreaper flag 的 exact。全阶段成功仍需六例与八个 Owner 命令全部闭合，所有原收尾门都通过。

## 有限费用和资格界限

H/work/final 保持 600/540/580 s，内存 8 GiB、CPU 200。每组共享 180 s，两次 list 各 10 s，各流 1 MiB；原 read 8 GiB / 200000 calls、write 1 GiB、JSON metadata 8 MiB、output 1 GiB / 256 件、aggregate disk 20 GiB、active disk 12 GiB 保持。Cargo 相关原 unused 字段保持，不授权任何 Cargo 调用。

新增固定证据/库两端以及额外 import/source 收尾读取合计 42148324 B；另外两份 maps 各最多 1 MiB，完整内容保存在 RESULT 内。源与 freeze 增量也计入原总账，详见 BUDGET.json。正常输出仍是 40 command 文件 +2 compiler 快照 +RESULT+MF，共 44 件。

每条 Owner 最多八次 prctl，natural/cleanup 各 waitpid 1024 次、各 reap 128；八条命令的显式上界见预算。自然 settle 最多五秒且受原 command/group/work 剩余时间约束；原 cleanup 五秒保留。上述费用不是物理 CPU/MAC 或全 child I/O 的完整认证。

原 fresh scan 的 F >= (12GiB − A) +2GiB、1 s cheap-free 检查与原 kill/close 链保留。2 GiB 余量不是独占磁盘保证，也不能界定外部 writer 或 metadata 峰值。任何读/时间/磁盘/metadata 上限触发都保留失败，不承诺此有限预算必然足够。

## 授权及交付边界

AUTH.cli6.template.json 的 approved 仍为 false；REQUESTS.json 的批准 SHA、实际 CLI9 H/结果/物化均为空。已发生的 Owner7 和原 artifact 恢复事实已精确绑定，不是待填的伪通过。Root 是唯一批准、宿主、H 与 normal-ref writer。

本包只经过完整字节、JSON 关联和精确差分静态核验，未执行候选 Python、AST、Cargo、模型或测试。旧 unit29、旧六例失败、Owner7 与未来 CLI9 分列；Native26 或其他后续不能据本包源码自动获得准入。
