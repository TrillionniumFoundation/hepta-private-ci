# T4/C593 单次 phase-I 诊断：V4 完整执行合同

## 1. 当前状态和原问题

本目录只完成源码、输入、运行时元数据与一次请求的冻结。未导入数值库，未调用 LP、精确松弛、RREF、Actor、DP、训练或产生 checkpoint。此前 V2 重建与 V3 完整输入准备保留；这不是旧执行的重试。

科学身份保持 `wsp601614-gate4-c593-phase-one-separation-20261221-v1`。输入是已实际保存的 597×85 状态表示及其增广 597×86 原字。T 固定为全局行 330、333、336、339（iid00 局部 11、14、17、20）；C 为其余 593 行。旧 T9/C588、完整 12 个动作变化与所有已曝光数据身份均不改写。

这四行由“动作直接变化且最终价值下降”的交集提出，仅用来检验一个仿射表示门是否可分。它们不等于已经证明的全部负 advantage 集；其他八个动作变化不被预先判为有益。

令原增广行为 y_i，T 上 a_i=y_i，C 上 a_i=−y_i。唯一数值问题为

min r，满足 a_i·u+r≥1（597 行），u∈R^86 自由，r≥0。

矩阵传给 SciPy 时是 [-a_i,−1]，右端全 −1，不能使用 linprog 默认非负 u。问题总可行，精确最优只能是 0 或 1；该数学事实不使任何一次浮点返回自动成为证明。

## 2. 唯一提议及后验决策

只调用一次 highs-ds：presolve=true，maxiter=2000，time_limit=10 秒，primal/dual tolerance=1e−9，Dantzig 权重，disp=false。V4 新增显式 threads=1；它是资源配置修订，目标、约束与提议次数不变。

本机已安装 SciPy 1.17.0 的 _linprog_highs.py 实际将 unknown_options 加入传给 HiGHS 的 options，_highs_wrapper.py 检查并向原生选项对象传递。HiGHS 官方选项文档声明 threads 为最大线程数，0 为自动。保留 SciPy 关于转交选项的 warning，不将环境变量当线程数证明。公开来源：
- https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.linprog-highs-ds.html
- https://ergo-code.github.io/HiGHS/stable/options/definitions/

LP 返回后先保存状态、消息、完整可用 x87/slack597/marginals597 原 F64 字；再检查合作 deadline 与向量资格。异常形状记录其类型/shape/dtype，绝不将部分数组拼成合格解。保存失败留存已写前缀，不能触发第二次 LP。

对完整有限 x，直接按原 F64 字解码为有理数，检查全部 597 个 signed margin。严格全正才产生“固定数据上的实仿射分离证明”；以精确最小 margin 归一化到 ≥1 只是同一向量的解析表达，不生成网络参数。

如果该证明不成立，只用全部严格正的 −marginals、零容差、原行次序作为唯一 support。support 不在 1..87 则 UNKNOWN。否则一次 Gauss–Jordan 解 86 个 adjoint 等式和 sum=1；首个非零 pivot、自由变量固定 0，不做 support 搜索或第二个解算器。独立回到原 86 维系数核对 λ≥0、sum=1、adjoint 全零；增广常数坐标还要求 T/C 权重各 1/2。这才证明本固定单个严格仿射门不可分。负浮点状态、近零残差、RREF 失败、负 λ 或超时均不升级为不可分。

“存在某个 ≤87 支持的精确重合证明”不保证当前浮点 support 能恢复。UNKNOWN 是完整保留的结果。

## 3. V3→V4 变更范围

四原核心的 V3 原字随 provenance 保留。bind_saved_gate_inputs.py 完全不变。其余变更是：
1. 逐个已完成的原始 margin、归一化 margin、λ 坐标及 adjoint 坐标交给分页 sink；RREF 每个完成 pivot 留事件；
2. LP 原始返回保全提前到合作 deadline/后验资格之前；
3. 只新增正常 HiGHS threads=1；
4. 外部函数签名接入上述 sink，数学运算、行顺序、唯一 support、判定条件不改。

原数字解码、2,000,000 次命名精确四则上限、规范化分子/分母各 8192 位上限保持。位上限与四则计数不是机器指令或位复杂度总账；分数运算的中间 Python 整数与库提议本身另受进程资源限制。

## 4. 真正的运行时身份

选择当前执行器新独立进程，Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、threadpoolctl 3.6.0。不声称与旧 Colab Python/NumPy/SciPy profile 位同，也不触碰旧 UNKNOWN 云身份。

RUNTIME_FILES_FROZEN.json 来自唯一只读元数据检查；没有导入这些数值库。清单包含 3005 个实际文件、214,273,555 字节：三个发行包 RECORD 中现存文件、现存数值 bytecode、解释器及四个系统库。新 child 在科学前和结束时逐字再核；这不是整个 OS 或全部原生传递依赖的闭包声明。

任务六模块从已核源字直接 compile 到真实、固定、可只读 origin 的 ModuleType；不使用任务 __pycache__。数值发行包沿其正常已安装导入，现存 bytecode 也在已冻结清单内。

实际 NumPy/SciPy 版本、所有已加载数值模块源路径、普通 threadpool_info、每个已观察 BLAS 文件与线程数、FE_TONEAREST、进程及已观察线程的 CPU0 affinity 都必须通过。用已绑定且已加载的 libc 的 RTLD_NOLOAD 句柄填入 threadpoolctl 原缓存后再调用普通 inventory，不改库源码。不把 BLAS inventory 当 HiGHS 内部线程证明，不声称完整 MXCSR/subnormal 或跨平台位同。

审计边界复用已经实际采用的普通 Python audit 形式：写入限本任务输出目录，拒绝 Python socket/额外进程事件；它不是 seccomp、容器或任意原生系统调用安全声明。CPU/AS/文件大小由独立进程硬限约束。此次不增设本机数值试跑来挑选场地或参数。

## 5. 限额与生命周期

| 范围 | 固定合同 |
|---|---|
| LP | 1 次；10 秒内部时限；2000 iterations |
| 精确工作 | 命名四则 ≤2,000,000；规范化分子/分母各 ≤8192 bits |
| child | CPU 软30/硬31秒；AS 512MiB；单文件4MiB；FD64；core0；CPU0；nice15 |
| 合作门 | child 全进程 CPU 快照 <25秒；entry 墙钟 <35秒 |
| child 外部墙钟 | parent 从 Popen 开始最多45秒；entry alarm44秒为提前留存尝试 |
| parent | CPU软8/硬34仅为 fork 继承；Popen返回后收为8/10；AS768MiB；wall90秒 |
| aggregate | 没有单一合计CPU限额；Popen返回后硬限和41秒，临时保守硬限和65秒 |
| 科学页 | 总16MiB；每文件4MiB；每行12KiB且实际计入 JSON 引号/换行；32行一页 |
| 完整留存 | 所有原始前缀总32MiB/160文件；ZIP_STORED最多36MiB；parent单文件40MiB |

旧 V3 的16MiB是科学 sink 的上限；本次完整外部留存还要保存 profile、stdio、入口/父回执，因此明确另列32/36MiB封套，不能把该额外留存假称原先已冻结。入口四个文件各≤1MiB；stdout/stderr各受 child4MiB文件限额；其余科学字节受总16MiB sink。

parent 必须在 fork 前保留足够硬 CPU 上限供 child 降为30/31，不能再次发生父 hard10 导致 child setrlimit 失败。临时34不是对父允许提高自身资源的运行重试。全部实际成本分别报告独立 wait4 的 child rusage、parent自身CPU增量与 Popen→wait4 墙钟，不能把自报CPU混为 wait4。

持久 claim 和 execution root 都必须不存在，且从第一个输出字节起位于当前 workspace。只允许一个 Popen；原错误管道、preexec错误、timeout、部分原件全部保留。Popen 返回不是科学开始证明；Popen异常无法定性时保留 unknown_launch_outcome。终态必须来自原进程，不能新key补跑。

## 6. 输出、失败与保全

分页保存全部原始/归一化 margin、全部 λ 与86 adjoint；未证明的坏行同样保留。LP返回先留原字；每个已完成 pivot 和主要阶段 fsync，页在32行或终页 fsync。这里只声明完成页与事件的同步，不宣称每一行抗断电。硬 kill 可以留下未关闭或半行前缀，parent把实际文件原字全部收集。

部分 write/close/fsync 失败使 sink poisoned，不能从已写尾继续重试。失败路径最多一次终态写入尝试；已尝试完成后不再次 finish。parent保留完整stdout/stderr、入口阶段、deny事件、原父状态、独立wait4、输入/源码前后pin与实际归档逐成员读回。最终 overall_passed 要同时满足正常child终态、完整ending guards和原件收集，不能只凭“数学proved”。

UNKNOWN但完整完成可以是一次有效的诊断终态；执行不完整与“严格不可分已证明”分字段。单门分离通过也不等于 F32门、预算、网络质量、价值或OOS采用通过。

## 7. 后续边界

原同次 P 与完整 Δ 的独立因果残差工作不包含在本次LP预算中。它会另冻结 a=(I−P_e6)Δ 的同law规范化和原始来源，不能用本次 T4 标签替代因果负集。多门、方向扫描、tanh gate 候选、读出修改或再次训练均为0，必须是新的明确问题，不能在本次失败后偷偷追加。

