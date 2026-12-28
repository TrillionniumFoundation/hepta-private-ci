# Old33 Q56：云分派前失败后的首次本地原生区间实验

本修订只为已经冻结的 Old33 单坐标充分安全区间问题建立一个新的隔离执行封套。原世界为 `old33_08_train_07`，完整 319 状态，坐标 56；F32 数值秩闭区间为 `[1134692051,1134696389]`，共 4,339 个数值。目标仍是实际 catalog V3 保存的 403 个 Bellman 充分安全动作的逆像。原数学方法 `METHOD_BASE_SOURCE_ONLY_ZH.md` 和查询算法逐字保留。

## 1. 原云尝试与本次执行的区别

原请求 `wsp601614-old33q56-bellman-interval-20261221-v1` 的正常 Colab 控制器已经退出；正式业务状态仍为 `RECONCILIATION_REQUIRED`，普通 release 返回 `RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB`。这些事实保留，不把本地研究写成云任务已关闭，也不释放、取消、重投或修改原云对象。

已恢复的完整 59 件失败包包含：原完整阶段日志、IOPub、正常 execute/inspect/collect/reconcile/release 结果以及四份实际已注册源码。root 已独立审查同一个 try 中的 `_stage_private` 与唯一 `science_wrapper_execute` 顺序。首 archive PUT 抛出 ConnectionError，原异常继续向外抛出，控制流未到科学 wrapper；后续 refresh 只读状态。该来源绑定证明原尝试的科学 wrapper 和科学 child 均为 0；后继 FileNotFoundError 或业务 UNKNOWN 本身不是这一结论的依据。

更晚的一次 2,284 字节 stage-inspect 原文随执行器环境替换丢失；本次只保存明确的缺失记录，不把摘要重建成原回执，不再新探测来替代过去的观察。原 59 件包不依赖这条后续观察。

新 key 为 `wsp601614-old33q56-inner-local-20261221-v1`，拥有新的本地 execution root 和 create-only claim。原 binder 仅把研究身份 KEY 字面量改成新 key，数学、数据、ABI 和所有分支保持不变；其余 10 份模块，包括完整科学 worker、两聚合二分、真实 checkpoint 探针、原生调用和运行时 guard，逐字复用。协议和入口记录场地、路径及新摘要。新旧源码和完整 diff 都保留。

这是本问题首次科学执行的候选封套，而不是未知科学执行的重试。跨场地科学累计上限仍为 28 个独特 rank 查询：旧云科学 0，加本地至多 28。若本次本地状态未知，不自动重发本请求，不新建第三场地。

## 2. 输入、语义和运行平台

49 份科学输入总计 3,542,128 字节，均从原冻结 Library 包恢复，全 SHA 和大小与原协议完全一致。保存 H48 为 e6 候选同一次完整 Actor 的输出；R3 只提供独立冻结的值 floor 和 catalog 参考。Q-only 编辑不改变隐藏层或解析通道；现成非 Q 身份门仍完整执行，不能把 e6 的保存 forward 换称 R3 新 forward。

新平台是当前本地执行器，CPython 3.12.16。解释器、libm 和 libseccomp 的真实路径、完整字节及摘要在实际只读运行库清单中冻结。它们不是旧 Colab 3.13.18 的运行库，也不据此宣称 NumPy/BLAS 历史等价。实际 child 在消费模型和世界数值之前，仍由原 guard 检查 Linux LP64 little-endian x86_64、FE_TONEAREST、MXCSR 的 RN/FTZ/DAZ、六个 SSE exception mask、单线程和实际资源限制。原生调用仍逐次保存并核对 fenv、五个固定竞争分数、完整 header 承诺、输出 canary 及真实状态 0。

所有新模块从已核 SHA 的真实源路径直接编译并加载，避免普通 import 的缓存文件探测。科学 child 的现有 seccomp 和 audit 禁止新进程、线程、网络、SDK、优化器及数值框架导入。父进程只启动这一个 child。

## 3. 计算计数完全不扩大

查询算法先观察原域两端，然后按原聚合二分执行，唯一查询总数至多 28，完整原生行至多 8,932。不能因为已知软件逆像结果而跳过原端点、改变方向、换域、挑选 rank 或预设成功。若原算法自然仅需两端，按实际两次记账，不人为凑足 28。

上限继续是：26,796 个源定义 Q 点积、1,286,208 次源定义 RN64 乘法、1,313,004 次源定义 RN64 加法；host argmax 至多 9,251 行，分数比较至多 46,255，安全集成员检查至多 6,380。实际 status0 工作量、完全合格工作量和失败前缀分别记录。

每个查询创建一个完整、真实 gzip checkpoint 探针，最多 28 件，并绑定其完整 gzip SHA；不把这些工件说成零 checkpoint。它们是固定区间求值工件，不选择优化或部署候选。0 新 Actor/body/H/tanh/sigmoid、0 Bellman backup/DP/BFS、0 梯度/优化器、0 新 RN32 投影、0 native argmax。

## 4. 与已经完成的软件逆像作有限比较

HIA 的原 `inner403` 和 `outer406` 已经各完成一次 319 状态的精确整数逆像。这里只绑定其保存的 RESULT、独立 PROCESS_RECEIPT、COMPLETION、两个 arm 结果、INPUT_BINDING、manifest、原 protocol/producer/launcher 及完整输出 ZIP。原 49 角色的大小/SHA 与本次逐项相同；原结果中的 H、Q、fixed-forward 身份也明确一致。

这组引用只交给独立父层；不进入原科学 worker，不改变原 49 输入集合，也不成为二分的 oracle。只有新的原生结果完成并全输出核验之后，父层执行至多四个整数关系：原生 lower 等于软件 inner lower；原生 upper 等于软件 inner upper；原生 lower 不小于软件 outer lower；原生 upper 不大于软件 outer upper。空区间时走显式空状态分支，没有原生或逆像补算。

比较成本单列为至多四个整数秩关系，以及固定有界的来源/完成状态检查；不把元数据 JSON 解析称为零 CPU。比较不同意必须保留为实际不同意；完整实验执行成功与区间一致不是同一个字段。outer406 不进入本次安全集查询，不重新做其 2,346 次 backup，也不再调用 inverse `compile_all`。软件原始成本直接引用保存字段，不与本次成本混合。

## 5. 资源、一次性执行和失败保全

child 使用原 45/46 秒 CPU、60 秒 wall、1 GiB AS、单文件 4 MiB、NOFILE 64、CORE 0、单实际 CPU、nice15。科学 worker 内部仍有 36 秒 CPU/50 秒 wall 的合作阈值。源码不提高这些限额。父层完整读取原输入、运行库与源码，确认至少 512 MiB 可用空间，并且继承 hard limit 足以容纳 child 及自己的固定封套后，才创建 durable claim 和唯一启动意图。

父层固定用同一解释器启动一次 child，独立 wait4 保存真实 child 终态和完整 rusage。父层自身 CPU 与 child CPU 分开，保留全生命周期和 START 后增量。父层启动后的 120 秒 alarm 覆盖等待和收集，其自身 CPU 90/91 秒余量用于读取、哈希和归档，不是给科学 child 增额；没有 cgroup 或 aggregate CPU 硬配额的声明。启动前元数据阶段采用原 15 秒进程 CPU 阈值，wall 如实观察，不宣称另有未知硬限额。

成功必须同时满足原 worker 完成/关闭流无错、entry 完成/所有源输入未变、完整科学 manifest、全部真实探针和 packets、独立父层 child exit0 及完整归档。ENTRY_RESULT 不是独立 watchdog，父层 receipt 也不是云官方 attestation。失败、被拒绝的 Popen、hard kill 和未能完整关闭的前缀都如实保留，不改 budget 或重复已尝试 rank。

科学 raw 仍上限 25 MiB；原 7 个查询 packet、global packet 和 manifest 上限不变。父层另外保留实际完整 work 输出与整个归档，原 full-work 64 MiB、归档 68 MiB、raw+archive 132 MiB 上限不变。额外软件比较只是一份有界小 JSON。实际可用空间不足时在科学启动前拒绝。

## 6. 结论边界

本结果是固定 319 状态、固定 403 充分安全动作集和已资格 literal-F64 seq48 实现的参数逆像。内域空不等于全局值不可行；与必要外域相同也只关乎这个固定值轴，不能替代其他权重/几何/跨世界/实际 NumPy Actor 门。禁止宣称全 177 世界、任意全局 NDU 权重、Fresh6 或部署资格。旧 iid17 请求和其未知结果完全不复用。

本文件和全部新封套当前仅为 source-only 准备。正式原始请求由 root 审阅后唯一派发；准备脚本只做文件复制、哈希、JSON 元数据和 AST 编译，未执行任何上述科学函数或原生入口。
