# Q13 无移位组合表示：环等价与来源边界

本片是独立的 Core 与保存整数适配源码。作者没有执行适配器、候选 Core、量化、模型、codec、HIA 或新的目标读取。旧单调用 Core 的 scalar-call proof 返回 unsupported，原原因是 `int.shr.checked` 不在实际白名单中；该历史不改写。新程序必须另行正式准入、证明和执行。

## 1. 实际来源

原 Q13 源 MF 为 `b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871`，Core 为 `50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad`。原唯一算术运行 1a2b958b133-49c7-13ea 的完整归档为 4,244,045 B、SHA256 `580776193c4545467cf309dc246f74c6b45dd965056d5d70223fb995be1ede65`。原752类、26,320个舍入返回与130,848个局部Core操作返回保留在该档；本片不生成替代原件。

既有独立只读结果 `ba485bc6c149e350fd4770962e93bc6c267a801fbd0987ff8223e1543c72cb42` 记录30,433项保存关系核对。新入口另核原normal四件、receipt、完整ZIP每成员SHA/EOF/CRC、旧97源与固定结果，再复制保存整数；新旧实际运行必须分账。

部署身份相同的checker原件SHA为 `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78`。其scalar-call集合允许wrap加减乘、bit、compare、select和bool，要求2–4函数、一显式export、每函数最多6参数、单块、源操作≤64、展开≤256。shift/div不在集合内。本片只静读原件，不导入或替代官方验证器。

## 2. 环等价

固定一类的原Q13整数为t_j，j=0,…,15；非零权重W_j=σ_j α，α∈[0,4]，σ_j∈{−1,1}。零权重的特征已置零，t_j=0，sign bit可为0；不能把零权重变成正权重乘非零特征。

令A为保存的unsigned α_Q13，C为保存的signed b_Q13+H_Q13，M=2^64。最终整数是 S=Σσ_j t_j，N=A S+8192C。旧lane raw_j=t_j+32768，旧helper对正号取raw_j、负号取65536−raw_j，四项后减4×32768；其模M返回恰是四项Σσ_jt_j。

新helper `q13_signed(x,negative)` 返回 `negative ? (0−x) : x`，运算位于Z/MZ。唯一export：

`q13_compose(f0:u64,f1:u64,f2:u64,f3:u64,mask:u64,affine:bool) -> u64`。

affine=false返回四项符号和，符号来自mask低四位；true返回f0×f1+8192×f2。所有算术wrap，两个分支即使都求值也不会trap。Core无拆包、shift、div、cast和signed参数。

| step | 新输入 | 期望唯一来源 |
|---|---|---|
| 0–3 | 四个原t_j的u64表示、局部4-bit mask、false | 原core_reference.calls[1+step].return |
| 4 | 原四helper返回、mask0、false | 原text_q13第17个opcode的total返回 |
| 5 | 原total、unsigned A、C的u64表示、0、0、true | 原core_reference.returned_u64 |

CPU仅拆旧words、取局部mask、编码已存signed整数、定位和复制原返回；不求S、AS或affine。第五步完整u64 group返回不可裁成16位；α=32768不能解释为signed i16；负C不能取绝对值。索引、bit拆包、JSON与hash是有成本的新元数据工作。

未来六步实际返回全部等于保存值，且MAP五条边/类的producer实际返回等于consumer实际参数，才可由环同态推得最终native结果=N modM。工作负载中后继输入来自保存期望，并不假称已经在线消费新native返回。跨批边仍须完整核对。

## 3. 范围和分类解释

沿原已资格的桥条件，q=2^-13、最近舍入误差≤2^-14、||f||1<2，因此Σ|t_j|<16384+8，0≤A≤32768，|C|≤(32+4)8192=294912。于是|N|<44·2^26+2^18<2^32<2^63。部分合法值可超过signed i32；最终u64须解释为二补码signed i64，类别比较不能使用unsigned顺序。

原Q13对exact-affine/F64的误差界和93 competitor margin继续属于原资格。新native整数等价若实际成立，可沿原桥传递这些有限结论；本片不预报新8/8、不重做margin或量化、不扩为未见输入或完整codec/模型保证。

## 4. 结构和长度界

helper为const、wrap sub、select共3条。entry为6const、4bit.and、4compare.ne、4call、3求和wrap add、2wrap mul、1affine wrap add、1select，共25条。总源28条、4callsites。已读checker用callee body替换call，故展开25−4+4×3=33条、4expanded calls。此源级计数没有运行官方checker。

函数均effects=[]、单块、单u64返回；entry6参数、helper2参数，全可达且无环。新context必须以新Core为baseline；旧不同ABI的unsupported不能重标为成功，也不能当作已证明新程序。

752类依row、slot、ASCII33…126，每类step0…5排列。global=6·class+step，共4512 case，固定24个连续切片、每片188。这是同752类的六调用展开，不是4512个新的资格样本。

每case为5个u64参数、1个JSON boolean和1个u64期望。u64十进制最长20字符，紧凑ASCII case含换行保守≤256；header/footer≤128，因此188-case JSON≤128+188×257=48444字符，base64≤64592，均低于65536。原schema另限最多512case，188也满足。实际提取逐批验长度、JSON精确类型和base64全字回读；超限失败，不动态换批大小。

Python int保留u64词；禁止以JavaScript Number解析/重序列化内层workload。CPU拆包使用的shift不是Core候选的指令，需如实计为新适配元数据成本。官方admission、lowering_refinement、native执行及全返回独立验收仍由根另行承担。
