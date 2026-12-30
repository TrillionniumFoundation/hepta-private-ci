# PRICE 严格向外区间资格：独立源审

## 结论与审查范围

对冻结 v2 协议、五份执行源码、完整设计，以及未执行 v1 到 v2 的差异作了只读审查。未发现阻止按该协议开展一次有界资格计算的数学或源码接线问题。这是执行前源审，不预判 79 项控制、31 对不等式、资源门或作业终态通过。

审查者未导入或运行科学模块，未运行边界控制、矩阵内积、GELU 包围、模型前向、HIA 或权重编辑。审查操作仅为读取、JSON 解析、SHA/字节与文本差异核对，以及新增本文件。没有读取新私有样本或重新评估旧实验。

对象是原固定 h1 和捕获 F32 merged parent 参数对应的精确实数模型。全部严格不等式成立也不授予任意 native F32 LoRA 路径、原机器范数门、其他 encoder 表示或真实收益的资格。

## 1. 冻结身份与执行前修订

| 文件 | SHA-256 |
|---|---|
| PROTOCOL.declared.public.json | 74102a343cc5ecfe5ccbfbf451914eac398c9dea53588a1316a2a78205dd1ab3 |
| interval_math.py | 785d3edef76728c2015af7c84afb1834fc43364cfcdafdf527753efac935fdba |
| interval_controls.py | e2e2f3758c54c8218084bf4abe7461873b7817226af312055520bc9034c330cc |
| price_interval_inputs.py | b477b9fd28c25f5f78482958ff0b84c1aaa03877503135b868e51bbacc8db62a |
| qualify_weighted_price.py | 0f16812b662d0d5cfc1c4b776b307bd256de3e196e0837467d9170d26adb6fe9 |
| bounded_io.py | 70154e86fdb28b6ab6fa3f33c529ae51e5ebe5c2a43dd0383912725531c20e3d |
| DESIGN_ZH.md | cafdc2e72d6886552f05b0f2cce4daa3d1c624c810b579a173bfaf948f5f51e2 |
| PREFLIGHT.public.json | 116b46fc36b032ce150ac53af5d6d30eee2c696ec6e79e65741b891e96be6d63 |
| PRE_EXECUTION_AMENDMENT.public.json | d565febe1472b622a88fa8e1118c07c1a41dda2a94b7cd50ba0a5cb0f0c93fc9 |

五源与设计的实际摘要均匹配新协议。入口在加载 helper 前核协议、五源及设计；入口本身也在五源清单中。

根代理在执行前发现 candidate.json 为 219,353 字节，超过原 131,072 字节上限。完整差异显示唯一源码变更是该输入 cap 改为 262,144；输入 SHA、读取后长度/摘要检查、数学、控制、预算、精度及资源未变。原七件文件完整保存在 unexecuted_v1，原协议 SHA 为 373d7c60c159af6703adbb10d35d9013db4e9b312a64d09fd78cb386ed12b308。不是根据失败科学结果改门或重试。PREFLIGHT 为同源元数据和原回执核查，控制及科学执行均为零。

## 2. 输入、类别对与固定预算

输入模块绑定原 weighted v2 源、协议、成功结果和 458 项通过的 BINDING_AUDIT，并核原输入摘要。adapter 精确键集合区分 parent 无 ACT adapter 与 child 有 ACT 因子；原 job 的 ACT 行/列/rank 和两个预算值也被核对。

捕获形状逐项限定为 W1[768,768]、head[1,768]、bias[768]、h1[1,7,768]、child logits[1,7]；dtype 为 F32，字节数必须精确相等。前置元数据列明 69 件捕获共 5,416,832 字节；不是新采集，也不读取完整 base。32 行 row ID 与 PRICE input ID 按原顺序对齐；标签限定为整数 0..6。有限 F32 解码后 max 按候选顺序取首个最大值，正负零并列仍取首项。错误行必须恰为原 31 个索引；没有按新界宽度或结果选择 j。j/y 由原固定文件和确定规则绑定，另输出类别对 canonical SHA。

层/全局预算保留原 JSON 经 binary64 解析后的精确有理数，分别为 5764607523034235/1152921504606846976 和 5764607523034235/2305843009213693952；没有替换成 1/200 与 1/400。范数平方在本阶段以精确整数/有理数计算，这不是对原机器浮点范数比较全部边界的等价性证明。

ACT 只取已有 500,717 字节 packet 中固定 F16 base W2 与 child F32 A/B，核 packet/manifest、原源码/job 和 adapter 因子字节。另回读旧 weighted_full_layer_v2.py（SHA 703c1f3a1ef27f0e79895171bfd276861b2c213e3208ca87bea4b9388d320834）：ACT 预算表达式确为 rank-one F32 B@A 后独立 F32 base 加法。新源码精确 RNE32 模拟 128 个单次乘法和 128 个独立加法，保留该两步计费定义；没有用实数未舍入 BA 偷换开销，也不证明一般 GEMM/FMA/FTZ 或 ACT 推理的机器级等价性。

ACT 固定开销先扣出全局平方预算。R1²/R3²各取相应层平方预算和全局剩余的 min，开方向外包围。原 child 的 W1/head/ACT/global 四个精确门必须通过，剩余和半径平方须严格为正。R1/R3 独立取值形成耦合全局可行域的外矩形，不能宣称同时用满可行。全 768 行及 rank 放宽仅用于排除上界。

## 3. 有限扰动界与端点方向

参考 a_j=W1 x_j+b、a_y=W1 x_y+b，h=g(a)，g 为实数 exact GELU。任意有限 D 对两个坐标产生 s/t；两个 GELU 增量之差可拆成固定增量下改变基点、固定基点下改变增量，界为 L1|s−t|+L2|a_j−a_y||t|；交换 j/y 后取较小输入范数。这是有限扰动恒等分解，没有丢弃二阶项。

Frobenius 界和 Cauchy–Schwarz 给出：

- Cu=min{L1(n_j+n_y), L1||x_j−x_y||+L2||a_j−a_y||∞ min(n_j,n_y)}。
- Cw=min{L1||w||(n_j+n_y), L1||w||||x_j−x_y||+L2||w⊙(a_j−a_y)||2 min(n_j,n_y)}。
- U=R1 Cw+R3||h_j−h_y||2+R1 R3 Cu。

源码 weighted_da 在 Q447 精确形成 w_i(a_ji−a_yi) 后求范数，符合加权项。可变 head 与 W1 的交叉项保留 Cu，不能替换成固定 w 的 Cw。三个非负项均以上端形成最终变化上界。

margin 每坐标按 w 正负选择 h 差端点，整数累加后由 Q149×Q128 转回 Q128，分别 floor/ceil。remaining.lower=margin.lower−U.upper，故 remaining.lower>0 的唯一排除条件方向正确。等号、负值或宽区间只表示该界未排除，不表示存在可达或有效编辑。

## 4. 严格常量与非线性包围

Q149 对有限 F16/F32 的解码正确，拒绝 NaN/Inf。W1 与 x 的内积在 Q298 精确累加，bias 左移 149 位后相加，不使用浮点 dot。signed zero 在实数域合并为零，不影响范数或首项并列规则。

Q128 的负数 floor/ceil、四端点乘法、带符号有理缩放及减法方向正确。min 的两个端点分别取 min 可包围两个被包围标量的最小值。sqrt_rational 用 isqrt(floor(n S²/d)) 后精确平方核验，完全平方同端点，否则上端加一，零和极小数均覆盖。interval_norm 以每坐标最大绝对端点形成安全上界。

Machin 负系数的端点交换正确；40 项 atan(1/5)、12 项 atan(1/239) 的下一项构成交替级数包围。反向包围 1/(2π) 再用整数平方根得到正态系数。g′ 极值在 ±√2，有限积分与 exp 的有理上界支持 L1=113/100；g″=(2−x²)φ(x) 的全域绝对上界 sqrt(2/π) 支持 L2=4/5。新有理常量不等于旧 binary64 常量逐位值，设计已区分。

0<t<8 时，偶数 N=128 的 exp Taylor 点态余项为负、绝对值不超过下一项，逐点积分得 P128−A129≤I≤P128；无需前几项幅值从起点递减。正项递推、交替累加、扣余项及与 I≥0 相交都向外舍入。g(t)=t/2+t c I(t) 包围正 t，负 t 用 g(−t)=g(t)−t；没有假设 GELU 全局单调。

t≥8 时 Mills 界给 tΦ(−t)≤φ(t)≤φ(8)。e² 前五项和为 7、后项为正，且 c<1/2，故 δ=1/(2·7^16) 为安全尾界。±8 分支由原精确 dyadic 决定，正侧 [t−δ,t]、负侧 [−δ,0]，零精确返回零。负端点、±8 边界和极小非零数的方向一致。

round_f32 的正有限编码二分、相邻距离和偶数 LSB 规则覆盖次正规/正规边界；最大有限值的半 ULP 溢出阈值也精确比较。该函数仅用于固定 ACT 两步计费，不扩展为整个 native 计算的舍入证明。

## 5. 控制、计数、资源与失败

控制静态计数为 40 个乘法/缩放、8 个 sqrt、10 个 F32 RNE、10 个 IEEE 解码、11 个 GELU 包围，共 79。GELU 控制由独立 Fraction 递推生成有限 Taylor/余项有理端点，检查 Q128 区间包含其端点；验证的是已审公式的舍入实现，不是调用另一近似 erf 当真值。本审查未执行控制。

31×2×768=47,616 个精确 768 项内积，对应 36,569,088 次整数乘法及 47,616 个标量 GELU 包围。每个多项式分支 129 次正项递推，最多 6,142,464 次。常量、范数、ACT 计费、控制和摘要另计。零模型模块调用不表示零实质运算。

helper 读取实际 self-cgroup，检查 memory.max/peak/events、CPU quota、nice 与单 CPU affinity。合同是 512 MiB、CPU 100%、nice≥15、180 秒、一次任务。初始 ML 模块检查和 Python socket audit hook 仅限定此固定代码路径，不是任意 native 代码的系统级隔离保证。实际 peak/OOM/耗时与 durable 终态仍须由执行回执给出；本源审不保证时限内完成。

输出目录与 result/progress create-only，逐对落进度，结束后重核输入摘要。失败保留状态、已完成记录和异常；外层须保留 JSON 写出前的异常、超时、强杀终态。没有依结果改变精度、阶数、常量、数据、预算或资源的重试分支。

PASS_STRICT_REAL_BOUND_EVALUATION 只表示完整通过计算/资源门，不能自动等同 31 对均排除。必须另外看 strictly_excluded_pairs、inconclusive_pairs、all_original_31_wrong_pairs_excluded。只有全部 31 个余量严格为正才可说该实数外包络内最多 1/32 正确，不能说每个候选恰为 1/32，也不能将历史已见 TRAIN 说成独立泛化数据。

## 6. 解释边界与后续

未覆盖任意 native F32/LoRA 合并方式、乘加次序、原机器范数门全域边界、native GELU 舍入、其他因子分解、其他 encoder 或新鲜 CPU h1。旧三行 CPU 前向的新 h1 不在本缓存定义内。没有新候选、训练、ACT 真值检验、NDU/收益评估或生产资格。

后续仅需读取该次原结果和终态，核源/协议身份、控制及工作计数、逐行整数判据与资源。本审查没有要求增加实验或新的 bound family。
