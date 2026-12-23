# Scalar-c E 执行封套独立静态审阅：V1 与 E2

## 结论和实际范围

全文静态审阅 execution_v1 七件文件及 freeze/request 九件，并补读 E2 完整最小 diff、协议、清单。V1 存在一项确定时限接线缺口；E2 已关闭。其余已审来源、实际退出、日志锁存、清理和完整结果门未发现确定的新功能错误。

本次没有 import 候选、解码 NPZ、执行边界、模型、数值实验或 Git 操作。31/71 及 A/B/C/D 的实际数学资格仍为零。新 E2 仍须更新完整 freeze/request 并经真实发布回读；不能用旧 d98f2a8c freeze 执行改后文件。

首读及五 Python AST：ab2788/0；余件全文：ddeaa6/0；V1 全 24 payload、AST 字面计划和快照：cb38d7/0；E2 diff/协议/清单及 collector AST：f141c9/0；E2 七件身份、diff 精确重建及 AST：ec9a81/0。原工具回包和全文快照均保留。若干准备写审阅的调用在 dispatch 前被 incoming 取消，没有脚本或科学执行。

SOURCE_IDENTITIES.json 保存 V1 九件的完整身份。旧 collect_once.py 为 7553B/d04ee8a5b3c5e13fb55f98971159c0d3cce1d5efac0f5b350f5d28758451da4b；旧 freeze 为 4304B/d98f2a8c999ad79ab859bc2b8f935dab26f31a5a861364036ee735d150a59d2b。请求真实位置是 review_v1/SCIENTIFIC_REQUEST_DRAFT.json，不在 frozen_candidate_v1 内；首次错误深一层查找只产生 exists=false。

## 1. 时限缺口和 E2

V1 在 owner.launch 返回后才调用 wait_leader(900)，后者从调用时刻新建 deadline。launch 已启动 child 并执行含 fsync 的日志，故这段时间可额外加入科学窗口；Owner 首次在截止后见到 terminal 也返回 timed_out=False。H 960 秒上限仍存在，但不能代替声明的 900 秒绝对科学窗口。

E2 在 launch 前固定 science_deadline=launch_clock+900，之后只传 max(0,deadline-now) 的剩余时间；wait 返回即记录时刻，owner_timeout 或 return>=deadline 均算超时。因此迟到的正常终态也不能 passed；没有重置时钟或续租，Owner 原 a242 字节不变。

E2 collect_once.py：8057B/136行/c3d318832e3ed1bcd74aae09f7ca0a44c3df2dd240b3c431e18fab733c7d5eaa；协议：4959B/35行/33fbbf8ed65fe4967252c6e347b1b8a365821caf5839813d487e0fa348fad3f6。其余五件逐字继承。STAGE_E2_MANIFEST 为 6ed91a21d49e2535f51cde34c4460cb66145b77fb08e273a1b75f2a2011a9f95；实际最小 diff 为 5f6b45dc0ec5d7e254e8b59be9cbbf4ef0e501c8c0b39bc0fd350a96a84cf1fb。

期限是对观测的保守限制，不是 Python 可立即抢占任意阻塞系统调用的证明。父 30 秒 reserve 检查在 CHILD_REQUEST 保存/流打开之前，不保证后续 I/O 也在这 30 秒内完成；H 独立总上限仍必要。

## 2. 完整源码、原输入与运行时

V1 freeze 含 24 payload，加自身共 25 件。snapshot 核 canonical 根、普通文件、无 symlink、精确文件集合及 bytes/SHA；RUN_PLAN/边界 PLAN 用 AST literal_eval 读取并逐值核对，不执行科学。实际本地 V1 frozen candidate 全 24 件与其 freeze 一致。

外部门绑定原 10 个 NPZ、48 缓存 NPZ、3 个原 RESULT 和原 freeze。固定输入须在原根，缓存按 16 个 BATCH_000…BATCH_480；RESULT 的 passed、seed、旧 c_accept=0、checkpoint 和模型首末身份必须对应。末次再核全部快照。本次只审源码及绑定元数据，没有执行远端输入散列或打开数组。

publication receipt 必须含完整 frozen inventory（含 freeze）、固定 commit、readback_all_equal 和真实 ls-remote=0 观察；其 SHA 另传，receipt 放闭合树外。V1 模板的 root/output/receipt、解释器、900/960/2GiB/CPU100 与 V1 freeze 一致，publication/receipt SHA 仍待实际发布填写。

runtime_check 核 14 个选定文件：解释器、venv config、libpython 及 NumPy/Torch 的 11 个入口/native/metadata 文件；逐段核声明 symlink 链，两个文件使用声明 nlink 10/3。不是完整 stdlib、所有包文件或 loaded-maps 闭包；协议已声明，不把本次静审称为当前远端 runtime 实测。

parent 用 -I -S -B，child 用 -I -B；显式 need(__debug__ and optimize==0) 使 -O 不能跳过来源门。gate 在科学 import 前核闭合树；结束检查全部指定 SCIENCE_MODULES/REFERENCE_MODULES 的实际 __file__。此为已声明 bootstrap/gate 的范围，不是恶意解释器或任意 site 启动代码的安全证明。

## 3. 边界、科学和写盘失败

child 创建新输出，先来源/输入/runtime gate、1GiB 容量检查、START；纯 stdlib 的固定 31/71 通过后才 import run_scalar。边界前后检查 numpy/torch 尚未加载；科学后再核模块位置和首末来源。

科学 RESULT、DRIVER_RESULT、outer RESULT 分开。collector 同时要求 driver/边界/科学成功、三 seed 各 512、6144 指标行、总 MAC 正确及零 BP/优化器/抽样；inner MANIFEST 必须等于实际 inventory 排除自身后的完整集合。

早期 mkdir/open、边界 close/RESULT、最后 save/manifest/stdout 失败可没有完整 CASES/RESULT。这些由真实非零退出、缺件和可得 partial 承接，不能伪造缺失原件。内部 acceptance、先前 passed 或 SystemExit 均不替代真实 H 终态。三 seed 负收益可为完整结果，不因 accepted=false 删除。

## 4. Owner 与 5+5 清理

Owner 保持 a242 原字节：核 Linux/glibc/PID namespace、默认 SIGCHLD、单线程及初始 ECHILD，设置并确认 subreaper。Popen 创建新 session；PID/PGID/SID 均取真实 OS 结果。只尝试一次终止自己创建且未回收的进程组，不向未经证明的 PID 发信号。

group、真实 Popen.wait(timeout=5)、另一个 5 秒 drain_adopted 分别 try；前项错误不跳过后项。成功须最后 ECHILD 且 observed=[]；实际观察到后代，即使后来收尽，也不能成功。创建前失败不会伪造 wait。

emit I/O 异常锁存而不阻断 cleanup；streams flush/fsync/close 和末次 emit、journal flush/fsync/close 全纳入失败。passed 还要求 child actual0、timed_out=False、无 errors/io_errors、完整来源与结果门。

两个 5 秒分别限制 wait/drain，不是日志 I/O、末次散列也包含在硬 10 秒内的保证。H 请求 960 秒的独立上限及原 job 真实终态/双 EOF 仍必须保存。

## 封存范围

本目录保留 V1 九件、E2 七件、最小 diff/清单及全部实际只读/AST 回包，没有修改原源、旧数据或资源限制。E2 关闭已发现问题，不追认 V1 已通过。新的完整 freeze/请求必须绑定 E2 身份；root 统一发布、回读和执行。原大结果分卷保持 ROG，本审阅没有触发传输或科学运行。
