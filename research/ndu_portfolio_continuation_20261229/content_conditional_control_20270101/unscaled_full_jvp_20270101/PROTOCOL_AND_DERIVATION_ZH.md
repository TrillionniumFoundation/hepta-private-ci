# 原 unscaled NDU 的完整一阶微分：有限律、Euler mark 与多时期接线

## 1. 本轮新增与范围

**历史 v1 状态：五组固定光滑样例通过之后，独立审计发现三个可复现的错误接受案例。原三个冻结源码与原 180 根结果完整保留；此实现不满足整个 finite 输入域的可靠接受要求。反例、严格界和后续 v2 分别记录。**

本目录提供标准库可执行的一阶 JVP，直接求原 unscaled 方程，补上冻结 autograd v3 对 profile 返回 None 所不能提供的参数链。保留 \(\beta(\sqrt{1+\operatorname{Var}Y}-1)\)，不把物理 h 偷换成 native 的 variance/delta 归一化，不改价格、风险偏好、冻结模型或 R5 科学源。

这是固定有限支持、固定状态转移拓扑、固定策略、固定槽数的光滑微分原语。它不是新的神经模型实验，没有训练参数更新、HIA、owner 或 native/Torch 调用。可训练 h/rho/lambda/beta 的导数计算能力与是否应当改变这些偏好参数是两个问题；本轮只给出前者。

数学来源沿用 [UNSCALED_NATIVE_CLOCK_EQUIVALENCE_ZH.md](../theory/UNSCALED_NATIVE_CLOCK_EQUIVALENCE_ZH.md)：原 model.py 的 Git blob c5ad976dfa066dc9718804a5e9471e9fdb06439a，冻结 autograd v3 的 Git blob 1dbd1e2f1a2c53b5c91ac08be323028d7bf48dd8，源提交 00b776c041b6861273df65d41462869a76b9d17e。新模块独立，不 import 或改写上述冻结源。

## 2. 精确实数方程与全部微分项

令 \(p_i\) 为正规化概率，净后继效用为 \(y_i\)，则

\[
\mu=\sum_i p_i y_i,\quad v=\sum_i p_i(y_i-\mu)^2,\quad s=\sqrt{1+v},
\]
\[
(1+h\rho)u+h\lambda\log\cosh u
=\mu-\beta(s-1)-hc. \tag{1}
\]

本接口采用 \(h>0,\rho\ge\lambda\ge0,\beta\ge0,c\ge0,y_i\le0\)。因此
\(D=1+h(\rho+\lambda\tanh u)\ge1+h(\rho-\lambda)>0\)，方程有唯一非正根；隐函数微分成立。若还要求控制算子的单调性、价值不变域或某个运行时域门，必须另核对应条件；它们不由“已求出一个根”自动成立。

对满足 \(\sum_i dp_i=0\) 的切向量，

\[
d\mu=\sum_i p_i\,dy_i+\sum_i y_i\,dp_i,
\]
\[
dv=2\sum_i p_i(y_i-\mu)\,dy_i
+\sum_i(y_i-\mu)^2\,dp_i. \tag{2}
\]

全部一阶 JVP 为

\[
du=\frac{d\mu-\frac{\beta}{2s}dv-(s-1)d\beta
-h\,dc-hu\,d\rho-h\log\cosh u\,d\lambda
-(\rho u+\lambda\log\cosh u+c)\,dh}{D}. \tag{3}
\]

式 (3) 可直接对任意上游参数方向求导，包含均值、方差、risk preference、running cost、节点 drift/curvature 及物理 h。不能只把 \(-hc\) 放在 Tensor 中，同时冻结 \(h\rho,h\lambda\)，然后宣称得到完整 h 导数。

实现为避免小方差的消减，用 \(s-1=v/(s+1)\)。同一恒等式用于 RHS 和 beta 导数，不改变目标。

## 3. 概率正规化是显式合同

一般 finite-law 入口接受非负权重 \(w_i\) 及 \(dw_i\)，\(W=\sum_iw_i>0\)，并明确执行

\[
p_i=w_i/W,\qquad
dp_i=(dw_i-p_i\,dW)/W,\quad dW=\sum_i dw_i. \tag{4}
\]

因此质量变化不能被忽略。若输入本来是合法概率及其零和切向量，式 (4) 化回式 (2)。对于 softmax logits，可由上游提供 \(dw_i=w_i\,d\ell_i\)，等价得到 \(dp_i=p_i(d\ell_i-\sum p_jd\ell_j)\)；本轮没有实现或验证 Torch 包装。

F64 概率 word 的实数和未必恰为 1。新模块计算**正规化权重语义的浮点近似**，并返回原总质量、总质量导数、正规化后的实际 F64 和与切向量和。它不冒充冻结 marked-event Python 独立舍入 words 后未再正规化的逐位程序。若需要复制那个程序的算法导数，需另外把它的质量和算术约定纳入合同。

所有权重严格为正且参数处于开放可行邻域时可做双侧微分。零权重、零 rate、零 fee、rho=lambda 等边界上的方向须单独判断是否只有单侧可行；函数返回光滑公式的形式切向量，不授权跨越可行域。中心差分的每一个扰动点独立检查可行条件。

## 4. Joint mark：物理时钟与随机费用均进入导数

固定源状态 i，每个 mark e 保留 destination、rate \(q_e\)、事件费用 \(\kappa_e\)。平行 mark 和 destination=i 的收费事件都不能合并丢失：

\[
p_e=hq_e,\quad p_0=1-h\sum_e q_e,\qquad
y_e=V_{\mathrm{dest}(e)}-\kappa_e,\quad y_0=V_i,
\]
\[
dp_e=q_e\,dh+h\,dq_e,\quad dp_0=-\sum_e dp_e,
\]
\[
dy_e=dV_{\mathrm{dest}(e)}-d\kappa_e,\quad dy_0=dV_i. \tag{5}
\]

一次事件费不额外乘 h；它通过事件概率进入均值和方差。只在 mean 中减 \(h\sum q_e\kappa_e\) 会漏掉 variance/covariance 以及相应导数，即使 destination 与源状态相同也一样。

euler_mark_jvp 用 exact Fraction 检查原 F64 h/rate words 的 \(h\sum q_e\le1\)，再产生 F64 权重及切向量，进入显式正规化合同。它保留无事件 atom，不跳过零 rate mark；支持固定合法方向的边界分析，但不声称任意零 rate 切向量都可双侧实现。

## 5. 函数与返回值

| 入口/结构 | 合同 |
| --- | --- |
| Profile(h,rho,lam,beta,c) | 单个物理槽的原目标参数 |
| Direction(h,rho,lam,beta,c) | 同方向的五个标量导数；默认 0 |
| finite_law_jvp(...) | 非正 atoms、其导数、非负 weights、其导数；显式 Work 计数器 |
| euler_mark_jvp(...) | continuation values/导数、固定整数 source/destinations、rates/fees 及其导数 |
| Work | root attempts/completions、H residual evaluations、JVP evaluations、实际 root wall seconds |
| 返回 dict | value、jvp、mu/v 及导数、D、七项分子、p/dp、质量诊断、观察 residual、point bracket |

一般 finite law 支持 1–128 atoms；Euler wrapper 加一个 no-event atom，因此最多 127 个 marks，状态向量最多 128 个值。输入拒绝 bool、非有限标量、错形状、负权重/费用/率、正 continuation value 和非法 Euler 总概率。导出的非有限计算报错，不退回一个默认梯度。

唯一根用有上限的二分法求解。对于 RHS<=0，理想实数 bracket 为 \([RHS/(1+h(\rho-\lambda)),0]\)；实际浮点运算有有限扩展和迭代上限。返回的 point bracket 与 residual **没有向外区间误差保证**，不替代先前 native enclosure 的严格误差边界。没有隐藏的 iterative solver、调用第二次 NDU 或将 JVP 称为训练步骤。

## 6. 多时期链与训练边界

固定策略的每一层按式 (5) 把下一层 \(V_{k+1},dV_{k+1}\) 送入式 (3)，从 terminal 的 \(g_\theta,dg_\theta\) 向后递推。终端 decoder、已知输入 encoder、条件 law、rate、费用模型等上游梯度须由真实计算图提供；这个原语不会从一个观测样本推断不可观测的条件概率导数。

资格中的三阶段例固定两个状态、三次 backup。h=(1/4,1/4,1/2)，dh=(1/32,-1/64,-1/64)，所以总物理 horizon=1 且一阶变化为 0。其六个节点均有非零 logcosh 曲率及同状态收费 mark，逐层传导 value 和 tangent。

若固定整数 N 而只改变每槽 h，则 T=Nh 也改变。若目标固定总时间，则必须像本例满足 \(\sum dh_k=0\)，或明确另一个时间参数化；不能在导数说明中忽略 horizon 变化。

本接口没有对 argmax、离散 action、top-k、terminal floor、事件支持切换、整数 horizon 或停止事件的不可微变化求导。唯一光滑最优 action 的局部 envelope 可以另外证明；有 tie 或动作切换时不能直接把固定策略 JVP 当作全局最优值的普通梯度。随机持续时间或新的信息到达时钟需要保留其合法条件律和递归结构，不能由同一个公共 h 标量替代。

## 7. 预先固定的有限验证

qualify_jvp.py 使用独立 Decimal80 forward：独立重新正规化、计算中心矩、用 exp/log 表达 logcosh，并用另一套二分解根；不复用 JVP 公式或本模块的 scalar solver。真实 work counter 分开记录 point 和 reference 根、H residual evaluations 与实际耗时。

固定五组：

1. 非单位质量权重且 dW!=0 的一般有限律；五个 profile 参数同时变动。
2. 平行 mark、同状态费用及所有 profile/rate/fee/continuation 链同时变化。
3. 仅物理 h 变化，检验概率链和节点显式 h 项缺一不可。
4. 同状态随机收费事件，仅 fee 变化，检验 variance 导数。
5. 三阶段、两状态、固定总时间的递归 JVP。

每组使用 \(2^{-3},2^{-5},\ldots,2^{-17}\) 共八个中心差分步长。预定接受门：基准 value 误差<2e-14；最后三点至少一点 JVP 误差<2e-11*(1+abs(JVP)) 且相对首点降低至少 500 倍；前四次缩小步长四倍的误差比均>10。检查以光滑函数的二阶中心差分收敛为目标，不把这些离散点当作一般误差定理。

预定工作量为 10 个 binary64 point roots，170 个 Decimal reference roots，共 180 个标量根。另有五个接口拒绝例，预期 0 root attempts。实际运行结果单独保存在 JVP_QUALIFICATION.json；源码/夹具 SHA 随结果保存。没有神经模型、参数更新、外部数据、native、Torch、HIA 或 owner 调用。

## 8. 实际接线的剩余条件

要进入真实训练，需要可观测且版本化的同 context 条件 law、上游可导参数化、真实完整费用和信息时钟；要进入 native/Torch，需要独立包装并验证域和梯度支持；要用于最优控制训练，需要固定政策或正确的策略导数/可微最优性条件。本轮提供完整一阶参数链及有限样例资格；后续反例表明 v1 的数值接受门仍需修复。全模态条件律、全局最优与模型质量还需要各自证据。

