# Circuit 放置、吞吐与信息量：独立静态审查

## 结论与精确对象

接受修订后的 `CIRCUIT_PLACEMENT.zh-CN.md`：22,037 B，SHA-256 `e7cef4ed71fc26fa35616eabf435296f51596b7632bc935dcb9aebd28273cae8`。在明确的加性链、固定任务和资源定义下，DP 递推、必要容量条件、用户数消去、相关均值方差公式和 Q24 融合反例成立。未发现需要改变数学结果的剩余问题。

原稿 21,687 B / `09b49eef50dc98ddcd12d39ee7ba541c2ea3e6061dc0cce30d8c77cdba0636c4` 中一项源码表述过强：Join 的不同引用不等于已检查引用对象存在。作者已保留原稿，修改表中这一行及 child/effect 说明；本审完整读了实际 validator、complete 和精确修订。没有据此推断真实权限漏洞。

本审读完整正文、PLAN、8,930 B 脚本、7,550 B RESULT、PREEXECUTION、ATTEMPT 与原执行回执；**没有执行脚本、枚举放置、重算 Fraction、运行项目、Cargo、HIA 或模型**。以下算术是对已保存结果的手推复核。身份核验只做字节 SHA/Git blob 和文本差异检查。

## 1. 真实控制语义

本次重新读取 `circuit_v2.rs` 的类型与上限、shape/同轮无环检查、Decision/Join/completion validator、完整 start/claim/complete 三函数及关联 store/fence 范围；另读 V1 compile/successor/role 映射和完整 SQL。三原件共 96,555 B 的 SHA/Git blob 均与冻结 source scope 一致。没有把局部语义读取写成全部 1,878 行 V2 或整个 Automation 工作区语义审查。

对于仅由这些入口构造、未被外部改写的同一 run，令 U 为 ready 或 claimed activation 数。start 插入一个 ready；claim 将 ready 改为 claimed，不增加 U；一次新 completion 在同一事务内把一个 claimed 终结，且只可能创建一个后继；exit 不创建后继，精确 completed replay 不创建后继。于是 U≤1 是归纳不变量。不同 run 的并发、OrganCall 内部另一个实际执行器的并行和多分支 DAG 的数据面均不由这个不变量否定，但也不由当前 API 自动实现。

需要保留的恢复边界是：claimed 并不会仅因 lease 失效自动重新变 ready；complete 的 round/activation 预算失败在 commit 之前返回，不能称自动写成 terminal failure。精确 completed replay 仍先核 matching run fence，之后才走只读完成记录分支。报告没有用放置优化抹去这些控制条件。

Join 实际只检查 2..256 个引用、不同 source_id、文本格式和非零 digest；不读取引用的执行记录。OrganCall 的 child_run_id、Effect 的 effect_step_id 同样只在该 validator 中检查角色和文本。本次措辞修正因此是必要的；当前稿已准确表达。Decision 的 optional propensity 允许 0，不能证明已发生的随机行为概率或正支持集。V1 compile 的 `authority_granted=false` 与 successor capability 子集检查也与原文吻合。

## 2. 成本域与 DP

式 (1) 是固定路径、无阶段重叠的加法账。入口、出口和中间所有主机边界都必须计入；同机 e=0 是四例的模型设定，不是对内存搬运的物理断言。式 (2) 使用的 crossing 与 encode/verify 项应作为互不重复的账目读取：若 crossing 已使用含 z 的完整 e，就不能再重复加同一个 z。该要求与报告已声明的完整分账一致。

DP 的状态保留最后主机，后缀可行性和成本只依赖该主机及冻结的阶段位置，因此可把任何非最优前缀替换为同终点的较优前缀。允许集不变时，归纳确实得到全局最小值。保留同成本的字典序最小前缀也安全，因为后缀相同不会逆转前缀字典序。

这个证明不适用于依赖已用显存、迁移历史、共享带宽、动态 queue、可变路由或前缀缓存占用的成本；那些信息必须进入状态或使用别的求解问题。最长依赖路径的加性下界同样按报告上下文理解为完整阶段/边传输的 finish-to-start 依赖；若使用流式早交付，必须把阶段拆成对应事件图，不能继续沿用原整块时延下界。

脚本把路径评价和 prefix 递推分别实现，枚举所有 3^8 个 tuple，再筛 allowed。一般证明来自上面的最优子结构；四个有限检查只覆盖其被冻结的具体数据。保存完整 tuple 的复制和比较增加 O(L)，Fraction 的整数位复杂度也不等于常数时间；报告已经披露这些区别。

## 3. 四个原结果的手推核对

每次跨主机费用为 e=20+704000/12500000=62676/3125 ms。按声明的成本表：

- 小算子全本机为 8；全同一远端为 4/5+2e=40.91264。任何采用远端的路径至少要进入并离开，已经不足以超过全本机方案。
- 大算子每阶段下界为 2，全同一远端达到总计算 16 加 2e，即 56.11264；全本机 160。
- 两远端交替快：固定同一远端的计算为 4×1+4×12=52，加 2e 为 92.11264；逐阶段最快的计算为 8，却有入口、7 次内部切换、出口共 9 次边界，得 188.50688。保留结果记录中的两同成本最优与字典序选择。
- 两个强制远端阶段要求至少经过 0→2→1→0，故至少三次边界；每阶段下界 1/10，路径 2,2,2,2,1,1,1,1 达到 4/5+3e=60.96896。第 4/7 阶段固定后，其余 6 阶段各 3 种，729 个可行 tuple；脚本仍按预先声明枚举 6,561 个，再筛选。

四例共 26,244 个枚举 tuple，与原 RESULT、PLAN 和脚本相符。没有把 0.195763 秒脚本主体耗时解释为实际放置服务、训练或网络性能。

## 4. 吞吐、数据与迁移条件

式 (4)/(5) 是工作守恒所需的平均负载不超过相应服务/cut 容量。它们不是充分的队列稳定、有限尾延迟或可行多资源调度定理；未知突发、故障、priority、资源耦合均不能由利用率数字消除。报告已保留这个方向。

在每用户 r、每请求 k、每 Cell 成本 c、每用户贡献 s 均不随 N 改变的声明模型中，Nrkc≤Ns 对 N>0 等价 rkc≤s。缓存/批处理可能使 c 随规模变化，固定共享瓶颈也可能破坏线性供给；这时须另建模型，不能从本等式得到对所有分布式系统的不可能结论。

相同方差 σ²、相同 pairwise correlation ρ 的模型给出 Var(mean)=σ²[N+N(N−1)ρ]/N²，故正方差下方差等价的 N_eff=N/[1+(N−1)ρ]。它不证明一般相关样本的置信区间、泛化误差或训练收益，也不能为每个用户事后估一个 ρ 后自动发奖励。ρ=1 的语义限于同分布同均值的完全相关情形。报告将其写为指定模型，范围恰当。

qg>M 是固定已实现节省 g 和未来 q 次完成请求下的单维摊销条件；未知请求量与失败概率时仅是决策条件。相同纯函数副本能增加服务容量，不增加该输出集合的线性张成方向。可变状态、权限、Unknown 和重复计费仍需要实际 owner；报告没有给出已经接通的新迁移器。

## 5. Q24 融合反例与原算子

另精读 exact113391 `cell_head.rs::evaluate` 的 137–198 行：按 row 在 i128 中累加 bias×Q 和 feature×weight，整体 checked_div(Q)，随后检查输出范围。整数除法对负数向零截断，不能用逐项 RNE 或 Q12 HardTanh 替代。

Q=2^24、x_q=1、w1=Q/2、w2=2Q 时，独立两次行求值先丢掉半 tick，再乘二，结果为 0；合并实数权重并只在最后量化为 Q×1/Q=1。各数值在原范围内；如接口要求固定 64 维，可把其余坐标/权重设为零而保留同一算术反例。此观察不声称已存在自动跨 head/Cell 串联 caller，也不声称任意 C1 文本能够产生这一 feature 点。

因此它确实否定无条件消除中间量化。中间范围拒绝、第一错误、状态与 effect 顺序的保留是另外的等价义务；精确实数矩阵乘积不能替代这些义务。原 HIA UNKNOWN 没有被本审解决。

## 6. 一手系统资料的有限复核

本审直接打开两篇官方 PDF：Petals 方法中服务器持有连续 Transformer blocks、client/server 双缓存、故障恢复、直接阶段通信/checksum 和 shortest-path 选择段；SWARM §3 的计算/通信尺度、固定阶段副本、backward/gradient accumulation/All-Reduce、随机配线与重新分配段。没有跑代码、读全论文所有页或移植论文性能数据。

- [Petals，NeurIPS 2023 官方论文](https://proceedings.neurips.cc/paper_files/paper/2023/file/28bf1419b9a1f908c15f6195f58cb865-Paper-Conference.pdf)：固定 blocks 的放置/恢复是系统参照；相同 checksum 只证明所比较字节一致。
- [SWARM，ICML 2023 官方论文](https://proceedings.mlr.press/v202/ryabinin23a/ryabinin23a.pdf)：保留 backward 和同 stage All-Reduce，其宽度增长下计算/通信比例的条件不能转写为小 Cell 数量增长的无 BP 性能保证。

报告正文对两者的用途和年代均恰当。本审没有新增“组织已实现”“生产并行已证明”或“用户更多必然有效”的结论。
