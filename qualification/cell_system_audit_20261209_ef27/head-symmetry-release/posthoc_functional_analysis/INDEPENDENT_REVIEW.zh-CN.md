# JE=0 原归档的独立数学复核

## 结论与身份

本次独立复核确认：把已归档 Float64 参数解释为精确二进制有理数后，五个 after 头在零态 action 直线上的标量 \(\ell_0-\ell_1\) 的精确最小 tanh 宽度，依次为 **4、8、8、3、1**。有效臂还产生了指定 parent 参数点的函数导数像之外的一阶方向；其在 \([-1,1]\) 上到该导数像的距离有严格正下界。

这些结果是**原五臂实验之后的数学分析**，不是预注册门槛、新实验或新的独立确认集。公共方向负控同样有形式宽度 8，却存在整个实轴上误差不超过 \(1.3010424501383656\times10^{-20}\) 的四单元近似。精确代数宽度不能单独当作有用容量、任务收益或 RSI 的证据。

本复核的程序独立读取原 NPZ 的 NPY 成员，使用 Python 标准库的 ZIP、struct 和 Fraction；没有导入另一个分析脚本、NumPy、生产模型或训练程序。模型导入、新 forward、激活函数求值、梯度计算、优化步骤与新科学任务均为 **0**。运行只读取原件，不改写封存目录。

## 输入绑定与独立实现

核心原件：

- arrays.npz：208,541 字节，SHA-256 为 b48938621adb6de2e7bdd99f6409ca52bfca36c8a0e628011c434973054b5a96。
- 同归档 models.py：SHA-256 为 cc0ede61a20e7b37cfa45ce375068395670da2166c8a3aec7a3a9a27dbf993aa；固定版本为 60f4d38498221be8083edd5e7ab19b8c7fcc8de8。
- [固定版本源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)。

脚本核对 NPZ 和源文件 SHA，独立解析 NPY 头、dtype、shape、排列方式和字节长度，逐个确认 Float64 有限。只读取证明需要的 Wh、bh、Wy、by：parent 的 4 个数组，加五臂 before/after 的 40 个数组，共 **44 个数组、1,193 个参数**。这些范围比主分析的完整参数清单小，不冒充全 NPZ 再验证；原实验的 Adam、梯度与归档完整性另由原 verifier 和主分析覆盖。

先将每个单独 Float64 转为 Fraction，随后才计算 Wy 的两列之差、参数位移、同组系数和上下界。不能先执行一次 Float64 减法再把其舍入结果当成精确实数差。每个读取成员的原字节 SHA 与 shape 均保存在结果 JSON。

独立脚本 SHA-256：4699c4fcbc3b0623390f4366066f993def79691654a4a7a778f5de66b02228d9。

独立结果 JSON SHA-256：fb77208ee228905cf7a775181df096988ac6542ccb59e6b4d04d085b90a9ed7c。

这里分析的是 initial_state 后直接 predict_from_state 的合法零态接口；原 forward 拒绝长度为零的历史，不能把本证明描述成运行了一次空历史 forward。

## 1. 精确最小宽度的直接证明

固定 fast=0、action=(t,0)，原头的理想实数函数为

\[
f(t)=\ell_0(t)-\ell_1(t)
=c+\sum_i a_i\tanh(w_i t+b_i).
\]

每个已存 Float64 是固定的精确实系数；t 和 tanh 使用数学上的实数函数。先删去零输出系数，将零斜率项吸收到常数，再利用 tanh 的奇性令斜率为正；按精确相同的 \((w,b)\) 合并，删除相消后的零组。

设这些有限个不同组与常数之间存在非平凡恒等关系。选择其中最大正斜率 \(w_*\) 的一项，其最近上半平面极点为

\[
z=\frac{-b+i\pi/2}{w_*}.
\]

同斜率的其它项因 bias 不同而具有不同极点实部；较小斜率的最近上半平面极点虚部更大。所以该项的非零留数不能被抵消，矛盾。它们与常数因此线性无关。

把任何另一种有限 tanh 头与它求差，重复同样约简，便可证明剩余非零组数是**单隐层、实参数、标量函数的精确最小宽度**。在非空实开区间上相等也足够，因为实解析恒等性会延拓。有限训练点或近似相等不适用这一步。

这是一维情形的直接论证，与以下正式文献的不可约性与可辨识性结论一致：

- Sussmann, *Uniqueness of the weights for minimal feedforward nets with a given input-output map*, Neural Networks 5(4), 589–593 (1992)：[DOI](https://doi.org/10.1016/S0893-6080(05)80037-1)。
- Vlačić 与 Bölcskei, *Affine symmetries and neural network identifiability*, Advances in Mathematics 376, 107485 (2021)，§3.1、Lemma 1–2：[正式论文 PDF](https://www.research-collection.ethz.ch/server/api/core/bitstreams/3c9d9091-0820-4a23-bd5e-349fbadb0ea4/content)，[作者机构页面](https://www.mins.ee.ethz.ch/pubs/p/nn-aff-id-2020)。

1992 年论文只核对了正式元数据与摘要；2021 年论文核对了正文中的对应命题。本独立证明不假装已逐页读取 1992 年全文。

| Arm | Before 精确最小宽度 | After 精确最小宽度 |
|---|---:|---:|
| active_zero | 0 | 4 |
| active_effective | 0 | 8 |
| active_public | 0 | 8 |
| balanced_zero | 0 | 3 |
| balanced_effective | 0 | 1 |

“宽度 0”只表示本次 0/1 log-odds 为常数，不表示整个三类分布、整个头或循环模型为常数。一个 log-odds 的下界可限制完整分布的同架构精确表示，但不能反向从该标量为常数推出完整头没有功能。

## 2. 有效臂超出哪个一阶方向集合

指定 parent 的 contrast readout 系数 \(a_j=0\)、bias \(b_j=0\)，已按精确参数逐个核对。因此其零态标量函数在该参数点的导数像为

\[
T_{\rm parent}
=\operatorname{span}\{1,\tanh(w_1t),\ldots,\tanh(w_4t)\}.
\]

对每个 \(g\in T_{\rm parent}\)，都有 \(g(t)+g(-t)-2g(0)=0\)。

令实际归档更新位移为 \(\Delta\theta=\theta_{\rm after}-\theta_{\rm before}\)，仅为分析定义参数直线 \(\theta(s)=\theta_{\rm before}+s\Delta\theta\)。有效 JE 臂的 before clone contrast 系数为 \(+1/4\) 与 \(-1/4\)，所以其一阶函数方向可写成

\[
D(t)=\Delta c+\sum_j\left[
 A_j\tanh(w_jt)
 +P_jt\,\operatorname{sech}^2(w_jt)
 +B_j\operatorname{sech}^2(w_jt)\right],
\]

\[
B_j=(\Delta b_j-\Delta b_{j+4})/4.
\]

四个 B 均严格为正，分别约为 0.001499999875445309、0.001499999849845585、0.0014999998615755493、0.0014999998701386674。所有四个负控的相应一般系数 B 均精确为零。对应的对称差为

\[
Q_D(t)=D(t)+D(-t)-2D(0)
=-2\sum_j B_j\tanh^2(w_jt)<0,\quad t\ne0.
\]

所以 \(D\notin T_{\rm parent}\)。这是真实更新位移在初点定义的一阶导数，不把有限一步函数差冒充精确的一阶近似。

进一步，对任意 \(g\in T_{\rm parent}\)，

\[
\|D-g\|_{\infty,[-R,R]}
\ge\frac{|Q_D(R)|}{4}
=\frac12\sum_jB_j\tanh^2(|w_j|R).
\]

由 \(e^{2u}\ge1+2u\) 得到 \(\tanh u\ge u/(1+u)\)（u≥0）。取事后展示区间 R=1，完全使用 Fraction 可得

\[
\inf_{g\in T_{\rm parent}}\|D-g\|_{\infty,[-1,1]}
\ge \frac12\sum_jB_j
 \left(\frac{|w_j|}{1+|w_j|}\right)^2
>0.0003806824039241049.
\]

完整精确分子与分母在 JSON 中。R=1 是符号下界实例，没有消耗新的 probe、任务或确认集。

范围必须保持严格：这是**指定 parent checkpoint 的函数 Jacobian 像**，不是所有同函数窄表示的导数像并集，也不是函数空间里整个四头集合的切锥。它不是有限更新后的全局四头最优近似误差下界。

## 3. 公共方向负控为何排除“形式宽度等于有效容量”

以 public after 的每对 top 单元的 \((w_j,b_j)\) 为四头近似的 incoming 参数，输出 contrast 系数取 \(a_j+a_{j+4}\)，常数不变。tanh 的全局 1-Lipschitz 性给出

\[
|f(t)-\widetilde f_4(t)|
\le\sum_j|a_{j+4}|
\left(|w_{j+4}-w_j||t|+|b_{j+4}-b_j|\right).
\]

独立精确核验确认四对 action 斜率完全相等，所以该界不依赖 t；整个实轴上，

\[
\sup_{t\in\mathbb R}|f_{\rm public}(t)-\widetilde f_4(t)|
\le
\frac{2161727560535645}{166153499473114484112975882535043072}
<1.302\times10^{-20}.
\]

该上界只针对本次 scalar log-odds，不宣称同数值的完整概率向量误差界，也不直接约束浮点程序的舍入误差。它说明 formal width=8 与有意义的近似复杂度之间存在巨大差距。

## 4. 本次独立复核闭合与未闭合之处

闭合的是原归档参数到上述精确数学结论的绑定、五臂全部最小组数、有效臂局部新方向的严格判别，以及公共负控四单元近似的统一误差界。结果与另一独立实现一致，但两者读取同一次实验原件，不能计成两次独立科学实验。

以下问题仍未由本分析回答：

- 有效 after 函数到所有四单元头的任务相关近似误差是多少；
- 非零 contrast 的一般训练后 parent 是否也得到类似一阶分离；
- 独立任务、更多 seed、保留能力或持续学习收益；
- recurrent hidden 容量、七类细胞的必要性、生产结构可塑性与长期自改进；
- 数值 tolerance 意义下的新能力，或任何强于当前 agent 范式的 RSI。

主分析中的 D(t) 展示公式曾漏写 P 项与 B 项之间的加号，已反馈并由作者修正；原分析脚本、原参数、数值结果和冻结实验协议没有改变。

