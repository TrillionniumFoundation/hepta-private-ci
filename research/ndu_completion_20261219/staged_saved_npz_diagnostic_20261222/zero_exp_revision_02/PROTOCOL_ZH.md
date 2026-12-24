# 固定三接受候选：现存 NPZ 的新保存值诊断

## 1. 本次范围

本包是新的 SOURCE ONLY 诊断源码。作者未导入、AST、运行任何候选，没有读取解压原 NPZ，没有新模型、反向、LP、exp/log 或资格执行。
固定对象为原 staged 运行的 (7103,k4)、(8207,k5)、(9301,k4)，每组全部 512 个原训练 ID。选择由已保存 SEARCH/DECISION 固定，不查看外部 USPS 结果，不改变候选、半径、顺序或任何原门。
原 staged 科学 H 为 1a2a70903b1-d253-199f6，原源提交 25bf188261c28bd02aff01ad4dbac23101ae6a3a；这些是历史身份，不是本次新执行回执。
Root 之后已观察到原 TRACE_000.jsonl.gz 缺失，原只读 robust H 1a2a7c878c5-d253-1b687 为 exit 1。该失败与 baseline reuse 历史门保持原样。
本入口不会生成任何名为旧 TRACE/CE_TRACE 的文件，不恢复其原时间、调用链或 SHA，不放行 baseline 完整历史比较。

## 2. 固定输入与能证明的内容

INPUTS.json 列 63 件：原 MANIFEST、INPUT_ORDER、SEARCH_RESULT；三组各 SUMMARY、DECISION、PROPOSAL、CANDIDATE_BIAS；三组各 16 件 ARRAYS，共 48 卷。
一遍固定原件 101247803 B。每件先核原完整 bytes/SHA 与原 MANIFEST 子项，工作完成后再完整读回一遍；缺件或身份不符立即保留未完成，不以 SUMMARY 补造行。
候选 NPZ 原写入者 source/backtrack_runtime.py 的真实键为 image_refiner_2_bias.npy。64 个实际 word 必须等于 slot.proposed_bias_hex，并核 candidate_bias_sha256；slot.rounded_bias_hex 是可能尚未向内修正的中间结果，不能替代实际字值。
每个 ARRAYS 的完整 ZIP 名称集合必须恰为原 64 个普通 NPY 成员，拒重名、加密、特殊文件与不支持压缩；整个 NPZ 原字节全部哈希，所选 26 成员各完整读取并核 NPY 版本、header、dtype、shape、C 顺序、精确尾界和有限浮点。
26 成员为两份 ID/index、两个角色各六组整数 count、quality/reward/correct/pixel_error、完整 leaf_macs、四 limb qplus numerators。未选 38 成员仅由整档 SHA 与目录绑定，不宣称已逐成员解码。
对每输入，原 hard_mac_actual.from_tables 重新核全部 141 个 count 行、Q=2^52 总和、合法掩码、实际不变的 p0/pt/actor0/actor1。
原 staged_payload_saved.from_saved_tables 由 count 重建 320 个整数历史概率质量，核 D=2^208、总质量 D、每个四 limb 原字节与奖励 payload SHA。不会重新编译 F64 概率或重新执行采样。
逐叶使用保存的有限 binary64 分数对应的精确 Fraction，计算 E[quality]、E[reward]、E[correct]、E[pixel_error] 和完整 leaf_macs 的整数期望。
同一行 MAC 差还必须等于原 I→IT 整数恒等式，并保留十个 prefix 的有符号贡献。这里的 MAC 是策略律下注册路径 Linear MAC 期望，不是本诊断 CPU、双端点评价成本或真实延迟。
对每组完整 512 行求精确均值，逐项比较原 SUMMARY 的两端五均值、五差分、mean_integer_MAC_delta、三个 cheap 门、五类逐输入负项列表及计数。任何负项都保存；不按单行负项提前拒绝全局均值。

## 3. 计算与历史证据严格分开

新的精确 cheap 与整数律重折叠是新计算，记录自己的算术、读写、解压、CPU 与 wall，不写成零成本验证。
原 SUMMARY 的 root CE gain 可原样引用为 historical_CE_values_are_not_newly_verified；本次 new_root_CE、new_Armijo、new_five_gate_acceptance 为 null，CE 状态为 not_evaluated。
因此本包只能确立“这些现存 NPZ 字值重算的 cheap 量与原保存标量/负项是否一致”，不能证明原 forward 的 Dense 输入输出、observer 恢复、每次执行时间或缺失 trace 的字节身份。
完整 new cheap 结果相等不自动认证原五门，也不证明模型、标签生成或 F64 网络正确。原模型/输入/teacher 的执行身份由历史证据承担，本次没有重做该层。
若三组全部完成且比较一致，stdout 的 saved_value_equivalence_verified 为 true，实际 H exit 0 才成立。
若全部计算完成但比较不一致，保存 complete_with_saved_value_difference，H exit 1；不得把差异变成容差通过。
若遇缺件、预算、非有限、身份、读写或关闭错误，保存 unresolved_incomplete；主错和清理错分别保留，不冒充全部候选拒绝。

## 4. 最小复用和运行边界

五个原数值/字节模块保持逐字不变，来源见 SOURCE_BINDINGS.json。baseline_io 使用已修复的 core_revision_02 版本，字节与 NPY 读取在消费前预留，实际返回和关闭错误保留。
只有 math、rows、study、IO 四个小模块和一个单进程入口是新实现；没有新 owner、子进程、GPU/provider、旧 main 或 HIA 接线。
revision_02 保留 v1，唯一执行语义修订是 /proc/self/maps 从单次 raw read 改为有界循环到明确 EOF；短读或末尾换行不能代替 EOF。计时范围另明确为 stdlib 导入之后的脚本账本区间，完整请求时长由 Root 的实际 H 提供。
入口首先完整读 SOURCE_MANIFEST 全闭包和已核的 158 件标准库/解释器文件；按被核字节 compile/exec 载入模块，不再从 helper 路径重新隐式装载。
末尾再核完整源、158 runtime、当前加载模块和文件映射均在已固定闭包内。原 Torch/libc10 与科学 runtime 的恢复 profile 不属于本标准库诊断，也不会被旁路修改。
解释器固定 /usr/bin/python3.14、版本 3.14.4，-I -S -B -X 新 cache，禁止 -O。新 owned 根必须事先不存在，入口一次创建；Root 不能向已有未知作业换 key 重放。

## 5. 冻结资源与完整成本

请求固定 180s、512MiB、CPU100；工作 cooperative 截止 160s，收尾截止 175s；打印和 flush stdout 后再次检查。该上限不是预计耗时或提速承诺。
全入口显式普通完整读最多 640 次，含 bootstrap、原输入、runtime、源末读和新输出反读；两个 /proc/self/maps 完整观测另列；各自在累计请求和返回都不超过原 1MiB+1 的额度内按最多 4KiB 小块循环，必须取得明确 EOF，并逐次登记请求、返回和 chunk 调用数。所有这些返回字节合计最多 512MiB。
bootstrap 最多 256 次、64MiB；后续 Reads 从全局额度扣除已发生 bootstrap 和预留 maps 额度。解压独立上限 96MiB，51 次 NPZ 打开、1251 个选择成员。
选择 payload 共 84813312 B，保守加每成员 2060B header/prefix 后 87390372 B，小于 96MiB。该值由固定 shape 推导，不是本次实际解压记录。
每个四分数端点需要 3848 次显式 Fraction 返回，MAC 一次；3072 端点共 11824128 次。1536 行 Fold 各 17 次、三组初始化共 33 次、三组收尾共 96 次，正常完整路径共 11850369 次。
原 from_tables 每行另外两个固定 Fraction 构造，完整 3072 次，数值域给出不超过 170 位；exact_cost 的导入常量另一次。未完成 legacy 调用只能给两次乘尝试数的上界，不能猜已执行构造数。
新 Arithmetic 上限为 20000000 次显式返回调用，每个返回都核 16384 位上限。此计数不是所有 CPython 内部分配、整数比较、哈希、ZIP/JSON 操作或物理 MAC；从脚本账本起点计量的 CPU/wall 覆盖这些显式工作，Root H 另给完整请求时长。
新保存 payload 核 3072 次，原整数律乘法 1443840 次，完整叶 MAC 乘法 983040 次；十 prefix ×1536 行全部保留。
新输出最多 32MiB、单文件 16MiB、单行 64KiB；开始剩余空间至少 256MiB，运行保留至少 128MiB。逐卷 fsync，关闭后完整反读，最后按显式名称集合检查 12 件闭合输出。
RESULT 中的成本明确截止于最终 RESULT/MANIFEST 写入之前；最终 stdout 另列收尾后的真实读写/CPU/wall。任何晚失败仍以实际 H 非零为准，不凭较早 RESULT 字段宣布完成。

## 6. CE 的明确后继边界

本次 new_exp_log_enabled 固定 false，没有可执行 CE 入口，不借用原 CE 结论充当新计算。
若 Root 后续需要 CE 保存值诊断，必须单独冻结并授权一个新阶段。该阶段只能消费同一原奖励与四 limb 数字，使用原 gamma=5、160 位向外舍入原语，逐输入 fresh cache、baseline→candidate 原顺序。
每行分别做原 interval_score 和 actual_moment，保留所有配对 CE 区间、两个原 CE 负项，再按原 512 行次序加 moment、over(512)、根 ce 和差区间；不能用均值 conditional CE 替换 root CE。
原 interval_score/actual_moment 都会调用 ce：三组合计正常固定 6150 次 ce；reward exp 的实际 key 并集必须逐 pair 计，先按最坏 1536×640=983040 个 key 预留，不凭历史较小计数冒充已知本次计数。
新阶段仍须自己的逐 primitive interval/整数位数和资源上限；当前文件只固定必要算法次序与计数范围，没有派发该阶段、没有替其填写实际费用或通过状态。
即使后继 CE 数值完全相等，缺失旧 TRACE/CE_TRACE 的原字节、Dense 观察、时间与完整运行证据仍不能恢复。
