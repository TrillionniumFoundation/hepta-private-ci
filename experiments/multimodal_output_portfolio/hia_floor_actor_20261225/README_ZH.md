# cap40 常量 floor actor 的 HIA 整数执行资格

当前可用版本是 `v2/`：一个独立的 HIA 标量内核，精确实现非终端动作概率 `Emit/A/B=(14,1,1)/16`，同时返回下一预算、下一 horizon 和终止标志。它已经完成实际 ELF 与 Core VM 的全部256个u8输入对照，并完成独立 Core/x86/ELF 模型中的全输入 lowering refinement。既有 cap39 route quote 与 finite binary64 比较核没有修改。

本包固定一条预指定常量策略。其算术、预算与机器执行资格不要求、也不证明这条策略对任意模型最优；某个有限400状态模型上的最优性必须由对应研究的原始结果单独支持。本包没有调用 encoder、QVI、critic、decoder 或媒体模型，没有新增训练或采样音乐。

## 1. 冻结的整数合同

原 cap40 profile 的抽象收费保持为：初态1、每次 refinement18、Emit3。初始预算40先由主机扣一次初态费，内核首次接收剩余预算39、horizon2。收费没有被替换为测量时延，也没有额外免除在线模型计算。

输入只有一个u8：

`code = bucket + 16*horizon + 64*reserve_class`。

| 字段 | 定义 |
| --- | --- |
| bucket | 0至15，低四位 |
| horizon | 0、1或2；码3无效 |
| reserve_class | 0无效；1、2、3分别表示剩余预算3、21、39 |
| admission | `reserve_class > horizon`，即 `budget >= 3 + 18*horizon` |
| 非终端动作 | bucket0至13为Emit，14为A，15为B |
| 终端动作 | horizon0总是Emit，不对不存在的refinement强加floor |

调用方必须提供在实际可见历史条件下均匀的桶。内核不产生随机数，有限输入枚举不证明实际随机源无偏。同一完整状态的16个桶精确给出14、1、1的计数；三个合法非终端状态总计42、3、3。

输出为u32：

`word = action + 4*next_horizon + 16*next_budget + 1024*done`，其中action为0/1/2，分别表示Emit/A/B。

Emit返回done1、下一horizon0、下一预算`budget-3`；refinement返回done0、下一horizon`horizon-1`、下一预算`budget-18`。v2的160个非法u8码统一返回`UINT32_MAX=4294967295`。消费端必须在解释位域或收费前拒绝该值；`floor_actor_contract.py`已经实现这个检查，并拒绝bool、非整数、越界数、错误profile和错误初始预算。

主机`BudgetSession`只演示本合同的一次性收费和单个待消费quote。它不是可信执行器，也不是实际模型调用的证明。一次quote不能重复消费；完成Emit后不再接受调用；错误返回不修改账本。物理模型失败时的实际费用仍须由真实模型执行器记录。

## 2. 预算与终止性质

若当前 `B >= 3+18h`，选择refinement后有 `B-18 >= 3+18(h-1)`，所以仍保留完整未来refinement路径和Emit。每次refinement严格减少h；h0强制Emit。因此从h2开始至多三个有效决策，账本始终满足累计收费加剩余预算等于40。

从初始状态出发，均匀枚举两层桶的256个序列，路径收费为4、22或40，对应224、28、4个序列。精确期望抽象收费为`209/32=6.53125`。这是一条冻结策略的整数组合结果，不是实际模型的平均时延。对实测的一步native返回表再做同样组合也得到这些数字；后者没有新增native调用或模型执行。

## 3. 实际资格结果

| 项目 | v2结果 |
| --- | --- |
| 不同u8输入 | 256，全域 |
| 合法输入 | 96，其中48终端、48非终端 |
| 非法输入 | 160，实际返回拒绝码，消费端全部拒绝 |
| native调用 | baseline256 + candidate256 = 512 |
| Core VM调用 | baseline256 + candidate256 = 512 |
| baseline/candidate关系 | 同一个已冻结artifact，未优化或采用 |
| 原生/VM观测 | 全部与冻结workload逐项一致 |
| HIA结构 | Core v6，一函数、一block、47个操作、一个u8参数、一个u32返回 |
| 实际产物 | 13,720-byte shared ELF；2,288-byte原始object |
| 执行终止 | report完整、workload完整、termination_confirmed=true |

ELF SHA256为`d9b37062138dd78386e7f3983b18e1a0b6f4a8992ceea401a18d38dc6512ea68`；Core SHA256为`0e91cc915a68fcc5a27675658d8af84ad2e7c5a13c9cba9cf01438072deb2839`。

独立lowering检查使用已保留的Core、原object和最终ELF，不重新生成证明输入。五个有序义务的实际结果为：调用者合同非空SAT；内存越界、SysV破坏、缺失终止结果、Core与最终返回/abort不一致四项均UNSAT。证据保留具体checker、Z3库/绑定、全部SMT查询及明确假设。该结果依赖独立Python模型、求解器和实际caller/loader合同；不是整个HIA语言或完整硬件ISA的核验定理。

四个native/VM子进程均exit0。保留报告经原序列化方式恢复stdout，再与实际捕获stdout的SHA256逐字节身份核对；四个stderr均为空且哈希匹配。这里只恢复既有结果，没有重跑科学任务。

`verify_retained_results.py`验证source manifest、原件字节哈希、256项全部观测、消费端拒绝、纯表合成的预算路径以及五项lowering结果。完整原档含23个本版artifact；公开包只省去包含历史未归属记录的原始全局费用账本，保留其完整引用与精确本请求费用摘要，其余22个artifact均原样保留。

## 4. v1失败如何保留

`v1/`或工作目录根中的前一合同对非法码使用`trap bounds`。它完成了Core、实际ELF、encoding与独立lowering证明，但原evaluate任务`1a2ade05f9d-d253-279d2`权威状态为timed_out、exit124，完整stdout/stderr都为空。服务没有成功的绑定domain report，返回`HIA_WORKER_TERMINATED`与unknown。没有换key重发它，也不把它计成实际全域执行通过。

实际安装源码确认，评测器把每个trap case放在单独native子进程中，且baseline/candidate分别运行；这个v1 workload会计划320个trap子进程。runner正确把SIGABRT识别为trapped，并设置RLIMIT_CORE=0。空日志不足以确定超时发生在哪个子阶段，也没有证据将其归因于SIGILL或core dump。

v2是明确的新错误返回接口：合法动作和预算完全相同，非法状态变为标量拒绝码，由主机拒绝。它先冻结新源码、ABI与全部256向量，然后以新context/candidate执行首次资格；静态Core只有返回路径，实际native批次没有trap子进程。v1的源码、证明、超时、原请求身份与诊断全部留下。

## 5. 费用、用途与剩余接线

v2原生子进程合计wall time为0.226828190秒，整个evaluation到报告为4.756332729秒，evaluation前归属该context的工具wall time为1.837983729秒。单次FFI总计时baseline399,011ns、candidate374,172ns，仅是无预热的一次顺序观测，不是加速证据。原始账本包含历史记录，公开摘要只取本context的四条所属记录；外部模型/发现费用仍为null且不完整，v1失败成本也没有被推定为零。

512次native与512次VM均是v2的已核统计。v1在超时前实际完成了多少子调用无法从空日志确定，因此512不能被当作本任务两个版本合计的完整调用数。

当前闭合的是预指定整数floor actor的编译、机器执行、VM对照、拒绝与预算转移接口。接入实际模型时，调用方还须提供冻结随机桶、原模型状态和真实action执行，并把其成功、失败和成本接回账本。这一步没有在本资格中冒充完成。不能据此宣称浮点400状态HIA原生运行、已部署产品、媒体质量改善或硬件加速。

全部执行发生在现有已授权HIA provider；未创建Colab/Kaggle资源，未修改自然memory任务、其认证或其目录。
