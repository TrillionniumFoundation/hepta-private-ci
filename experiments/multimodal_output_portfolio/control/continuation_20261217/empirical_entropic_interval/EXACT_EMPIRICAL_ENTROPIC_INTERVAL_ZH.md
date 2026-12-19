# count/N 经验 entropic CE 的严格数值包络参考

状态：独立受限数学/源码候选，未 AST/import/执行；不改已发布 Rust point estimator 或任何接受字段。
本页只约束声明输入的实数经验目标。总体采样、目标合法性与自然任务误差仍独立。
源码 empirical_entropic_interval.py 不调用 float、libm exp/log 或 Decimal；只用整数、Fraction 和整数 factorial。

## 1. 输入、目标与适用域

每行给正整数 count_i、reward_q32_raw、continuation_f64_bits；另给 eta_f64_bits。
F64 用16个小写十六进制大端位字解释，不通过十进制浮点解析；全部非有限位字拒绝。
normal 为 (-1)^s(2^52+m)2^(e-1023-52)，subnormal 为 (-1)^s m2^-1074，正负零均精确为0。
这是该 F64 位字的精确实数，特别不是把 η 的0.7位字改成7/10。
r_i=raw_i/2^32，c_i为解码有理数，x_i=r_i+c_i使用精确有理相加；
因此以后与Rust输出比较时，reward+continuation的F64加法舍入也属于被测整体误差。

固定域：1≤K≤1024；每count为非bool整数且≥1；N=Σcount≤16384；
|raw|≤2^32，保持当前fitted owner的reward域，而不是声称所有i64均由它准入；
2^-10≤η≤16，|x_i|≤2^20，η(max x−min x)≤32。
这些是参考器的额外限制；η更小或更大、跨度超限、原子过多均明确拒绝，不扩域猜结果。
continuation可含subnormal；单个F64解码整数并不只有400bit。
原JSON≤192KiB，顶层/atom键严格固定，重复键、非有限常量、错误类型和零count均拒绝。
整数token先限12字符再调用int，覆盖合法raw最坏11字符/count最多5字符；JSON总bytes、嵌套异常与父CPU限制仍分别处理。
相同atom可分成多行，数学目标仍按整数count/N求和；ID与来源须由外部绑定。

令m=min_i x_i、u_i=η(x_i−m)∈[0,32]，声明目标为
\[
 Z=N^{-1}\sum_i count_i e^{-u_i},\qquad
 C=m-\eta^{-1}\log Z.                                      \tag{1}
\]
至少一行u=0且count≥1，因此1/N≤Z≤1；绝不先将count/N投到Q32概率。
若给可选point_f64_bits，它只是外部提交的点值；本库不声称它来自真正运行过的Rust。

## 2. 固定二进网格与每步外向舍入

固定Q=2^192。整数区间[l,h]表示[l/Q,h/Q]。
精确Fraction x量化为floor(Qx)、ceil(Qx)。
加法端点相加；减法[l1−h2,h1−l2]；乘法取四个端点积的min/max后分别除Q取floor/ceil；
除以正整数n分别取floor(l/n)、ceil(h/n)。负数也用数学floor和ceil，不能用朝零截断。

**基本不变式。** 若各操作前区间包住真输入，上述操作后区间包住相应真实四则结果。
证明是区间四则的端点极值，加上floor(v)≤v≤ceil(v)；对每一步归纳即可。
固定分母不是忽略中间误差，而是每次把误差向外保留；不会发生Fraction平方造成分母指数膨胀。
与已证明的真实范围求交也有效；空交直接失败，不重试或放宽精度。

## 3. exp(-u)：degree40、缩放与平方

u=0返回[1,1]。否则取最小k使r=u/2^k≤1/2，域保证0≤k≤6。
使用次数40的多项式P40(r)=Σ_{j=0}^{40}(-r)^j/j!，共41项（含常数1）。
源码循环j=1,…,40，只执行40次term递推；term初值1，每次term*=r、term/=j均按第2节外包。
奇数项做区间减法，偶数项相加，故得到P40(r)的外包[L,H]。

交错级数项递减，故
\[
 P40(r)-\frac{r^{41}}{41!}\le e^{-r}\le P40(r),\quad
 0\le\frac{r^{41}}{41!}\le\frac1{2^{41}41!}.                 \tag{2}
\]
下端减去最后统一余项的向上网格量，随后与[0,1]求交。
区间先保证非负，才作k次平方；每次仍重新floor/ceil到Q网格并与[0,1]交。
平方在非负区间上保序，因此最终包住(e^-r)^(2^k)=e^-u。
若最终正指数的下端未能严格大于0，失败；不把未分辨的正质量静默置零。

## 4. log：正项atanh级数与二幂约化

对z∈[1,2]，t=(z−1)/(z+1)∈[0,1/3]，
\[
 \log z=2\sum_{j=0}^{95}\frac{t^{2j+1}}{2j+1}+R,\qquad
 0\le R\le\frac{2t^{193}}{193(1-t^2)}
 \le\frac9{4\cdot193\cdot3^{193}}.                          \tag{3}
\]
该恒等式由对几何级数2/(1−t²)积分得到；余项分母以193下界，再求几何尾。
t量化为网格区间，term=t、t²和每个正项都逐步外向运算。
虽然量化上端可略大于1/3，余项(3)使用的是精确输入t≤1/3；partial sum区间已覆盖该精确t。
96项和乘2后只给上端加统一余项；z=1精确返回0。
log2用同一z=2过程求一次外包，不接受任何硬编码的libm常数。

对x∈[1/16384,1]，由整数bit_length和一次精确比较得到x=2^e z、1≤z<2、−14≤e≤0。
于是log x=e log2+log z；e<0乘log2区间时交换上下端点。
此式连同(3)给log x的严格外包；x=1精确返回0。
无需沿分母连续取极限或假设log的浮点正确舍入。

## 5. count混合、CE与外部point误差

设每个exp外包为[l_i/Q,h_i/Q]。对正count精确求和并除N，得到partition外包；
再与[1/N,1]交，得到0<Z_L≤Z_U≤1。
log单调，所以取log(Z_L)的下端A和log(Z_U)的上端B，则
\[
 C\in[m-B/\eta,m-A/\eta]\cap[\min x,\max x].               \tag{4}
\]
η为严格正的精确有理数，最后除法和求交仍用Fraction。
空交或最终宽度>2^-100均失败；没有自适应增精度或输入依赖的重新试算。
本稿证明的是每个成功返回区间都有效，不用未执行的性能推断保证所有域内请求都会成功。

给定有限F64点p，误差有严格界
\[
 p-C\in[p-C_U,p-C_L],\quad
 |p-C|\in[\max(0,C_L-p,p-C_U),\max(|p-C_L|,|p-C_U|)].        \tag{5}
\]
p是否落在很窄的参考区间内，与误差是否小于某个工程容差是不同判断。
典型F64点可在区间外但仍有很小误差；不因此扩宽参考区间，也不把区间包含当采样law认证。
输出保留该误差上下界及原point位字；未给point则该字段为null。

## 6. 有限工作量与失败范围

每次请求至多40960个exp term递推、6144次平方、288个log正项递推；
log288包含log2及两个partition端点各96项，特殊常量分支只减少次数。
无自适应迭代、抽样、网络、模型或训练；输入size、K、N、η、跨度均事先固定上限。
grid端点bit_length≤209，单个grid乘积≤418bit；这不覆盖F64精确输入的较长临时整数。
Fraction显式限制分子/分母≤4096bit；初始F64最大指数与subnormal固定，因此精确输入转换有限。
4则的中间整数由固定输入bit上限约束，不会随平方次数出现分母爆炸。
源中的factorial只求固定整数41!；Python整数/Fraction的正确性属于可信算术基础。

每个返回JSON≤64KiB；失败不返回伪区间，不修改生产接受字段。
库本身只实现结构/数值范围限制；CPU、wall、RSS/地址空间由真正执行父监督另设和记录。
计划核验只读取本候选，建议沿现有小门wall10秒、CPU5/6秒、单核及128MiB内存profile；
并非本稿宣称已测可在该资源内完成，失败必须原样保留。
该限制可使某些合法实数请求拒绝，不可把拒绝当总体偏差为0。

## 7. 与当前Rust及总体保证的边界

接口比较目标是当前count/N经验目标、原reward Q32和continuation/η的精确F64输入解释。
Rust在reward+continuation、居中、exp/expm1、求和、log/log1p和最终相加除法的全部舍入都由(5)统一对照。
这里不调用Rust，不接收public prediction作为owner认证；外部需从不可变model查询取得原count/target/point及身份。
raw输入SHA只绑定所给字节，不证明数据/point来自原执行。
不增加W、clock、reset、STOP或一般g_y/g_z，不证明总体IID/支持/政策改进。
生产Rust numerical_error_bound仍为None；将来绑定原输出后可另发经本参考得到的误差原件，不回填旧结果。
源自身不含Decimal；独立检查可按Python官方正确舍入exp/ln合同构造高精度有向参照，必须逐操作外包。
官方文档：https://docs.python.org/3.12/library/decimal.html 。
当前core来源c674248f084d67d5691dde8d0e8f4042ca377ee7已重读，raw域与接口边界据其实际源码。
