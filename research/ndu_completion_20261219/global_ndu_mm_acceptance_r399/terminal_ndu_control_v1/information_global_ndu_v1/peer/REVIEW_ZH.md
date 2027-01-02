# 信息集完整策略集合 NDU 后继：独立静态审阅

## 结论与被审身份

本次覆盖内未发现新的确定数学或源码阻断。结论为 SOURCE_ONLY_NO_DETERMINISTIC_BLOCKER；没有执行候选、参考数值函数、原七例、AST、模型、H、Rust 或 CI，也没有修改普通 Git refs。

被审完整包：6e28f4cb3a83de6da470703dedc1a21891ed1534，158545 B，SHA-256 243b7089b20fa05a5d64b45ca6036cd368815cd9589f2abe5a97ed66d77297e9，16 成员全部核针。
父包 a11a8f10d8f2fbaa0b691ad21979cfcedb6913a8 已整件读取。原 oracle before 与父包相同；finite_terminal_control、finite_terminal_reference、information_partition、qualify_information_partition 四件全字不变。
新 oracle 14273 B / e75b7898901b5b1c5f6cbc22cf50932575ede147804b88eeea141520eac467d0；新 qualifier 14399 B / d13759ca168e4f463abb9805a5d4dc2eefde67b93501ca5f0aaeda6f593a4e83。

阅读覆盖：新 oracle 全文、before 全文及完整 81 changed-line 差分、新 qualifier 全文、四例完整输入、证明/合同/资源/冻结表；原 partition、reference、qualifier 全文与原 core 全文，特别是 induced_law、square_root_band、objective_band。没有将“读取原 qualify 的代码”记为执行其七例。
附 STATIC_JOIN.json 的 39 项是保存源码/JSON/针脚/差分接合，不是算法运行或资格结果。

## 1. 同一有限策略集

information_partition.py 按信息类身份归组，检查每类的动作 label 集、此前信息/自身动作历史和无同一路径重复访问。节点本地动作索引由 label 映射，因此固定输入中 node 2 的 b/a 排列不会被误解为 node 1 的 a/b 排列。
完整 Π 是每类动作 label 的笛卡尔积；新 global_ndu 与原 moment/center 都在同一个 self.partition 上使用这一积。未到达的类仍保留在完整计划中；产生相同 law 的不同计划可以重复出现，不会漏掉任何声明计划。
这里“完整”只针对声明的信息分区和动作集合。它不认证真实传感器权限、真实 action mask 完备性、费用来源或总体分布。沿用原树准入和 declared_net_terminal 字符串，不等于取得了实际净终值证据。

## 2. 原目标核、上下界和选择

每个策略都复用原 induced_law 与原 objective_band；未调用 solve、Bellman 或 contact，也没有另写一个目标函数。原核计算
Jπ = μπ − βδ(√(1+vπ/δ) − 1)。
β≥0、δ>0 已由原准入检查，因此根上端给 J 下界、根下端给 J 上界的方向正确。原 64 位二进制根带的单个 J 带宽至多 βδ·2^-64。

令每个完整返回为 [lπ,uπ]。实现只在全部 P 个策略完成后形成
L=maxπ lπ，U=maxπ uπ，
并返回首个达到 L 的完整策略 πhat。于是
L≤Jπhat≤maxπ Jπ≤U，
maxπ Jπ−Jπhat≤U−L≤βδ·2^-64。
最后一式取取得 U 的策略 k：U=u_k≤l_k+βδ·2^-64≤L+βδ·2^-64。
这是数值包络选择，不是对重叠区间作精确代数排序；首项 tie 规则不证明真最优唯一。证明不需要 βD≤1，因为此入口直接枚举完整有限集合，不用风险单调性传播。

global_upper 只在完整枚举后发布；enumerated_prefix_max_upper 明确只是已完成前缀。若最后计算 gap 触发位宽/操作门，全部逐策略对象及 complete_global_bounds 仍在 journal，但没有 COMPLETE returned_result。不得将失败调用当完整成功。
旧 core 的辅助域准入仍完整保留，虽然此方法不在辅助域上做网格优化；本后继未放宽其 λ/support 前件。

## 3. 共用资源账与失败前缀

每个 InformationOracle 仅在构造时创建一次 Arithmetic。_scope 只切换 journal 挂载位置；operations/maximum_bits 不重置。moment、center、global_ndu 共用 calls_started 和 policy_evaluations_started。

global_ndu 在新 law 计算前检查完整 P 个策略的工作需求与完整 P 个 root slot 需求。root slot 在 objective_band 前计入，失败不退回；新 root cap 默认 0，旧 moment/center 不需要它。新旧入口之间不能各自得到一个重置的策略工作预算。
原 objective_band 最多调用一次 square_root_band，因此受控入口的实际根次数受 root_slots_started 上界限制。original_root_calls_entered 的精确定义是已创建的原 root journal 记录数；original_isqrt_returns 按 returned_isqrt 字段计，整个 objective 返回单独计。若在根记录生成前拒绝，slot 已收费而原记录计数可以较少，不能混作已成功目标返回。

每次请求先挂 ATTEMPTED row。预检失败不开始新策略、不消耗新根，保留前一调用的原返回对象。算术中途错误保留 active policy、原 law/partial moments、原 arithmetic 操作数/返回前缀以及已生成的根见证；进入 FAILED 后不能继续把同一对象当 READY 使用。协议仅承诺串行、不可重入、调用者不修改 journal/计数；它不是反射沙箱或并发锁实现。

受检算术计数沿用原 256-bit / 250000 checked-call 门，根整数门沿用原核。该计数不等于全部 Python CPU 指令或全部临时分配。原检查是算后拒绝，不能称零临时分配。

## 4. 四个固定例的纸面预期

共同树：root 的 continue 以各 1/2 进入 node 1/2；node 1 的 a/b 分别到收益 1/0；node 2 的 b/a 分别到收益 1/0。β=1/4、δ=1，支持 [0,1]，原 λ_upper=3/2 的覆盖门成立。

1. HIDDEN_COMPLETE_GLOBAL_NDU：
   两个隐藏状态同类，只能共同选 a 或共同选 b。两者均有 μ=q=1/2、v=1/4，J=3/4−√5/8。两带完全相同，按首项规则选 index 0；根非 dyadic，包络 gap 恰为 2^-66。
2. VISIBLE_COMPLETE_GLOBAL_NDU：
   两个状态可分别选，积序为 aa、ab、ba、bb。其 law 分别为公平 Bernoulli、恒 1、恒 0、公平 Bernoulli。index 1 的 state0:a/state1:b 给 J=[1,1]，全局 gap=0。
3. SHARED_PREFIX_ROOT_BUDGET_REFUSAL：
   mean_max 完成 2 law，global_ndu 再完成 2 law/2 root。第三请求所需策略工作总量 6 不超上限 6，但 root 总需求 4 超上限 2；故精确 InformationWorkLimit 根配额拒绝。保前两个返回，最后政策列表为空，checked operations 不增加。
4. SHARED_PREFIX_POLICY_WORK_REFUSAL：
   global_ndu 完成 2 law/2 root 后，mean_max 要求工作总量 4，超上限 2；根配额仍有空间。故精确共享策略工作拒绝，保原 NDU 返回，最后政策列表为空。

对应静态预定数为 4 构造、7 请求、5 返回、2 拒绝；law=2+4+4+2=12，候选目标/根=2+4+2+2=10。参考矩为 12 次，参考根和目标各另 10 次。它们是未来实际的预期值，不是本次测量结果。
新 qualifier 在检查前保存原返回及 reference 行，校验完整 assignment/choices/atoms/moments/区间、原见证、全部 policy_objectives、选择规则、同一 Arithmetic 身份，以及两类拒绝前后的资源计数和既有对象身份。仅复用原 qualify_information_partition.build 作为静态输入构造器，不调用其 qualify。

## 5. 资格与物理范围

独立 reference 不导入候选核；矩同时用二阶矩与中心平方复核，根有独立调用和整数平方见证。它仍共享受信 Python Fraction/isqrt 基础，不应写成另一种底层根算法证明。
固定四例没有覆盖每一种未来浮点输入、late-bit 或信号故障路径；这些一般路径的本次结论来自代码阅读，不应扩写成实际故障注入成绩。没有要求新增菜单。

本包明确未准备物理 owner/request，尚无完整序列化上界或实际日志。下一 owner 仍须固定输入/源码、保留完整 journals/返回/双流、以不触发候选位宽门的 serializer 保存失败对象，并另定真实资源及输出帽。这是其已声明的后续工作，不是新算法的数值阻断。
没有新增实际信息权限、paid-cost、统计泛化、生产策略启用或大规模 POMDP 效率信用。随机策略纯化只能在文稿所述独立随机种子、合法纯计划条件化和逐路径可行性等前件下引用；期望预算不能自动套用。
