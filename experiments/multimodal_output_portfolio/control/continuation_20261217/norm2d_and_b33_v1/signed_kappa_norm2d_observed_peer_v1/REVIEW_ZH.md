# 五通道范数与阶段观测：独立静态审阅

## 结论与边界

对 core e4e26ebb2498bf8839db8e6d6c92059269591c31（43,360 B、795 行）、driver 437d509f24305e894c3ca8e2935832ae36a74a27（77,758 B、1,365 行），以及两份完整差分、INPUT 7ac4e79a850053cfec9774ebfc7f9cdc5b5d16db、THEORY、WORK_BUDGET、RECEPTION 进行全文审阅后，未发现阻断其进入 ROOT 最终合同审核的源码问题。

本结论仅为静态审阅和纯文本/JSON 元数据核对。没有执行这些 Python 源码、Torch、模型、范数、solver、codec、接收器、AST/compile、H 或项目测试；没有写 ref。最终 PROCESS 尚未交到本次审阅，真实 stage、运行环境、运行终态、完整输出及科学正确性仍由 ROOT 分别验收。当前本地 executor 离线；本包先用正常不可变 Git create/fullfetch 封存，不声称本地目录已落盘或独立重算了文件 SHA256。两新源 SHA256 以 INPUT 声明和 ROOT 的原元数据观察为来源，Git 全文相等已独立核对。

旧 signed-κ v1 的科学退出码 1、INCOMPLETE、25 个已保存 norm、未完成 proposal 和零实际树继续保留。旧失败不是原 κ 不可行性证明。新版本使用独立 task/schema；不重放旧 job，不消费旧半成品范数作为新输入。

## 1. 完整来源与差分

全文范围包括新 core 795 行、新 driver 1,365 行、CORE_DELTA 的全部 7 hunks 和 DRIVER_DELTA 的全部 11 hunks。核心差分 16,610 B、119 新增/97 删除；driver 差分 20,370 B、236 新增/53 删除。逐行元数据程序从固定旧源正向应用每条上下文/删除/新增行，并从新源反向重建，四个全文结果都逐字一致。此程序仅处理源文本，不解析或执行 Python。

旧源仍为 core ddfb0cf722002fa83daed9919f73ea9103d30760 / driver 6457f798f8cd4220dc8e4e628e7fad699d26f8a2。纯五通道候选 bfd5a3e37535b8bcc21a2decdc333a62d23fc1aa 的独立 peer DEL 968fcd30d2c15cd9be119fb97f7546b71e8f1a91 保留；本次覆盖其后新增的只读观察器和完整合同绑定。

JSON 比较独立确认原 menu、budget、runtime、selection、完整 checkpoint、bundle、bank 及 baseline 身份、四类接收 provenance、train/eval ID 全部与旧 INPUT 逐字段相同。十个继承 helper 和 native binding 的 bytes/SHA/Git 身份不变，仅新 task 下路径改名。全部实际差异保存在 INPUT_COMPARISON_RESULT.json；没有用“相似”替代逐项比较。

## 2. 五通道整数归约的精确范围

原五个 int64 parts 按 lane 堆叠为 (5,N)，原 exponent index 只读扩展为 (5,N)，目标仍为 (5,299)。dim=1 scatter_add 的第 r 行只把 parts[r,i] 加入 bins[r,index[i]]，与原第 r 次 dim=0 scatter 的定义相同。重复 index 不混合 lane。空集合 N=0 仍给 1,495 个零桶。

合法输入上的每项非负且小于 2^37，最多 N<2^20 项进入一桶，因此所有部分和小于 2^57，远低于有符号 int64 上限。加法次序不造成整数溢出或舍入差异。原 18/18/17 位分解、E 范围 [-171,127]、Q/2^446、722 位上界和 292 个候选幂二 σ 的最小性检查均不变。因此在同一合法输入、两实现均成功返回的条件下，桶、Q、最小 σ 完全相同。

新 primitive 次数为每 norm 一次，56 个 norm 共 56 次；数学上每 lane 的贡献数未减少。原五 parts 与新 stack 同时存活，显式额外 stack 保守上界 33,084,920 B。这个数不包含 backend 临时区，也不证明总峰值或运行时间改善。观测、stack 分配和原预算门会影响能否完成，所以不能把条件等价写成整个 producer 无条件完成、快于旧版或 backend 已实测逐位一致。

## 3. 观测菜单从调用链可完整数出

| 阶段 | 次数 | 实际位置 |
|---|---:|---|
| admission / data_load / native_admission / proposal | 各 1 | 原准入、训练 bank、native 身份与单轮提案 |
| norm | 56 | 8 固定 fixture 与 48 原生行 |
| basis_row | 48 | 原行读取、投影、headroom、norm、σ |
| native_read | 96 | 基底和最终方向组合各 48 次 callback |
| gram | 1 | 原 202 块、2,304 项完整收缩及原 stream SHA |
| model_build / finite_solver / model_check / direction_composition | 各 1 | 原 195 行构造、49,920 次访问、精确门、48 次乘加 |
| endpoint_freeze | 1 | 全部三个 F32 checkpoint 先冻结 |
| endpoint | 3 | 各自完整 8 树、质量、域、分区与比较 |
| postimage | 1 | 原输入和既有科学输出的全文回读 |

合计 214 范围、428 begin/end 事件，固定容量 512。当前调用结构最大正常嵌套为 3，受代码深度帽 8 约束。加构造 origin 和发布 report 各一份，完整正常路径有 430 次 observer snapshot；每次恰读一次 process_time、monotonic、getrusage。RUNTIME 复用 report 摘要不是新增采样。这些计数不包含原 deadline 检查的读时钟，也不是新增模型、范数或科学案例。

96 个 native_read 是原完整 callback 的两轮读取，不包括 Gram 自己的 stream read 或最终 input postimage。原四次完整 native hash pass 仍保留，不能拿 observer 计数替代 byte/hash 或导数正确性证明。核心在 with 内 return 的 Gram 值仍先经 __exit__ 再返回，未移出原 stream/finally 清理。

## 4. 条件不干涉与异常控制流

观察器仅接收固定 phase、短 label 和异常类型，未接收科学 tensor、系数、方向、概率、质量、payoff 或选角参数。新增包装保留原调用参数、执行顺序、回值和已有 check；唯一数值实现差异是上述已限定的整数归约。

require_complete 在 run 返回之后执行，检查 entered/closed/normal 三张表、无 open、无 recording_errors、旗值和 428 事件。它是完整发布条件；原实际 candidate/filter 决策不读取 elapsed、rusage 或这些观察计数。主发布仅给既有 PROGRESS_FINAL 添 phase_observations，给 RUNTIME 添不含 events 的摘要；没有新增科学输出菜单。

ObservationSpan.__exit__ 返回 False。原科学异常已存在时，若 end 记录再失败，代码尽力标记 recording_failed 和短异常名，然后让原异常继续传播。没有原异常时，end 失败直接传播到原 INCOMPLETE 路径。这后一分支可以保留 recording_failed=false；所以该旗 false 本身不是日志完整证书。接收须同时核完整 LIFO、计数、open/error 字段和真实终态。

异步 alarm 可以打断列表 append、stack、计数等多步更新。失败 trace 因而可能部分更新；应保留原事件和原异常、精确标明缺口，不能补造 428 事件，也不能仅据半更新把原科学状态改判成功或伪造。若 observer 的最终 report/publication 自身失败，原 UNKNOWN_PUBLICATION_PREFIX/部分输出边界继续成立。模块级 observer 构造失败或硬杀也可能没有尾文件，仍以 ROOT 的原终态与实际文件为准。

## 5. 读数能说明什么

Python 官方文档将 process_time 定义为当前进程累计 user+system CPU，monotonic 只有同钟差值有意义；RUSAGE_SELF 汇总进程各线程。Linux ru_maxrss 是进程最大 RSS，单位 KiB；block 字段是操作数。参见 PRIMARY_SOURCES.json 和其中的官方链接。

这三个读数按顺序采样，不是同一时刻的原子快照。嵌套范围是 inclusive；proposal 包含 basis、native read、norm、Gram 等，不能把所有层耗时相加。ru_maxrss 不是某阶段独占峰值或当前 RSS；块计数不能直接解释成字节或等待时间。记录包含观察器开销，也不覆盖外部宿主的完整负载。未来可对正常配对事件作数据诊断，但当前无阶段实测值，也无旧失败根因或性能改进结论。

RECEPTION 9280ed063ec04395ea06e340b57daf449188fb85 已逐项保留这些解释、false flag 边界和异步半更新边界，不需要为迎合 peer 再修改已审源码。

## 6. 科学合同未被观测替代

原 180 CPU / 240 工作 wall / 189 发布 CPU / 250 发布 wall / RLIMIT 189–190 / service 255，CPU0、100% quota、nice15、1GiB、swap0、每件8MiB、总256MiB、source131072 全部保持。观察 JSON 单独帽1MiB，完整正常输出仍57件。最大源77,758 B，INPUT21,421 B。

原48实际 VJP只复用身份，不重新证明其计算图；先投影四个保护块，再算精确 norm/σ，全部2,304 Gram条目重算，195行/16×16有限步骤/9,312有理乘积/原始与上取整 RHS 两旗分开。proxy旗失败不取消三个实际端点，也不替代实际科学可行性。

四保护块291,920词按原字复制，包括负零；自由535,203词仍经过原F64乘加、box4与F32 ties-even。全部λ=1、1/2、1/4，8训练context、3分配律、原每律32κ、三profile、文本、动作、域、完整root/child partition、F32编辑范数和原exact filter完整保留。额外 Q≥Q0 仍为诊断，不重新变成硬门；CELL_EXIT/partition变化仍独立记录；heldout/目标臂/新VJP/自动额外轮均为0。恢复选择仍不使用NDU，不能把通过恢复filter自动称作全局NDU最优。

未来完整接收须基于新 proposal schema、真实终态和全部payload，独立验实际F32、媒体解码、全部三律质量与有限filter，保留失败和不可用值。观察齐全、元数据pin相等和旧prefix receiver成功均不能替代这些验算。最终 PROCESS 和现场运行准入尚需独立附录；本静态结论不替 ROOT 发起任何运行。
