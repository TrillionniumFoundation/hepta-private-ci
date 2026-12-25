# 96 字段 raw-F64 校验、定点转换与 actor 点积：最小融合候选设计

**状态：只读研究后形成的设计草稿，不是已执行或已冻结的资格协议。** 本文没有新编译、模型调用、案例枚举、参数解码或性能测量；现有 scalar、18 actor、量化格式和原始结果不变。相关固定文件的当前字节身份列于 `SOURCE_IDENTITIES.json`。

## 1. 推荐的最小实现边界

生产候选入口使用一个新的明确名称，例如 `ndu_raw_f64_actor96x3`：输入 768B、输出 24B、完整 packed-u64 ABI 返回。输入含 96 个 little-endian binary64 原始位，输出是三个 signed i64 点积。不能复用旧 `ndu_quantized_dot96x3` 的同名入口，因为它的同样 768B 输入实际解释为 96 个已经量化的 i64；长度相同不代表格式兼容。

采用现有固定 Hepta a2bc7、已实际通过的 scalar RNE 操作序列及 profile-specific checked dot。新 codegen 从完整 prepared-profile SHA 绑定 arm、s/t、共同分母 D、所有整数权重和 bias、输入界、累加界、严格动作阈值；格式不重选，不读 validation 来调尺度。先针对现有 18 retained profiles，实际 s 为 20/24；新联合训练 actor 的新权重不能继承这些 profile 身份和运行资格，必须另做 weight-only preparation 与资格。

建议同一资格批次保留一个**资格专用的 96 输出诊断入口**，输出 768B 的全部 q，便于逐字段确认接线、offset、符号和舍入。生产只调用融合入口。两入口复用同一冻结的字段验证／RNE codegen 模板；诊断入口不是额外的部署调用，不应混入生产 MAC 或隐去其资格开销。按当前格式可按三 arm × 两 s 共享诊断资产，融合产物仍逐个绑定 18 profiles。

这比只比较三个最终分数更容易审查：某个字段转换错误可能落在特定权重的零空间中，分数相等不能单独验证全部 96 个中间整数。已有标量资格证明的是单个元素实现，整向量的新接线仍需自己的证据。

## 2. 必须精确匹配的字段域

以下输入已经经过原路径的 arm 可见性处理；新 native 校验不得悄悄把非法非零字段清零。首次集成继续保留原 Python 特征构造和 arm 消融，不改变原神经输出。

| 维度 | confidence | state | blind |
|---|---|---|---|
| 0:16，encoder h | [-1,1] | [-1,1] | 全零 |
| 16:26，token | 0/1，恰好一个 1 | 0/1，恰好一个 1 | 全零，不要求一个 1 |
| 26:90，图像 | [0,1] | [0,1] | 全零 |
| 90:92，used | 每项 0/1，至多一个 1 | 同左 | 同左 |
| 92，remaining | 任意有限值属于上层输入域；native 快域 [-1024,1024] | 同左 | 同左 |
| 93:96，confidence diagnostics | [0,1] | 全零 | 全零 |

任意维度的 NaN/inf，包括应该被消融为零的字段，都必须拒绝。浮点负零在原 `visible_input` 中等于零，故所有零谓词须识别 `magnitude_bits==0`，不能只认全零 u64。正一只认 `0x3ff0000000000000`。不能新增 `p_current<=p_max` 等当前接口未要求的关联条件，也不能笼统假设所有字段绝对值 ≤1。

r 的校验不能假设 budget≤18000，不能因微型模型已观测的路径值为正就拒绝负 r。上层当前允许 physical 和 virtual18k 坐标，均以 18000 为固定单位；真正 ledger 一致性仍由原 guard 验证。

## 3. 拒绝顺序是新接线的重点

原 `quantization.visible_input` 是：检查 arm/长度 → 全部有限 → 逐字段界（跳过 92）→ used 离散性和至多一次 → 非 blind 的 one-hot；`quantize_input` 在这些都通过后才将有限的 |r|>1024 返回为快域外。不能把这些检查合成“遇到第一个坏 lane 就返回”的不同优先级。

建议为新入口预声明以下顺序与 Core 状态，最终数字须在写实现前由 root 审定：

1. 沿用固定 borrowed ABI 的 extent/null/alias 高位状态；禁止伪造指针。
2. Core input 长度 10，随后 output 长度 11。
3. 全 96 项非有限检查：12。后面的 NaN 必须优先于前面的有限字段越界。
4. 逐字段连续域／被消融字段为零：13；92 暂不检查快域。
5. used 两项为 0/1 且不同时为 1：14。
6. 非 blind 的 token 十项为 0/1、恰好一个 1：15；blind 跳过这一项，其前 90 项已在第 4 项判零。
7. 有限 r 的快域判定：16；这是可识别的“无需执行整数 dot，进入 F64 路径”，不是任意 native 错误的通用回退。
8. 全部通过后才进入 96 次 RNE 与三个 checked 点积，最后统一写出；成功为完整 u64 零。

例如，“第 26 项负值且第 95 项 NaN”应先得非有限；“token=0.5 且 used=[1,1]”应先得 used 错误；“非法 one-hot 且 r 极大但有限”必须拒绝 one-hot，不能把它当作合法 F64 回退。上述混合错误应成为独立预声明 fixture。

这组低位状态属于**新命名入口**。它不能与旧整数 dot 的 12（整数 box 越界），或 scalar 的 13（标量幅值越界）无标识地混用。

## 4. 位谓词、RNE 和整数等价性

全有限后，h 的 [-1,1] 用 magnitude bits 与正一位模式比较；非负 [0,1] 用“零，或正符号且幅值≤1”；被消融字段只允许 magnitude bits=0。one-hot 与 used 的离散谓词只用零／正一位模式。one-hot 计数最多 10，用 checked 无号加法即可；Core 的 bool 不直接 int.cast，须使用已支持的分支或安全常量 select。

每个已校验字段按原 scalar 公式计算 q=RNE(2^s x)：E=0 直接零；正规数 M=2^52+F，r=1075−s−E。域内 s≤28、|x|≤1024 保证 r≥14。必须用 CFG 先分出 r≥54 的零分支，只有 14≤r≤53 才移位、比较余数／半格／商奇偶。不要把 select 当作非法移位的短路。负幅值先 checked 转 i64，再 neg；零归一为整数零。

诊断入口逐 q 与独立 Fraction 参照、固定 Python formatter 比较。融合入口的三个结果必须逐位等于相同 q 输入旧已资格 integer dot 的结果，并符合 profile 的绝对界。RNE 不变意味着 q 不变；每列的整数 i 顺序相同，交错计算三列也不改变精确整数和。

令 Q_i 为 profile 的输入绝对上界，A_ij/c_j 为其整数权重/bias。既有边界

`H_j = |c_j| + Σ_i Q_i |A_ij| ≤ 2^62−1`

继续约束每个乘积、每个前缀和与最终分数，分数差不超过 2^63−2。不得改成更小的经验输入界来放行不合格 profile。共同 D 和 `floor(D(E_a+E_k))+1` 阈值也不改变：gap 等于这个整数接受阈值应接受；gap 等于原实数误差界才不能接受。

## 5. 不写出部分结果的实现约束

诊断入口必须在所有字段通过、所有 96 个 q 已算完后才开始任何 output store。融合入口必须在所有字段通过、全部 96×3 checked 算术结束后才写三个 score。预声明拒绝路径没有 store；未知状态、异常或 abort 是失败，不以“已有部分结果”返回成功或回退。

可复用旧 kernel 已实际使用的“大量 SSA block 参数”方式承接 q；或者融合路径在全域验证后，以私有不可变输入为前提重新逐项读取、转换并更新仅三个累加器，最终只 store 三次。后者可避免携带长向量状态，但需要在 ABI 文档明确输入在调用期间不变。不得为了省状态而把 q 暂存在用户 output 中，再在后续发现非法字段时返回拒绝。

原 scalar 和旧 integer kernel 保持字节不变；新 codegen 应引用其既有操作合同，新增文件实现组合。当前不能预先保证多 lane Core 的构建体积、寄存器分配或代码缓存行为，必须保存实际产物和失败，不能据此先写加速结论。

## 6. 最小 caller 变更与完整费用

首次融合建议继续保留一次原 `visible_input` 及既有 `liability_menu`、coordinate/ledger 检查，随后将已构造 raw F64 转成当前调用独占的、连续且 little-endian 的 96 项缓冲区。它们保证与旧 guard 的上层错误顺序及物理账本一致；native 的完整域检查同时通过专门 fixture 独立资格。

这样首次只消除旧 `quantize_input` 内的第二次 visible-input 遍历、96 项 Python ldexp/round 列表和 `<96q` packing，改为一个 raw-F64 native call；不是已经移除了所有 Python validation。若先做 native dot 再检查 ledger，非法账本可能已经耗费 288 MAC；若提前移动 ledger 检查，又可能改变非法输入的错误优先级。两者都不应在“优化”中悄悄发生。把 ledger 也迁入 native 属于后继控制 ABI 设计。

自有输入复制、dtype/stride/endianness 校验、FFI、位转换、域检查和严格动作判据均为实际非 Linear 工作，单独计时。避免逐 float struct.pack；不能把新内存复制或验证称为零开销。源、输出必须是独立且活到返回的分配，不将任意 ndarray 地址当作无条件安全借用。

| 新融合返回／控制分支 | 已确认的政策 Linear MAC | 其它处理 |
|---|---:|---|
| 整数 dot 完成，严格动作条件通过 | 288 | bit/validation/FFI/guard 另计 |
| dot 完成但 margin 不足，原 F64 回退完成 | 576 | 保留原回退概率与计时 |
| 16，合法有限输入的 r 在快域外 | F64 完成后 288 | native 只校验、不执行整数 dot；额外开销仍记录 |
| 已声明输入拒绝 | 没有进入整数 dot | 调用失败，不能随意 F64 回退 |
| 未知 native 状态／异常／abort | 完成状态未知 | 保存 attempted/unknown，不重试、不静默回退 |

DECISION_RESERVE=576、admission 6368、实际 288/576 扣账及下一状态 r 保持原合同；不要因为转换迁入 HIA 就降低 STOP 责任或换成 288 的旧菜单。严格判据仍只针对 exact-real linear argmax，不因此成为对旧 rounded-softmax 全域等同的证明。相同 q／score／菜单／fallback 可以支持与**既有 guarded policy**的条件等价，这与旧 softmax 是否总同动作是两个命题。

## 7. 后继资格与性能门

正式编译前应另写并冻结：新 source/profile closure、诊断和融合 ABI、完整状态优先级 fixture、所有权 wrapper、固定数量及首失败停止规则。本设计没有提前生成任何 fixture，也没有给未枚举的计划伪造执行次数。

资格至少覆盖三 arm 的全字段边界、±0、one-hot 十个位置、used 三种合法状态、全部拒绝优先级组合、r 的 ±1024 及相邻位／大有限值、被消融字段的非零和非有限，以及自有 buffer 的长度/null/alias/guards。诊断 q 逐字段比较，融合三 score 逐位比较；所有拒绝验证完整分配不变。复用已经保存的 scalar/旧 actor 终态作前置，不重新运行它们来凑新的通过次数。

新实际单路径资格使用已规定的旧训练输入，不读新的 test/external；保持权重、坐标、预算、RNG、菜单及费用，逐路径比较 token/image/route/真实 MAC/共同决策字段，显式排除必然不同的 backend 身份、计时和新日志字段。若 q/score/action 的组合等价成立，才可用相同生成器与 RNG 的状态递推说明整路径条件等价；实际实现仍需对照。

性能另立预声明协议，至少包含旧 F64 softmax、相同 F64 dot 后直接 logits argmax、现有 Python 转换＋integer HIA、以及新融合调用。只有同机交错、相同实际输入／路径、完整 caller 窗口和载荷核验，才能归因任何速度差异。新融合可能因多字段检查、代码体积或复制开销仍然更慢；该结果必须原样保留。
