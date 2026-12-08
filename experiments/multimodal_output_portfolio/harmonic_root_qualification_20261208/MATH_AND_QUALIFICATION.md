# 真实量化四模态生成器的 harmonic 梯度接口：候选与资格范围

## 1. 本候选具体解决什么

`harmonic_q_gradient_v1.py` 只实现一个固定条件生成分布上的

\[
q(\theta)=\mathbb E_{Y\sim P_\theta(\cdot\mid x,a_{1:H})}
 \left[\frac{1}{1+k(Y,y_*)}\right],\qquad D\text{ 估计 }\nabla_\theta q.
\]

`x` 是完整冻结public input，`a_{1:H}` 是预先固定的content schedule，`y_*` 是只用于离线评分的独立冻结target。`Y` 是现有完整 PNG / PCM WAV / timed lossless APNG / two-label UTF-8 text 的实际量化输出；`k` 是既有 `joint_kernel_v4.kernel`，不是新拟合critic，也不是以前 proper U-score 的粒子间pair项。预定终值是 `V=1+k`，因而 `V∈[1,2]`、`X=1/V∈[1/2,1]`。

这是一项合成离线效用下的梯度接口资格。actor与两个learned critic完全冻结且不调用；encoder、Hepta core、四模态decoder保留autograd。整个模块不构造optimizer、不更新参数、不做action selection、不把target交给policy，不宣称多步controller、语义可靠性或全局最优已闭合。

新模块依赖原封存 temporal v2 的**环境无关**model/kernel/codec代码，base manifest精确为 `88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433`。它不修改这个封存树，不继承其尚未完成的科学资格。模块调用 `runtime_identity()` 记录完整环境，并检查单线程和deterministic；它不调用 temporal 的 Kaggle-only `validate_runtime()`。

## 2. 全1071文本law的精确Rao–Blackwell化

真实decoder的两head分别有63和17类，共1071组合。条件数据集常见的16种target支持不等于模型只输出16种结果；截掉其余mass会更改训练law。

固定canonical媒体与target的距离为 `d`。kernel只依赖两个text head是否等于其target，故1071组合可按 `(match,match)`、`(match,mismatch)`、`(mismatch,match)`、`(mismatch,mismatch)` 四组精确折叠。对组 `g`，令 `m_g∈{0,1,2}` 为mismatch数，`w_g`为完整两head概率之积，则

\[
k_g(d)=\frac13\sum_{h\in\{0.1,0.3,1\}}\exp\left[-\frac{d+m_g}{2h^2}\right],\quad
C=\sum_g\frac{w_g}{1+k_g(d)}.
\]

每组先取reciprocal，再按概率加权；`1/(1+E[k])`是另一个量，不得替换。mismatch mass通过**完整其他类别的sum**计算，保留全部off-target质量，避免浮点 `1-p_target` 抹掉小概率。完整text probabilities保留autograd，两head没有采样score重复计数；实际text样本依然由原emission RNG生成并写成真实媒体文件，只是不参与已经解析积分的X和score。

模块含一个资格专用oracle：逐1071组合调用原NumPy canonical kernel，形成完整reward矩阵，再与两个完整probability向量相乘。它与四组公式有不同的实现路径，可核对值和两head全部logit梯度。此oracle不是normalizer的1071次generator调用。

## 3. D的完整混合law梯度与同raw augmentation控制变量

每个generator粒子使用显式独立core和emission RNG。Hepta core继续使用已审global-hit atom与conditional-survivor transport；每一步、每层、每coordinate的global-H log mass全部相加为 `L_H`，没有只保留末步或仅保留命中项。

现有 `registered_emission_particle` 保留同一次Gaussian raw latent `L`。量化后的actual output给出C；同raw latent上的有界连续transform给出proxy `P_fixed`；把同一个Gaussian innovation重参数化连接回decoder mean，得到 `P_path`。两个proxy都使用完整text law和同一个reciprocal组公式。

单粒子的autograd surrogate为

\[
S=C-P_{\rm fixed}+P_{\rm path}
  +\operatorname{sg}(C)L_H
  +\operatorname{sg}(C-P_{\rm fixed})L_{\rm raw\ Gaussian}.
\]

`sg` 表示停止该系数的梯度。最终D取K个独立粒子的 `∇S` 均值。C中的direct text梯度保留；proxy的两条direct text梯度抵消。媒体部分没有对round操作使用straight-through，也不把raw-dependent proxy从quantized-cell likelihood score中减掉。

条件于完整core轨迹，原Gaussian score与重参数化恒等式给出

\[
\mathbb E[\nabla P_{\rm path}]
=\mathbb E[\nabla P_{\rm fixed}+P_{\rm fixed}\nabla L_{\rm raw\ Gaussian}],
\]

因此proxy只改变估计器，不改变 `q=E[X]`。全trajectory H项使用完整C作为未来回报；core的continuous-survivor路径导数仍经所有后续shared/slot/decoder递推传播。这是一阶、理想实数混合law的表述，依赖合法条件transport与可交换微分/积分的常规正则性。有限PRNG不因seed不同就得到数学独立证明，binary64也没有精确无偏证书。新模块沿用原核的数值拒绝域，不丢弃失败后继续只报成功样本。

`mean+(latent-mean).detach()` 在机器算术上可能有少量重建误差，因此两proxy的值用预定绝对16×FP64 epsilon检验，原始差额也写入receipt；没有把此检查冒称全局roundoff证明。此容差仅检查同augmentation的两条proxy表达式，不用来改动canonical utility或过滤观察。

## 4. 面向独立normalizer的接口

`condition_identity` 绑定完整source、模块源码hash、model execution/parameter身份、public和target摘要、固定schedule、外部kernel/codec profile、utility定义以及实际runtime。`estimate_q(... role="D", count=K_D, draw_id=r)` 返回所有X、完整D张量/None以及原始结果receipt。`role="NORMALIZER"` 返回另一组独立owned streams的X，使用no-grad生成，逐粒子都从同一public input、同一theta重新encode并执行完整suffix。

seed只从单独的 `generation_stream_binding` 派生：base generator source、model execution、public input、固定schedule、codec和runtime，加上role、repeat id、particle index及core/emission类型。这个binding明确排除private target与score-only字段；完整objective identity仍绑定target和效用，用于D/A同条件准入。因此同一public/model/schedule/role/draw下只改target时，所有生成轨迹、raw latents、actual media与core/emission RNG必须完全相同，只有离线score/梯度可变。不会把一条不断演化的路径当成iid suffix，也不会从缓存K粒子中无放回抽样构造乘积。`check_independent_packets`验证两个完整原receipt、每个科学文件、同条件、相同generation binding、不同role、无seed交集以及返回D与原tensor packet的一致性。它只准入这两个packet，**不替外部normalizer证明其公式**。

若以后用harmonic root `H=1/q`，需要独立估计 `q^-2` 的A，然后使用 `-stopgrad(A)*D`。不得用同一D粒子构造A后仍宣称population root梯度；也不得先用A选action，再复用这个被selection条件化的A乘D。

control_theory已单独给出固定预算K=12候选：

\[
A_{12}=\sum_{n=0}^{12}(n+1)\prod_{j=1}^{n}(1-X_j).
\]

它无偏于截断系数 `T_12`，不是精确 `q^-2`；其独立乘积梯度无偏于明确primitive

\[
\widetilde H_{12}(q)=\sum_{n=0}^{13}(1-q)^n.
\]

对本域q∈[1/2,1]，系数相对bias≤15/16384≈0.0915527%；primitive相对value gap≤1/16384≈0.00610352%，绝对value gap≤1/8192。这个primitive不是constant-preserving certainty equivalent：常数V=2时取值为2−1/8192。可称它是原harmonic H的有界偏差梯度，或另一个非归一化primitive的无偏梯度；不能把它直接逐层替换harmonic continuation并沿用原NDU profile。以上是理想law的解析tail bound，不是对有限sample梯度误差的置信区间。本模块暂不实现A、root组合、random-N或任何截断装成无偏的路径。

## 5. 已实现的保留与不变量

每次估计先保留PLAN、完整MODEL_BEFORE、public tensor和target canonical数组。每一个实际transition之前保存完整state/core RNG，之后保存原core trace；每个粒子保存raw Gaussian latents、所有text probabilities、四组概率/reciprocal、两个proxy、完整H和Gaussian log scores、terminal state与两个RNG前后摘要。

每粒子真实生成并read back四个媒体文件。结果分别计数generator particles、core transitions、actual media files、解析text groups；不会把4组或1071 oracle项当作生成次数。最终D保留所有被训练generator参数的原shape、值以及真实None，不把None写成zero。`torch.autograd.grad`不修改参数`.grad`；所有参数前后字节、frozen heads、flags、public、target、source和runtime必须完全不变。每个owned core/emission RNG按实际生成推进，逐粒子保留前后状态；另行检查进程global Torch RNG前后字节相同，不能把这两种不变量混称“RNG不变”。最终receipt绑定完整文件清单。任何异常保存原planned streams、已完成前缀和trace，不自动重抽、不把partial population当complete。

计时包括本模块的validation、实际生成、文件写/read与保留；nested粒子timer不与outer timer重复相加。没有声称测量全部硬件生命周期成本，或本目标包含真实physical-cost梯度。

## 6. 建议最小资格：新owned Colab独立study，0 optimizer

本地容器无Torch；当前仅AST审查，尚未运行以下任何科学资格。outer协议需在运行前冻结新source manifest、原ancestor文件hash、新数据namespace和全部owned seeds，并绑定独立Colab环境。现有只读probe的18-field environment SHA为 `625b8239e4a04ba1cb0ce64ba25149482a08e6679e24e728e32087dc29b6e9e9`（Python3.13.18 / Torch2.14.1+cpu / NumPy2.4.6 / Pillow13、单线程、FP64模型）；它只是环境probe，不是本候选资格。

只建议以下直接检验新增风险的检查，不重复跑所有旧项目：

1. **完整文本law oracle。** 四组公式对1071逐组合canonical oracle：覆盖两个target label边界、普通/集中text law、相同/不同媒体。比较value以及全部80个logit梯度；专门加入大off-target mass和极小off-target mass。把只取16组合以及倒数放到期望外的错误实现作为明确反例。
2. **CV恒等式和raw-law适配。** 在固定原registered Gaussian emission接口上，以独立数值积分或已知一维量化参考检查 `C-P_fixed+P_path+(C-P_fixed)logp_raw` 的期望梯度；不得用逐seed有限差分给混合law梯度背书。另核查完整raw latent和proxy共享augmentation，所有媒体维度进入距离，所有text类别进入C。此检查只审新增reciprocal reward/CV代数，不替代真实整模检查。
3. **真实原ancestor的完整D。** 四原ancestor分别跑两个预定新namespace条件，例如 `(source0,mask9,H1)` 和 `(source1,mask15,H3)`，每condition K_D=4。应有32实际D粒子、64core transitions、128实际媒体文件；保留所有参数梯度和None、真实hit/survivor trace、actual text/output/RNG、无optimizer与模型前后byte一致。资格记录所有命中计数，不能把未访问的核分支说成已验证。
4. **独立normalizer packet通道。** 若root把K12候选纳入本次同一个新协议，每condition独立12次完整重启生成、无grad，得到96normalizer粒子、192core transitions、384媒体文件。与D合计128粒子、256transitions、512实际媒体文件。原始X、乘积、每项和tail证书由独立normalizer模块保留，`A`必须detach；不得把sample `q` 的倒数或其平方作为该系数。
5. **信息、状态、来源与失败准入。** 校验不同role/重复draw的owned identity；拒绝stream重叠、条件或theta变化、缺失/改写媒体、替换梯度packet、partial population及坏source。增加一个同public/model/schedule/role/draw、只修改离线target的实际生成对照：完整objective identity应变化，generation stream identity、core trace、raw latents、actual媒体和所有RNG前后必须字节一致；score允许改变。此重放产生的真实额外particles/transitions/media须单列计数，不隐含在上面人口内。实际评分的target不被传入encode/advance/outputs。所有真实失败作为失败保留，绝不通过删请求/换seed放行。

`qualify_harmonic_q_v1.py` 已将上述新增代数与真实D检查写成outer runner可调用的两个函数。`qualify_components(output)` 固定8个1071全枚举案例（每例80个logit导数）、两个错误law反例、极小off-target质量保留，以及两个Gaussian均值各32/64阶Gauss–Hermite的smooth-CV恒等式；量化canonical score单独对全部256 cell解析积分，不把不光滑canonical score的Hermite近似当reference。单个image坐标使用原768坐标归一化，其他媒体坐标固定相等，此缩减参考只检验新增公式。

`qualify_ancestor(model, ancestor, source_manifest, output)` 固定上述H1/H3两条件各4个主D粒子，各额外1粒子target-only重放。每ancestor共10粒子、20transitions、40媒体；四祖先共40粒子、80transitions、160媒体。若outer同时加入每条件12个normalizer粒子，总人口为136粒子、272transitions、544媒体。两个资格函数不自行批准环境或ancestor，outer必须先验证独立协议、环境与完整祖先输入pins；所有target-only重放明确排除于主D均值及normalizer样本。当前仍未实际运行。

通过标准是上述完整人口及不变量实际通过，并由独立reader核实所有原文件。只看非零梯度、只看4组值相近、只有artifact存在、只有provider成功均不足以宣称完整资格。失败应定位到原输入、原seed、原参数和原数值域，再以新身份修复。

这个资格能够推进“真实全图reciprocal效用D接口”和“固定预算harmonic root近似梯度系数”的具体blocker。它仍然不提供模型训练收益、多步NDU Bellman闭环、校准continuation critic、反馈优于最强相同compute基线、自然语义效用或连续时间模态portfolio的证据。
