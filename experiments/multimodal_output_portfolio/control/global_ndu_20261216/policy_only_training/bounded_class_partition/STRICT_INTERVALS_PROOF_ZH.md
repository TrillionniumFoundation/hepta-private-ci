# 固定 Decimal 区间与正态分布函数外包

状态：源码与证明；有限工程门尚未运行。本文件不把有限测试当全域数值证明。
执行源 strict_intervals.py 固定为 Git blob 44ce191bc6aa9abd3ad7816218f32cae67a0b1bc。

## 1. 数的解释与实现依赖

输入 int、Fraction、有限 Decimal 和 ASCII 十进制/有理字符串均表示精确实数；
Python float、bool 被拒绝。Interval 的两个输入端点在舍入前检查顺序，
再以固定80位、ROUND_FLOOR/ROUND_CEILING向外转换。
每个算术操作建立自己的 localcontext；不能依赖调用者的默认28位或陷阱设置。
内部 CONTEXT 和模块函数须保持冻结，不对恶意修改模块内状态作保证。

基本加减乘除采用区间端点/四角公式。分母含0必须拒绝。
ROUND_FLOOR 与 ROUND_CEILING 对有符号数分别向负/正无穷，不能替换成截断。
一元负号使用 copy_negate，避免 Decimal 一元算术意外使用调用者 context。

exp、ln、sqrt 在单调端点求值，使用 HALF_EVEN 正确舍入结果的
next_minus/next_plus 包住实数值。精确 exp(0)=1、ln(1)=0、sqrt(0)=0 单列。
exp/sqrt 的下端可与已知非负域取交。ln 要求整个输入严格正，sqrt 要求非负。
输出溢出/非有限、空的已知域交集均失败；下溢仍由向外舍入处理。
该合同依赖 Python/libmpdec 的十进制四则及超越函数实现，不自证该库。
官方接口依据：https://docs.python.org/3.9/library/decimal.html 。

## 2. Machin 常数

令 a=atan(1/5)、b=atan(1/239)。tan(2a)=5/12、tan(4a)=120/119，
故 tan(4a-b)=1；结合 0<4a-b<pi/2 得 pi=16a-4b。
atan(x)=sum((-1)^k x^(2k+1)/(2k+1)) 在0<x<1为绝对值递减交错级数。
源固定使用64项和20项，余项由首遗漏项及其符号给出精确 Fraction 端点。
减法按相反端点组合，得到 pi 的严格外包；随后 c=1/sqrt(2pi) 亦向外计算。
所有常数只缓存一次；缓存不是统计估计。

## 3. Phi 的积分 Taylor 余项

对 x>=0，Phi(x)=1/2+c*integral_0^x exp(-t^2/2)dt。
第k个积分项 a_k=x^(2k+1)/(2^k k!(2k+1))，固定递推为
a_(k+1)=a_k*x^2*(2k+1)/(2*(k+1)*(2k+3))。
截断于k=N的 Lagrange 余项，在积分内有因子 exp(-xi) in (0,1]；
故积分余项符号为(-1)^(N+1)，绝对值不超过 a_(N+1)。
这个结论不要求前若干积分项绝对值递减。

固定分段：x<=1 用N=24，x<=4用64，x<=8用128，x<=10用192。
N是最高k；实际求和N+1项，最高幂为2N+1。源还计算首遗漏正项。
各项、和、余项以及normalizer乘法都向外计算。
返回 metadata.remainder_upper 只描述解析截断余项的上界；
最终区间宽度还包括所有舍入误差，不等于该metadata。

x>10不再增加项数。Mills不等式 1-Phi(x)<phi(x)/x，
配合尾概率单调性，给出 [1-phi(10)/10,1]。
负数由 Phi(-x)=1-Phi(x)；非点区间由单调函数在两端的外包组合。
与[0,1]取交使用已证明的概率域，不允许把空交集悄悄修成0。

## 4. 独立工程参照

工程门的pi参照不使用Machin：取BBP的固定160项，
pi=sum 16^-k*(4/(8k+1)-2/(8k+4)-1/(8k+5)-1/(8k+6))。
各括号为正且<=4/(8k+1)，从N起尾和<=64/(15*(8N+1)*16^N)。
公式原论文：https://www.davidhbailey.com/dhbpapers/digits.pdf 。
部分和和尾界用Fraction；这是独立有限包络，不使用硬编码近似pi。

Phi参照不重复Taylor。对x>0定义
I_n=integral_0^infinity t^n exp(-xt-t^2/2)dt，r_n=I_n/I_(n-1)。
分部积分给 nI_(n-1)=xI_n+I_(n+1)，所以 r_n=n/(x+r_(n+1))。
正性给固定深度N的 r_N in [0,N/x]。逐层向后通过递减映射得到区间：
下端用上端分母的向上舍入，商向下；上端方向相反。
边界 1=xI_0+I_1 给 Mills ratio R=1/(x+r_1)，
Phi(x)=1-phi(x)*R。采用独立160位Decimal向外计算phi、乘法和减法。
任意固定深度都有效；深度只影响宽度，不能因首次不够窄而自动加深。

这些参照仍共享正确舍入的Decimal库契约，但Phi公式、pi级数与待测源不同。
工程检查要求独立参照区间被待测外包包含，不以两个精度接近替代包含关系。
未覆盖的输入依赖本证明与实现审查，不能从有限边界点推广成实验全域证明。

## 5. Row mass 检查与范围

partition_rows.positive_row 的概率是未加权p，子值非负。
小工程参照枚举概率盒与 L<=sum(p)<=U 交集的全部顶点：
盒角点，以及一个质量边界与除一个坐标外的盒端点交点。
线性目标的极值在顶点取得；参照不重复待测的排序分配算法。
正子值区间的下/上端目标分开求极值。

另只构造一行工程输入 gap=1/2、encoded=(0,0)、七个plus权重全1；
这不是16prompt粗网格或实际teacher数据。它检验83次计划CDF、
共同retained mass、分箱及常值子函数接口，不证明完整actor性能。

固定主计算的12208次区间CDF、至多24416端点和4712288个Taylor求和项
是前瞻工作计数，不是执行时间证据。尤其Mills10误差被image exp放大时，
合法外包可能不足以判号。必须如实输出 inconclusive，不自动改degree、网格或样本。
