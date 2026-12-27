# F32 原始词到 Q24 输入：逐位规范、误差与布局前件

## 1. 本稿的范围

本稿给出一个可逐位审查的输入转换候选，将**已选定的 binary32 张量**接到现有 Q24 multimodal stem。它不修改已发布 bridge，不修改原 stem 或 CellHead 的整数除法，不选择自然模型、投影权重或 Encoder，也不声称任何模型兼容或测试已经通过。配套 f32_word_to_q24_reference.rs 是未集成、未编译、未执行的参考源码。

静态来源固定为 main beab161a409ec0c621d016065c632a7af905cae3 的原始 [stem][stem]、[shared Encoder owner][owner] 和 [CellHead][head]。Root 已报告三文件 bridge 发布于 aeef87d64aee3aa00d23697c81de41dad00dd40b；本稿没有另行读取该提交，不把此报告写成本人的远端复核。原 bridge 仍无 Rust 测试实际结果。

候选配置固定为：Q=2^24，输入尺度 S=1；有限输入 x∈[-8,8]；q=RNE(Qx)，RNE 表示最近整数、恰好半数时取偶数。超域拒绝在舍入之前发生。不做饱和、按批次缩放、重新归一化或遇错换模型。需要其他尺度时，应另立精确配置和误差分析，不能在当前转换器内静默改变语义。

## 2. 原始词、字节序与失败口径

输入单位是一个 u32 原始词，而不是经 JSON 十进制重编码的浮点数。若上游原件声明 little-endian，字节调用层先用 u32::from_le_bytes 组成原词；这项字节序约定必须由输入格式显式给出，不能依赖宿主端序。这里没有把一种原件的 byte layout 默认推广给所有模型。

以 s∈{0,1}、e∈[0,255]、f∈[0,2^23-1] 表示 sign、8 位 exponent、23 位 fraction。本文选择的 binary32 数值定义是：

\[
x=(-1)^s f\,2^{-149}\quad(e=0),\qquad
x=(-1)^s(2^{23}+f)\,2^{e-150}\quad(1\le e\le254).
\]

e=255 一律拒绝，包括任何符号的 infinity 和任何 payload 的 NaN。有限原始幅值位大于 0x41000000 即 |x|>8，一律拒绝。+0 与 -0 都映射为 q=0；要保留二者原始来源差别，必须另存原字节及其身份，不能从整数零恢复符号位。

批次调用者须先固定完整形状、模态 ID、每个张量的选取规则与行序，并报告失败的精确模态、坐标和原词。不能因为某行转换失败就删行补样；也不能把失败行当作“缺失模态”。本稿只规定转换错误，不替换原 stem 的 NoModalitiesPresent、宽度、范围或摘要检查。

## 3. 不使用浮点运算的逐位算法

对 normal 值令 M=2^23+f，则

\[
Q|x|=M\,2^{e-126}.
\]

先执行第 2 节的 finite 与范围检查，再分支：

1. e=0：最大 subnormal 的 Q|x|<2^-102<1/2，所以结果为零。
2. e≥126：返回 M 左移 e-126 位，再恢复符号。范围门使 e≤130，左移最多 4 位；e=130 时只有 M=2^23 被接受。
3. 1≤e<126：令 k=126-e。若 k≥25，则 M<2^24≤2^(k-1)，严格小于半 tick，返回零。
4. 否则 k∈[1,24]。令 u=floor(M/2^k)，r=M mod 2^k，h=2^(k-1)。当 r>h，或 r=h 且 u 为奇数时返回 u+1；其余返回 u。最后恢复符号。

第 4 步正是正数 nearest-ties-even。最近偶数舍入关于零对称，故先舍入幅值再恢复符号也得到负数的相同规则。k=24、M=2^23 的半 tick 特例必须返回 0；不能把所有半 tick 都向远离零取整。

配套源码只使用 u32 位操作及加减、比较，最后转换成 i64 并加符号；没有 F32/F64 运算、除法、libm、动态分配或 unsafe。它不依赖宿主浮点舍入模式，也不把浮点异常标志当输入验证。

**位宽证明。** M<2^24；非负返回码≤8Q=2^27。左移分支的最大移位是 4，域内最大实际结果是 2^27；右移分支的移位为 1..24，floor+1≤2^23。所有 u32 中间量均可表示；负号在 i64 中施加，不会对 unsigned 值取负或触及 i64::MIN。此证明只针对所附固定算法，不能由最终小输出推断任意改写的中间算术安全。

以下是解析边界值，**未作为执行结果**：

| 原始词 | 精确值/类别 | 规定结果 |
|---|---|---|
| 0x00000000、0x80000000 | 两种零 | 0，原字节身份另存 |
| 0x00000001 | 最小 positive subnormal | 0 |
| 0x33000000 | 2^-25，Qx=1/2 | 0 |
| 0x33c00000、0xb3c00000 | ±3·2^-25，Qx=±3/2 | ±2 |
| 0x34200000 | 5·2^-25，Qx=5/2 | 2 |
| 0x41000000、0xc1000000 | ±8 | ±2^27 |
| 0x41000001 | 刚超过 +8 的有限值 | OutOfRange |
| 0x7f800000、0x7fc00000 | infinity、一个 NaN | NonFinite |

## 4. 输入量化误差

**命题 1。** 对每个被接受的原始词，令 \(\widehat x=q/Q\)，则

\[
|\widehat x-x|\le\frac1{2Q}=2^{-25}.
\]

证明：最近整数距离至多 1/2；除以正数 Q 即得。半 tick 可能取到等号，不能统一写成严格小于。量化边界 ±8 本身是格点，不需要裁剪。

对 m 维被接受向量：

\[
\|\widehat x-x\|_\infty\le2^{-25},\quad
\|\widehat x-x\|_1\le m2^{-25},\quad
\|\widehat x-x\|_2^2\le m2^{-50}.
\]

这是相对于**原件中实际表示的 F32 数值**的界。若要比较理想模型实数输出 x*，必须另外给出每坐标 |x-x*|≤ε_i，于是 |q_i/Q-x_i*|≤2^-25+ε_i。本稿没有提供模型、kernel、归一化或数据误差 ε_i。

即使 x 已被上游声明为单位向量，量化后也不保证精确单位范数。若 ||x||_2≤U，令 δ=√m/(2Q)，则
\[
\big|\|\widehat x\|_2^2-\|x\|_2^2\big|\le2U\delta+\delta^2.
\]
不能为“恢复范数”再做未冻结的归一化，并继续沿用当前误差或摘要。

## 5. 原 stem/head 的截断算术不能偷换为 RNE

原 stem 与 CellHead 都累加 checked i128 整数，再用 checked_div(Q) 做**向零截断**，并独立执行输出范围检查。[stem][stem] [head][head] 本候选仅规定输入 F32→Q24 的舍入；不改这两个原核，不声称它们内部已经采用 nearest-ties-even。

固定某个原始合法仿射行，整数权重 W_i、偏置 B，对应 w_i=W_i/Q、b=B/Q。原实现返回

\[
A=\operatorname{trunc}_0\!\left(\frac{BQ+\sum_iW_iq_i}{Q}\right),\qquad a=A/Q.
\]

令同一组**已经量化的参数**作用于原 F32 输入的实数仿射值为
\(a_*=b+\sum_iw_ix_i\)。如果中间整数精确、原 checked arithmetic 未报错且该行被原输出门接受，则

\[
|a-a_*|<\frac1Q+\frac{\|w\|_1}{2Q}.
\tag{1}
\]

证明：向零截断距被截断实数严格小于 1 个整数码，归一后贡献 <1/Q；剩余差是 Σw_i(q_i/Q-x_i)，以三角不等式和命题 1 上界。所有参数误差都不在 (1) 中。如果另有未量化参数 w*,b*，须再加
\(\sum_i|w_i-w_i^*||x_i|+|b-b^*|\)。

**中间量不能假设 wrap 后仍正确。** 对当前原核的合法界，|q_i|、|W_i|、|B|≤8Q 且行宽 n≤4096，所以每一步累计绝对值不超过
\[
8Q^2+4096(8Q)^2=2^{51}+2^{66}<2^{67}.
\]
这确实在 signed i128 内；原 checked 运算仍保留。最终值可能违反 ±8 输出门，这时只能报告拒绝，不能裁剪后说 (1) 已证明原 pipeline 成功。

对一般输入坐标误差 ε_i，同样得到 <1/Q+Σ|w_i|ε_i。若后续真实 Encoder 在相关输入集上有已证明的 Lipschitz 界 K，才可把 stem 的误差通过 K 运输；若 driver 输出另有量化/计算误差，也必须加上。当前 SharedEncoderDriver trait 没有给任何 K，因此单行仿射界不是整模型误差界。

对于固定合法动作集，若 action a 的理想分数与任意其他动作 b 的差严格大于 ε_a+ε_b，且部署 selector 只按这些分数的最大值选择，那么所有满足相应误差界的实现仍严格选择 a。没有严格 margin 时，任意小误差都可能改变 tie/argmax。其他 selector 规则、阈值 abstain、状态合法性与风险需分别分析，不能从 (1) 得出全局 NDU 或每输出风险结论。

## 6. 布局必须和已存在 API 精确相接

原 stem 的输出是：按 manifest 中 projector 的顺序拼接各输出，随后按同一顺序追加每个模态的 missing 值；present 为整数 0，absent 为整数 Q。absent 的投影输出也是固定零向量；原位图中 1 表示 absent。模态不能全部 absent。[stem][stem]

布局合同至少固定以下字段，作为模型/driver 的显式外部前件：

| 项目 | 必须明确的内容 |
|---|---|
| 原张量 | 模型/输出接口身份、选定张量名、F32 word layout、维度、row order |
| 模态 | StableId 与输入槽位的显式双射；不按 enum ordinal 猜 |
| 数值配置 | Q=2^24、S=1、finite/±8 门、RNE ties-even、signed-zero 处理 |
| 投影 | 每模态 input/output width、完整 Q24 权重偏置、projector/manifest identity |
| 拼接 | manifest projector 顺序；末尾 mask 的顺序、0/Q 约定 |
| Encoder | 具体 driver 与 encoder artifact 对该有序布局的语义同意 |
| Cell | encoder identity、generation、输出 width、head 参数与期望 feature layout |

目前已审 E64 文档的顺序是 text/image/audio/video，MP1 owner 的枚举顺序是 text/audio/image/video；这只是需要具名映射的具体实例，不构成两者已经接通的证明。本文没有读取 E64 私有原件、运行模型或转换已保存向量。

SharedEncoderOwner 校验 generation、encoder_digest、输入/输出摘要及宽度范围，但没有 expected stem manifest 字段。bridge 保留 stem 与批次来源，不能自动证明任意 stem 都与某个 Encoder 语义兼容。Root 已在 bridge API 文档明确这项调用前件，本稿不新增 profile/error API。[owner][owner]

## 7. 一个实在的尺寸限制：4×768 不能直接冒作现有 dense identity stem

当前原 stem：每模态输入≤4096、输出≤1024、每 projector 权重数 input_width·output_width≤262144；总 Encoder 输入含 masks≤4096。[stem][stem]

因此，**单模态 768→768 的 dense identity 矩阵需要 589824 个权重，超过 262144**。仅检查四模态拼接 4·768+4=3076≤4096 会漏掉这个更早的拒绝条件。本稿不把四个 dense 768 identity projector 记为合法默认配置。

若输入宽固定 768，在当前 dense API 下单 projector 输出宽至多
\[
\left\lfloor262144/768\right\rfloor=341.
\]
四个 341 宽输出加 masks 为 1368，但这只是形状上界；它既没有选定投影权重，也没有证明信息保留或模型质量。需要 lossless identity 或 sparse projector 时，须另做明确 API/实现后继；不能用 F32 量化合同暗中绕过参数门。

转换本身对 N 个选定 F32 坐标恰好逐词处理 N 次。按现有最多 32 模态、每输入≤4096，N≤131072；原词负载≤524288 B，若全部保留 i64 Q24 副本则其值负载≤1048576 B，均不含容器、摘要、投影参数、driver 或输出费用。此处是逻辑计量上界，未测运行时间/峰值内存，也未把它算作免费 Encoder 前置工作。

## 8. 来源链和训练边界

原 canonical_multimodal_source_digest_v1 根据模态 ID 与 **Q24 输入向量**构造，不能把 F32 文件 SHA 塞进该字段替代原算法。[stem][stem] 如需证明 F32→Q24 的具体来源，可在调用记录中保留：

1. 原始 F32 字节完整身份、shape/order 与选定张量接口。
2. 当前转换 profile 身份及逐词成功/失败范围。
3. 转换后完整 Q24 向量身份，以及原 canonical source digest。
4. 原 projector/manifest、stem digest 和 bridge binding digest。

两个不同 F32 原始词可能量化为同一个 q（包括 ±0）。因此 Q24 source digest 不会保留所有 F32 原始区别；新 bridge 对其输入来源的绑定也不会自动恢复那些已丢的信息。以上链条是来源解释，不增加 Owner 调用，不改变现有 digest 域。

量化映射对实数输入几乎处处导数为 0，在阈值处不连续。有限前向误差界不能证明 straight-through estimator 是无偏梯度，也不能证明对原模型参数 θ 的梯度一致性。若 θ 改变 encoder/decoder/law，仍需独立的训练目标、law/pathwise 导数条件和部署误差分析；本稿只解决输入数值语义。

## 9. 可审交付与未完成项

当前交付包含本文、独立逐词 Rust 参考源码，以及 bridge 的类型/接口静态审阅。参考源码没有加入 crate、没有新测试结果；已有 bridge 的四个 fixture 也仍未执行。没有改 main、研究分支、C1 文件、旧 stem/head 或模型权重。

下一步如要真正接原自然张量，首先需 caller 冻结第 6 节布局与合法投影，并选择一个已有具体 driver；随后才能由 Root 决定一次数值资格。不能以当前误差定理替代 F32 原件验证、实际 driver forward、完整费用或原始科学比较。

## 原始源码身份

| 文件 | Git blob | bytes | SHA256 |
|---|---|---:|---|
| multimodal_stem.rs | 624e4fcbd86d3d0b6604015db547d0a416b3afa9 | 21603 | 94806c0e0cc3321089d3b4fb874dab95ac7f8eaa2432646f77d937d84c83c176 |
| shared_encoder.rs | de693d7e60bbee25ce132f63c6c93d643e65f5a7 | 11146 | 95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886 |
| cell_head.rs | 43e2259fd71a000c953cad69b85f024e506de1e3 | 11391 | 1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7 |

[stem]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/multimodal_stem.rs
[owner]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/shared_encoder.rs
[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/cell_head.rs
