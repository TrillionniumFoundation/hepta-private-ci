# 连续时间尺度的一次固定确定性验算合同

## 身份和范围

本包身份为 hepta.continuous-time-ndu-scaling.v2。准备者只阅读、写入静态源码与文档、核文件字节并创建不可变 Git blob；未执行、import、compile 或 AST 解析 verify_scaling.py。ROOT 是本包唯一科学执行者。这里冻结的是一次完整菜单的请求，不是周期任务、搜索调参、重启策略或可自动扩展的实验。

它只检验一个标量、确定性、零阶段收益的 NDU 时间尺度实例及其严格有理包围。它不调用模型、encoder、LP、研究 R 模块、随机源、训练器或项目科学模块，也不评价多模态质量。HJB 与共享头相关结论仍只具有 THEORY_ZH.md 写明的条件范围；本次运行不能验证 encoder 的 Markov 充分性、项目 PDE 比较原理或共享网络全局最优。原有 Δ=1 实验、失败记录、输入与预算不变。

## 与原 v1 的关系

原 v1 已由 ROOT 唯一执行并完整封装八件，科学状态为 UNKNOWN_RESOURCE_PREFIX、exit 1；完成 3667/4092 步、469376 个中点比较，RECEIPT CPU=3.425389093 秒、wall=23.504632571000002 秒，all_input_postimages_verified=false。本包保留原目录和原失败，不把八件完整封装解释成菜单成功。PREDECESSOR_V1.json 固定原件针及 ROOT 报告的启动/终态标识。该观察支持工作墙钟守卫触发，不支持更细的根因推断。

v2 是独立源码身份与新目录的一次拟议执行。只在 inverse_interval 中提取常量 K 与两个 rhs、作完全相同的整数多项式因式分解、展开两端点小循环，并把两项固定轮数容量检查前置到单次 inverse 入口。每轮仍执行两个比较、精确增加 1/2；未把计数批量预填为完成。SOURCE_EXACT_DELTA.patch 给出全部源码差异，HOT_LOOP_EQUIVALENCE_ZH.md 给出逐句映射。SCHEMA 的 v2 后缀只区分独立身份；其他科学菜单、数值算法、最终括号、输出字段、完整 N 步、参考路径、资源代码与限制不变。checks 是守卫调用次数，因已声明的前置检查而减少；数值工作计数不变。

## 一次性固定数学菜单

参数仅为 T=2、c=3/4、δ=1/8、κ=1/64、r=0。N 仅取 2、4、8、16、32、64、128、256、512、1024，Δ=T/N。对每个 N，各作完整 N 步 fixed_h 与 scaled_h：

- fixed_h(y)=9y/8+y³/64。
- scaled_h(y)=(1+δΔ)y+κΔy³。
- 两者均从 c 开始，逐层施加逆函数，禁止在 Q64 下界为零时提前终止。
- 每一步将前一步的两个 dyadic 端点分别求逆。每个端点在 [0,2^64] 字格上恰用 64 次二分，并核最终相邻字的左右不等式。只能返回保守区间，不能用 binary64 近似冒充精确值。

scaled_h 的整数比较为 (32N+8)mQ²+m³ 与 32N·target·Q²；fixed_h 为 72mQ²+m³ 与 64·target·Q²。Q=2^64。每次区间逆同时包含两个端点问题；“paired rounds”与“scalar comparisons”分别计数，不混用。

所有 N 共用一次独立参考包围：
V(0)=[(c^-2+κ/δ)exp(2δT)−κ/δ]^-1/2，
此处 2δT=1/2、c^-2+κ/δ=137/72。

exp(1/2) 使用 k=0..64 共 65 个精确 Taylor 项；上尾仅用 term65/(1−1/132)。参考根在 Qref=2^96 字格上进行恰好 96 轮，每轮同时核 m²Dhi≤Qref² 和 m²Dlo≥Qref²。若两判据不能唯一决定方向，立即保留拒绝/未决前缀，不增加 Taylor 项、不提高精度、不重试。此菜单的成功与否由 ROOT 实际结果决定，准备阶段没有预填。

正常完成的显式工作量固定如下。

| 项目 | 精确数量 |
|---|---:|
| 两 law × 十个 N | 20 cases |
| 完整 backward steps | 4092 |
| 区间逆调用 | 4092 |
| 端点根 | 8184 |
| Q64 双端点二分轮数 | 261888 |
| Q64 标量中点多项式比较 | 523776 |
| Q64 最终左右端点比较 | 16368 |
| exp Taylor 项 / 上尾项 | 65 / 1 |
| Q96 二分轮数 / 双判据比较 | 96 / 192 |
| Q96 最终端点比较 | 2 |
| fixed_h 解析正上界检查 | 10 |
| scaled_h Euler 方向及误差检查 | 10 |
| N=2、Δ=1 的两 law 全路径一致性 | 1 |

这些计数是源码中显式受限的菜单操作，不包括 Python 内部任意精度整数运算、Fraction 约分、文件散列或 I/O 的所有底层指令。

## 验证的数学陈述

固定 law 的每个有限 N 精确值严格为正，且 ≤c(8/9)^N。输出同时保存 Q64 区间与正的解析上界；Q64 lower=0 只说明网格分辨率不足，绝不记为真实值等于零。fixed_h 的解析界不被声称是全部网格误差的数值观测。

scaled_h 对应反向时间的隐式 Euler。F=f(c)=411/4096、L=f′(c)=155/1024，f(y)=δy+κy³。理论给出 0≤V_N−V(0)≤TLFΔ/2=63705/(2097152N)。源码把最终 Q64 区间减去独立 Q96 参考区间，要求整个差区间落入 [0,63705/(2097152N)]。不把误差下界硬截为零，也不以理论预先替换计算区间。

该检查不是 STOP/hazard 的数值试验；不是扩散、跳跃、随机递归或共享参数控制的收敛实验。相应内容仅在理论稿中按各自假设论证。

## 输入、环境与资源

INPUT.json 绑定源码、理论、BUDGET.json、本文以及实际解释器的绝对路径、完整字节数与 SHA256。源码要求 stdin 全字等于固定 INPUT.json，且只接受固定字段与菜单；输入前后均完整回读。输入中的浮点 JSON 数、重复键和非有限常数被拒绝。Git blob 标识仅用于发布字节一致性，不是密码学安全研究。

执行器固定为本机实际 CPython 3.12.16，命令显式使用 -I -S -B。源码不导入项目模块。解释器二进制全字已绑定；本包不声称独立冻结了操作系统、全部标准库文件或底层硬件。

全部 20 cases 共用 CPU 10 秒、源入口 wall 20 秒；输入核验、参考区间、两 law 与全部 N 均不得重置计时。封装最多 CPU 12 秒、源入口 wall 24 秒。CPU 采用进程累计时钟，wall 从源码首部载入 sys/time 后建立的 START 起算，不声称覆盖宿主调度或解释器建立前的时间。封装结束也再次通过该界限。

SIGALRM 为 25 秒；RLIMIT_CPU soft/hard 为 15/16 秒；RLIMIT_AS 为 128 MiB；RLIMIT_FSIZE 为 1 MiB；RLIMIT_NOFILE 为 64；RLIMIT_CORE 为 0。所有 rlimit 使用原继承值与本合同请求的有效较小值，不放宽已有限制。实际 affinity 缩为继承集合中的最小一个 CPU，nice 至少为 15；记录实际值。该 limits 函数与原 v1 全字相同，原实际 affinity 为 [0]；ROOT 在新请求前须确认继承允许集合的最小 CPU 仍为 0。若不满足则保持未执行，不能另选 CPU 规避原墙钟限制。无需修改 HOME、home 或 CODEX_HOME。此本地包没有 cgroup 或外部 watchdog 已生效的宣称；它依赖上述实装进程限制和被记录的合作式界限。

进程收到默认 SIGALRM、硬资源终止或外部中断时可能没有完整终态；这只能记为 UNKNOWN/未收齐，不能推断成功。唯一命令在 PROCESS.json，ROOT 审阅后决定实际执行。既有 actual_one 会拒绝，不覆盖、删除或复用。

## 八件固定输出和验收

正常命名空间为同目录新建 actual_one，必须恰有以下八件。单文件 ≤1 MiB、总字节 ≤2 MiB；每件 exclusive-create、fsync 并完整本地字节回读，不写运行占位。

| 文件 | 内容 |
|---|---|
| ADMISSION.json | 全输入针、解释器、实际限制、固定菜单 |
| REFERENCE.json | 65 项、精确尾界、96 轮双判据和最终参考区间 |
| FIXED_TRAJECTORIES.json | 十个 fixed_h 完整 backward 路径 |
| SCALED_TRAJECTORIES.json | 十个 scaled_h 完整 backward 路径 |
| COMPARISONS.json | 解析界、误差包围、N=2 全路径一致性 |
| RESULT.json | 科学阶段状态、受限计数与明确范围 |
| RECEIPT.json | 资源观测、后像检查和状态；计时值不用于数学证明 |
| MANIFEST.json | 前七件 size/SHA256/Git blob，明确排除自身 |

只有实际 exit 0、主状态 COMPLETE_DETERMINISTIC_TIME_SCALING_ENCLOSURES、publication_complete=true、全部显式计数完全相等、输入后像一致、八件全字回收并匹配 manifest，才能称本次固定菜单正常完成。RECEIPT 的 checks 快照是进入封装前的守卫次数；输出封装自身还含额外守卫，不声称快照涵盖它们。

任何输入/证明前提失败、资源限制、I/O 或实现异常均保留已观测前缀并退出非零。封装失败时终端 UNKNOWN_PUBLICATION_PREFIX 优先，primary 保留先前阶段；已写 RESULT 中的阶段 complete 不可越过终端失败。原 SIGALRM/硬终止没有自动补跑或“缺件即成功”的规则。

ROOT 应保存真实执行请求、启动/终态、stdout/stderr、八件完整字节和独立接收记录。准备 DELIVERY 只证明静态输入与 blob 字节；不代表运行、结果、合并、部署或发布成功。
