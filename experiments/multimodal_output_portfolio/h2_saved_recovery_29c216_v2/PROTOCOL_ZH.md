# H2 保存数据独立恢复 V2

本包是新的只读消费者，尚未执行。原数学任务、R1 源、分片 PLAN、旧输出与 idempotency key 均不改变。没有模型、native、FD、codec、目标加载或新 CE 求值。

## 固定原件和原历史

R1 MF833bed02e1341559eb01212dff579dc26f002c0c471fa947ca1f747046581d57 的75 payload加MF逐字收入 vendor/r1。完整实际 PLAN191324B/12598b08f932a793dbe0cb43d2e9510db9aa3ba3e149f60549189698ab4785d3 在 provenance/PLAN.original.json，不重生成。

原CAS0..29已观察成功；最终join仍须核其全部实际request/start/status/两流、receipt、完整ZIP、每条journal，不能仅信计数。它们覆盖前61440唯一CAS，不再解压这30片。

原CAS30 job1a2bb76686d-49c7-4e88的runtime原观察仍为finalizing/unknown、非authoritative、没有terminal publication。完整同unit/nonce/boot journal记录systemd-oomd杀死两个进程。这不是原normal成功或从未执行，也不能断言自身MemoryMax越限。原request、START、13次观察及诊断原件随包保留。

## 唯一顺序与命名空间

新ROG根为 /home/qian-qi/work/ndu-h2-saved-recovery-29c21622-v2。

1. Root审阅、发布、create-only安装；安装只做全ZIP/SHA/EOF、源落盘和AST/compile。
2. prepare_recovery.py --mode requests只写binding及130个精确normal，不dispatch。
3. Root实时准入后串行执行新CAS30..71、graph0..86、comparison0。原plan和CAS0..29不START。任何非零或UNKNOWN停止新片；观察异常只对账同job，不自动重启、换key、扩预算。
4. 原plan+30片真实normal及新130片真实normal分两个custody根。--mode completions只据实物创建hybrid binding，缺件拒绝。
5. Root审实际完成情况及契约后才唯一启动join。

所有半开范围、原order及160槽位保持。最终明确30 original_normal_complete、1 independent_recovery_of_interrupted_saved_slice、129 new_consumer_first_saved_slice_read；all_original_160_normals_succeeded=false。

first_saved_slice_read仅指这些预定R1槽位尚无首次worker，并非历史上从未读过相应文件。原producer自读、旧1800秒失败读回以及已完成阶段的重复读量各有历史范围，不能据新标签归零。

## CAS30前缀和重读成本

新CAS30先完整复制旧平面输出及现存receipt/ZIP，逐字读回并核前后inode/size/times、目录全集。缺失只表示此次观察缺失。完整旧journal request/return前缀按原ordinal/descriptor核对，最后未完成行保留原字。由完整return证明的重复raw/compressed读量仅为下界；未写入/未fsync的旧工作量未知。若迟到的原成功receipt出现，拒绝并交Root对账。

随后独立读取原CAS30的2048文件、33757025压缩字节、140687755 raw字节。这是新增只读成本，不是无重复工作，也不修复原normal。前缀复制固定最多64MiB，总新输出门不放宽。

## 全字与语义继承

CAS以64KiB块累计完整压缩/raw SHA、大小、zlib EOF；拒绝截断、trailing、串接成员，不创建整raw或缓存、不导入NumPy。Graph仍用原GraphView/27类registry、全部F64/alias/pool校验、原project。仅raw传输流式化，LRU128MiB改16MiB；大合法raw供当前图使用而不缓存。LRU门不等于当前图总内存。

Joined、native saved解析、NPZ、parent/child、400state、C0/CE、费用、payload及梯度原字关系继承原字。每条journal的语义fold和最终完整目录inode/全集检查也是原字复制。新join只增加old/new normal分派和明确lineage，不用期望值替代实际值。

## 固定资源与真实失败

CAS/comparison: work300+close60秒、CPU240/270、AS/normal1GiB。Graph/join:600+60、CPU540/570、AS/normal2GiB。normal另留60秒终态开销。每阶段输出128MiB/ZIP160MiB、全新输出4GiB、join输入档2GiB。元数据准备180秒/CPU120,150/AS1GiB；源安装150秒/CPU90,120/AS256MiB。

原Budget绝对closing到期直接_exit124；正常stdout flush后仍在原timer内_exit0/1。来不及封口则保留真实已fsync前缀、缺receipt或非零，绝不占位PASS。

每阶段先完整保存proc原文：MemAvailable至少AS+1GiB，memory full PSI avg10/avg60各≤1.00%。这不是预约或防OOM保证；Root仍须实时外部准入及串行。没有host设置、cache驱逐或进程清理。

作者仅源码/既有小原件/整数元数据与AST。0 reader、zlib资格、H、科学、模型、native、ref操作。预算/容量/耗时尚未实际验证，不能预报成功。
