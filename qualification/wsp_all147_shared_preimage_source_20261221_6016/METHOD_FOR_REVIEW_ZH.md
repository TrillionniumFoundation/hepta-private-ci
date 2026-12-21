# 真实 147 单坐标族：共享精确逆像与完整策略切换结构

状态：SOURCE_ONLY。本文、绑定器、编解码器及正常 Colab 源码未运行新的真实问题、head、逆像、原生目标、Actor、DP、训练、测试或候选选择。已有 21 组新增合成数学资格的真实成功是上游事实，不等于本次完整绑定器或 319 状态全编译已通过。

## 1. 固定问题与来源

唯一研究身份为 `wsp601614-old33-all147-shared-preimages-20261221-v1`。世界是已经曝光的 `old33_08_train_07`，原始状态轴 319、根 0。每一个族都从同一个 563ac58c…748a86 完整 checkpoint 出发，只改变它自己的 Q147 坐标，其他所有字保持不变；不同族不是同时编辑的 147 维域。

输入保持此前已核的 59 件原字，共 3,645,400 B。完整链包含实际 e6 单点 177 世界运行的独立父/entry/科学终态、全部原 manifest、同次 tanh 返回的 H48、raw50、原 R3 checkpoint、完整 563a checkpoint、147 个 F32 头字、全部 147 几何域报告、原 46,686 门结果、两 law 的已完成 319 状态安全动作资格及必要外域资格。全量文件 SHA 和原始完成身份在新 factory 中重新读取；原函数求值不重做。

`family_results` 的固定全 SHA 为 5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce。其 52 个空族完整保留为既有几何空域；95 个非空族只提供先前精确得到的完整有限 F32 秩区间。读取端点字/秩一致性是新元数据检查；不重新计算 13,165 个 slack、R4、box、sqrt 或原最优 L2 点。旧报告的 winner、目标数值及最优字不进入新编译器。

原 563a 与 e6 仅在坐标 56 的原字不同。当前保存 H 和固定 STOP/Call/Put 来自 e6，但完整 typed JSON/原始数字词素检查证明其 body、Belief 及其他非 Q 字与 563a/R3 相同。新编译器必须提升 563a 的全部 147 原 F32 字；不能用 e6 的 Q147 数组计算其他 146 个族。旧 e6 字仅参与来源核对。

## 2. 绑定器的实质边界

新 `all147_admission.py` 依次读取完整来源、已保存安全集、必要外域、原数值词素和全 147 几何域。原五个来源读取器逐字保留；其旧 Q56 key 仅存在于一个明示的只读 reference view，view 只将每件原 SHA/长度不变的路径迁到新输入位置。旧入口、claim、调用次数、未知 cloud 身份均不复用。

原 `planning_contracts.py` 的数学类型和定义保持不变。唯一函数修订是把原未实现的 admission stub 明确接到上述完整 factory。caller 不能传一个 Boolean 或声称存在某个 digest 来替代实际原件。factory 在返回 `BoundPlanningProblem` 前，必须写出并完整读回 `GEOMETRY_DOMAINS.json` 和 `ADMISSION.json`，由真实字节得到 admission SHA。

数值来源检查中，294 个原 JSON Q 词素执行一次精确 Fraction→RN64 绑定，294 次原 F32 整数提升，另 147 次取共同父 Q147 的整数提升；这些都是本次实际工作，单列计数。完整 4324 个网络数值的 shape/原始数字词素被绑定，但没有把它说成重新做了 4324 次数值投影。

已有 21 组资格的完整协议、原 RESULT、PROCESS、manifest、13 成员 ZIP、root 准入和原工具对象被绑定，不重新运行 21 或旧 18/25/6/2。数学模块的历史 docstring 保留了原冻结时的 SOURCE_ONLY/never evaluated 文字，以保存已资格源字节；当前状态以本方法及实际 21 组原回执为准。完整 all147 编译仍未运行。

## 3. 数学语义

目标语义是每个乘法和加法分别 round-to-nearest ties-to-even 的 literal binary64 顺序 Q 行：

\[
P_0=+0,\qquad p_j=\operatorname{RN}_{64}(w_jh_j),\qquad
P_{j+1}=\operatorname{RN}_{64}(P_j+p_j),\qquad
q=\operatorname{RN}_{64}(P_{48}+b).
\]

H48、原 mask 和 STOP/Call/Put 的原 F64 字固定。其余两个 Q 分数由同一 563a 顺序图计算。first-legal argmax 按原 action 索引比较，数值相等保留索引更小者；正负零数值同分，但所有原字在证据中保留。

对一行 target action，先找固定合法竞争者的 first-legal 最大分数 `c`。target 索引更早时胜出条件是 `q>=c`；更晚时变成 `q>=nextDistinct(c)`。无 target 合法、只有 target 合法、H=±0 都是明确常分支。不存在把 B49 双 terminal 或 Reset 动态扩展进本次 Q-only 界面的步骤。

对有限 F64 阈值 t，令 p 为其数值前驱，则

\[
I_a(t)=\min\{x\in\mathbb F_{64}:\operatorname{RN}_{64}(x+a)\ge t\}
=\operatorname{ceil}_{64}((p+t)/2-a,\ \text{tie-parity}(t)).
\]

共享原 forward 前缀与 backward 阈值后，每个 feature 只需逆穿自己的 prefix 加法，再将乘积条件精确除以 H。H<0 翻转半线；H=0 不做除法。bias 则直接逆最后 RN64 的 midpoint 后减完整前缀，不错误地增加一次 F64 ceil。一般 F32 投影先做全范围比较，再选择 binade 和至多 24 位商，用整数余数处理开闭端点；没有 rank 二分。

所有原 F32 是有限字，保存 H 还须逐字满足 |H|≤1，固定 terminal 分数受完整 finite bound 检查。新软件参考逐项门保证归一化 Fraction 分子/分母≤8192 bit，并拒绝超出既定内部有限数值域，不能只以最后分数 finite 代替中间有界。投影 numerator≤1617 bit，正 denominator≤2^1075（1076 bit），26×64 是 magnitude 宽度，符号独立；本次 Python 大整数代码不是已执行的 HIA limb 实现。

上述结论不自动等于 NumPy/BLAS 重关联、FMA 或其他实现对全族的实际 argmax。新结果只属于明确的顺序图和保存 H/terminal 语义；没有完整 Actor、177 世界收益或部署资格。

## 4. 必须保留全部切换

每状态在一个 Q 单坐标族内，target 分数单调，其余合法分数固定，所以最多一次 first-legal policy 切换。每个非空族最多 319 个切换状态、320 个策略 cells。同 rank 上的全部状态改变原子发生。

每个状态、每个非空族保存 target 获胜的完整秩半区间，及它相对于原几何域的补集。inner/outer 动作集合分别只用于两个独立交集，不过滤策略记录。即使 before 和 after 都属于安全集，这次切换仍保存。旧 Q56 的 plateau 不构成跳过其他坐标或安全状态的依据。

输出 `POLICY_SWITCHES.bin` 保留每族最小秩处的完整 319 字动作数组，以及所有 `(rank,state,before,after)`，按 rank/state 稳定排序。它是全族策略的无损差分表示，不是挑选的参数候选；可以还原每个 cell 的完整策略，但本次不展开所有 cell 的完整向量，也不计算任何 cell 的价值、NDU、平均收益或最优点。

## 5. 原件无损输出

每状态记录固定 28,416 B：4096 B 共享头和缓存，95×256 B 族记录。共享头包括原 H48、全部六分数、三行 products/prefixes/suffix thresholds；族记录保留每个精确 numerator、开闭/方向、阈值原字和全部 winning/inner/outer 区间。重复的 H dyadic 值、denominator 与 prefix 只能从同一已保存 H/cache/几何 SHA 还原，不用重新运行逆像。每个 encode 都执行一次独立 byte decode 并逐字段比对原 record，额外编码成本计入。

319 状态加 10 页头共 9,065,344 B。每页最多 32 状态，单件最大 909,376 B。63,162 个原始意图/完成事件用 8 B 固定记录，总 505,328 B，仍区别 STARTED、COMPLETED 和完整页。事件在完成状态边界 fsync；不声称每一个单独意图都具掉电耐久性。

策略数据最多 275,113 B，实际 cap 524,288 B。95 个族的所有切换，包括不利、空 inner/outer、相同 rank 等情况都保留。科学原件总 cap 16 MiB；数据按三个 state-page 组及一个其他原件组保存为四个 ZIP_STORED 归档，每件≤4 MiB，不依赖压缩率；正常 collect 总封套≤32 MiB。早期失败允许一个明确的空 ZIP 组，它表示该组没有原件，绝不伪造观察。

写入为 create-only；部分写入立即计实际字节，失败 poison 后不可重写/续写。完整文件、完整状态前缀、完整数学结果是不同字段。只有全部319状态/95非空族完成、所有来源及资源结束门通过，才称本次完整编译。

## 6. 操作数与独立旧解

固定 forward 是每状态 144 个乘法和 147 个加法，全 319 状态为 45,936 mul、46,893 add、957 个顺序 Q 行。这是新的软件数值工作，不以“无 native/无 Actor”改称零科学计算。

若全147 feature 都请求，三行共享算法每状态最多 288 次 F64 inverse-add，另 3 个 bias direct cuts 和至多147个 F32 投影。一个明确的独立重复尾算法对 feature j 需 `49-j` 次 inverse-add，48个 feature 每行共1224、三行3672。这个数是结构比较，不是已运行全147原解，也不是任何独立算法的复杂度下界。

真实输入只有95非空族且有 mask/常分支，实际 ledger 另算已完成 shared 次数，以及完全相同 feature 分支若重复尾段的结构计数。稀疏请求下差值甚至可能为负，因此不预设节省比例。高层 ledger 和 reference ledger 有重叠，不相加成新操作总数；不得由操作数比冒称实测 CPU 加速。

根已确认，没有已完成的全147策略逆像旧解。原 ALL147 文件只是几何域。现成独立逆像只覆盖 Q56，因此另一个 after-only 控制函数须等新编译及结束门完全成功后，再绑定原11件独立 Q56原件，做最多4条整数边界比较。该旧解不在 worker 输入或文件读取集合内。Q56 的563a与e6独立族等价依赖完整“其余所有字一致”来源；不能由此混同其他146族。

比较不同意与新算法实际完成分字段保留；不会改变新结果、另选坐标、重跑逆像或增加第2次任务。

## 7. 固定有限执行设计

优先使用已存在的正常 Colab private-input 通道。两个真实传输文件分别装59原件及完整source/reference准备；每件≤4MiB、整体≤8MiB且数量≤16。private source 仍由普通 plan/execute/inspect/collect/release 管理，没有直连 SDK、账户切换、历史 ledger 改写或对旧 UNKNOWN 重投。所有抽取成员、路径、bytes、SHA 及源接口先冻结；不会将模型数据塞进源码来规避 private-input 合同。

标准子进程仍是 CPU软45/硬46、wall60、AS1GiB、FSIZE4MiB、单核 nice15、NOFILE64。worker协作门 CPU40/wall55；reference编译操作cap2,000,000、高层cap2,000,000，原词素绑定另294。外层正常 provider 才是独立 watchdog，entry/source 自报耗时不能替代实际 provider 终态和资源回执。

当前21组总耗时含加载、文件门和收尾，不能用它证明全147能在45秒内完成，也不承诺本次一定跑完。超时/硬杀、源码加载失败、序列化失败均保留真实前缀。此合同没有块续算、换key、提高预算、自动 fallback 或追加族选择。

源代码及预算现在供逐字审阅；准备包不是执行授权。新的正常 plan/源传输/唯一 execute 需要绑定其实际普通账户、登记路由和完整具体请求后由根接续。不会把源码审查或无损格式审查写成已运行资格。

## 8. 真实入口、归档与终态边界

`cloud_source.py` 只在普通 provider 已施加标准 profile 的同一子进程内工作。它读取两个完整私有 ZIP，逐成员核对全部冻结字节，再在 create-only 暂存目录中加载唯一 `scientific_entry.py`。没有额外 Popen、隐藏 worker、SDK 直连或第二场地。Python 3.13.18 及解释器全文件 SHA 来自已完成正常 CoreWSP 运行的保存原件，只是本次拟定运行映像；本次仍必须在实际 entry 重新核对，不能把上次环境当作新运行的证明。

entry 在任何目标模块加载前核对解释器、完整源码/数据、单核、nice、资源上限；然后只从已验证的源字节、用其真实已绑定 origin 创建 ModuleType。audit 仍拒绝未绑定缓存和其他文件，不以正常 Python source fallback 掩盖拒绝事件。任务模块按完整固定顺序加载；全部标准库预加载在 audit 前完成，目标函数还没有调用。

entry 的 ending guards 后才执行四组归档，归档仍消耗同一 45/46 CPU 和独立 60 秒 watchdog 预算。归档后再次读取全部原输入/源码/解释器、核资源和零 audit 拒绝；这层不能由前一个 entry receipt 代替。外层 source 保存自己的终态和所有声明产物全字节身份。正常 provider 的原始终态、自动输入 attestation 与实际 resource 文件仍需独立收回，任何自报 success 不能替代它们。

四个 ZIP_STORED 组成功时全存在；如果写入或独立硬限额先失败，允许仅保留真实的部分组和原始工作目录，不声称归档全量已完成。原始 stdout/stderr 由正常 provider 管理，本 source 不重新包装成假 wait4 成本；自报 CPU 增量、进程 CPU 快照、source wall 与 provider 观测分字段保存。

独立 Q56 比较器不随科学 source 或两个 private ZIP 发送；它在收集端运行，实际全部新结果/entry/归档后 guard/source 成功原件均先绑定。完整 provider 终态和收集来源由调用收集器另外核对；比较函数不会制造 provider attestation。未来实际输出 pin 需要收集后才能冻结，现在只冻结这一后置接口及 11 件已有参考原字。后置比较最多四条整数边界关系，不重复任何 inverse/head、全族策略计算或 DP。
