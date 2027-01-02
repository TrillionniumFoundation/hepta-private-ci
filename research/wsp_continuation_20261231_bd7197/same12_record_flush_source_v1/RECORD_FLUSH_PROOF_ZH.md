# Same12 单记录 token 刷盘与观测增量：证明和边界

状态：仅源码。新身份 `wsp-bd719729-same12-matched-execution-v5-record-flush-r1`。没有运行新 solver、反向图、F32 路径、模型、消费者、RNG 或 H 任务。旧 Schur、warm、cold 身份均不重放。

## 1. 已知事实和待检原因

Root 本会话报告 Schur r1：外部 exit 0、输出完整持久，BP 完成 60/128，61 次 backward，臂截止约 240.384 秒而 BP CPU 约 28.413 秒；DIRECT 墙时约 24.855 秒、CPU 约 6.889 秒。15 次因素构建、122 次复用、137 次方向，BP 3,508,486 次 tracked rational operations。150 个 run 文件合计 8,246,770 字节。这里是对 Root 原观察的转述，不是本作者另取原 RESULT 重新验证；当前包不合成缺失原响应或完整因果分解。

这些数值不证明磁盘、调度或某个 syscall 是瓶颈，60/128 也不能形成完整方法排名。静态可确认的事实仅是：r1 的每个新长字符串 token 都单独 fsync，随后每条 journal 另 fsync，关闭对象文件还会再次 fsync。每一次都可能阻塞，但实际成本待新独立身份观测。

本修订比跨多个科学步骤缓存更窄：只合并一条 canonical JSON 记录内的新 token 刷盘。完整记录、每次物理引用读回、完整逻辑重构、原步骤保存屏障和每八步不可变检查点均保留。

## 2. 数据模型和保持不变的数值路径

原 canonical encoder 是 sorted、compact、ASCII JSON 加 LF；阈值仍是完整 JSON 字符串 token 长度至少 128 字节。独立 decoder、object record schema、引用序号、对象哈希、字节长度、最大 32,768 个对象、每条逻辑/物理记录 3 MiB、目标 chunk 262,144 字节都不变。RESULT.private.json 仍为原 raw canonical 格式，F32/NPY/NPZ 格式不变。

dense_qp、schur_projection、schur_factor_check、warm_working、independent_dense_check、rational、reverse_graph、supervised_problem、fixed_realization、原输入构造/独立重构全部原字。BP 和 science 只插入显式观察上下文和传递 observer；删除这些确定的包装、import 与唯一 observer 变量后，AST 应逐节点等于原 r1。此静态条件由随包字节/AST脚本核对，不执行目标函数。

因此在相同原输入、实际 scalar binary64 环境和双方共同完成的前缀内：
- DIRECT 的 dense 求解及独立完整 KKT 未改变；
- BP 的常量视图、F64 图、反向传播、梯度位解码、eta 更新、严格 warm 工作集和 Schur 方向未改变；
- 每次完整投影仍独立验 379 行可行性/互补及 12 个平稳分量；
- 投影保存返回后才更新 point、标记完成并捕获下一步 warm seed；
- 原 128 次最终步选择、固定四诊断、原 coarse-halving F32 路径均不变。

此处不声称跨运行日志时间戳或整个 artifact 字节一致。观测值和新的私有成本文件当然不同。准确字节等价针对每次本运行产生的 canonical 科学记录：编码再独立解码必须等于该记录的全部原始字节。观察开销也计入原 wall/CPU；因硬门而停在不同前缀并不违反上述条件等价。

## 3. Fsynced frontier 不变量

以 L 为完整已登记 object location 数，F 为 `fsynced_token_frontier`。始终要求 0 ≤ F ≤ L。一条 location 只在整条 object record 的 write loop 返回、实际 fstat 尺寸/单链接/regular 检查通过后登记。

新记录可暂时使 F < L。这个阶段只允许 token 构造，不允许引用读取。对象 fd 的 dirty 标记在首次 write 之前设置；关闭或 rollover 必须先执行 _flush_objects。

_flush_objects 在以下全部返回后才令 F=L 且清除 dirty：
1. 当前 fd 存在；
2. os.fsync 返回；
3. fstat 仍为 regular、单链接，实际长度等于已记录写入长度；
4. 当前文件已有完整 location 时 dev/ino 等于该 location 的原身份。

新 chunk 的目录项仍在创建后 fsync；关闭文件仍 fsync 目录并完整读回文件身份。原单 worker 无并行写入前提不变，不新增敌对并发文件系统保证。

对一条逻辑记录，完成全部 token interning 后、第一次 D.restore 引用之前显式调用 flush，并要求 F=L。_read_object 接受的序号严格小于 F。之后每次引用仍重新打开既有文件，以固定 dev/ino、offset、size、record SHA 做真实完整 pread；原 stable fstat/lstat 和完整 token 字节比较不变。原 get_object 序列还必须逐项等于本条记录的预期 token 列表。最后 D.restore 返回值必须逐字等于该条原 canonical raw。

由归纳：初始 F=L=0；每个成功 flush 只推进已 fsync 的完整位置；每个读取只使用已推进的前缀；所有完成并持久化的 envelope 均不引用未 flush token。hash 碰撞也不能绕过最后的真实 token 与原字比较。对象文件 rollover 不改变序号或记录顺序。

任何失败后未完成 logical call 不标成保存成功。下一 encode 入口还要求没有遗留 dirty 或 F<L，禁止把上一次不完整构造当作可继续引用的成功。finally 的关闭可保存已写原件，但不补造未完成的逻辑记录；硬退出可能不经过 finally。

## 4. 写前扣账及失败前缀

r1 Evidence 的 named save/journal 在 IO 全部返回后才累加总 bytes，原审查已指出已落部分尾部再失败时可能少计内存状态。本版统一 _charge：先检查原限额，再把本次完整拟写长度和新文件数加入账，之后才 open/write。token 也在任何本次写入前扣完整 object record 长度，不再以已返回 write 的局部计数当总额度。

因此在本 worker 独占 create-only 输出、无外部修改的原范围内，每次新写入最多其请求剩余长度；所有已经写到磁盘的本任务内容长度之和，不超过已经预扣的完整尝试长度之和。失败不退款、不重试，故后续 finally 检查点无法利用一个漏记的物理尾巴绕过 20 MiB。若 open 尚未成功即失败，账可能偏大，这是有意的保守界。

所有 IO 均成功时，预扣总量恰等于原累计内容字节；在失败时 bytes/files 明示为保守尝试上界，不冒充物理 inventory。实际整树库存和外部终态仍是最终权威。此界不是磁盘 block、目录元数据、外部并发写入或停电一致性的证明。

## 5. 精确同步次数和存储上界

在全部相关操作成功的前缀中，把每次 dirty flush 覆盖的新对象集合按先后分组。组间不交，每组非空，所有完整新对象最多属于一组，故 F_dirty ≤ U，其中 U 是新对象数。r1 已有 U 次逐对象 fsync，另有关闭时重复 fsync；新稿只在 logical record barrier 或 rollover/close 时对 dirty 文件同步，clean close 不重复同步。若一个记录跨多个 chunk，先 flush 并关闭旧 chunk，再继续新的 chunk，不能把所有跨文件写入错误当作一次 fsync。

此不等式仅比较 token fd 的同步结构；不宣称整个程序总 fsync、CPU 或墙时必定更少。新观测文件有额外持久化成本。发生 partial IO 时，finally 可能同步不构成完整对象的尾巴，不能把该失败同步也算入“非空完整对象组”的成功路径证明。

原每八个完整保存投影以及最后关闭的 checkpoint 上限仍为 18。每个 checkpoint 在原闭合步骤后增加一份至多 65,536 字节的累计 PERFORMANCE 文件，最多 18 份，额外 science 字节上限 1,179,648；最后 worker control 快照再至多 65,536 字节。这些分别计入原 science/run 总门，不豁免、不增大 20 MiB/480、23 MiB/512、32 MiB artifacts 等限制。checkpoint 自身 65,536 字节上限不变，新 PERFORMANCE 以同一闭合清单的普通成员进入其 SHA 链。文件内容超过新快照门则失败，不截断统计字段。

最多 24 个固定 phase bucket、16 个固定 IO bucket、最近 16 个完成/异常 phase scope，以及最多 8 层活动观察栈。固定全部成功路径最多 1,296 个 phase scopes：BP 的 1 个常量阶段 + 9×128 逐步阶段 +127 warm captures +4 diagnostics，加 orchestration 最多 12 个。源码硬门 4,096 次；IO 硬门 2^31 次；所有累计整数统计逐项 <2^63。未保存的最近 scope 可被后续覆盖，但所有 bucket 的累计 attempt/return/exception/time/rusage 保留。

正常执行的第 8、16、…、128 个保存投影及最终关闭提供累计快照，故可取相邻快照差研究区段成本。快照发生在 projection save 的观察上下文内部时，该 scope 仍列 active，不能误读为完整返回。worker 最后快照在 evidence.close 尝试之后、其自身写入及后续 runtime/source 检查之前；这个边界明确写入记录。原信号直接退出可能没有最后快照，外部收集须保留已有所有完整及不完整前缀。

## 6. 观测解释和代价

每个 phase 与被选的 write/fsync/readback 包装记录真实调用前后 monotonic_ns、process_time_ns 和 RUSAGE_SELF 的 voluntary/involuntary context switch、block input/output operation 差。尝试计数先于操作，return 只在操作返回后增加；异常不吞掉，原返回对象不变。

这些是包含子调用的 inclusive 区间。bp_run 包含其内部阶段；token_encode_restore 包含 token fsync 与引用读回。因此不能把所有 bucket 简单求和当 end-to-end。block 操作次数不是字节；context switch 次数不是等待秒数，也不能单凭它们判断 IO 或调度器因果。没有读取 /proc schedstat，未直接测 runnable wait。单独 open/close、owner、runtime/source hashing、打包、provider 与 Library 不作分项计时；observer 窗口总时间可包含未分类间隙。

观测代码自身用时和额外同步都由原门支付。其整数上限或系统观测失败会令新运行失败，不静默跳过计量，也不把该失败当作数学不收敛。当前没有任何该版本实测性能。

## 7. 资源、许可与后续有限核验

原 5 秒 fixture、30 秒 shared setup、每臂 240 秒；worker 515 work / 525 exit observation、CPU 480/488、AS 512 MiB；owner 540 success /570 alarm、CPU20/22、AS256 MiB；Root 外部600+1、单核、nice≥15全部保持。监督器的 Popen/信号登记、WNOWAIT→PGID cleanup→reap 及完整 evidence cap 原字保留。

新 ROG namespace 需要新的完整 source freeze、真实 metadata、独立源审、Root admission、实际解释器/timeout/外部终态。原 ROG typing.py 117,428 B/c45d935c…2214d 的具体 pin 与所有 alias 检查原字保留。不借旧 namespace、已释放 lease 或旧运行库 admission。

可以在 Root 另行授权后冻结小型纯字节 codec fixture，覆盖同记录多个 token、跨 chunk、重复引用、无 token、完整 raw RESULT、模拟写/fsync/readback 异常、负前缀和硬 cap；这些只能验证存储组件。当前未运行任何此类 fixture，也未生成、搜索或验证新数学点。

本版本唯一科学提案仍是原固定 DIRECT 与 BP128 在同379域的完整对照，目标不改、budget不增。Root 的独立有限 F32 修复或消费者实验是另一身份，本包不自动采用其新候选。实际完整128、收益或质量改善、通用BP上界、真实交易NDU、生产采纳仍全部未知/false。
