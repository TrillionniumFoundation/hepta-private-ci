# Fixed-clock joint score：唯一窄工程门（前瞻冻结）

## 1. 状态与精确输入

本门只验证新 NumPy/F64 score 接口。源码已经 AST 检查；尚未 import 候选、计算数值 oracle、调用 sampler 或训练。不得把已通过的 one-hit sampler 门计为本门通过。

| role | Git blob | bytes | SHA256 |
| --- | --- | ---: | --- |
| score | d14a18e3022dd984923c50008966d7bef4dcf47b | 5494 | bdb5f25cdc8c89f9b239710b9dfdb59dab3881e7b8e842d759724edc11b30386 |
| n=0 reference | 607ec103d97a4abb6fa4805a658b5abbfb5fc996 | 7663 | 09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac |
| verifier | ec1b6801af532029d213313d4e8da1f15e2df54c | 17759 | db0441cd0f597c85a34abff865d420a3d88526bbf6c0da0109d0849ee7f6e435 |

API 合同为 905bbac477c4295a48ecb19d804c5ac741a84073。数学证明为 FIXED_CLOCK_SCORE_ZH.md（28940edb1233f65c97847788a1a75d937ebb5472）；本门不扩大其共同观察、支配条件或数值域。

## 2. G1：normalization、score 相消与 μ 停时恒等式

物理参数固定 g=σ=h=3/4、b=5/4、μ∈{−1/2,0,1/2}。每一行只使用无条件 hit 密度和无条件 survival 密度，不另加 Bernoulli 因子。

采用 Gauss–Legendre 的两个固定阶数 32、64，不根据结果增阶或改区间：

- hit：八个 dyadic panels [h/2^(j+1),h/2^j]，j=0,…,7。
- survival：十六个等宽 panels，覆盖 [0,Umax]，其中 Umax=g−μh+12σ。
- 独立 E[D]：在 [0,h] 十六个等宽 panels 积分 1−H(t)；H 和三个偏导由独立 math.erfc 反射 CDF 表达式计算，不调用被测 score 或 sampler CDF。

每个阶数分别检查 hit 的 mass/三个 score 积分为 H/∂H，survival 为 1−H/−∂H；合并 mass 为 1、score 为 0。另检查两分支 duration 期望等于独立生存积分，且 Iμμ=E[D]/σ²。这里仅验 μ 方向 Fisher，不计算 g/σ 方向二阶矩。

每个 mass、score、duration、μ-Fisher 的绝对差上限为 5×10⁻¹¹；32 与 64 阶的完整汇总向量差上限为 5×10⁻¹²。全部三行、两个阶数均须通过，不能选择更好的一行或分辨率。

### 显式截尾上界

令 φ 为标准正态密度、I_j(a)=∫ₐ∞x^jφ(x)dx。e>2 给 φ(12)<2⁻⁷²；Mills 上界和积分恒等式给
\[
 I_0(12)\le 2^{-72}/12,\quad I_1(12)<2^{-72},\quad
 I_2(12)\le(12+1/12)2^{-72}.
\]
源码用 Fraction 保留这些有理上包络，不使用 F64 结果去声称外向舍入。

hit 被省略的 s<h/256 满足 x=g/(σ√s)>12。由
\[
 f_\mu(s)|ds|=2e^{\mu g/\sigma^2}
  e^{-\mu^2s/(2\sigma^2)}\phi(x)dx\le6\phi(x)dx
\]
及下列 score 包络，得到每个输出指标的尾界：
\[
 |S_g|\le\tfrac43(1+x^2)+\tfrac89,\quad
 |S_\mu|\le2,\quad |S_\sigma|\le\tfrac43(x^2+\tfrac83).
\]
μ-Fisher 因而只需要 24 I₀；duration 尾不超过 (9/2)I₀。

survival 的 U≥Umax 对应 y=(U−g+μh)/(σ√h)≥12/√h>12。使用 p⁰≤Gaussian、κ≤1，得
\[
 |S_g|\le\tfrac{16}{9}y+\tfrac43,\quad
 |S_\mu|\le\tfrac43y,\quad
 |S_\sigma|\le\tfrac43(y^2+3).
\]
由精确系数 h/σ²=4/3，其 μ-Fisher 尾不超过 (4/3)I₂；duration 尾不超过 (3/4)I₀。输出 JSON 保留所有七列的精确有理尾界；每一界均小于 10⁻¹⁸。

这些是理想积分的截尾界。Gauss 阶数差、libm 及实际 F64 运算没有被合并成严格总误差区间；本门是具有独立恒等式和可忽略尾部的确定性工程核验，不把数值 refinement 当作全域误差证明。若以后增加 g/σ Fisher，则涉及 I₄，不能沿用本门 I₀/I₁/I₂ 的范围。

## 3. G2：固定观察有限差分与 mixed 广播

三条 μ 各取 hit s=1/4、survival U=3/8；对 g、μ、σ、b 使用两个固定中央差分步长 10⁻⁵、5×10⁻⁶，共 48 个 scalar FD。每项须满足 |FD−score|≤2×10⁻⁸(1+|score|)。

另用预声明的 3×8 数组偶数列切片，得到非连续 3×4 mark/observation；四物理 shape 为 (3,1)、(3,1)、()、(4,)。逐元素 scalar 对照及四个输出的差上限为 2×10⁻¹⁴；survival 的 log-density 与前四 score 列须和冻结 n=0 调用逐位相同。该逐位检查验证接线，不冒充第二个独立 survival law 实现。

## 4. G3：reset 重构、后续 barrier 路径与 VJP

显式检查三状态×四参数 Jacobian。三个固定稠密方向、两个差分步长核对完整广播 VJP，共 6 个 FD。上游 log-density/state cotangent 和方向均由源码中的固定数组给出，无 RNG。

再用两个固定两段 history：第一段 hit s=1/4 或 survival U=5/8，第二段 survival U=3/8。第二段初始 gap 必须由第一段 state 输出读取。对共享 barrier 的两个步长，共 4 个 FD，检查
\[
 \partial_b(\log p_1+\log p_2+V_2)=
 \begin{cases}1+S_{g,2},&\text{第一段 hit},\\1,&\text{第一段 survival}.\end{cases}
\]
hit 行还须满足 |Sg,2|>1/4，确保“错误 detach 后预测为 1”确实会漏掉可检测的路径项。两段仅是固定观察 likelihood/state 函数，不调用 Brownian sampler，不是训练或总体估计。

G3 全部 FD 使用同一 2×10⁻⁸(1+|analytic|) 阈值。

## 5. G4：21 个预声明拒绝

覆盖标记类型、F32/非有限/空输入、四物理域、clock 类型与域、hit 的 s=0/s=h/s>h、广播不匹配、极大 survival gap、极小 hit time/clock。每条须抛出声明类型且错误信息对应预期原因；数值极小值允许报告浮点下溢或明确 subnormal variance，不允许静默裁剪后继续。固定 cohort 没有重采、过滤或替换。

## 6. 唯一执行、资源与留档

复用已经审过的 bounded-runner 结构，最终 runner 及精确闭包需在首次执行前由 root 审定。计划 Python 3.12.16 / NumPy 2.3.5、1 CPU、256 MiB、nice=15、CPU soft/hard 8/9 秒、wall 10 秒、CORE=0、全部数值线程=1；进程组消失检查及最多 2 秒 cleanup 按既有合同处理，残留组不得记通过。

执行前核三源码及 runner 的精确字节并保存独立 snapshot。verifier 从已读取且已核 hash 的同一 bytes 编译 source/reference，避免 hash→re-read 间隙；执行后再次核原件和 snapshot。source 中的 metadata 常量不替代这些实际检查。

每组在检查前保存结果行；失败保留当前 partial、已完成 groups、异常、stdout/stderr、资源和 source-before/after 原件。只接受四组全部通过。任何首跑失败都先归档，修复须保持独立版本并由 root 再授权；不得自动改 cohort、容差或重试。

本门没有 Torch、自动微分运行、随机输入、sampler 调用、GPU、模型或训练。即使通过，也只闭合当前解析 score 接口的这组工程性质，不证明 F64 inverse-CDF sampler 的精确程序 score 或全部训练目标已获无偏梯度。
