# Walsh 证据派生与单进程外层独立静审

被审完整包：0a4faf0cdbf68cb9c7ac071c06df427866533ebf，156679 B，SHA256 e5f5003352e61335955a8763ae47b43977aac0854d4a196cd75160e93a5a3df6。
实际范围：DIRECT.py 496行、owned_io.py、run_study_events.py全文，3个diff、OUTER_PROTOCOL、EXECUTION_PLAN及原14件身份。只读；0 Python AST、0 import、0 run、0新样本。

结论：未见需阻断唯一执行的源码/证据合同错误。该结论是静审；仍需根代理绑定具体Linux解释器/新输出路径/唯一START并读取真实退出与全部原件，不能先称科学通过。

## 1. 身份与计算不变性

包内28件的声明bytes/SHA全部重算一致；EXECUTION_PLAN的18个固定文件pin全部匹配。source/的14件与本人原7af297候选的完整字符串逐字相同，原错误reference001及其修正历史均保留。

DRIVER_EVIDENCE_ONLY.patch的8处增量增加同步sink、记录事件及相关计时。原phi、数据生成seed/抽样次序、出生/激活、累计统计、24归并、系数、独立参考、12次评估、8负控、每seed失败后继续下一预声明seed的数值路径未改。

原RAM-only原件确实不能保证行先落盘再学习；新派生先同步记录SEED_ROWS，sink完成后才构造shards/ingest。该修正应保留为源级缺口修复，不把原001记作曾通过。

## 2. 前置原件与返回值连接

每checkpoint的固定系数、4分片、合并摘要、packet身份及累计更新先形成CHECKPOINT_PRIMARY并完成写入/回读，然后才调用该checkpoint独立参考。参考返回后先保存CHECKPOINT_REFERENCE，再进行assessment；完成项再存CHECKPOINT_COMPLETE。

参考仍按checkpoint交错，并未变成“全部主程序先于全部参考”。后续权重更新不取参考值，但原数值失败可以按原规则终止该seed；文案正确保留这种顺序。

require_result将最终rows/namespace/bytes/hash连接到学习前SEED_ROWS，并连接完整SEED_TERMINAL；最终coefficients/分片/packet身份/更新计数连接到参考前原件，参考/完成项/控制结果/整体返回值连接到对应完整保存事件。

STUDY_RESULT在原4MiB输出门与真正return之前写入，并明确entry_returned=false。外层只有调用实际返回、完整成功roster、全部连接检查通过后才可能accepted；仅存在这个文件不会误当成功。

## 3. 拒绝与硬失败

EvidenceFailure继承BaseException，使证据I/O失败不会被原per-seed except Exception误当可恢复数值失败再继续学习。Python finally仍可能尝试保存SEED_TERMINAL，这只属于已开始seed的原件收尾；没有再次运行学习或重试seed。

普通数值失败仍按冻结原规则留下SEED_FAILURE/错误/当前checkpoint，再继续其余固定seed。PhaseGate一旦看见失败只放宽失败原件的顺序保存，最终gate.failed会禁止接受；不放宽成功roster。

CPU软信号/TERM/INT使用BaseException，硬CPU和默认SIGALRM可以直接终止进程。源文案没有承诺这种终止一定有最终回执或当前未返回局部变量；已有durable文件保留，未知执行不得重放。finalization或最终receipt写入再失败将导致外部非零/不完整结果，不会凭内存accepted标志授予通过。

## 4. 资源和输出

数值定义加载前设置CORE0、PR_SET/GET_DUMPABLE0、CPU60/65s、AS512MiB、FSIZE8MiB；90s默认SIGALRM保持到os._exit，未在收尾取消。单线程只作开始/结束实际观察，结合固定已读源码无线程创建；不把Python API guard称OS隔离。

外层不fork/exec/Popen，audit禁止相应Python API与socket事件。标准库有限启动在保护前，文案明确；这不是对任意恶意本地扩展的安全沙箱。

DurableStore按尝试字节先预留，写入O_EXCL/O_NOFOLLOW、文件和父目录fsync，并完整回读；失败不释放预算。29MiB事件+1MiB研究控制与独立1MiB外层receipt不超32MiB总上限。partial文件留存，不修复覆盖。

完整成功静态事件数为2初始+4×(1数据+9checkpoint+1终态)+2负控事件+1整体结果=49。加2研究控制为51；START/SCIENCE_INTENT/最终DIRECT_RECEIPT使全部成功文件54。最终receipt前要求53文件，与代码一致。这些是预声明数，不是实际执行计数。

## 5. 计时和结论范围

内部phase计时纳入新增证据I/O，但whole-result事件、最后编码和真正退出仍位于相应内部采样边界之后。外层RUSAGE_SELF到receipt准备阶段另列，最终写出/stdio/提供者退出必须由外部owner记录，不能叫完整进程CPU已覆盖。

固定数值计数691072训练更新、84288归并加法、312系数、696184参考包含项、422检查、8拒绝均未由外层增加或冒充实测。外层额外身份/文件检查不计作新的数值控制。

实际全256点风险不要求单seed单调或低于期望上界；所有固定seed/负面结果保留。Four-seed可重复模拟仍不证明真实用户数据iid，packet是完整合成JSON消息，未测实际网络。

协议的model_runs/models=0应在对用户文字中解释为“没有调用现有神经/外部基础模型”，不能掩盖本研究确实拟合了渐增线性系数。该措辞不改变代码或验收数值；未发现因此需要扩展试验的缺口。

根代理可在原冻结方案内继续单次执行；本回执本身没有执行资格结果。
