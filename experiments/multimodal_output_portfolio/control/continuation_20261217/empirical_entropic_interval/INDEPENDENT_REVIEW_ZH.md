# 精确 count/N entropic 区间参考：独立静态审阅

状态：数学与完整源码静态审阅通过；本审阅没有 AST、import、compile、核心/检查器执行、Rust 调用、H 或 ref 操作。
返回区间有效性是在声明域与 Python 整数/Fraction 正确算术前提下的数学结论；病例是否实际通过另待原执行结果。

## 1. 最终绑定和范围

| 文件 | Git blob | 行/bytes | SHA256 |
|---|---|---:|---|
| empirical_entropic_interval.py | e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40 | 242/8862 | bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a |
| EXACT_EMPIRICAL_ENTROPIC_INTERVAL_ZH.md | 31a00a468f9ea0d02763f8bf16a462ec1073a43a | 128/8271 | 2e32328c0a25d828a6828bc45c09070220f1aea5826a579f9e541dac04a4d940 |
| verify_empirical_interval.py | 9be8751e8ab6f7ec6c565e864c32089842b63ef0 | 206/10100 | f7c139590358f246766645efc3f391ea301e96e735e5ee13e9f806184b23aaa8 |
| 检查计划 | 6e9fede5637e470489e01312a0f7e807a20a3d27 | 68/4975 | 609c6c579045db632d3a4cde5b1d59001215127c53cd48642d02276aed1cc945 |

四件原候选全文审阅，最终整数token极小差分逐行独核；最终字节的SHA256/Git blob均独立重算吻合。
源合计644行，其中Python448行。原core f2860ec3ea994005edf9803b37f947a191477015的数学算法完全保留。
最终仅增加parse_int预界、一个13位整数拒绝、对应pin/26计数与说明。
本件没有把 checker 中 passed=true 赋值当作实际结果。
固定成功病例8个、指定拒绝26个、其中4个成功病例有独立 Decimal200 有向参照；均为检查计划数量。

## 2. 输入精确性与有限范围

F64 位字的 normal/subnormal 拆解正确，指数2047拒绝，负零在实数目标中等于0而输入原字节仍有各自 SHA。
η=0.7 的位字解释为对应的精确二进有理数，不替换为7/10。
reward raw/2^32 与 continuation 先在 Fraction 中精确相加，故对比未来实际 Rust point 时也覆盖其初始加法舍入。
|raw|≤2^32、η∈[2^-10,16]、K≤1024、N≤16384、|x|≤2^20、η跨度≤32均实际检查。
正 count 和 reward 使用严格 type(int)，bool/float 不能通过；所有合法原输入仍在新整数 token 预界内。
12字符 token 上界在 int() 前执行；它不是全局 CPU/RSS 上限。原 JSON 字节界、解析异常和固定工作量各自保留。
原子可按相同数值拆行，不假称保有外部 state/action/来源身份；真实 owner/model/target 绑定仍由调用方另验。

## 3. 核心区间不变式

固定 Q=2^192，量化使用数学 floor/ceil；减法交换第二操作数端点，乘法取四个角，再外向除Q。
除正整数仍分别 floor/ceil；任何空交或越界均拒绝，没有增加精度或自动重试。
这些操作逐步保留真值，不能把中间正负抵消当成无误差。

exp 先把 u∈[0,32] 缩到 r≤1/2，最多6次；degree40是含常数项的41项，不是40项多项式。
逐 term 递推及交错区间相加减包住 P40；交错余项给 P40−1/(2^41·41!)≤e^-r≤P40。
统一余项向上量化后仅减下端，交[0,1]，再逐步向外平方。
平方前非负限制有效，终值下端不严格正则拒绝，不把未分辨的正质量置零。

log 的96个正项到 t^191/191，尾从 t^193 起，统一界9/(4·193·3^193)正确。
量化 t 上端可能略大于1/3，不破坏证明：部分和区间覆盖精确 t，余项界针对精确 t≤1/3。
二幂约化用 bit_length 后一次精确比较，得到 x=2^e z、1≤z<2、−14≤e≤0。
e<0时乘 log2 区间交换端点；log2 自身同样来自有向级数，不依赖 libm 常数。
x=1/log-unit z=1的精确分支与通用公式一致。

每条正 count 以整数加权，故 partition 按真实 count/N 混合，没有 Q32 概率投影。
至少一个 min-x atom 的质量≥1/N，提供严格正的 partition 下界；与[1/N,1]求交有效。
取 log(Z_L) 下端、log(Z_U) 上端，再反序除正η，最后交[min x,max x]，CE包络方向正确。
宽度门≤2^-100仅限定成功返回；没有据未执行性能推断所有域内输入必然成功。

对外部点p，p−CE与绝对误差上下界公式均正确。
point不在极窄参考区间内不表示工程误差必大；应看实际 absolute_error 区间及预设容差。
当前point0/point1是固定检查输入，不是声称它们由 Rust 返回。

## 4. 独立参照及固定病例

检查器用 struct 解码再 as_integer_ratio，与核心整数拆位路径独立。
精确 exponent 的 Decimal 除法先分侧 FLOOR/CEILING，exp 正确舍入后各扩一个 next 邻点。
正 count 乘、加、除N均分侧有向；ln 也对两个 partition 端点正确舍入后各扩一个邻点。
最后精确转 Fraction 并除原η，避免再引入未记账 Decimal 除法。
所依据的是官方 exp/ln 正确舍入和 next_minus/next_plus 合同，不借用非整数 Decimal.power 的弱保证。[1]
要求整个独立参照区间位于核心区间内，比只比较近似中点更严格，但实际是否通过仍待执行。

8例覆盖常数精确值、N=3非dyadic law、精确1/8平移、负center/非7/10η、η/N/u边界、subnormal范围准入、拆count与负零。
subnormal例只确认区间位于[0,2^-1074]；没有声称解析出相对高精度的近零CE。
恒定/平移/拆分三个精确关系可直接由核心有理运算导出。
N=3的 largest-remainder Q32 会使低值质量少1/(3·2^32)；e>2给partition差>1/(6·2^32)。
这条解析反例正确，未把另一个law混入本核心求值。

拒绝集合包含schema、整数token、位字、各域边界与point非有限；逐例要求规定 Rejected 类型及原因。
它不是穷尽所有非法 JSON 或所有拒绝路径，也没有对每个合法atom数量做性能压力测试。

## 5. 运行、原件和资源声明

检查器先核完整core SHA，用同次 raw compile/exec，正常结束后再次核原路径SHA。
普通异常保存已返回调用对象及拒绝前缀；OS强杀或写盘失败仍由外层原stdout/stderr/partial说明。
输出xb防覆盖，report序列化后检查256KiB上限；核心单结果64KiB门真实存在。
库内有有限结构/精度/整数界，未实施CPU、wall、RSS或核数隔离。
40960个exp term递推、6144次平方、288个log term是域内算法计数上限，不是实测CPU。
约418bit是grid乘积上界；F64/Fraction的较长精确中间数另有4096bit边界，二者没有混称。
父监督计划的单核、wall10/CPU5,6/128MiB须以真正执行原件判断，未在本轮发生。

## 6. 关闭与保留

已闭合的是这份受限数值方法及冻结检查源的独立静态审查。
未闭合的是首次实际检查、与实际Rust输入/point的来源绑定及真实误差原件。
input_sha256只标所给字节；不证明它们来自immutable model或已授权continuation。
总体采样、同数据自适应target、真实自然任务、动态NDU、W/clock/reset/STOP信息均仍独立。
生产 Rust numerical_error_bound仍保持None；若以后转成F64上界必须向上转换并绑定新原件，不回填旧结果。
population_guarantee_established、production_adopted、candidate_accepted不因本静审变为true。

[1] Python 3.12官方 decimal 文档，本审阅实际核读 exp、ln、next_minus、next_plus条目：
https://docs.python.org/3.12/library/decimal.html
