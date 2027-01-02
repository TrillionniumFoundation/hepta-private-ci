# 静态工作、位宽和输出预算

SOURCE_ONLY；没有据此执行候选，也不把上限当完成保证。原 Arithmetic.py 复用完整 output_mixture_optimizer.py 中的类，保持 BITS=8192、OPERATIONS=20000，旧128-atom入口不调用。

## Checked Fraction 操作

代码中 jet 的31次上界来自 mean3/variance5/dm2/dv4 的 Horner共28次，另 beta*v'、/2、1+v 三次。每个精确 derivative 额外至多4次平方比较，因此每次<=35。

最大允许 iterations=48：
- 34 atom：每项6次support/曲线操作+21次一二阶累加，共918。
- 归一化/variance修正/两导数多项式/曲率：33。
- 两端+48中点的 derivative：50*35=1750。
- 48搜索中点：96；最终bracket中点：2。
- 3次 value interval：每次31+6+2+2+1=42，共126。
- 3条切线上界：21。
- gain/gap：2；MSE诊断至多3。
- 34选点atom：每项Horner6+payoff1，共238。

合计最多3189 checked Fraction ops；默认40步最多2893。它们均小于未改的20000门。number、比较、gcd、整数移位/乘除/isqrt等不是这个计数，不宣称这些是总CPU操作。完全返回时恰3次isqrt、34 admitted/accumulated/selected atoms；derivative至多50、search至多48。

## 有效输入的位宽

D_c=3*2^310<2^312。支持检查后原A/B/c分母<=D_c、分子绝对值<2^313。目标均值系数分母整除34D_c<2^318；variance系数分母整除34²D_c²<2^636。

评价点来自最多48轮二分的中点，约分分母为2^k且k<=49。于是mean分母<2^416、variance分母<2^832、mean'分母<2^367、variance'分母<2^783；k_derivative再除8，分母<2^786。

用通用乘积分母上界而不依赖约分收益，h²s与k²之差的分母<2^3138；所有对应分子的幅值仅比这些界增加有限常数位，保守统一为4096位。值区间分母<2^498；带符号导数区间<2^1234；tangent upper<2^1781；gap<2^2279。MSE诊断的比值也在4096位内。

根precision<=80时scaled target整数小于约1000位，使用原result最大8192位推得的ROOT_INTEGER_BITS=8360仍是显式额外门。整数平方见证完整保留。所有这些界都依赖已通过分母格、支持和34固定atom的前件；门前非法输入拒绝，不能借输入检查后的证明放行它。

Fraction运行会先产生中间整数再检查；从8192位操作数通用可推出至多约16385位的单步乘加临时整数，不能把结果位数门声称为零临时分配。内存/CPU另由物理owner限制，未在本模块伪造。

## 完整 journal 大小

固定上限下含当前失败行的重复引用序列化，保守计<=2000个Fraction出现位置（atoms、数组、最多50derivatives、48search行、3values、3tangents、34selected rows及result/current字段）。有效输入算术Fraction统一4096位；以 numerator_hex/denominator_hex、紧凑ASCII JSON编码，每个<2150B，所以这一部分<4,300,000B。所有整数见证、字段名、固定字符串和结构余量取500,000B，kernel report上界<4,800,000B，向上声明5MiB。

这不是任意外部异常traceback或未来owner的总上界。物理wrapper应另行冻结before/use/after/原件/journal的完整预算；可选8MiB单RESULT，但只有完整owner及实际输入绑定审阅后才能声称总预算已闭合。超帽时保留原错误和真实前缀，不能删atom/搜索步骤争取PASS。

## 实际输入仍待绑定

当前只有source与接口，无ABC actual pin、冻结run identity、native请求或物理owner；不启动。上游V2首次实际在256KiB输出帽失败，没有RESULT；独立后继只增至1MiB，需root审阅后的实际完整byte pin与正式终态绑定，不能把未保全内存系数当实际输入。输出只代表34-window validation经验目标，0新模型、0test、0旧实验重跑。
