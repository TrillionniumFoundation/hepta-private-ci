# cheap → CE：原五门不变的最小端点效率接线

## 本版改动与验收范围

本版只把实际 CE/Armijo 放到全部 512 行 cheap 均值门之后。它不缓存 baseline forward，不减少已执行候选的物理 forward MAC，不改变 24 槽、k-major 顺序、首过后停止、64 个保存字值、三 seed 或任何原五门阈值。基线源码为 45194c4f7a1bbd1c0cecd34248171d1e1da75936；原科学 H 1a2a69c1e46-d253-18aff 的退出 1 永久保留，独立 retained 检查 H 1a2a6c99788-d253-190fa 的退出 0 仅对应其自身验证范围。

四个核心已独立发表在 882cdaa958b5f2be2bd3d6522576fa33f6d57a21 的核心交付中，单独核心标记 execution_ready=false。本候选提供必要的父复核、资格与装配源；本文件不是实际执行回执。原 118 件冻结源、原 16 次结果和所有负行均不改。

## 科学出口

- 每个已启动候选仍从同一个 STEP600 基线出发，执行全部 10 witness 和 512 对实际端点，最终恢复同一完整角色。cheap 是 exact mean quality ≥ 0、exact mean pixel error ≤ 0、exact mean q+ selected-path Linear MAC ≤ 0；不得因某一输入下降就提前判断均值门。
- cheap 任一严格 false：候选 cheap_rejected，accepted=false；两个 CE 门、实际 root/conditional CE、相关负行和计数为 None，状态 not_evaluated。这是已完成的科学拒绝，不是零收益或 CE 已失败。
- cheap 全 true：用每行 fresh pair cache，baseline 后 candidate，调用原 interval_score 与 actual_moment；保持原 row outward interval、逐行加法、over(512)、root CE 的舍入图，再由原 assess 检查完整五门。
- 任何 required CE、输出、恢复、owner、deadline 或父复核异常仍是 failed_incomplete，不能当 all_rejected。任何接受必须五门全部完成且 true、restored=true、evidence_closed=true；所有剩余槽始终明确 first-accept 后未运行。
- 三个实际训练选择、tiny gain、不代表 holdout/部署的原范围全部保留。既有上游 4608 次 reverse API 照计，不宣称 BP-free。

## 最小实际复核

唯一下一次科学运行必须自行按固定 24 槽和首过顺序执行。父端事后对照原 16 次完整历史，不能用这些历史结果删除新计划中的任何槽。必须逐项相同：16 次试验顺序；8192 行全部五种 cheap 精确均值、逐行负项和输入/model identities；完整 Dense 输入输出字节、概率字值与计数（仅实际 wall/cpu 字段独立）；实际整数 MAC 恒等式和配对 TV；三 seed 的选中 k4/k5/k4。

仅新 CE 被实际执行时，对照原同一行条件 CE、moment、配对 gain、CE 负项及 trial root/conditional 区间和五门。新 cheap 拒绝的原 CE 仅作为历史引用，新结果保持 None。实际接受选择必须相同；若不同，完整保留差异并失败，不改变选择策略适配历史。

新父检查会从原 manifest 绑定读取原 science/RESULT 与 256 个完整 gzip TRACE，再做第二遍完整文件哈希。516 次 whole-file reads，按已保存 manifest 合计 2,738,673,056 B，独立读盘上限 4 GiB、单文件 8 MiB；逐行 gzip 解码保留原 16 MiB 行/128 MiB 流界限。此额外比较有真实 CPU/墙钟/IO 账本，不能算作推理成本。

## CE payload 与费用

每试验只暂存实际已生成的 reward binary64 和 320×4 limb 的 q+ 分子字节：512×2×(2560+10240)=13,107,200 B。完整 512 cheap 行后才决定是否使用。CE trace 经原 TrialOutput 落盘，绕开仅观察物理 forward 的 ObservedOutput，避免计成新增模型调用。

父端保留原 18 个 NPZ 成员/volume 与全部原 byte/member caps。它使用已经读取的完整计数表和 reward 字节重建 CE payload 的 320 个整数分子并验证 SHA；这是真实新增的保存整数乘法工作，不声称“零律运算”：每端点固定 470 次 checked integer products，最大 11,550,720 次、24,576 个 payload 核对；不调用 F64 概率编译器、模型、评分或 exp/log。两角色 reward 联合键仍按原 pair cache 作用域计，±0 同键、其余有限字值不合并，非有限拒绝。

child 每试验预留原物理 UNIT 和最多 512 CE rows/1024 endpoint CE calls/327680 exp keys。实际 proof 分开固定物理字段、可选 CE 字段和动态 reward keys。父端核实际被 CE 选中的 volume keys，不把 cheap 拒绝的潜在 keys 冒充执行次数。原 interval counters 全保留并比较实际 CE/exp 调用减少；不预先宣称所有 interval 运算计数相同或墙钟必然缩短。

物理上限原样：最多 24×(10+1024)=24,816 attempts、9,439,152 Dense、15,889,397,760 Linear MAC，new reverse=0。每完整 trial 1024 endpoint attempts / 661,946,368 endpoint MAC，另 witness 111,872 MAC；本阶段没有 forward 缓存。

## 原 owner、原预算与当前源码资格

沿用原 collector/child/ownership/bootstrap/metadata 入口，只把 collector 的失效固定长度 +10 改为完整 expected-set 的长度；所有实际文件必须仍与精确集合相等。计数从真实 41 个基础 trial 文件及实际 CE trace 推导，不能宽放额外文件。原失败目录和原 stale-count 源保留。

原 H 上限 3000 s、child cooperative 2400 s、owner 2640 s、最终 2990 s、CPU 200%、内存 2 GiB、输出 4 GiB、启动 free 6 GiB、持续保留 free 256 MiB 均不扩。父 saved NPZ 上限仍 384 volumes / 6912 members / 1 GiB uncompressed / 4 GiB file bytes。历史比较另账的 4 GiB 读取不能冒充原 NPZ 的免费工作。耗尽任何上限留 incomplete。

原 70 项有限资格直接调用已改 Search/Work/assess，不能用旧通过替新源码背书。旧实际 H 1a2a690b7b1-d253-1899e 退出 0，保存的 result 前 CPU 2.500751253 s、墙钟 2.517488871 s；它只有纯 Python 合成标量/字值/状态，0 模型/真实端点/NPZ/LP 求解。新候选复用同一 strict_endpoint_boundaries.py，完整保留原 62+8 名称和断言意图，adapt synthetic decision/Work fixture 到阶段字段，新增 18 个固定案例，共 88。完整名称/预期 ValueError 集合在 BOUNDARY_PLAN.json。

新增资格覆盖严格 bool/None、未执行 CE 状态、错误接受、cheap 拒绝后首过、零 CE 工作、跳过后非零 exp/CE、五条路由的 payload 字序、短 reward、bool count、缺失总质量、trace/payload 绑定。synthetic fixture 仍确有 form/verify 调用；它不读取训练资料、不重新求 LP，真实 science load_tables 仅独立 verify 保存 proof/slot。

新资格必须按其新 MANIFEST 全文首末核 source_files，包含四新核心、所有变化父检查器和入口。新 receipt/result 在装配后逐文件与当前源相等；不删除 current-source gate。原 70 receipt 与原源码不变。仍用实际 stdlib runtime 158 件固定清单，-I -S -B、fresh cache、FE_TONEAREST、__debug__，cooperative 100 s/H 120 s，512 MiB、CPU 100%。

## 装配与未运行请求

assemble_efficiency.py 复用完整 SHA 固定的原 assemble_strict_endpoint.py 字节/AST/预算 helper；不是另一 owner。第一次 helper 读取先固定预留 18,769 B/1 次，完整实际 18,768 B 与 identity 随后加入同一 reads/read_reserved 账本；保留 module_from_spec 的身份，只 compile/exec 已验证的原字节，不二次打开该文件装载。105 s deadline 从该读之前开始，静态总 read 上界 426，不扩大 512/32 MiB 原限。先核原 source freeze、所有新源、现有实际 strict S2 publication/parent、NEW 88-case result/receipt、原 24+8 mechanical 映射源字节；只 create-only 新 runtime，不导入科学模块。32 MiB/512 reads、8 MiB 输出、105/120 s、512 MiB/CPU100 的装配界限不变。prepare_identity 沿用原固定 venv 与入口。

REQUESTS_NOT_RUN.json 中 ACTUAL_* 是明确待 Root 用真实回执填写的值，null 不是通过。先实际新资格、装配、metadata 与完整源码发布/readback，再由 Root 独占 prelaunch 和新科学派发；本候选没有执行这些步骤。
