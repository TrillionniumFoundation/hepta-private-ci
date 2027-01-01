# 完整收益的 L2 误差如何进入 NDU 候选接受门

状态：纯数学推导与源码审阅；没有新样本、模型、过滤器、策略枚举、求解器、梯度或原生执行。本文给出有条件的误差转移，不提供 Pocket 的完整收益耦合证书，也不改变任何旧质量拒绝、预算、恢复或生产权限。

## 1. 目标身份及已有结果

固定同一无量纲目标配置中的有限实数 beta≥0、Delta>0。对实随机变量 X∈L2，定义

$$
F(X)=E X-\beta\Delta\left(\sqrt{1+\operatorname{Var}(X)/\Delta}-1\right).
\tag{1}
$$

本稿只研究式 (1)。仓内完整创新矩表示已经给出同一个风险项及其导数，而实际单步递归值是

$$
T(X,r)=H^{-1}(F(X)+\Delta r),\qquad
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u.
\tag{2}
$$

两者不能同名。完整多期递归 NDU 也不自动等于“先累积全部收益，再计算一次 F”。若要这样接线，必须另有目标等价性证明。创新基不完整时，原 Z 风险与完整方差风险也可能不是同一目标。[S1–S3]

仓内已有矩误差、有限盒单调性、TV/W1 law 误差、固定策略耦合及两模型规划差。本文复用这些目标边界与接受逻辑，补充以完整收益 L2 耦合差为输入的界及其锐常数，不宣称发现新的 NDU 定义或一般误差传播方法。检索为固定主干与少量已知证明的定域检索，不是全仓或文献的不存在证明。[S4–S10]

## 2. 主定理：均值和中心化差应分开

令 X、Y 在同一概率空间上且均属于 L2。记

$$
D=X-Y,\quad a=E D,\quad
C Z=Z-E Z,\quad b=\|C D\|_2,\quad
\sigma_X=\|C X\|_2,\quad \sigma_Y=\|C Y\|_2,\quad
k=\beta\sqrt{\Delta}.
$$

则

$$
\boxed{
|F(X)-F(Y)|
\le |a|+k b
\le \sqrt{1+\beta^2\Delta}\,\|X-Y\|_2 .
}
\tag{3}
$$

**证明。** 常数随机变量与零均值随机变量在 L2 中正交，因此

$$
\|D\|_2^2=a^2+b^2.
\tag{4}
$$

风险惩罚可以写成

$$
P(s)=k\left(\sqrt{\Delta+s^2}-\sqrt{\Delta}\right),\qquad s\ge0.
$$

由范数反三角不等式，

$$
|\sigma_X-\sigma_Y|\le\|C X-C Y\|_2=b.
$$

函数 s↦sqrt(Delta+s²) 在非负半轴上的导数为 s/sqrt(Delta+s²)≤1，所以

$$
|P(\sigma_X)-P(\sigma_Y)|\le k b.
$$

将均值差加回得到第一步。再对二维向量 (|a|,b) 与 (1,k) 用 Cauchy–Schwarz，并代入式 (4)，得到第二步。证毕。

这比把均值项和标准差项都各自界为 ||D||2 后所得的 (1+k)||D||2 更紧。式 (3) 不需要 F 对逐路径收益单调；它与已有的有限盒单调门是不同性质。beta=0 时退化为 |E D|≤||D||2。[S4]

### 可用的更细信息

若有独立有效的证书 |a|≤A、b≤B、||D||2≤d，则可采用

$$
\epsilon_F=\min\{A+kB,\ \sqrt{1+k^2}\,d\}.
\tag{5}
$$

只使用已实际取得的证书对应项。没有中心化误差证书时不能把 B 填零；样本均值、样本方差和有限缓存差不是总体证书。均值相同若已证明，可用 kb；随机部分相同若已证明，可用 |a|。

## 3. 全域常数的锐性

若概率空间存在非零的零均值 L2 随机变量，选 Z 满足 E Z=0、||Z||2=1。设 beta>0，固定 epsilon>0，令

$$
Y_t=tZ,\qquad X_t=\epsilon+(t-\epsilon k)Z,\qquad t>\epsilon k.
$$

则 ||X_t−Y_t||2=epsilon sqrt(1+k²)，且

$$
F(X_t)-F(Y_t)
=\epsilon+k\left[
 \sqrt{\Delta+t^2}-\sqrt{\Delta+(t-\epsilon k)^2}\right].
$$

当 t 趋于无穷，方括号趋于 epsilon k，故比值趋于 sqrt(1+k²)。因此式 (3) 的全域常数不能普遍减小。这个锐性是上确界结论，不声称在有限方差的一对不同变量上取得该极限。

beta=0 时常数平移已达到常数 1。若概率空间只含常数随机变量，最优常数也是 1；不能在这种退化空间上声称必须用更大的 sqrt(1+k²)。以上全是符号构造，没有生成任何样例数据。

## 4. 有限方差或完整收益范围能进一步收紧

### 4.1 端点标准差给出的精确割线系数

有恒等式

$$
|P(\sigma_X)-P(\sigma_Y)|
=k\,\frac{\sigma_X+\sigma_Y}
{\sqrt{\Delta+\sigma_X^2}+\sqrt{\Delta+\sigma_Y^2}}
|\sigma_X-\sigma_Y|.
\tag{6}
$$

两标准差都为零时分子为零；两者相等时风险差为零。式 (6) 可直接使用经过认证的端点矩，但不能把观测样本矩冒充真实标准差。

若只知道 max(sigma_X,sigma_Y)≤M，则 P 在 [0,M] 上的最大导数为

$$
k_M=\frac{\beta\sqrt{\Delta}\,M}{\sqrt{\Delta+M^2}}.
$$

因此

$$
|F(X)-F(Y)|\le |a|+k_M b
\le L_M\|X-Y\|_2,\qquad L_M=\sqrt{1+k_M^2}.
\tag{7}
$$

M=0 时两变量各为常数，式 (7) 给常数 1。

### 4.2 共同完整收益区间

若完整净收益 X、Y 都几乎处处落在已证明的共同区间 [ell,u]，宽度 R=u−ell，则

$$
\operatorname{Var}(X),\operatorname{Var}(Y)\le R^2/4.
$$

一个直接证明是令 m=E X，从 (X−ell)(u−X)≥0 得
Var(X)≤(m−ell)(u−m)≤R²/4；Y 同理。因此可取

$$
\boxed{
k_R=\frac{\beta\sqrt{\Delta}\,R}{\sqrt{4\Delta+R^2}},
\qquad
L_R=\sqrt{1+\frac{\beta^2\Delta R^2}{4\Delta+R^2}}.
}
\tag{8}
$$

把式 (3)、(5) 的 k 与 sqrt(1+k²) 分别换成 k_R、L_R 即可。R 有限且 beta>0 时，L_R 严格小于全域常数。

这里 R 必须覆盖完整收益及全部费用；单步范围、当前缓存的最大最小值、平均费用或一次实际运行的时长都不自动给出该 R。若两变量分别有不同但有效的区间，可以取两个半宽的较大值作为 M，而不要求两个区间中心相同。

### 4.3 有限范围常数也有精确的普遍锐性边界

在允许等概率两点空间的全部 [ell,u] 值随机变量类上，R>0 时式 (8) 的 L_R 不能普遍减小。由于 C 是有界正交投影且 Delta>0 使增广范数处处光滑，沿任意 L2 方向求导并应用链式法则，对任意 X∈L2 得 F 的 Fréchet 梯度

$$
\nabla F(X)=1-\frac{\beta C X}{\sqrt{1+\operatorname{Var}(X)/\Delta}},
\qquad
\|\nabla F(X)\|_2^2
=1+\frac{\beta^2\Delta\operatorname{Var}(X)}
{\Delta+\operatorname{Var}(X)}.
\tag{9}
$$

取 Z=±1、两点等概率，X_e=(ell+u)/2+(R/2−e)Z，其中 0<e<R/2。它的两点值都在区间内部。沿有界方向 grad F(X_e) 做足够小的扰动，仍在该区间内；目标差除以 L2 距离的极限是 ||grad F(X_e)||2。令 e 趋零，得到 L_R。

这是整个有界类的最优普遍系数；对某个不含等概率两点结构的固定概率空间或受限策略族，最优常数可能更小。R=0 时共同区间只有一个点，X=Y，最优常数为 0，式 (8) 的值 1 仅是有效但不锐的表达。

## 5. 耦合是需要证明的输入

式 (3) 允许 X、Y 来自不同策略或不同环境模型。它不要求两策略的轨迹 law 相同，但要求所使用的联合分布确实以两侧完整收益 law 为边际。

一种有效形式是明确构造共同外生随机量 U，并以各自真实的策略、动作依赖转移、观察、停止与费用程序定义 X=G_c(U)、Y=G_b(U)。两边可以走不同状态和动作；关键是各自边际仍是被比较对象的真实 law。相同 seed、相同行号或把旧轨迹放进两个 logits 读出器，本身都不证明这一点。动作改变 law 时，不能继续沿旧状态路径评分并假称已耦合真实新策略。

独立耦合在两个 L2 law 间存在，但所得 ||X−Y||2 可能很大；这不等于已经找到有用的小误差耦合。对于实数收益 law，取所有有效耦合上的下确界还得到

$$
|F(P)-F(Q)|\le\sqrt{1+\beta^2\Delta}\,W_2(P,Q).
\tag{10}
$$

式 (10) 只是数学推论，不表示本任务已取得 W2 或最优耦合；有界范围版同理。

停止时刻不同也可以在共同概率空间定义完整收益，但必须证明终端支付、后续费用及必要的吸收延拓没有改变各自收益 law。这个要求不同于“给递归 NDU 补若干零收益备份”：后者通常改变递归效用，已有仓内证明明确排除了这种补深度操作。[S6]

总体 L2 误差也不提供每一个罕见观察历史上的条件 L2 误差。若在某个 belief 节点调用本定理，需对那个条件 law 重新具备相应的有效条件证书，不能从平均预测 loss 推出逐历史保证。

## 6. 全部费用必须进入被认证的随机变量

例如 X=R_X−C_X、Y=R_Y−C_Y，费用可以与收益相关。Minkowski 给出

$$
\|X-Y\|_2
\le \|R_X-R_Y\|_2+\|C_X-C_Y\|_2.
\tag{11}
$$

均值差和中心化差也可以分别按三角不等式拆分。确定费用平移只改变均值；随机手续费、滑点、失败重试、延迟、停止成本或终端结算必须进入完整净收益及其依赖结构。只比较期望费用而省略随机波动和相关性，不满足式 (11) 的输入身份。

若实际目标在 F 外另外计费用、使用不同效用函数或逐期递归折现，应按真实目标重推对应界，不能在此把目标悄悄换成式 (1)。beta、Delta、单位、终点、折现与评分规则在两侧必须是同一冻结目标身份。[S1,S3]

## 7. 候选接受：代理下界扣除两侧完整误差

令 G_c、G_b 是实际编译后候选与原点的完整真实收益。比较模型或数值方法提供对应代理收益 Ghat_c、Ghat_b。分别有有效耦合证书及式 (3) 或 (7) 得出的

$$
|F(G_i)-F(\widehat G_i)|\le\epsilon_i,\qquad i\in\{c,b\}.
$$

若另有已经覆盖其数值、统计及求解误差的代理改善下界

$$
L_{\rm proxy}\le F(\widehat G_c)-F(\widehat G_b),
$$

则

$$
\boxed{
F(G_c)-F(G_b)\ge L_{\rm proxy}-\epsilon_c-\epsilon_b.
}
\tag{12}
$$

因此若目标是严格超过 margin≥0，所需条件是

$$
L_{\rm proxy}>\mathrm{margin}+\epsilon_c+\epsilon_b.
\tag{13}
$$

区间重叠返回未确定，不能声明候选无效，也不能声明已经改善。若只有数值点估计，可在已有有效误差 e_num,c、e_num,b 下构造
L_proxy=Fhat_c−Fhat_b−e_num,c−e_num,b；统计误差须有其独立有效依据。没有的项保持未知，同一项不得在 L_proxy 和 epsilon 中重复扣除。

这个代数结构已经存在于仓内 TV/W1 与固定组合误差稿；新增的是完整收益 L2 可以怎样提供 epsilon_i，而非新的接受原则。[S7,S8]

若在整个共同可行策略类 Pi 上都同时有 |F(G_pi)−F(Ghat_pi)|≤epsilon，并且代理求解满足
sup_pi F(Ghat_pi)−F(Ghat_pic)≤eta，则

$$
\sup_{\pi\in\Pi}F(G_\pi)-F(G_{\pi_c})\le\eta+2\epsilon.
\tag{14}
$$

对任意 pi 插入两次统一误差再取上确界即可，无需假设最优点取得。仅验证一对候选不提供全类最优性；自适应选模型、参数或停止时刻时，所用统计事件必须对该选择有效。本文不添加新的置信区间或实验。

## 8. 固定 H 单步递归值的条件推论

在式 (2) 中另固定相同 H，并已证明 H'(u)≥m_H>0，则

$$
|T(X,r_X)-T(Y,r_Y)|
\le \frac{|a|+k_M b+\Delta|r_X-r_Y|}{m_H}.
\tag{15}
$$

这里 r_X、r_Y 指该节点已知的标量奖励，随机费用应按实际公式进入联合随机 continuation。若 rho≥lambda≥0，可取 m_H=1+Delta(rho−lambda)。没有方差上界时 k_M 换成 k。若比较的是已经含全部奖励的完整 F，不再重复加 Delta|r_X−r_Y|。

式 (15) 不取消实际 Rust profile 中更严格的 rho>lambda、范围、整数原子、资源与 authority 门；也不把一次求根 residual 当成完整 roundoff 或模型误差证书。所审 moment_ndu.rs 的基础求值路径明确保留 numerical_error_bound=None；这不否定其他独立 enclosure profile 可能提供的资格。[S2]

固定且递增的 H 保持改善符号；要把正的 F 改善下界换成正的 U 改善下界，需 H' 的上界，而绝对误差上界使用 H' 的下界。多步复合、变化 H、不同信息揭示或不同次数的递归计算需另证，不由式 (15) 自动覆盖。[S7]

## 9. Planner 使用范围

配套 APPLICABILITY_CONTRACT.json 是 source-only 适用合同，不是已安装的验证器。它要求可信任务解析器绑定目标、实际候选/原点、完整收益、coupling、费用、证书范围和数值语义。调用者提交的“同 law”“费用完整”“L2 很小”等布尔字段不是证明。

在完整前提被独立绑定前默认 NOT_COVERED。即使式 (13) 被证明，输出也只是该目标与范围下的数学接受条件，不授予 checkpoint 写入、部署或下单权；原 F32 预算、质量门、资源、可行性与精确回滚门继续独立适用。

当前 Pocket/scorer3 的 Brier、类别命中、logits、ACT 或参数范数差，没有在本稿中转成完整金融收益误差。有限 HMM posterior 数值资格同样不是真实交易 law 的误差证书。缺少这一桥接时，本定理指出缺什么，不把代理改善升级为端到端收益改善。

## 来源标识

精确路径、Git blob、原字 SHA256、读取范围与去重说明见 SOURCE_BINDINGS.json 和 SOURCE_REVIEW_AND_DEDUP_ZH.md。固定主干为 TrillionniumFoundation/hepta-private-ci@e367716b6b1edc02d3670bcdc9f52dfe51c1003d；两份本任务既有数学稿按 immutable blob 绑定，不冒称都来自该主干。

[S1] 完整创新矩表示 THEORY_ZH.md，blob 2cac504c16371fdadb0aa456d72baf44b17c5d3c。
[S2] Rust moment_ndu.rs，blob c51ff48aa0def707e826a12936906587c948046b。
[S3] NDU_FBSDE_SPEC.md，blob be04f02fbc5e509ef0076bce890f1584e7bd6d5d；仅审列明章节。
[S4] 有限盒尖锐单调性独审，blob 5035cfcfc294c83299dd49fe906ae36d7963d167。
[S5] moment_risk.py，blob eb373c5b6d36abbc1455fe8d3166cdabf33b6acc。
[S6] approximate-belief 完整策略误差稿，blob 36dd6d06d6e052bb40f1338fed2f9a1a860999c2；原稿状态仍 SOURCE_ONLY。
[S7] 既有 TV/W1 完整 law 误差稿，blob 7f2e5e2ba9f4817bbe548b5176b011205e748878。
[S8] 固定组合误差稿 v2，blob 7c450e1147ed8a3b3bf019d841f7c6b697a795a6。
[S9] 矩风险增量研究审文，blob 99f07bc6bf939aab639687b273f41c82c7f649dd。
[S10] paired CVaR-NDU 稿，blob 92dc67a680ab07e6c250c5645d4b74d7885ad2e2；其目标不同，不移用其系数。
