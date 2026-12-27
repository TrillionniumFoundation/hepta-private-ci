# Binary64 原生有限算术：独立参考与静态证明

状态：仅准备与静审。此文不是运行回执；写入本稿时没有执行新 oracle、Core、native、模型或训练。参考使用精确 Fraction 与有限编码格点，HIA 使用整数 shift/jam 与两 limb 乘法；两条算法路径分开。

## 1. 固定对象与外部接口

审阅 HIA 生成器 BUILD_HIA.py，16108 B，SHA256 5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5；其已生成 PRIMITIVES.hia，25241 B，SHA256 1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2。新参考沿用旧 RN32 参考的独立格点思想，但没有调用旧参考或复制 HIA 的移位算法。旧 REFERENCE.py 来源 SHA256 为 d5b32690077c7df4d75781dbd2e10fb667a5c6cf5a99d3021291679e6309fd95，旧证明为 7446cee8e2f35ac266a9307b9eae4b402d614d300711713a8d96df4a2fa88959。

| 函数 | 输入 readbuf | 输出 mutbuf | 返回 |
|---|---:|---:|---|
| f64_add_rne | 16 B，两个 little-endian u64 | 8 B | u32 status |
| f64_mul_rne | 16 B，两个 little-endian u64 | 8 B | u32 status |
| f64_dot53_rne | 848 B，前 53 个 x，后 53 个 w | 8 B | u32 status |

status 0 成功；1 本次实际执行的算子遇到非有限输入；2 本次实际执行的算子 RN 到无穷；3 任一 buffer 长度不合。内部保留 NaN word 0x7ff8000000000001、...0002 传递状态 1、2，参考另用 ...0003 表示 extent 错误。这些保留 word 如果来自外部输入，同其他非有限 word 一样属于 status 1，不能被调用者当作已认证内部结果。

所有 entry 先查 extent。dot 按项执行 mul_i，成功后 add_i，成功后才读取下一项；不是预扫描全部输入。因此第 0 项溢出而第 52 项是 NaN，返回 2。参考明确保留该顺序。

调用数据只传 bytes_hex；ORACLE.json 可以由 Python 保存大整数 word，不能经 JavaScript Number 再序列化假称无损。资格中 readbuf/mutbuf 是独立实参；不由此证明任意跨 buffer 别名的外部 ABI 使用。

## 2. 精确二进制格点与参考独立性

设符号 s，指数域 E，尾数字段 F。有限 word 的绝对值为 E=0 时 F·2^(-1074)，否则 (2^52+F)·2^(E−1075)。非负有限编码从 0 到 0x7fefffffffffffff 严格递增对应数值。REFERENCE.round_exact 在此格点二分定位相邻点，再用精确 Fraction 比较距离，最多 63 次二分比较。没有 host float cast、libm、NumPy、shift/jam 模拟或 HIA 结果参与答案。

相邻编码 word 最低 bit 与有效 significand 的奇偶一致，包含幂次跃迁及次正规/正规交界。距离相等选偶 word 即 ties-to-even。最小次正规的一半 2^(-1075) 舍入到带原符号的零；3·2^(-1075) 舍入到第二个次正规。更深乘法下溢同样由 exact Fraction 覆盖。

最大有限值是 2^1024−2^971。下一个扩展格式点是 2^1024，中点为 2^1024−2^970=max_finite+2^970。到达中点时较高 significand 为偶，RN 到无穷，返回 2；低于中点但高于 max_finite 返回 max_finite。负数按绝对值同样处理；overflow status 不保存无穷符号，因为外部没有写结果。

参考 add 用精确和；精确零仅在两输入均 −0 时给 −0，其余抵消给 +0。参考 mul 用精确乘积和 xor 符号，包含舍入为零的符号。dot 初始 +0，逐项分别 RN 乘/加，不能替换为 exact sum 后一次 RN 或 FMA。

## 3. Shr-jam 的确定含义

对非负整数 n，J_0(n)=n；d>0 时，J_d(n) 是 floor(n/2^d) 的 bit0 与“被移走的任一 bit 非零”做 OR。d≥64 且 n 是 u64 时为 [n≠0]。生成器分 d=0、0<d<64、d≥64 三路径，绝不执行 count=64 的硬件移位或依赖 masked count。

有 J_r(J_t(n))=J_(r+t)(n)：先后丢弃 bit 的并集等于一次丢弃集合。此恒等式保证乘法归一化后再下溢不会形成双重 RN；jam 本身不是 nearest rounding。

若移位后精确实数 X 有被丢弃部分，对应 jam 整数 J 为奇数，且 X 位于 (J−1,J) 或 (J,J+1) 的一个开区间。这不能被误称为精确半点。


## 4. 加法对齐、抵消与左归一化

先按有限 word 绝对值编码选 hi≥lo。指数 E=0 以有效指数 1 解码；mantissa m<2^53，扩展 m<<3<2^56。h 是大数扩展 mantissa，l 是小数按指数差 d jam 后值。h≥l，所以即使 select 两边都构造，checked h−l 不下溢；h+l<2^57，不溢出。异号精确抵消设 +0，两个 −0 保留 −0。

抵消必须分两类：

1. 对齐精确：原 mantissa 左移 3 bit，所以 d≤3 必然精确；更大 d 若丢弃位全零也精确。任意次左归一化都是精确操作。
2. 对齐不精确：必有 d≥4，证明只需 d≥2。大数 h≥2^55，小数移位前小于 2^56，d≥2 后小于 2^54，故真差大于 2^54，最多左移一次。实际 d≥4 还给更强余量。发生丢弃时大数有效指数至少 5，左移一次不会进入深次正规区。

不精确时 h 为偶、l 为奇，D=h−l 为奇数，真差在 (D−1,D) 或 (D,D+1)。无左移时 RN 半点为扩展单位 4 mod 8，左移一次后以移前尺度看半点为 2 mod 4，都是偶整数。上述开区间不能跨过或包含相邻偶半点，jam 保留正确低/高/精确半点分类。不能推广成“任何 sticky 值都可任意左移”。

同号加法无多次左移；进位右移只用 J_1，半点在移前尺度仍为偶整数。进入 E=1 的次正规加法精确落在最小次正规格点上，停止左移再编码正确。

## 5. 53×53 精确乘积与 u64 范围

非零输入归一 mantissa 到 [2^52,2^53)，同时降低有效指数。最小次正规最多左移 52 次，有效指数最低 −51，最高 2046。

令 ma=a0+2^32 a1、mb=b0+2^32 b1，其中 a0,b0<2^32，a1,b1<2^21。四部分积满足 p00<2^64，p01,p10<2^53，p11<2^42。cross=p01+p10<2^54；middle=(p00>>32)+(cross mod 2^32)<2^33。定义：

    lo=(p00 mod 2^32) OR ((middle mod 2^32)<<32)
    hi=p11+(cross>>32)+(middle>>32)

展开基数 2^32 进位得 P=ma·mb=lo+2^64 hi。每个 checked 部分积/add 都小于 2^64，lo 两位域不重叠。hi 由非负项相加，不存在先溢出再抵消；P<2^106，故 hi<2^42。实际 HIA v343…v362 保留 middle 高 carry，顺序与此式一致。

P∈[2^104,2^106)。hi≥2^41 等价 P≥2^105，选 d=50，否则 d=49。组合 (hi<<(64−d)) OR (lo>>d) 等于 floor(P/2^d)，两字段不重叠，值在 [2^55,2^56)。d=49 时 hi<2^41，d=50 时 hi<2^42，对应左移 15/14 均小于 2^56。再 OR lo 低 d bit 的非零指示即 J_d(P)。mask 的 d49/50 不触及 u64 移位边界。

送给 round_pack 的指数 ea+eb−1023+[P≥2^105] 范围 [−1125,3070]，满足预置 [−1200,3200] 前门。范围包含最终 overflow 的有限输入，不能只按有限输出限制中间指数。

## 6. Round-pack 与单次最终 RN

扩展 mantissa 数值尺度为 m·2^(e−1078)，保留 3 guard 位。入口 m<2^57；加法最多一次进位右移，乘法 m 已在 [2^55,2^56)。精确抵消可反复左移，但只在 m<2^55 且 e>1 时循环，每次结果<2^56。

e<1 时用 J_(1−e) 并置 e=1。乘法先 J_d(P) 再此 jam 等于 J_(d+1−e)(P)，此前没有 RN，所以深次正规仍只最终一次舍入。

最终 q=m>>3、r=m&7；r>4 或 r=4 且 q 奇时加 1。sticky=1 不会把严格越过半点误作 r=4；r=4 且 sticky=0 时更低位确实全零。q≤2^53，carry 后右移并增指数，无 u64 溢出。e=1 且 q<2^52 为次正规，包括 signed zero；q=2^52 正好为最小正规。

e≥2047 返回 overflow。e=2046 的最高 mantissa 到中点时 q 进位使 e=2047，正好是 §2 的阈值。远大于中点的有限输入乘积同样拒绝，不写无穷输出。

以上证明针对 add/mul 送入 round_pack 的不变量，不能宣称内部 round_pack 接受域的任意三元组都有同一已证外部语义。


## 7. Dot53、错误原子性与执行顺序

dot 每项先载入 x_i,w_i，乘积成功才相加，最多 53 次 mul 与 53 次 add。索引 0…52 给 x 偏移 0…416、w 偏移 424…840，最后一字节≤847。extent=848 时读取有界。accumulator 每步为有限 word，或立即进入 error 返回。

所有 export 的 output store 只出现在 success/done 块，计算与错误检查已经全部完成。成功输出写 0…7，output extent 已为 8，不会在正确长度路径写一半才因边界 trap 失败。extent/nonfinite/overflow 路径没有 store，保留 marker 全部原字节。readbuf 没有 store 指令；资格中两 buffer 独立，逐条核 readbuf 长度/hash。

dot 不等于数学内积的一次 RN、FMA、树形归约、任意 BLAS 实现、Torch 当前 backend 或重排函数。原语正确不证明现有 53 维头的 Python/Numpy 算序相同；接线必须显式选择左折叠合同，或另证实际算序。

## 8. 480 个预声明 fixture 与计数边界

add 203：64 edge +64 rounding +64 固定 LCG finite +4 extent +6 nonfinite +1 extent 优先级。
multiply 202：192 finite +4 extent +6 nonfinite。
dot53 75：16 directed +32 dense moderate +8 underflow +8 wide paired +4 extent +6 late nonfinite +1 first-overflow 优先级。

合计 448 个有限输入数值 body（192+192+64）与 32 个合同 guard。finite body 可产生 overflow，不能写成全部成功。13 个 extent/extent-priority guard 不进入 scalar arithmetic；18 个 nonfinite guard 归入 status1；额外 dot first-overflow guard 为 status2。dot 首错会减少实际 mul/add 数，须从保存 trace 分别统计。

finite body 的 scalar RN 调用上限为 384+64·106=7168。计全部 guard 的 scalar function 调用上限为 396+64·106+6·105+1=7811；其中非有限/溢出前门未必进入 round_exact。静态上限不是实测计数。每次 round_exact 二分最多 63 次精确比较；错误、零、max 超区间可提前返回。

LCG 是固定常数的确定整数展开，不读熵、不训练，不用模型或标签选例。同数值可出现在不同语义 case，但 id 预先唯一。菜单不是穷举 2^128 输入组合；有限例通过须与静态论证合用，不能代替证明。

## 9. 后续误差连接与未覆盖范围

若读出把实际 F64 word 按本 dot53 合同执行，可用保存的 rounded-product/rounded-sum 与精确值之差做后验误差证据，或在无溢出前提下用带渐进下溢项的递推。每步 RN 满足 |RN(z)−z|≤u|z|+2^(-1075)，u=2^(-53)。必须计每次乘法/加法与实际中间值；不能默认最终两个 logits 的相减精确。如果仅把两个保存 word 解释成 Fraction 再相减，得到的是精确 word 差，应另标为代数操作。

本准备没有实测证明 HIA 解析/编译成功、Core/native 一致、实际 ABI 错误 metadata、生产 replacement/quality transaction、模型质量/收益、原三预算或旧 159 头泛化。正式资格须冻结 reference、cases、generator、HIA、driver、依赖与 protocol，保存预期、trace、实际双 buffer、失败前缀。源证明接受的通用整数/borrowed-buffer 语义也由 HIA 平台合同提供，不能把纯静审写成该平台执行证明。
