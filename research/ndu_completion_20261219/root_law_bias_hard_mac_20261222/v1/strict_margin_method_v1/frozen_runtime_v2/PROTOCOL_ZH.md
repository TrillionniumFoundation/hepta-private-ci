# 严格参考余量方向的训练端点评价接线

## 固定事实和范围

本候选是 SOURCE ONLY。没有执行本候选的资格、装配、元数据准备、模型、反向、LP、端点或云任务。
上游新 S2 实际 H 为 1a2a6434ade-d253-180c0；根代理核实 actual 0、完整持久和双 EOF。
本候选作者完整读取三份 CERTIFICATE、24 份 CANDIDATE wrapper、PARENT_RESULT，并核对保存的完整字节身份。
三 seed 是 7103、8207、9301，均有 positive_reference_margin；24 个槽保存的 qualified 均为 true。这不是任何新端点通过。
INPUT_BINDINGS.json 固定 27 份原件、父结果、三份旧参考和原 10 个输入路径及 SHA。
严格方向已由根代理实际发表；其真实收据仍通过完整独立文件绑定。本 revision_03 的70项资格尚未执行，不能用 revision_02 的62项通过替代新 manifest 所需收据。

## 候选和实际门

PROPOSAL 原样保留 S2 的 endpoint_evaluated=false；它描述方向形成阶段，实际端点是否完成由独立 TRIAL_RESULT/父结果表述。
完整 wrapper 不扁平化：schema 为 hepta.strict-margin.stored-slot.v1；所有实际字值、偏移、四参考积和 Armijo 预测均从 wrapper.slot 读取。
三 seed 各八槽 k=0…7 全部进入 CANDIDATE_PLAN。全局沿原 k-major_then_seed_ascending 次序，每个 seed 的 k 单调增加。
每个槽都从同一 STEP600 的 64 个原 bias 字值出发；不累计编辑。
沿原首过停止规则选择该 seed 第一个五门同时通过的槽，后续七槽中的剩余项标成 not_run_after_first_accept。
不得根据 LP 得分、旧失败、预期成本或运行结果删除、重排、替换任何槽。

五个实际门保持原算术和阈值：
1. 全 512 行均匀输入混合的 root net CE 改善区间下端严格大于零。
2. 实际 q+ 律下平均 quality 差精确非负。
3. 实际 q+ 律下平均 pixel_error 差精确非正。
4. 同一个 root 改善区间下端不小于保存实际偏移的 g0·s / 4。
5. 实际 q+ 律下平均注册路径 Linear MAC 差精确非正；完整整数路径恒等式必须同时成立。

g0/g1/g2 来自旧训练域保存的参考梯度，上游 4608 次 reverse API 仍列账；本次新增 reverse 为零，不声称 BP-free。
成本 c 是已有锚定平滑参考，四行归一化 max-min 的证书不是 root-primary NDU 最优证明。
每个保存槽已独立验证 signed products ≥ (2^-k/16)κ‖a_i‖₁/2，其中 a=(g0,g1,g2,−c)。
这只是参考余量。未填入未知 F64/q+ 桥接误差或曲率余项，不保证固定八步成功，也不放宽原五门。
旧 S3 六个完整失败及其 pixel/MAC 正差保持原状，本候选不会重放它们。

## 子端和父端独立准入

两个进程各先持久保存 ADMISSION_PLAN，再读取 33 件文档：27 个新科学原件、3 个原始参考、S2 父结果、实际发布收据、INDEX。
每件读两次，总 66 次；逐次预留读额度，包含额外一个 EOF/超界探测字节。最多预留 8 MiB，单件最多 1 MiB，小件最多 64 KiB。
每次记录完整路径、实际读字节、完整 SHA、普通单硬链接/稳定元数据检查、起讫返回状态及真实 CPU/wall。
三次参考解析、三次独立 primal-dual 验证、24 次独立实际字值验证，各实例 20000 个 checked Fraction 上限和 16384 位上限不变。
两个数学模块逐字复用已发表 strict S2；实际执行只调用 verify_saved 和 verify，不调用 solve 或 form。
上述准入核的分子、分母、所有派生 Fraction 超限都中止为 unresolved_incomplete，不能降为 κ=0、qualified=false 或 all_rejected。
完整 wrapper.proof_file 与新 CERTIFICATE 全字节 pin 相同；梯度、成本、原 bias 与三份原参考全字段匹配。
子端保留 DIRECTION_ADMISSION_PLAN.json 和 DIRECTION_ADMISSION_RESULT.json；父端另留两个 PARENT_DIRECTION_ADMISSION 文件。
父端重新计算全部证明和字值，比较所有非计时字段和各级计数；双方 CPU/wall 各自保存，不要求相等。
解析子窗口包含在方向准入窗口中，不能相加为总耗时；总体 child/parent/H 费用继续独立记录。

## 原有执行和完整保存结果复核

复用同一模型、教师、输入顺序、64-bias 唯一改动、10 个 directed witnesses、每试验 512 行双角色。
复用 BiasEdit/finally 恢复、完整角色复制、owner 进程组/回收、ECHILD、所有原数组和 trace 的父端独立重折叠。
每次模型工作开始前持久预留原 Work 预算；新证明/输入费用是独立的真实工作，不冒充模型 MAC。
expected.macs 仍是策略律下所选路径的注册 Linear MAC 期望，不能把两端点完整枚举 MAC 当单次推理成本。
原完整负行、未决行、未完成试验、首错和全部未运行槽保留。资源耗尽是 failed_incomplete，不是 all_rejected。
成功时内部科学库存为 10 + 41N 件，N 是实际完成试验数；比原版新增两件准入证据。父端另外新增两件准入证据。
原逐数组/整数计数/reward cache 检查不变；所有 384 个潜在 volume、最多 6912 个选中 NPY 成员仍受原界限约束。
最终接受必须联合真实外层 H、child/parent、owner、IO、恢复及全部收尾门；不能单取 SEARCH_RESULT 的内层 accepted。

## 原 24 次上限不变

每试验：1034 次实际调用、393298 个 Dense、662058240 个 forward MAC、144418 个 q+ 节点、512 个 pair、16 个 volume、2069 次角色赋值。
总上界：24816 次调用、9439152 个 Dense、15889397760 个 forward MAC、3466032 个 q+ 节点、12288 个 pair、384 个 volume、49656 次角色赋值。
保留 7864320 个 scored leaves、122880 个整数成本 prefix term；新增 reverse/optimizer/sampler 均为零。
科学子进程 2400 秒 cooperative，owner 2640 秒、最终收尾 2990 秒、外层 3000 秒；CPU 200%、MemoryMax 2 GiB。
输出仍最多 4 GiB，启动空闲 6 GiB、保留 256 MiB；采样/协作界限不能描述为内核目录配额。
证明解析和父端重复核验占用上述既有时间/内存上限；没有扩大科学总上限。

## 资格、装配和待执行次序

保留原62项逻辑并新增8项 mapper 边界，总70项有限资格源码覆盖原路径 MAC 恒等式/五门/Work/失败终态，以及新 proof-wrapper/slot、保存位型、独立费用和额外字段边界。
新增8项检查独立映射、原错误schema覆盖、父commit、父freeze、消费者声明、缺失旧目标、本地字节pin和strict来源pin不一致；只读审阅包自身的JSON fixture，不读原模型或原源码树。
资格仅使用合成向量、标量、字值和状态；不打开原训练 NPZ，不调用 LP 或模型。当前尚未执行，不能标为通过。
资格 fixture 会实际调用 synthetic form/verify、固定解析证书构造和 verify_saved；这些是合成边界操作。真实 science 的 load_tables 只调用 verify_saved/verify，不调用 form/solve；两阶段均无新模型或梯度。
资格可复用已实际绑定的 158 件 stdlib/runtime 清单 RUNTIME_BINDINGS.json；-I -S -B、新 cache、__debug__、FE_TONEAREST、首末全字节身份仍强制。
根代理先审核并发表候选，再唯一运行资格；随后给出真实资格结果/收据和真实方向发布收据。
assemble_strict_endpoint.py 只读固定 source/data metadata 并 create-only 写新 owned root，AST 解析但不导入研究模块。
装配预算建议：外层 120 秒、cooperative 105 秒、CPU 100%、512 MiB；最多 512 次有界读取/32 MiB 预留，总新字节最多 8 MiB，空闲启动 64 MiB/保留 32 MiB。
原训练 10 个 NPZ 不在装配阶段解码；prepare_identity 阶段按原代码逐文件哈希，并记实际 CPU/IO。
装配成功后才用固定 venv、-I -S -B -X 新 cache，180 秒/512 MiB/CPU 100% 跑原 prepare_identity。
它增加 RUNTIME_EXTRA 和 SOURCE_FREEZE 两件；最终文件数和完整身份必须以真实库存为准。
根代理发表并完整 normal-ref 回读最终全部源后，再给真实 source publication receipt、prelaunch 和唯一 collector 请求。
任何阶段失败保留原 H 和部分输出，不覆盖、不改 key 重放。本包没有执行任何上述请求。

## revision_03：修复已发生的机械映射命名覆盖

旧 revision_02 已发表且62项有限资格实际通过；其装配成功后，prepare_identity H 1a2a67e2519-d253-18738 实际退出1。
首错是继承 execution/upstream.py 期待 hepta.root-law-bias.mechanical.v1、父82a5a6a41519e2356634ab5581c535e49716730f及freeze efbfae444f74b1f22197d2e469211c94d023293fa09134dedcc846e0b2e17070，但同名文件被新8项审阅metadata覆盖。
原24项使用 path，新8项使用 origin，并非可以互换的schema；不得只改头部或删除字节验收。
本版恢复原 MECHANICAL_REFERENCES.json 的完整5829字节（fc956e8af02d4d6d7a8f355d62d1336ad904b5b93ac6ff475241ec68f9c9b3aa）。
新8项 metadata 改名 STRICT_MECHANICAL_REFERENCES.json，2593字节和原审阅字节不变；用途是独立来源审阅，不是原upstream消费者的替代品。
继承 execution/upstream.py 本身3002字节完全不改，原完整父树、24个实际来源字节及10个模型/数据输入哈希继续由它验证。
作者已只读比较24个实际原路径文件与失败装配中的24个对应文件，全部完整字节相等；这些目标与revision_02所有 source/execution overlay 的交集为空。
另8个原路径/本地文件也全部完整字节相等。65次文件读回含原父freeze8304字节；完整身份和范围见 MECHANICAL_STATIC_AUDIT.json。
新装配在创建任何runtime输出前，再完整读取24+8来源、核对本地待写字节、两种schema/父声明/闭合目标集合和consumer字面常量。
新增读取仍受原512次/32MiB界限；8MiB输出、105秒合作、120秒外层以及全部科学预算不扩大。
新owned root为 /home/qian-qi/.cache/ndu-hard-mac-strict-endpoint-runtime-282018167c22-v2；原v1失败目录和已发revision_02保持不动。
70项资格必须绑定本版完整manifest；重做原因仅为具体修复相关边界和源闭包变化，不重放任何真实模型/LP/端点。

## 阅读顺序

先读 INPUT_BINDINGS、WORK_PLAN、strict_contract；再读 backtrack_math、backtrack_inputs、strict_admission_io。
随后看 child prototype/runtime/state 的窄改、父端 saved/control/rows 的窄改和 gate/contract。
margin_certificate 与 strict_slots 是逐字复用件；最后看有限资格、装配与 PATCH_GROUPS。
