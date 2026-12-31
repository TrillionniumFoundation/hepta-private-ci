# 原训练目标中的严格支配：保存图像、固定静音替换的精确实提升证明 V1

## D0. 对象、原件和实际执行范围

本证明对应仓库 TrillionniumFoundation/hepta-private-ci 的固定 commit
31c70c29434b8b7a9a356b827a359b0cbcb4e429，
前缀 P=research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/。
唯一数值输入是 P/actual/results/RESULT.json：
Git blob 04d40769c513e279ea3b4175e9b48ccda83dedda，
391831 B，SHA256 d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080。

采用的数学公式来自冻结原训练源码 training_implicit_ndu.py、
training_law.py、training_models.py、training_baselines.py；
这些文件的完整发布路径、Git blob、SHA256 与阅读范围见 READ_SOURCES.json。
原训练报告及原审核记录保留原字。本证明未修改其目标、策略结果或负结果。

本批只运行独立保存数据算术：SOURCE_FREEZE 在运行前封为 immutable blob
81055072125f0b3f9e58083be0a4534aefd20273，并全文读回。
2,628 个检查全部通过；8 组，1,024 个原值/替换值映射，512 个严格语音改善。
新模型前向、模型反向、训练、native、采样、sqrt、标量求根、provider 均为 0。
这里的“通过”仅指该保存数据算术，不是新部署策略或原私有梯度的重新执行。

## D1. 精确提升与固定策略

原 JSON 的每个有限 binary64 标量先恢复为该二进制数的精确有理数；
不将其十进制显示当成任意精度测量，也不将未舍入的真实波形损失与它混同。

四臂 original_mean、original_ndu、context_mean、context_ndu，
各取 validation、test，共8组。对每组定义长度128的向量：

- y^0 为该臂该 split 保存的全部 continuation，前64是图像，后64是语音；
- y^1 前64项逐位保留 y^0，后64项取同 split 的 mean_image_silence 基线保存语音 continuation；
- p_i=1/128，不改变任务权重、样本顺序或任何旧图像；
- 替换规则对全部语音固定为零波形，不是按样本选择较好输出。

源 training_baselines.py 明确以同一 datasets[split] 的 target、lengths 调用同一 terminal；
training_passes.py 与 training_models.py 的原始顺序是 image64 后 speech64。
本审阅完整阅读这些源码并连接原报告/已有审计。没有重新读取私有波形或重新计算 MSE。

独立算术逐项核得：

\[
\Delta_i=y^1_i-y^0_i=0\quad(i<64),\qquad
\Delta_i>0\quad(i\ge64).
\tag{D1}
\]

每组64个原 speech MSE 也分别严格大于保存的 silence MSE。
MSE差仅作额外原值核对；证明直接使用保存 continuation 的精确提升，
不假定浮点 terminal 的舍入可以消去。全部 JSON pointer、原 binary64 word、
整数分子/分母和精确差都在 ATOM_MAPPING.jsonl。

## D2. 必须使用同一原目标

各臂统一评价的原风险目标是

\[
\mu(y)=\sum_i p_i y_i,\quad
v(y)=\sum_i p_i(y_i-\mu)^2,\quad
F(y)=\mu(y)-\beta(\sqrt{1+v(y)}-1),
\tag{D2}
\]

其中 delta=1、rate=0，beta 为原 binary64 .1 的精确提升：

\[
\beta=\frac{3602879701896397}{36028797018963968}.
\]

外层为 U(y)=H^{-1}(F(y))，H(u)=a u+\lambda\log\cosh u，
其中 a 是原 Python host 计算 1.0+1.0*.02 后得到的 binary64 1.02，
lambda 是 binary64 .005：

\[
a=\frac{2296835809958953}{2251799813685248},\qquad
\lambda=\frac{5764607523034235}{1152921504606846976}.
\tag{D3}
\]

a 不能偷换成数学十进制 51/50，也不能换成 1+Fraction.from_float(.02)。
两者都是其他实提升合同。本证明采用原已形成系数。
全部 beta、delta、rate、概率与 H 在两端相同。

这就是原 mean−sqrtvariance profile，未替换为 simplex robust extension、
每模态各自算根、条件 NDU 平均，或新的调参目标。

## D3. 整个共同凸盒上的严格单调性

对每组令

\[
\ell=\min_i(y^0_i,y^1_i),\quad h=\max_i(y^0_i,y^1_i),\quad W=h-\ell.
\]

核验给出两端均在[-9/4,-1/4]，所以 W<=2。
考虑完整凸盒 K=[ell,h]^128，包含整段 y(t)=y^0+t\Delta。
对 K 上任何 y，不只两个端点，mu(y)也在[ell,h]，
s(y)=sqrt(1+v(y))>=1。直接微分得

\[
\partial_{y_i}F
=p_i\left[1-\beta\frac{y_i-\mu(y)}{s(y)}\right]
\ge p_i(1-\beta W)>0,
\tag{D4}
\]

因为 beta*W<=2*beta<1。
该估计对负的 y_i-mu 仍成立：此时括号反而大于1。
因此这是整盒的真导数下界；不依赖端点 q_free 标志或抽样到的方向。

沿线段积分，利用全部 Delta_i>=0：

\[
F(y^1)-F(y^0)
=\int_0^1\sum_i \partial_{y_i}F(y(t))\Delta_i\,dt
\ge (1-\beta W)\,\overline\Delta>0,
\quad
\overline\Delta=\frac1{128}\sum_i\Delta_i.
\tag{D5}
\]

最后的严格性来自至少一项严格增加；本数据每组有64项。
这同时回答风险惩罚变化问题：即使方差增加，原目标在该共同盒上
仍严格坐标递增。不能仅凭均值增加而跳过本节。

## D4. 无需求根的外层效用改善下界

Popoviciu 不等式在宽2盒上给 v<=1。
又 sqrt(1+v)-1<=v/2，对整盒可得

\[
-\frac94-\frac\beta2\le F(y)\le-\frac14<0.
\tag{D6}
\]

a-lambda>0，故 H'(u)=a+lambda*tanh(u)>0；
H 连续严格增加且端点无穷时分别趋向正负无穷，因此全实域唯一可逆。
logcosh(-4)<=4 给

\[
H(-4)\le -4(a-\lambda)<-\frac94-\frac\beta2,\qquad H(0)=0.
\tag{D7}
\]

中间严格有理不等式已由独立算术检查。因此整盒 U(y)位于(-4,0)。
在两个根之间 H'<=a；D5又保证 U_1>U_0，故

\[
F_1-F_0=\int_{U_0}^{U_1}H'(u)\,du
\le a(U_1-U_0).
\]

结合D5：

\[
\boxed{\quad
\Delta U\ge
\frac{(1-\beta W)\overline\Delta}{a}>0 .
\quad}
\tag{D8}
\]

全部右端为精确有理数。验证不调用 sqrt、logcosh、tanh、根求解器
或原隐式 backward；不是用机器报告的近似 U 相减冒充严格下界。

## D5. 八组实际保存算术

下表仅显示精确有理下界的十进制近似，显示值未声明向下舍入。
严格数值对象是实际 RESULT.json 的 F_gain_lower、U_gain_lower 分子/分母。

| 臂 / split | 严格语音项 | mean(Delta)约值 | Delta F 下界约值 | Delta U 下界约值 |
|---|---:|---:|---:|---:|
| original_mean / validation | 64/64 | 1.47709639097e-4 | 1.45539136612e-4 | 1.42685428051e-4 |
| original_mean / test | 64/64 | 1.47388580991e-4 | 1.44928681012e-4 | 1.42086942169e-4 |
| original_ndu / validation | 64/64 | 1.47710660844e-4 | 1.45540146763e-4 | 1.42686418395e-4 |
| original_ndu / test | 64/64 | 1.47389560173e-4 | 1.44930478769e-4 | 1.42088704676e-4 |
| context_mean / validation | 64/64 | 2.36049226968e-4 | 2.32502839174e-4 | 2.27943959975e-4 |
| context_mean / test | 64/64 | 2.39315857003e-4 | 2.35193790642e-4 | 2.30582147688e-4 |
| context_ndu / validation | 64/64 | 2.36050478679e-4 | 2.32503989839e-4 | 2.27945088078e-4 |
| context_ndu / test | 64/64 | 2.39323702543e-4 | 2.35201404201e-4 | 2.30589611962e-4 |

例如 original_mean/test 的严格下界是

\[
\Delta F\ge
\frac{216897028705425521763914308928677604169679032315}
{1496577676626844588240573268701473812127674924007424},
\]
\[
\Delta U\ge
\frac{216897028705425521763914308928677604169679032315}
{1526509230159381506589944649773820746446369628094464}.
\]

这个例子不作逐点最优选择；所有组均采用同一个“语音全静音”规则。

## D6. 结论边界与最小后继

证明已经闭合的是：上述固定开发留出分布、保存标量和原精确实提升目标下，
每个训练终态都有一个保持其图像、统一替换语音的严格更优有限输出向量。
原已有 mean_image_silence 基线替换了图像和语音，因此不能代替此逐坐标比较。

尚未闭合：

1. 新机器策略的实际部署、setup、语音省算、硬件/传输成本与动作可行性；
2. 从保存scalar leaves到波形MSE真实算术/浮点端点的误差桥；
3. 原开发留出之外的数据分布、语义质量、听感和同context联合生成效用；
4. 任意神经参数下的可达性、完整动态 STOP/portfolio 最优或全局训练最优。

若要加入真实成本，必须保持原完整目标中的 cost 合同，并重新比较包含成本的向量；
不能由“调用次数似乎更少”自动推出完整目标改善。
当前无需额外8次scalar root：它们不能增强D8的严格性，也不能填上这些不同缺口。
