# H2 已保存原件读回 V1R1：检查点遍历与失败库存关闭

本包是独立的 source-only 修订。作者只读取既有源和四件失败元数据，进行文件身份、JSON、AST/compile、差分和归档静态核对；没有运行本包 planner、reader、候选、模型、native、codec、CE、梯度或 FD。根代理独占源安装、实际 saved-data normal 和发布引用。

## 1. 原件与历史不变

原 H2 数学 job `1a2ba68ebc1-49c7-29a2` 的数学结果为成功；原 1,800 秒 reader 和原 outer 失败，均不改写。生产者 MF 为 `63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc`，INDEX 为 59,241,043 B / `a291b22a751d57c3f4aa080643170cf3e57defaaab2d90782020dcce3aa36b41`。

第一次 sharded V1 的 PLAN job `1a2bb1c6cfc-49c7-4216` 也已实际失败。其 MF `76f262d003368e3ab505dd75877e0c23c00f28bfb2200970cea8caa08be39b7e`、原 HANDOFF、原协议及四件完整 ERROR/PROCESS/RESULT/receipt 在 `provenance/reader_v1*` 保留。V1 没有成功 PLAN，不能据该失败继续启动旧分片或重用其空库存。

新的独立 namespace 为 `/home/qian-qi/work/ndu-h2-sharded-saved-readback-29c21622-v1r1`；源安装、output 父目录、normal key 都用新 R1 身份。旧数学输入路径、原 run identity、全部科学字节不变。这是显式新修订的一次许可入口，不是旧 key 自动 retry。

## 2. 失败能说明什么

四件元数据记载 work expired，wall 338.3202474389691 秒，user CPU 4.3995 秒、system CPU 2.169916 秒，RSS 347836 KiB。失败归档中的 INPUT_FILES 和 JOURNAL 都是 0 B。旧 `snapshot_tree` 在第一个 checkpoint 前完整求值 `sorted(root.rglob('*'))`；此前还读完 47,363 个 entry header。原记录没有这两段的独立时间。

因此不能把 wall 减 CPU 当成 fsync 耗时，更不能声称库存逐行 fsync 导致本次失败：旧 Journal 本来就是 128 行/1 MiB 批量同步，此次尚未写库存行。共享 CPU 竞争、冷目录 I/O、重复 metadata 查询及前置 header 读取都没有被原证据分别测量。旧 finally 又用已经关闭的 work 回调关闭 inventory，遮蔽了首个异常。

## 3. 完整语义保持

仍先核完整新源、原生产者源、原正常控制和完整小 CONTROL ZIP，再核 INDEX。所有 entry 的原 bytes/SHA、完整 graph manifest、原顺序的声明数全部读取；一次小 probe 原图只提供固定坐标，后续原 graph 分片仍完整核它。

CAS、graph、comparison 的贪心半开分区和各维度上限不变；每个原图仍不可拆分。所有 unique CAS、全部节点/引用/原数组词/别名/不可达池、原 comparison 和全局 causal joins 均不删减。新库存仍逐文件保存原 `name/stat/pin` JSONL，side 文件仍完整 SHA，evidence 内容仍由相应完整分片核查。最终 join 仍核原完整 inventory、每件 stat 及完整文件集，没有用摘要替代原记录。

原范围仍是 47,363 logical captures，195,073 个 INDEX 前 evidence 文件，2,538,887,203 个 INDEX 前存储字节和 11,910,106,725 个 unique raw 字节；还须包含 INDEX 及固定 math side 文件。全部真实计数只有后续实际读取可确认。本包不重算原 360 LINEARIZE、72 VJP、两方向 FD 或 730 个 probe terminal，不读取新目标。

## 4. R1 遍历与顺序

`h2_saved_inventory.walk_files` 使用 no-follow `os.scandir`，每个枚举项之前和之后检查工作期限，按每个目录内的全部名称统一排序后深度遍历。不会把目录单独排在文件前。该顺序与旧 `sorted(PosixPath)` 的路径分量字典序一致。

每个枚举项只取一次 no-follow `DirEntry.stat`，用同一个结果判型、拒绝 symbolic link、要求普通文件单硬链接并记录原五元 stat。目录用 no-follow fd 打开，检查列举前后身份、子目录进入身份，拒绝重复 physical directory alias。所有文件、目录及异常都被处理；不捕获或忽略遍历 OSError。

原文件/字节门不变。另明确目录数量至多 240,000、深度至多 128 的遍历资源门；触门是失败，不跳过子树。旧输入是根保管且无并发写入的 immutable tree，本方案不声称抵抗能伪造 inode/时间的攻击者，也不声称原子文件系统 snapshot。

最终 join 和新输出总库存也使用同一有检查点的遍历。join 逐文件的原 stat 核对与第二次完整集合核对仍保留。

## 5. 耐久与期限

普通 JOURNAL 保持 128 行或 1 MiB 同步；仅 INPUT_FILES 改为 4,096 行或 1 MiB 的固定块。所有行仍原样写入，无采样。每个完整块 file flush/fsync，最后 file fsync、directory fsync、完整 SHA/EOF 全通过后才能产生完整 journal pin。每行不声称单独 durable。硬截止时最多只知道已同步前缀，pending 块不能冒充完整库存。

inventory 的持有者是 runner。正常完成时在 work 内封口以形成 PLAN；异常时不在 `make_plan` 的 finally 继续调用 work。runner 先保留 primary error，再把仍持有的 inventory 回调改成 `budget.close`，在同一个绝对 closing deadline 内封存失败前缀。关闭错误只进 preservation_errors，不能替换 primary，也不能使 PLAN 通过。

work 超时采用独立于 OSError 的 `ReaderDeadlineExceeded`，避免被目录库的 OSError 处理误吞。work 300 秒、close 60 秒及所有 CPU/AS 上限不变。close 截止仍是 `min(entry+work+60, actual_work_end+60)`，截止直接 `_exit(124)`，不进入 ZipFile 隐式额外 I/O。没有延时、自动 retry 或失败后缩片。

## 6. 新诊断与实际门

最多 14 个阶段事件分别记录 INDEX、probe、CAS declarations、graph headers、partition、inventory、inventory seal 的开始/结束。每个事件原样写入普通 JOURNAL 并同步。事件含整数 monotonic_ns/process_cpu_ns 和完成计数；这些是测量，不是算法成本校准或唯一原因归因。失败 PROCESS 还保存当前阶段、已完成 header 数和遍历计数。关闭时 `INVENTORY_STATUS.json` 明确完整 snapshot 与失败 prefix。

根必须审本包源及实际资源后，才能安装并唯一启动新 PLAN。只有真实 PLAN 成功，才生成各 worker 的请求；只有全部实际 normal、完整分片/归档及唯一 global join 成功，才称新 saved-data 审计完成。静态复杂度减少不保证 300 秒必够。若本版仍失败，完整保留该事实，不自动增时或换 key。
