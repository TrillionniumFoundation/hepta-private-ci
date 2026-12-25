# 固定三候选 NPZ 的新增 CE 与有限 context 稳健诊断

## 1. 冻结范围与历史状态

本包为 SOURCE ONLY。没有 import 候选、AST/资格执行、NPZ 解码、exp/log、模型、反传、LP、HIA、云或 Git 写入。只有 Root 审阅、发表并核正常 ref 后可按 REQUEST_TEMPLATE 唯一派发。实际执行将是新的保存值计算，不能写成原 TRACE 的恢复。

对象固定为 7103/k4、8207/k5、9301/k4，各自原 512 个训练 context，原顺序、原两端整数 q+ 律、原净 reward F64 字、原 64 个候选 bias 字不变。全部三组运行，不按新稳健结果重选 seed、步长或候选。原 24 槽、首过规则和五门不变，本诊断不重新 adopt 候选。

原 staged H 为 1a2a70903b1-d253-199f6，原执行曾实际 H0；但原数值 TRACE 现缺件，历史执行闭包不能由摘要或新行补成通过。新 cheap H 1a2a7ff7adb-d253-1c076 已由 Root 核 actual0、完整持久终态与双 EOF。其 RESULT/MANIFEST 和三份完整 512 行 cheap/summary 的八件身份在 PRIOR_CHEAP_INPUTS 固定。该前阶段的模型、exp/log 为零；本后继的 exp/log 全部计为新工作。

INPUTS.json 原字节复用，包含原 63 件完整 SHA/bytes。其 new_exp_log_enabled=false 描述先前 cheap 计划，未被修改；本包通过独立入口、RESOURCE_PLAN 与 REQUEST_TEMPLATE 明确注册新增 CE。不得执行旧 run_cheap main，也不调用原模型入口。

## 2. 最小复用与完整来源

原 interval_math.py 7826 B / d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d 逐字复用：160-bit 向外 dyadic、η=5、48 项 exp、10 次平方、128 项 log、原正下界/域门均不改。

saved_ce_functions 只摘出原 row_metrics 的 bump/interval_score 和 root_acceptance 的 actual_moment；运行时将完整函数文本与附带原文比较。不得改舍入分组、奖励键或 CE 调用图。need 的入口异常由现有 exact_cost 合同处理。

既有 Reads、bounded_npz、整数 law 绑定、Arithmetic、Outputs 和 158 文件 stdlib 身份逐字复用。新 npz_ce_io 仅替换五个固定流名。run_ce 机械复用原 r2 入口的两遍 source/runtime、maps 明确 EOF、创建/关闭/输出全量读回与首错保留；仅换独立根、模块表、新工作和 300 秒预算。没有第二套 owner。

原 63 件与新 cheap 八件均首末完整读取并核 SHA，输入 ID/顺序、原 SEARCH 的三个选点、SUMMARY、DECISION 五个 bool、PROPOSAL.slot、CANDIDATE_BIAS 实际字、全部 48 卷 NPZ 全档身份都核对。新 cheap RESULT 必须 complete/verified_equal，source_before=source_after 与原 18 文件冻结表相同，且其原输入表与本次 63 件完全相同。

每卷原 64 成员目录及 26 selected NPY 的 dtype/shape/有限性/尾部/完整 SHA 门保留。每行重核整数表与原完整 320 分子、两端 reward/numerator payload 身份、四种 score 原字和前阶段 cheap 行身份。不会从质量与费用均值重构 reward，也不会重算概率、模型或全 cheap 均值。

## 3. 新增 CE 的逐项求值图

每 pair 建新空 cache，先 baseline 再 candidate。每端按原 320 顺序把有限 F64 reward 转精确 Fraction，调用原 interval_score，再调用原 actual_moment。后者再次调用 ce(moment) 并与前者相等；因此每 pair 恰四次 CE，不是两次。

cache 键仍为 Fraction.from_float 的数值：±0 同键，其他有限 F64 一一对应；cache 不跨 pair 共用。新 exp 次数恰为两端该 pair 奖励键并集大小，actual_moment 只查 cache。不得把原工作费用搬作本次费用，也不得把缓存省略的工作写入新实际计数。

每行保留两端 moment/CE 原整数区间、配对 CE 差、负/未决标志、reward/numerator pin、各角色与整 pair COUNTS 差、实际新增键数，以及同输入的五个原 cheap 差/全部负标志。不存在只保存平均条件 CE 的替代。

每 seed 的 row moment 按原 512 顺序相加后 over(512)，再两次 ce，再相减；conditional gain 也按原顺序相加后 over(512)。与保存 SUMMARY 的四组区间、两个 CE 负行全集/计数及原 root bool 精确比较。完整三个 seed 共 6150 次 CE/log，_LOG2 只首次构造一次。

所有比较通过只表示新增保存值计算与现存保存摘要相等。new_reference_Armijo/new_five_gate_acceptance 仍 null，原五门和旧来源不被解除。缺件、差异、首错、预算中断均保留，不能改称原执行成功。

## 4. 原语预约与真实新费用

新进程要求原 interval 模块 COUNTS={}、_LOG2=None，不重置或 monkeypatch 模块。每个 pair 在任何 I.fraction/exp/ce 前预约 143593 ticks；每个 root 聚合前预约 2617 ticks。最多 1536 pair 与三个 root，全部预约保守总界 220566699 < 225000000 原语事件 cap。

手推界：每新增 reward 键为 I.fraction+times(-5)+exp，共 217 ticks；一次 ce 至多 1048 ticks；首次 log2 额外 516。pair 额外差与累加五次，故 217×640+4×1048+516+5=143593。root 两次 over、两次 ce、差和 conditional over 共五次，故 2×1048+516+5=2617。

整图更紧界是 217K_total+1048×6150+516×cold_instances+7695，正常 cold_instances=1。预约余量不是实际费用；每块结束从原 COUNTS 作差，实际值、释放量、失败和未闭合块分开保存。成功必须所有块闭合、6150 CE/log、一份 log2、48×exp 项和 10×exp 平方等式成立。

调用方 F64→Fraction 明记 983040 次 attempted/returned；原 actual_moment 的 3072 次调用及成功返回单记，每次至多 320 个内部 Fraction。失败中途只能报告已完成构造数及该调用 320 的上界，不编造精确部分计数。另有 1536 个整数成本证明各两个固定旧 Fraction，单列于 payload 工作。

奖励先限于固定 scorer 的有限 [-1,1] 范围，其精确 F64 分数分子/分母至多 1075 bit。原 interval 计算使用定长 dyadic：ratio 初始缩放至多 1235 bit；exp 的 |y|≤1/32、48 项与固定尾项使初始和绝对值小于 2·SCALE；含舍入的 10 次平方可用 3^1024·SCALE 包围。再乘至多 208-bit 分子、320 叶求和和 512 行累加，4096-bit 的保守整数界有余量。返回 moment/CE 显式核 4096 bit；固定原语内部没有新逐整数计量，不将这个解析界冒充每次整数检查。

稳健阶段使用旧 Arithmetic 的每次 Fraction 预约/返回计数与 16384-bit 检查，20m attempt cap 不变；整数顶点比值形成前另核 4115 bit。所有原生整数乘法、比较、hash、JSON、解压、读取、fsync 与解释器实际消耗归本次 CPU/wall；ticks 不等于全部 CPU 指令，更不等于 forward MAC。

本次新增 forward/reverse/LP 均零。注册工作为 3072 payload 核验、1443840 law 整数乘法、1536 成本证明、48 卷和 1536 行；不重复前阶段 983040 次完整 MAC 均值乘法，full_law_MAC_integer_products=0。物理所选路径的 expected MAC 和诊断计算成本继续分列。

## 5. 固定 ε=1/512 的有理后处理

完整原合同 ab396d8e09be57bf529614f8ae3ae4ffc690695a 附在 references。集合固定为 (511/512)·uniform_512+(1/512)·simplex_512，两端使用同一物理 context 权重；它不是 TV 球。

逐 seed 保留完整 512 对 moment 的 160-bit 整数端点。全部 baseline lower>0 后，对每个 j 计算
r_j=(511·Σ candidate_upper+512·candidate_upper_j)/(511·Σ baseline_lower+512·baseline_lower_j)。
公共 262144·2^160 消去，r_U=max_j r_j。若 r_U<1，则全集合 root gain≥(1-r_U)/5>0；不新增 log。r_U≥1 记本包络未证严格，root gate=null，不能据此断言真实 root 下降。

三硬指标消费前阶段精确 d=(-Δquality,+Δpixel,+ΔMAC)。完整 512 项分别算 support=(511·Σd+512·max d)/262144，support≤0 才给该硬门证书。保存所有 signed deltas、全部 512 比值、最大项索引、支持值和 root 下界，不筛除负行。

三个 seed 分开报告，不能 pooled，也不依据结果改 ε、γ、候选或门。稳健证书不通过是保留的诊断结果，不触发选择/部署；只有输入/数值完整性失败使过程失败。该有限训练支持分析不等于新 USPS holdout、支持外泛化或全模态生产保证。

## 6. 输出、边界与派发

最终显式集合为 18 件：三个 NEW_CE_ROWS、三个 NEW_CE_SUMMARY、三个 NEW_MOMENTS、三个 NEW_ROBUST，以及 NPZ_MEMBERS、PROGRESS、RUNTIME_BEFORE/AFTER、RESULT、MANIFEST。这些都是新文件，不覆盖旧 TRACE/CE_TRACE。

每条 CE/成员/进度行最多 64 KiB，单文件 16 MiB，输出总量 32 MiB。源 payload 最多 32 件；普通读取最多 640 次、与 maps 合计 512 MiB；原 NPZ 51 次、selected NPY 1251 次及 96 MiB 解压额度均不改。新增八件 cheap 原文单遍 10245054 B，均读两遍，包含于总读界。

资源为 300 s /512 MiB/CPU100；工作 cooperative 270 s、收尾 290 s。开始 free≥256 MiB，持续 keep≥128 MiB。原 source/runtime 首末绑定、maps 两次累计 request≤1MiB+1且空读明确 EOF、完整 final inventory/byte readback、stdout flush 后 deadline 都保留。所有上限均是失败边界，不保证任务必成功。

只创建新的 owned root；不预建、不覆盖、不重放 UNKNOWN。原 H0/当前 H 的终态必须分别保留。RESULT 写成不替代最终 actual H0：其后最终输出与 deadline 门仍可拒绝。失败保留原始首错、清理错误、实际计数、已写行及部分状态，不以零补未知。

Root 按真实 SOURCE_MANIFEST SHA 填请求，核正常 Git ref 的所有源字节后唯一执行。作者没有执行这个包，未把手推界、静审或 source freeze 写成实际数值通过。
