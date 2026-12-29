# 固定 portable 策略 owner 的严格实数值桥

## 1. 本片所解决的缺口

本片为两个已经保存的策略 owner 计算有限问题的严格 J/H 区间。它不提出新权重，不重做训练、有限差分、生成器 refinement 或硬量化，也不读取新目标。作者阶段只写源码、核对源身份、做 AST/compile-only。未来一次运行是**新的区间数值评估**，不能因为输入已经保存就称为“零科学只读”。

固定选择为原 portable `raw_aware` arm 的初始 owner 和第16次固定更新后的 owner，使用原48个 even-parity training contexts。它们是已见训练输入。原评价集合、另一 arm、schedule 或 DP 不参与本次选择或计算。即使结果阴性或区间重叠，也不换 owner、精度、节点或输入。

原 `root_policy_smooth_reference_v1/PROOF_ZH.md` 与 `DOMAIN_CLARIFICATION_ZH.md` 已全文阅读，并在 `origins/` 保存原字。它们给出的 LH=50、LJ=90 是精确 sigmoid/CE/三次逆、固定终端、固定可达图下的 Hessian 参照界。本片不把这些常数用作机器程序误差界，也不据此认证保存的梯度或任一 Armijo 增量。原64次 F64 二分程序不是这里被求导的光滑函数；本片根本不计算梯度。

## 2. 固定 word-real 问题，避免事后切换语义

设每个原 binary64 字的精确实数值记为 word(·)。115个 owner 参数、保存的22个特征、LOW、SPAN、eta、kappa、PRICE 都按其八字节原词解释。

原函数写作 `(1.0 + RHO) * y + KAPPA * y**3`。Python 先将 `1.0+RHO` 舍入为 binary64。本片统一采用

\[
a=\operatorname{word}\{\mathrm{RN}_{64}(1+\operatorname{word}(\rho))\},\qquad F(y)=ay+\kappa_{word}y^3.
\]

a 由已 pin 的源表达式和原 typed rho 字经**整数 ties-to-even**推导。它不是从旧 typed capture 读取的独立系数。返回同时保留 rho 字、未舍入有理数 `1+rho_word`、推导的 a 字、两者精确差以及推导来源。整包不在执行后切换为精确 `1+rho_word` 的另一问题。

每个状态的 Stop/leaf gross 常量使用原 forward 中 `float(g)` 的保存词。每个硬终止路径的净值 h_p 使用原 `metrics.path_words[4p+2]` 的保存 hard-net 词。另保存其 `g−(warmup+steps+critics)/2000` 的原 exact Fraction 净值、原费用和 word-minus-Fraction 差。本片 H 不把精确 Fraction 净值偷偷替换保存词。

J 的动作费和 critic 费沿原 forward 使用 PRICE_word；H 的费用已包含在保存 hard-net_word 中，不能再减一次。J 根外的 warmup 费仍是 `warmup_n * PRICE_word` 的精确实数乘积，放在整棵行递归之后。

这些定义与原 F64 程序有可说明的不同：本片的仿射累加、非线性、归一化、CE 和 F 逆都是实数函数；原程序保存中间浮点词并使用64次机器二分。输出的 `reference_minus_original_machine_point` 只包围这两个**有限固定点**的差异，不是全 IEEE 图的统一误差、梯度误差或执行环境舍入定理。

## 3. 精确图定义与相同目标连接

每行21状态、5决策节点。离散路径固定后，状态特征与 terminal 均不依赖 owner。对五动作 a，令

\[
z_a=\theta_{110+a}+\sum_{j=0}^{21}\theta_{22a+j}f_j,\quad
\ell_a=\eta[LOW+SPAN\,\sigma(z_a)],\quad
\pi_a=e^{\ell_a}/\sum_b e^{\ell_b}.
\]

leaf 为保存 gross_word。非叶节点动作值为

\[
Q_0=g_{word},\qquad Q_{m+1}=F^{-1}(V_{child_m})-P_{word}.
\]

节点递归值

\[
V=-\eta^{-1}\left[\log\sum_a e^{\ell_a-\eta Q_a}-\log\sum_a e^{\ell_a}\right]-P_{word}.
\]

同一 owner 的所有深度共同使用同一115个词。这里没有冻结 actor 路或 child-value 路来定义另一种值函数。

由归一的 pi 形成21条终止路径的概率 p_p。H行值为

\[
H_i=-\eta^{-1}\left[\log\sum_p p_p e^{-\eta h_p}-\log\sum_p p_p\right].
\]

实数式中路径质量严格为1。实现仍保存 numerator 和 denominator 两分支的完整区间返回，不把浮点路径 mass 当成1，也不把旧保存 probability/log-probability 词当成本次参考 law。它们仍在选定原 frame 内保留，仅不用来定义新 law。

全局 J/H 都以同一 eta=4 对原48行等权归一 CE 聚合；行费用先在各自位置处理，再进入 context CE。所有选定 context 请求都以具体 owner receipt 与48个 row/forward/metric receipt join，不能仅依赖字符串 phase=initial，因为旧 FD endpoint 也使用该 phase 名。

## 4. 合法共同值域

准入逐节点核保存 raw 满足 −1≤r_j≤1、x_j r_j≥0，核原 input/target identity、保存 payload 与 exact quality 的有理等式，核 gross_word 在 [49/100,1]。这没有重新量化或生成 payload。

来源的可达闭包由从零开始的原 refine 定义给出。不能从任意 raw∈[−1,1] 推出同一质量下界；原 domain clarification 的限定继续保留。

准入还核 a≥209/200、0≤kappa≤1/32、a+kappa≤11/10、0≤P≤1/1000。在[0,1]，F严格递增，且 F逆(v)≥(10/11)v。CE位于动作最小/最大值之间。因此从 leaf≥49/100 归纳，两步节点值下界至少

\[
(49/100)(10/11)^2-2(1/1000)(1+10/11)>0,
\]

上界≤1。代码只在这个已证明的 exact-real 域内将计算区间与[0,1]相交；每次保留 raw interval、理由和结果，交集为空立即失败。这不是对未知目标值盲目 clipping，更不证明任意深度图的范围。

## 5. 有界整数区间及截断包含性

固定 S=2^192。整数[L,U]表示[L/S,U/S]。有符号整数商使用向下取整和 ceil(n/d)=−floor(−n/d)，d>0。加减精确，乘法对四角积除以S后向外取整；正分母除法对四角比例乘S后向外取整。单步包含性归纳给出有限复合包含性。

每个 primitive 先核有限输入/域。endpoint上限384bits，整数中间量上限4096bits。word转换及q输入分子/分母额外≤1100bits，覆盖binary64的1075-bit分母；其最多1074位移位仍在4096门内。没有不断累乘未约分Fraction。失败后不自动扩大项数/precision/bit门。

## 6. exp的解析尾与累计截断

exp接受[−64,64]。对dyadic endpoint x，令t=|x|/64∈[0,1]并outward包围。正Taylor保留j=0,…,128：

\[
e^t=\sum_{j=0}^{128}t^j/j!+R,\qquad
0\le R\le(130/129)t^{129}/129!.
\]

因为后继比率≤1/130。代码逐项outward `term*t/j`，partial上下端已包括全部累计截断；尾使用**计算出的next_term上端**再向上乘130/129。因此不是只将精确Taylor尾加到可能向内舍入的和上。

随后固定六次outward squaring；x<0再取正倒数区间。exp单调，interval输入由两endpoint包络组合。每endpoint返回t、partial、最后项、next term、tail、base、六次square与结果。

为控制保存字长，t≤1给e^t≤11/4。把t自身最多1/S的上取整也计入，term upper≤2的归纳给逐项误差 e_j≤e_{j−1}+4/S；128项及尾累计小于2^16/S，故base upper<3。平方每步误差≤1/S；将upper加1/S后可由(3+1/S)^(2^j)<4^(2^j)归纳控制。最后正exp<2^128，scaled整数不足321bits。任何尾界或精度均不依赖libm。

## 7. log、负k与同源ln2

log接受正[2^-128,2^128]。整数bit_length给出精确dyadic endpoint的k，使x=2^k m、1≤m<2，然后outward包围m。令t=(m−1)/(m+1)；实现允许outward t至1/2，仍为固定收敛域。N=128时

\[
\log m=2\sum_{j=0}^{127}t^{2j+1}/(2j+1)+R,
\quad 0\le R\le2t^{257}/[257(1-t^2)].
\]

power/term/sum逐次outward；尾使用power上端及1−t_hi²正下界。ln2用同一式t=1/3、同一precision/128项，仅初始化一次。最后加k·ln2；k<0时必须交换区间端点，scale显式处理。log interval也由单调endpoint包络组成。

尾指标是257，不是255；完整返回保存power、partial、tail、k、mantissa及结果。没有Python exp/log/tanh/Decimal。

## 8. 三次逆的精确括界

rhs两端各固定192步，初括界[0,1]。a/kappa必须是192bit网格上精确可表示的point。比较y=M/S与rhs=R/S时使用整数

\[
a_I M S^2+\kappa_I M^3-RS^3,
\]

分母S^4。没有F64多项式或模糊半格。192次后每端root bracket宽≤1/S。返回全部192个分支位、最终两端、精确F(endpoint)−rhs的分子和最终不等式；区间由rhs低端的根下界与高端的根上界合成。原64次机器二分只作为历史保存点。

## 9. 有限复合及接受门

word解码与source-defined a投影确定唯一实数问题。第5–8节给出每primitive包含性；按深度归纳得到node、row、context严格区间。路径probability乘积与归一两路均留在该归纳中。

充分接受条件为 J_after.lo>J_initial.hi，且H_after.lo≥H_initial.hi。反向严格分离可证明相应门不成立；否则inconclusive。运行完成不要求这些门为真。没有梯度包络就不认证Armijo；不宣称共享网络全局最优。未计算的owner/方向点需另一预冻结输入契约。

## 10. 保全边界

durable单位是输入准入、完整terminal table、完整owner-row、context与比较。内部exp/log/inverse完整返回进入有界trace；整个call返回和trace写/fsync/readback后才ACK。内部算术helper没有外部durable ACK；不暗自继承更细粒度承诺。

可捕获失败保留已完成trace和pending series/root状态。资源耗尽、写盘失败或绝对截止时可能只有先前durable prefix与未闭合request，不能补造缺失返回。关闭绝对时刻min(entry+540,math_end+60)，到期不可捕获非零退出，不在ZIP异常展开后继续归档。阴性或重叠结果不触发重跑。
