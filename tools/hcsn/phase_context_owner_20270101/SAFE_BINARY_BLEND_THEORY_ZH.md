# 按真实 binary64 输出收缩的逐样本 NLL 保持界

## 1. 任务、评分与精确合同

本模块独立于 gate V2，原 gate 源、两个 F32 cell 和原 `NoUpdate` 结果均不改动。它接受父预测 p 和提议 r，返回父到提议闭区间上最远可行的 binary64 值 q。输入必须是有限 Python binary64 float，且严格位于 `(0,1)`；signed zero、端点、NaN、无穷、bool 和隐式类型转换均拒绝。

固定

\[
c=\frac{1999}{2000},\qquad m(x)=\operatorname{fl}_{64}(1-x).
\]

可行条件使用实际存储 scalar 的精确有理表示：

\[
q\ge cp,\qquad m(q)\ge c\,m(p).
\tag{1}
\]

模块不计算训练损失，不读取终端标签，也不修改权重。这里的“最远”指在满足式 (1) 的 binary64 网格中沿 p→r 方向最接近 r，不是任意连续实数或理想乘法插值。

实际固定评分源 `independent_oracle.losses` 将输入转为 `np.float64`，共同裁剪到 `[1e-12, 1-1e-12]` 后计算

\[
-t\,\texttt{np.log}(p_c)-(1-t)\,\texttt{np.log1p}(-p_c),\quad t\in\{0,1\}.
\]

负标签的数学函数是 `-log(1-p_c)`，而不是先形成浮点补数再取 `-log(m(p_c))`。因此本稿的主结论先处理补数舍入，再处理共同 clipping，最后给真实 log/log1p 的界；NumPy/libm 和归约误差另外列出。[1]

## 2. 有界位域搜索与最大性

正有限 binary64 的无符号位模式按数值严格递增；`(0,1)` 的位模式从 1 到 `0x3fefffffffffffff`，不足 `2^62` 个。父点始终满足式 (1)，所以可行集非空。

若 r≥p，段内第一约束自动成立，而 m(x) 单调不增，所以可行网格是包含父点的前缀。实现用上中点二分寻找最后一个可行值。若 r<p，第二约束自动成立，第一约束随 x 单调递增，所以可行网格是包含父点的后缀，二分寻找第一个可行值。

每次搜索把整数区间至少缩短一半，最多 62 次；没有不定长 nextafter 循环。输出再次做 Fraction 检查。`ratio_audit` 若输出未到达提议，还以一个位模式增减检查朝提议的下一点确实不可行。这与单调性一起给出整个存储段上的最大性，而不需要枚举数万亿个点。

## 3. 补数舍入是必要项

假设使用标准 IEEE binary64 round-to-nearest，且执行期间舍入模式不被改变。记 unit roundoff 为 `u=2^-53`。任意 binary64 `x∈(0,1)` 的真实 `1-x` 都是正 normal 数，至少为 `2^-53`，因此

\[
(1-u)(1-x)\le m(x)\le(1+u)(1-x).
\]

对 x≥1/2，减法实际上精确；对 x<1/2，真实差位于 `(1/2,1)`，最近舍入的相对误差仍由 u 控制。故由式 (1) 可得

\[
\frac{1-q}{1-p}\ge c\frac{1-u}{1+u}.
\tag{2}
\]

不能从式 (1) 无条件推出真实补数比率≥c。冻结控制实际找到三个反例，包括最小 subnormal 父概率朝接近 1 的提议移动时：舍入补数比率满足 c，真实补数比率略低于 c。它们保存在结果的 `mathematical_complement_counterexamples` 中。因此直接把 `-log c` 写成原 np.log1p 评分的无条件界会不准确。

## 4. 共同 clipping 保留所需比例

设 C(x)=min(max(x,a),b)，其中 a、b 是两个模型共用的实际 binary64 裁剪界。对任意非负 x、y 与 `0<c<1`，若 x≥cy，则 `C(x)≥c C(y)`，可按 y 位于下界外、区间内或上界外直接验证。

由于 m 单调不增，浮点选择形成的 clip 恰满足

\[
m(C(x))=\min\{\max\{m(x),m(b)\},m(a)\}.
\]

右侧是对补数使用另一对共同界进行 clipping。因此 p_c=C(p)、q_c=C(q) 仍满足

\[
q_c\ge cp_c,\qquad m(q_c)\ge c\,m(p_c).
\]

再应用式 (2)，真实补数比率仍至少为 `c(1-u)/(1+u)`。这包括 NumPy 实际使用的 a=`float(1e-12)`、b=`fl(1-a)`；不需要把十进制裁剪常数误当成精确可表示实数。

## 5. 对未知终标签的严格真实 log/log1p 界

将真实数学评分记作

\[
\ell(x,+1)=-\log C(x),\qquad
\ell(x,-1)=-\log(1-C(x)).
\]

正标签的退化至多 `-log c`。负标签由补数舍入得到

\[
\ell(q,-1)-\ell(p,-1)
\le-\log c+\log\frac{1+u}{1-u}.
\tag{3}
\]

为了避免依赖 libm 算这个上界，可用完全有理的松弛。令 `x=1/2000`，积分给出

\[
-\log(1-x)=x+\int_0^x\frac{t}{1-t}\,dt
\le x+\frac{x^2}{2(1-x)},
\]

且 `log((1+u)/(1-u)) <= 2u/(1-u)`。所以式 (3) 至多

\[
\frac1{2000}+\frac1{2\cdot2000\cdot1999}
+\frac2{2^{53}-1}
<\frac1{1999}=:\beta.
\]

最后的严格不等式只需检查 `2/(2^53-1)<1/(2·2000·1999)`，可用整数算术完成。因此对两个未知标签都成立

\[
\boxed{\ell(q,y)-\ell(p,y)\le\beta=\frac1{1999}<0.001<0.005.}
\tag{4}
\]

这是按真实评分数学函数建立的逐样本保持界，已经包含从实际浮点补数约束到真实补数的转换。它还没有把 NumPy transcendental 实现误差或浮点均值误差当成零。

## 6. 均值与任意 top-k 尾部均值

令同一面板上的父损失为 `a_i`，新损失为 `b_i`。式 (4) 对每个样本、每个可能标签都给出 `b_i<=a_i+beta`，所以总体或任意固定子组的平均退化至多 beta，无需标签独立或同分布假设。

定义 `Top_k(v)` 为最大的 k 个数的均值。对 `1<=k<=n`，

\[
\begin{aligned}
k\,\operatorname{Top}_k(b)
&=\max_{S:|S|=k}\sum_{i\in S}b_i\\
&\le\max_{S:|S|=k}\sum_{i\in S}(a_i+\beta)\\
&=k\,\operatorname{Top}_k(a)+k\beta.
\end{aligned}
\]

因此尾部均值退化同样不超过 beta。父、新方法可以有不同的最坏样本集合，不需要假定尾部排序相同。这正覆盖原评分中各组独立排序后取最坏 `ceil(0.05 n)` 个损失的定义。[2]

## 7. NumPy/libm、均值和排序误差另外处理

设实际 log/log1p 返回值相对真实函数值的绝对误差，在当前实际输入集合上均不超过 eps。原评分的目标指示量为精确 0/1，clip 后两支 log 都有限，所以标签选择本身不会额外产生非有限的 `0*infinity`。对计算出的逐样本 loss scalar，有

\[
\widetilde b_i-\widetilde a_i\le\beta+2\epsilon.
\]

对这些已经算出的有限 float scalar 做正确排序，不会产生新的舍入；libm 误差可以改变排名，但上述 top-k 证明直接作用于计算后的数值，已覆盖这种情况。没有假定它们与理想排序一致。

均值归约和最后的差值计算仍可能舍入。若这些步骤的合计误差预算为 eta，则实际报告的均值或尾部退化上界为 `beta+2 eps+eta`。要严格推出实际 0.001 门，只需

\[
2\epsilon+\eta < \frac1{1000}-\frac1{1999}
=\frac{999}{1999000}.
\]

0.005 尾部门的余量更大。这里不假定任意 NumPy/libm 实现都有某个未经证明的统一 eps。通常的 IEEE 归约分析可以在明确实现、有限损失范围和操作次数下给 eta；也可以直接审计当前面板的实际 loss scalar 与实际归约结果。本模块不改原 score，后续新任务仍按原实际门判定。

冻结控制以 400 位定向 Decimal 输入除法及正确舍入 ln 的相邻值包围真实 log 比率，另外测量实际 NumPy log/log1p 的损失差误差。16 个固定输入对上的最大已观察误差上界为 `7.13201575315018298512533e-14`。这只描述已检查输入及当前 NumPy 2.3.5 环境，不是全域 libm 误差证明。控制中的 top-k 比较使用计算后 loss scalar 的 Fraction 精确和，故没有把额外 mean 归约误差混入该项核验。

## 8. 目标期望损失非增的条件

设当前历史的真实终端正标签概率为 theta，父预测为 p。若提议 r 位于 p 与 theta 之间，则本模块输出 q 位于 p 与 r 之间，也就位于 p 与 theta 之间。真实条件交叉熵

\[
L_\theta(x)=-\theta\log x-(1-\theta)\log(1-x)
\]

满足 `L'_theta(x)=(x-theta)/(x(1-x))`，因此沿 p→theta 方向移动不会增加条件期望损失：

\[
L_\theta(q)\le L_\theta(p).
\]

如果新 cell 的理想 forecast 就是真实条件概率 theta，而理想两 cell gate 提议为 `r=w p+(1-w)theta`，其中 `0<=w<=1`，便满足上述方向条件。不需要 oracle 标签输入，方向来自该已知模型假设。若输出因网格约束未移动，则只能得到非增，不能得到严格收益。

共同 clipping 也不会破坏这个条件结论：裁剪后的点要么一起停在同一边界，要么仍沿使真实交叉熵下降的方向移动。这个结论使用真实 log 函数，实际 log/log1p 误差仍按上一节处理。

“理想 gate”不能直接替代浮点实现条件。严格的执行版本要求**实际提议 scalar 确实位于实际父 scalar 与真实 theta 之间**，或另有方向及误差分析。近端舍入、cell 模型失配或未知 theta 都可能使该条件不成立。因此没有承诺任意未知任务、任意提议或有限样本都会有收益；独立新任务协议仍必须验证目标质量。保持界与这一条件收益结论是两件事。

## 9. 冻结实现和确定性控制

公开接口为 `safe_binary_blend(parent_p,proposal_p)->float`；`ratio_audit` 返回实际正、负 scalar、精确比率、存储位模式、二分次数及下一点不可行检查。若调用者持有 NumPy scalar，应显式转为 Python float，而不是依赖本函数悄悄转换类型。

算法源 SHA256 为 `217ac6498dd7316d2e6f7e2704447cfc04030638de8e6322e5e719f7777c7fca`。执行前冻结协议 `DETERMINISTIC_PROTOCOL.json`，SHA256 为 `7e089ef1644ad5a101d04b76de4f881196047cae8f1d8214529dabddfc8b1dd8`；结果位于 `control_run_001/SAFE_BLEND_CONTROL_RESULTS.json`，SHA256 为 `dab1d65ffa07924a846ed7ff1d7bc6ef1796c2f42c9fba8e120315d9c6ca8ea8`。

16 个确定性输入对覆盖 0 邻域、最小 subnormal、normal/subnormal 分界、0.5 两侧、1 邻域、相同输入和相邻值。另覆盖 signed zero、NaN、无穷、端点及非法类型。共174个断言通过，包括三个有限 subnormal 网格的独立穷举、最大性、共同 clip、真实评分界及双方可能标签的处理。174是同一次确定性控制的断言数，不是174项独立研究实验。

主选择器未使用 log 或 nextafter。三项补数反例均在选择器的两个实际 scalar 约束内，证明舍入项确有必要，而不是实现违反约束。所有执行新增模型调用、随机抽样、任务标签及任务 episode 均为零。

## 10. 与原目标的关系

这一步对任意二值预测提议提供可检查的逐样本输出保护，能承接 Bayesian gate 或其他提议来源。它没有改变 gate V2、训练任何 cell 权重，或消除未知大模型权重反演的可识别性困难。输出保护也不等于目标收益；后续采用仍需要冻结的新任务质量验证、实际评分误差与操作成本记录。

原始评分源：

[1] `independent_oracle.py` 的 `losses/score`，固定 SHA256 `c16d17e59711160a5a2174efdc492dcc80d9d66b5e40feb623a2dd2d7f9d2dde`：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/565e0daa7b861b4f1d2f731a4bc57c58f8fe5570/tools/hcsn/phase_type_stem_20270101/independent_oracle.py

[2] 本轮原 `cold_consumer/phase_worker.py` 的 `score_tasks`，冻结 SHA256 `5e34238beac9422c0488ea5890366a55079d776b7b5d96891ee63bdb1d198fd4`；各组分别对实际 loss scalar 排序并取最坏5%均值。原文件及冻结协议保存在本任务目录，不因本模块变化。
