# 固定 Q16 / |z|≤256 的 HIA 整数 helper V1

状态：SOURCE_ONLY。只准备原始 hepta.hia.program.v8 JSON、逐分支证明和来源身份；没有 H 查询、Core admission、编译、SMT、VM/native 调用或参数读取。

## 1. 精确合同和当前能力边界

唯一导出 f32_q16_rne_bits(raw:u32)->u32。raw 是 IEEE 754 binary32 原始32位字；令其表示实数 z。

- z 有限且 |z|≤256 时，返回整数 q=RNE(65536·z) 的 u32 二补码。RNE 是最近整数、精确中点取偶数。
- NaN、±Inf 或 |z|>256，返回 0x80000000。
- 合法 q∈[−16777216,16777216]，所以错误码不与合法输出相撞。
- ±0 和非零微小值舍入到整数0都返回 0x00000000；这是整数结果，不保留 F32 负零符号。
- 输出不是 F32 位串，也不是已执行的 Cell 距离/球成员判断。它只完成固定S/B的单字量化。

源码使用 registry 中已有 const、bit.and、unsigned compare、bool.and/or、select、int.add.wrap、int.sub.wrap、checked integer shifts 和 call；所有数据类型只有 u32/bool，两个函数各一块、单返回，只有导出入口调用内部 helper。effects 显式为 ["trap"]，符合 checked shift 的声明要求；下面另证从唯一导出对所有 u32 原始字实际不触发移位越界。

**操作预算与合法 opcode 是两道不同门。** 当前固定 Hepta commit 2c9b23acfc4d25293797acc22221b1cf0e3e443c 的 registry 注册 int.shl.checked / int.shr.checked，但 hia_safe_core.py 的 unsigned scalar-call 白名单不含它们。因此本源码达到64 source/256 expanded/4 functions的数量上限要求，却不能声称符合该完整验证profile、已通过 admission/refinement 或原生可用。没有改白名单、profile、检查器或已部署配置。普通Core语法/registry支持也不自动构成验证器的全输入证明。

## 2. 原始位域到安全内部输入

设 m=raw & 0x7fffffff，符号 negative=(raw≥0x80000000)，界限字 H=0x43800000。正有限 binary32 的幅值字按实数大小递增，H 正好表示256；所有 Inf/NaN 幅值字都大于H。因此 in_domain=(m≤H) 与“有限且绝对值≤256”等价。

入口先计算 bounded_magnitude=select(in_domain,m,0)，再调用 q16_bounded_magnitude。select 不是惰性控制流：即使输入非法也会执行内部函数，但非法路径先被置零，绝不把 e=255 或过大移位数带入 helper。这一前置净化是所有原始32位字都不 trap 的组成部分。

内部接收 0≤m≤H，故 e=m>>23∈[0,135]。f=m & (2^23−1)∈[0,2^23−1]。源码一律令 M=f+2^23，故 2^23≤M<2^24。对正常数这个M是真正有效尾数；对零和次正规数它只是安全代理，必须通过§4的零分支证明，不能当作真实次正规尾数。

对正常数，65536·|z|=M·2^(e−134)。helper 用
u=min(e,134)，n=134−u，r=min(n,25)，l=e−u
将其分成右移舍入和最多一位左移。0≤n≤134，0≤r≤25，l∈{0,1}。

## 3. 精确 ties-to-even

令 d=2^r，a=floor(M/d)，s=M mod d。原Core依次使用右移得到 quotient=a；左移1得到divisor=d；mask=d−1，bit.and 得 remainder=s。这些都是非负整数和2的幂，故余数关系精确：
M=d·a+s，0≤s<d。

然后计算
I = [2s>d] OR ([2s=d] AND [a mod 2=1])，
a_round=a+I。

当 s<d/2，a最近；s>d/2时a+1最近；精确中点时a、a+1距离相同，仅当a奇数才加1，结果为偶数。故 a_round=RNE(M/d)，不是有偏的 half-up，也没有F64或F32中间舍入。若 r=0，则d=1、s=0、I=0。

最终 rounded_magnitude=a_round·2^l。这里没有一般意义下“先舍入再放大等价”的假设：l=1只可能是e=135，且合法域只允许m=H，f=0，M=2^23；此时r=0、原值已是整数，乘2精确得到2^24。其他e都l=0。

## 4. 穷尽指数与非法分支

| 原始情形 | r/l 与结果 | 精确原因 |
|---|---|---|
| m>H，包括任何NaN/Inf及超域有限数 | helper先接收0；最终返回0x80000000 | 不能借最终select掩盖不安全中间移位 |
| e=0，包括±0和全部次正规 | r=25,l=0，输出0 | 实际65536·|z|<2^-110<1/2；代理M<2^24仍令2M<2^25 |
| 正常1≤e≤109 | r=25,l=0，输出0 | 真正n≥25，M/2^n<1/2；饱和到25保持RNE=0 |
| e=110 | r=24,l=0 | M=2^23时恰好1/2，偶数0；其余M更大而小于2^24，结果1 |
| 111≤e≤133 | r=134−e∈[1,23],l=0 | §3商余规则给完整最近偶数结果 |
| e=134 | r=l=0 | 输出M，原缩放值已经是整数 |
| e=135且合法 | m=H，M=2^23,r=0,l=1 | 输出2^24，精确包含端点256 |

舍入饱和上界必须是25而不是24：若把所有 n≥25 直接当作24，则小数的代理M可能被错误舍入到1。当前 r=25 的零结果由严格不等式2M<2^25保证。

最后 sign 处理使用 int.sub.wrap(0,Q)，返回 (−Q) mod2^32，再由negative选择。最近偶数对整数格关于0对称，所以 RNE(−x)=−RNE(x)，包括舍入到零的情形。只在这个有号编码步骤有意使用模2^32下溢；其余 wrap 算术均在实际非负范围内精确。

## 5. 所有执行操作的位界

合法或已经净化的内部输入满足以下界；并非只检查最终ret祖先。

| 项 | 严格范围或上界 |
|---|---|
| e, min(e,134), n | e≤135，min≤134，0≤n≤134 |
| r,l及常量指数移位 | 0≤r≤25，0≤l≤1，23<32 |
| f,M | 0≤f<2^23，2^23≤M<2^24 |
| d、d−1 | 1≤d≤2^25，0≤mask<2^25 |
| quotient、remainder | quotient<2^24，0≤remainder<min(d,2^24) |
| twice_remainder | <2^25 |
| increment | 0或1 |
| rounded_quotient | <2^24；r≥1时至多2^23 |
| 最终无号幅值Q | 0≤Q≤2^24 |

四个 checked shift 的count分别为23、r、r、l，均在[0,31]内。已读 hia_program_runtime.py 的语义是：先拒绝count越界，左移结果再按类型wrap，右移为整数右移。本文没有误把 checked shift 解释成“左移数值超界必trap”；本实现另外证明所有左移实际值≤2^25或≤2^24，因此根本不需要数值截断。

所有变量在对应函数 entry参数或先前操作中定义；内部调用只接受bounded_magnitude。没有 source branch、循环、递归、内存、借用、资源操作或隐式浮点转换。调用图仅 f32_q16_rne_bits → q16_bounded_magnitude。内部helper不是独立导出接口；其输入范围来自主函数净化，不能把这个前提挪用为对任意直接callee ABI的承诺。

## 6. 逐操作数学映射和准确计数

内部helper的1–30号操作按原JSON顺序：

1–6：e/f/M；7–10：min(e,134)与n；11–13：r饱和到25；14–18：商/幂分母/余数；19–26：2s、严格大于、中点、商奇偶与布尔组合；27–28：0/1增量和舍入商；29–30：l和最后安全左移。

主函数1–6：幅值、合法域及前置净化；7：唯一调用；8–9：符号；10–11：u32二补码；12：合法返回或错误码。

| 口径 | 数量 |
|---|---:|
| helper源码ops | 30 |
| 主函数源码ops，含call | 12 |
| 两函数源码ops合计 | 42 |
| source call sites / 实际调用图展开calls | 1 / 1 |
| checker内联后的非call ops | 41 |
| 若把call执行动作也计入 | 42 |
| 函数 / 块 / 显式导出 | 2 / 2 / 1 |
| 每次导出调用经过的ret | 2 |

这里的41按 hia_safe_core.py 303–327行的真实算法：call被替换为callee非call操作，不把call自身append到expanded；expanded_calls另计。不能把不同README里“含call的展开数”与此计数混用。const、select和所有错误路径上仍会执行的操作全部计入。42/41都不是机器指令数、CPU费用、SMT复杂度或ABI开销；后者未测、未界定。STATIC_COUNTS_V1.json保留各opcode直方图。

数量满足现有64source/256expanded/4functions，单参数≤6，单返回、各一块、全函数可达、一次无环call。但现有 unsigned scalar-call opcode门明确缺 int.shr.checked 和 int.shl.checked，四条移位实例导致静态范围不满足。**该缺口不能用足够小的操作数消除。**

## 7. 不执行的手算边界

以下是数学对应，不是生成或运行过的测试向量。十六进制均为32位原字/结果字。

| raw | 缩放值或情形 | 预期u32 |
|---|---|---|
| 00000000 / 80000000 | +0 / −0 | 00000000 |
| 00000001 / 007fffff | 最小/最大正次正规 | 00000000 |
| 00800000 | 最小正正常 | 00000000 |
| 36ffffff | 正数、略小于1/2 | 00000000 |
| 37000000 / b7000000 | ±1/2，中点取偶0 | 00000000 |
| 37000001 | 略大于1/2 | 00000001 |
| b7000001 | 略小于−1/2 | ffffffff |
| 37c00000 | 3/2，中点取偶2 | 00000002 |
| 38200000 | 5/2，中点取偶2 | 00000002 |
| 38600000 | 7/2，中点取偶4 | 00000004 |
| 3f800000 / bf800000 | ±65536 | 00010000 / ffff0000 |
| 437fffff | 2^24−1，界内最大前驱 | 00ffffff |
| 43800000 / c3800000 | ±2^24，含域端点 | 01000000 / ff000000 |
| 43800001 / c3800001 | ±256的域外后继 | 80000000 |
| 7f800000 / ff800000 | ±Inf | 80000000 |
| 7fc00001 / 7f800001 | quiet/signaling NaN位模式 | 80000000 |

后继Cell使用者必须先拒绝80000000，再将其他结果按有号二补码解释；不能直接把负值编码当正u32参与距离。此稿不新增完整距离核、FP乘加、128项求和、编译包装器或资格套件。

## 8. 实际读过的依据与下一步

全部依据固定在 SOURCE_IDENTITIES_V1.json。关键定位：

- Hepta 2c9b23acfc4d25293797acc22221b1cf0e3e443c：hepta/hia_opcodes.py，151–198行操作名/同类型规则/效应；243–261行属性与常量检查；265–309行真实JSON字段与entry参数契约。
- 同commit hepta/hia_program_runtime.py，213–265行整数wrap、移位count、bit、compare、select语义。
- 同commit hepta/hia_safe_core.py，63–84行unsigned类型/封闭白名单/限额；241–327行两至四函数、显式导出、可达、ops和calls计数。只据此静态读取判断，未调用该checker。
- 本研究已发布 COMPARE_U32_PRODUCTS.core.json：完整两函数v8 JSON、显式导出、call attrs.function、entry params和返回接线例子。它的旧原生结果不迁移到本 helper。
- 已发布 UNIT_MARGIN_F32.core.json：真实checked移位/布尔/选择写法例子；其作者README明确只有Core/oracle来源工作，未完成正式Core/refinement/native。它不能替代本次实际准入。

runtime e8ae5b5fd2dbf8ced7c7a443581cf4556198efed 中已读取 authoring/public_hia_service_current/hepta/hia_opcodes.py；其字节与上述Hepta registry相同。这是固定仓库证据，不是当前H服务发布身份或server-issued profile引用，本轮禁止H且没有去获取。

交付完成的是可供下一次正规来源/语义审阅的实际Core源码和全raw字数学说明。下一次root若决定运行，须先解决所选验证profile的真实opcode范围并绑定其权威引用，再分别记录admission、emission、refinement与native终态。不得把本稿当已通过证明，也不得仅因公开registry支持而绕开验证门。当前没有改任何现有源、权限、profile、分支或ref。

### 固定来源链接

[R1：registry与真实JSON字段](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_opcodes.py)；[R2：参考整数执行语义](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_program_runtime.py)；[R3：unsigned scalar-call封闭门与计数](https://github.com/TrillionniumFoundation/Hepta/blob/2c9b23acfc4d25293797acc22221b1cf0e3e443c/hepta/hia_safe_core.py)。完整字节SHA和精确阅读范围见 SOURCE_IDENTITIES_V1.json。
