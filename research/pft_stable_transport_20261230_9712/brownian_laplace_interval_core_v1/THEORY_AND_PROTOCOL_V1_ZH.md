# 双折现无条件首达 Laplace 区间反演：最小规范与证明

## 1. 本版对象与 API

本版只准备一个纯标准库函数 invert_laplace_box(request, trace)，暂不执行、不附新框架或子进程。它实现已终审双折现稿的无条件首达子合同，不实现 reset 价值 V 的反演。

模型是共同常系数 law
\[
dX=\mu\,dt+\sqrt v\,dW,\quad v>0,\quad a=h-x>0.
\]
已知准确的 \(0<\rho_1<\rho_2\) 与距离 \(a\)，外部给出确定保证的无条件区间
\[
q_i=E[e^{-\rho_i\tau_h};\tau_h<\infty]\in[q_i^-,q_i^+]\subset(0,1).
\]
连续首达、共同 law 以及区间保证都是外部观测合同。本函数不从样本产生统计置信区间，也不核验调用者的 source_id 是否真实。条件于命中的数值不能冒充此输入；元数据标签错误会拒绝，但正确标签本身不是 provenance 证明。

request 必须恰含 schema、observation_contract、law_id、source_id、rho1、rho2、distance、q1、q2 九键。schema 为 hepta.brownian.unconditional-laplace-box.v1，observation_contract 为 continuous_unconditional_first_hit_laplace。两项 ID 是 1–128 个可打印 ASCII 字符的调用者声明。

三个已知标量各为规范有理对 ["numerator","denominator"]；q1、q2 各为 [lower_pair,upper_pair]。整数使用无符号、无前导零的十进制字符串，最长 39 字符；数值分子、分母各至多 128 bit，分母正且 gcd=1。拒绝 float、Decimal、NaN/Inf、负数、非规范对、错误维度及额外键。q 的每个端点必须严格在 0 与 1 之间；可以是单点区间。trace 必须是调用者持有的空普通 dict。

正面符号实例可用 \(\rho_1=1,\rho_2=3,a=1,q_1=1/2,q_2=1/4\)。其精确真值为
\[
k_1=\log2,\ k_2=2\log2,\quad
v=(\log2)^{-2},\quad \mu=(2\log2)^{-1},\quad \sigma=(\log2)^{-1}.
\]
这是供后续有限检查使用的解析预期，当前未执行。

## 2. 固定 256-bit dyadic 对数包围

令 \(S=2^{256}\)。对一个准确有理 \(q=n/d\in(0,1)\)，仅通过整数位长、比较和移位选择非负整数 e，使 \(r=2^eq\in[1,2)\)。输入位宽门给 \(e\le128\)。定义 \(z=(r-1)/(r+1)\in[0,1/3)\)。另以 \(z=1/3\) 同法取得 \(\log2\)。

使用恒等式
\[
\log r=2\sum_{j=0}^{95}\frac{z^{2j+1}}{2j+1}+R,\qquad
0\le R\le\frac{2z^{193}}{193(1-z^2)}
\le\frac9{4\cdot193}3^{-193}<2^{-256}.
\]
最后严格不等式可由 \(3^{192}>2^{288}\) 得到，不调用浮点指数或对数。

每一步都保留整数下界/上界，代表单位 \(1/S\) 的 dyadic 区间：

- 准确 z 的两个端点是 floor(Sz)、ceil(Sz)。
- 非负区间乘法分别使用 floor(lower_product/S)、ceil(upper_product/S)。
- 除奇数分别向下/向上取整，再准确累加。
- 幂递推只使用该 dyadic 区间和 z² 的区间，绝不形成分母为原始 128-bit 分母之 193 次幂的 Fraction。
- 最后乘 2，上界加一个 dyadic 单位覆盖解析尾项；z=0 分支尾项准确为零。

逐次乘除舍入均已进入上下端点，尾项不是用来掩盖累计舍入的替代量。非负性使区间乘法保序。若 \([\ell_2,u_2]\) 包围 \(\log2\)、\([\ell_r,u_r]\) 包围 \(\log r\)，则
\[
-\log q\in[e\ell_2-u_r,\ eu_2-\ell_r].
\]
被减的区间端点必须交换。因 q<1，可将下界与 0 取 max，仍是合法下界；若这个固定精度下界未能严格为正，后续给 not_established，不增加精度重试。

每次成功路径固定调用五个 96 项 series：一次 ln2、四个 q 端点。即使两个输入端点相等，也不删减调用。固定 480 个 series 项、四次 range reduction；无自适应项数、二分或 Newton 点根。

## 3. 根、参数和平方根保守盒

利用负对数的反单调性，
\[
L_i=\frac{\operatorname{lower}[-\log q_i^+]}a,\quad
U_i=\frac{\operatorname{upper}[-\log q_i^-]}a.
\]
所有除法都是准确 Fraction。先要求 \(L_i>0\) 和 \(L_2>U_1\)，再要求
\(n_-=\rho_2/U_2-\rho_1/L_1>0\)。这是对整个根包围盒的充分合法性门，未通过不证明原观测盒完全不相容。

通过后令
\[
n_+=\rho_2/L_2-\rho_1/U_1,\quad
v_-=\frac{2n_-}{U_2-L_1},\quad
v_+=\frac{2n_+}{L_2-U_1},
\]
\[
\mu_-=\rho_1/U_1-v_+U_1/2,\qquad
\mu_+=\rho_1/L_1-v_-L_1/2.
\]
这些独立端点取界保持方向，返回的盒可比真实参数像宽。它不是最紧区间，也不声称两个参数误差独立。

平方根固定使用同一 \(S\)。对每个正端点 \(v=n/d\)，令
\[
t=\operatorname{isqrt}(\lfloor S^2n/d\rfloor),
\]
并准确核
\[
t^2d\le S^2n<(t+1)^2d.
\]
下界取 t/S；上界若左等号成立也取 t/S，否则取 (t+1)/S。两个端点共两次 isqrt，零/完美平方和相邻非平方均有明确定义。若极小 v 使输出 sigma 下界为零，该闭区间仍有效；真实 \(\sigma>0\) 由已经严格通过的 \(v_->0\) 单独保证，并有字段明确标识，不把零下界冒充真实零方差。

## 4. 三种终态与部分账本

- 输入合同不满足：抛 InputRejected，trace 标 input_rejected。
- 输入有效但固定充分门未通过：正常返回 not_established，含已算根区间和固定原因；不输出伪造参数盒，不称不存在兼容模型。
- 全部门通过：返回 enclosed，包含准确有理根/参数端点、source/law 声明、固定精度及非统计范围说明。

算术 cap 失败单列 ArithmeticBudgetExceeded，不等同于输入无可达模型。所有显式 Work 操作先 attempted，cap 通过后 admitted，算术返回后 returned，规范位宽通过后 validated。普通异常保留已挂载的部分账本；调用者不得修改 trace 或并发重入。进程杀死、内存耗尽到无法写入等不承诺完整 Python 回执，后续 owned outer 必须保留其已观察状态和成本。

本模块没有时钟、文件、网络、模型、checkpoint、数组或样本读取。source_id 只随输出保留，不访问其所指对象。

## 5. 位宽、工作量与后续一次执行预算

硬门固定为：输入分子/分母 128 bit，规范 Fraction 的分子/分母 8192 bit，显式整数保留值 32768 bit，显式算术 attempted 上限 20000。没有自动扩大 cap、精度或项数。

这些门针对保留值，并非声称任何内部临时整数也受相同位数限制。两个 32768-bit 整数的乘法临时结果可到 65536 bit；加减至多 32769 bit；最大 512 位左移可到 33280 bit。两个 8192-bit 规范 Fraction 的直接交叉乘加在约分前可到 16385 bit。构造 Fraction 时进入的整数先受整数门约束，约分后再过规范门。Python gcd/isqrt/内存分配的内部机器步骤不按一个数学操作计为一个 CPU 指令。

公开入口的一次完整成功路径，以下为源码逐项静态上界，尚非实测：

| 部分 | 显式 Work 操作上限 |
|---|---:|
| 7 个输入的 gcd 与 Fraction 构造 | 14 |
| 5 个 log series，每个 775 项显式操作 | 3875 |
| 4 个 range reduction，扣除其 series | 44 |
| 4 个根端点除法 | 4 |
| variance 分子/分母及两个端点 | 13 |
| 两个 mu 端点 | 8 |
| 两个 isqrt、平方见证与端点构造 | 18 |
| 合计 | 3976 |

480 项 series 与上表 3875 个操作是不同口径。循环索引、类型/比较/位长检查、序列化、内存及标准库内部工作不在显式 Work 表中。20000 是额外防御门，不声称在正常公式路径下会耗尽。任何未来注入 cap 的控制须标为故障注入，不能伪称输入自然耗尽。

本次只交源，不新写通用 outer。后续由根线程审读后，用既有正常 owned 单进程监督落实：1 CPU，AS 512 MiB，CPU soft 30 s / hard 35 s，wall 45 s 与有界终态收取；若需要 kill/reap，额外 cleanup 至多 5 s。输入若经过 JSON 字节入口，上限 4096 B；成功/失败的输出与 trace 统一序列化后必须在写前核 65536 B。纯函数本身不宣称实现了进程限制或完整 CPU/RSS 计量。根线程若采用不同已审 host 外壳，须先明确绑定其实际预算，不能事后声称按此运行。

完整输出成本包含输入解析、所有有理运算、gcd/isqrt、trace、输出编码与监督开销。达到数学门不意味着已证明该实现运行时间足够；资源超限应保留失败，不自动重试。

## 6. 后续有限核验建议，当前未执行

无需重新运行旧资格。根线程可在同一小进程中选以下有区分力的新对象：

1. 上述 q1=1/2、q2=1/4 解析正例，核返回盒包含对应 \(\log2\) 表达式的独立包围，并核固定五 series、480 项、两 isqrt。
2. 一个非 dyadic q 端点例，针对 range reduction 和每步向外取整；独立 oracle 不能复用本函数自己的 log 端点作为答案。
3. q=0、q=1、反序/零距离/不规范有理、conditional-on-hit 标签等输入拒绝。
4. 相同或交叠根盒，以及严格分离但无法保证正 variance 的盒；应返回 not_established，不能当成输入 malformed 或声称全局无解。
5. 平方根的准确平方与相邻非平方手算边界；这是本版新增 isqrt 包围的有限检查，不是旧模型或旧 RNE suite 重跑。

具体运行次数及原始记录由根线程在源码审阅后固定；以上没有预填任何通过结果。

## 7. 来源与准备状态

数学依据为已终审 TWO_DISCOUNT_IDENTIFICATION_V1_ZH.md，blob 31d3369f0fdbdcca145e535ba175084ff1b1e224，17,258 B，SHA256 1d55c7e44b854f5aa98dfc2bac02487939172ca81c24de8feb30aa1acd74cdb8，及本文件自含的 dyadic-series 包围证明。所用 \(\log r=2\sum z^{2j+1}/(2j+1)\) 可由 \(2/(1-z^2)\) 的几何级数在 [0,z] 积分得到；无需假设某个 float log 的方向性。

这里只实现已知距离的无条件 Laplace 子合同，不包含 running ell、event kappa 或 reset 距离 b 的完整价值反演。输入固定 law 也不等于历史大模型权重。没有随机模拟、模型、数组、旧数据读取、求根点运行、资格、源码 import/AST、云调用或 ref/commit 更新。源码是待根线程全文审阅的候选版本；实际有限正负实例尚待执行授权。
