# 真实 profile → HIA 整数点积 → 单路径：实现候选 v1

本目录新增实现，不改已发布的 `quantized_actor_20261221` 五源。当前仅静态实现/AST/身份核对，没有 import 本目录、执行 codegen、编译、native 或模型。A 组为 native_identity/kernel_codegen/build_native，B 组为 native_loader/qualify_native，C 组为 quantized_path；按每组 <500 行分批审阅发布，全部闭合后才冻结并授权执行。

## 1. 固定依据与整体资格门

原数学 source freeze：`f8e58cbabc520449f72fd6a668017a11beb2bb096c6a01310c19623cb6f7b1f6`。已准备的 18-profile MANIFEST：`2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba`。保留原格式、共同尺度、155 候选选择规则和 576 责任菜单；不重新读取样本来调整格式，不重训。profile 的准备不等于真实整数核已执行。

合成 ABI v1 的 inner 437 次通过、outer failed/1 均保留。后继整体 v2 RESULT SHA 为 `2889a5df669017f6b2c4d3701827679d4f2d64fc64726ad7948b94e33de8f48f`，MANIFEST SHA 为 `1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7`；它的 overall/driver 都为 0，最终 ECHILD、observed=[]、output_complete=true。新门要求所有这些字段和完整 v2 `{output_complete,files}` manifest；inner passed 不能代替 overall passed。合成域通过仍不替代每个真实 profile 的资格。

本目录 SOURCE_FREEZE schema 为 `hepta.quantized-native.sources.v1`，files 精确包含 `native_identity.SOURCES` 的七个文件及各自 bytes/SHA。它在全部源发布后创建/固定，预期 SHA 由正式执行计划传入。中间源码提交不授权执行。

## 2. A：真实常量 Core 与固定构建

build_native 一次处理一个明确 profile。完整计划须按 raw/pre×1103/2207/3301×confidence/state/blind 全部 18 项运行；首次失败停止保留，未执行项列明，不选通过子集。profile 必须在成功 prepared MANIFEST 中，原 NPZ SHA 对应冻结 training provenance；构建还对 F64 hex 调用冻结 build_profile 作 weight-only 重算，要求完整 profile 逐字段一致。旧五源、相关父源、阈值与尺度都在身份闭包内。

Core 使用 `weight[i][j]` 的 96×3 布局。系数、bias、输入界始终是精确 Python 整数，经 JSON 写入；不经过 F64/i32。逐列复核 `|bq|+ΣQ_i|Wq_ij|≤2^62−1`，生成 288 个有号 checked mul/add，三列全算完再写。输入逐坐标比较自己的 ±Q_i，包含 r 的大界，不能沿用 int16 合成域。

固定 Hepta commit：`a2bc7dd6d479ca667098b83bc4c9fcce87e92580`。已只读核对 const→immediate→Code.mov_imm 的 64 位路径；大负数按完整位模式进入 `<Q` 编码，仅精确非负 u32 可用短编码。此源码判断仍须用真实 profile 的 zero/basis/全界输出核实，尤其 bias 与大系数。

调用实际 `hia_core_api.build_core(document, output, backend='native', kind='object'/'shared', linker=..., foreign_buffer_exports=((EXPORT,768),), command_log=...)`。两次构建分别保留 commands/elapsed/原 receipt，object SHA 必须相同，各 artifact SHA 核对。限定 Python 3.12.16、Linux x86_64 little-endian、固定 GNU ld 2.44 SHA；compiler HEAD/tree/完整 clean 状态和关键八源前后相同。任何 HEPTA_HIA_* helper 选择都会拒绝，不修改环境、安装、slot 或默认配置。没有 LLVM/selfhost，不把 hosted-direct 称为自举编译。

输出必须是 compiler checkout 外的新目录。源码、输入、linker、完整 ABI manifest 前后复核，失败保存真实异常/终态；不重试。构建不执行生成的核。正式外层还必须记录真实进程 exit、deadline 与生命周期收尾；不能仅凭内层 RESULT 发布一个实际退出失败的构建。

## 3. B：borrowed-buffer ABI 与整数资格

Core `(readbuf,mutbuf)->u32` 对应 C ABI `(void*,u64,void*,u64)->u64`：高 32 位为 ABI 状态，低 32 位为 Core 状态，完整返回值 0 才成功。Core input/output/domain 错误为 10/11/12；foreign extent/null/alias 错误为高位 1/2/4，不能截掉高位。正常 input=768B、output=24B。

adapter 只使用调用期内存活、由自己分配的 buffers；输入与输出带 guard，正常调用相互独立。拒绝要求原字节全部不变，成功只许改变输出的 24 字节。不接受任意本地地址。相邻、重叠、null 只是明确的 owned-buffer 功能 fixture，特殊组合固定长度。loader 在 CDLL 前检查整体构建/ABI、完整 profile 和生成 Core，不能将几个 SHA 字符串当成已经执行的证据。

每个真实 profile 固定 228 次：197 个数学箱向量（零、全 ±界、96 坐标 ±界、两交替界）＋1 个相邻成功＋30 个拒绝。拒绝含 3 短 input、5 错 output、2 extent、2 null、2 overlap、坐标 0/47/92/95 各 4 个越界值。正常198/拒绝30，18 项计划4104次，正常3564/拒绝540。箱向量是整数/ABI资格，不是生成器可达样本；zero直接检查大bias，domain_92检查更大的预算坐标界。

worker 每次先写 before_call 并 flush，再写返回的完整原字节；abort 不能补造完成记录。正常结果与独立 Python 整数逐项相等并检查 prefix 界；该 oracle 另有每次288整数乘累积。拒绝没有点积 MAC，却有实际检查费用。worker 禁止 core dump，CPU 60 秒/地址空间512MiB；它不自行并行或管理他人进程，外层仍须拥有墙钟 deadline、真实exit和收尾。

path_qualification 模式另要求绑定该 build/profile 的成功 integer RESULT 与完整 MANIFEST。root 只能在真实外层成功之后发布/传入其预期 SHA；外层失败的 inner pass 不作已完成资格。部署模式尚未开放。

## 4. C：真实路径、严格动作判据和费用

load_pair 将 profile seed 绑定到旧 source freeze 中同 seed checkpoint SHA，加载后 generator F64 数组只读。rollout 接受单输入、显式 RNG/B/坐标和持久化 event sink。B<6368 在任何 generator Linear 前拒绝；只执行选中的 refiner，两种 refiner 都用过后强制停止。STOP 保留原 token/image；文本只在 initial 和实际 T refinement 采样，actor greedy 不抽样。

每个 feature 用真实 spent：physical 为 `(B−spent)/18000`，virtual18k 为 `(18000−spent)/18000`。冻结 controller 仍预留576、实际付288或576；每层记录batch-one shape、布局、算术类型、MAC及started/completed，终态总计恰为spent且≤B。回退费用会进入下一次feature，不使用旧固定288账本。

每次控制另算冻结旧 softmax 的 F64 shadow、同一次 F64 dot 的直接 masked-logit argmax、精确 dyadic oracle；每次 native 再算整数 oracle。严格动作判据通过时须与精确实数动作同一；回退须保持同feature/menu的旧F64动作。其它旧F64差异完整报告，不宣称全域等价或NDU regret。冻结旧字段名保留兼容，新术语使用“严格动作判据”。

`T=floor(D(Ea+Ek))+1` 是接受阈值：gap=T 接受，gap=T−1拒绝；只有 gap 恰等于实数界 D(Ea+Ek) 才必然不满足严格条件。后继主资格须据此区分边界。

policy_macs 只记生成与选择，diagnostic_counts 单列额外 F64 dot、dyadic 乘积和整数oracle。计时分别给 feature构造、choose全窗、owned-call纯FFI、诊断和整路径含诊断窗口；窗口嵌套不能相加。整路径含进度输出/身份核对，排除 load_pair 冷装载及外层结果导出，因此不是部署延迟。后续性能必须有 F64 dot→argmax 公平基线，去softmax的收益不能归给HIA。

## 5. 正式执行前的剩余接线

本批提供逐profile build、integer worker及实际path函数。统一18项调度、原协议前两条已用train输入/15预算/双坐标的主资格、输入舍入/严格阈值fixture、外层收尾与完整原件封存，仍须在运行前冻结。不得读取validation/test/external/targets；原外部结果及320叶law保持封存。任何身份、整体资格、字节、整数、预算、STOP/RNG错误均停止保留首个失败。合成ABI、真实整数核、真实生成路径三个层次分别报告。
