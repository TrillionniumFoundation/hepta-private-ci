# Tail-risk joint admission：独立数学审阅

## 当前状态与来源

当前数学设计没有发现阻断性错误。独立读取 Maurer–Pontil 原文 Theorem11 及其证明后，确认固定 balanced IID/OOD 抽样可以直接使用 pooled empirical-Bernstein 界；不应强加只允许 stratum-only 的限制。本轮不修改设计公式或对方源码。

原文：[arXiv:0907.3740v1 HTML](https://arxiv.org/html/0907.3740v1)，Theorem11 与证明位于第219—235行；[PDF](https://arxiv.org/pdf/0907.3740) 第4页。定理针对独立、有界观测，目标为平均期望，并不要求同分布。前面的 Theorem4 采用 i.i.d. 表述，不能混用其假设。

初次读取绑定为 PROTOCOL SHA `a0b09ddfa79f0ba1fe900d888336a306464127d60f1e5530b6538d83602e8642`、DESIGN SHA `ce8b9c2d7a758b0b76ec3e9f3bb48a34f8fdaa49823ae58668ca1a8bd7f196b6`。当时尚未出现 Python 实现。此文件记录数学阶段；代码阶段另列，不把纯数学检查冒充实现验收。

## CVaR grid 的方向

设尾概率为1/20，loss支持为[-1,3]，定义每世界函数
`f_pi(W,eta)=eta+20 E[(loss_pi-eta)+|W]`。
对固定 cohort，`F_pi(eta)=E_W f_pi(W,eta)`，其最小值为该世界和条件轨迹混合总体的CVaR。

当 eta 向右增加 t>=0 时，hinge 增量在[-t,0]内，故 F 的增量在[-19t,t]内。parent 最优 eta 向上取到包含两端点的步长 h 网格，误差最多 h，得到

```
C_parent <= min_grid F_parent <= C_parent + h
C_candidate <= F_candidate(frozen_eta_candidate)

C_parent - C_candidate
>= min_grid E[f_parent(W, eta) - f_candidate(W, frozen_eta_candidate)] - h
```

如果所有坐标期望同时不低于其 LCB，则对网格取 min 仍然保持下界方向。先取每点 LCB，再取 min，最后减 h 是正确方向。两个预声明网格的下界可在同一事件内取 max。

不能用 parent 的单个固定阈值代替其 grid min。精确反例为 deterministic parent loss=0、candidate loss=1/2：真实改善为-1/2，但 parent eta=1 与 candidate eta=1/2 的固定阈值差为+1/2。增加样本量不能修复该方向错误。

完整网格可以证明更锐利的19h/20误差，但当前明确采用 h 的修正有效且保守，应保留原预声明。deterministic loss=left+h/20 恰好达到19h/20；只考虑向上取整那一个点的系数1仍然是锐利的。这两个锐利性对象不同。

## 支持界、union 与抽样

对 parent阈值 eta 和 candidate冻结阈值 eta_c，单坐标范围为

```
eta - eta_c - 20(3 - eta_c)
<= f_parent - f_candidate
<= eta - eta_c + 20(3 - eta)
```

宽度恰为 `20(6-eta-eta_c)`，最大160；来自全支持范围，不可替换为pilot观测范围。eta=eta_c=3时宽度为0，坐标恒为0，后续实现不得在这里除以宽度。mean/calls 的配对宽度8/12同样有效。

步长1/256的网格有1025点，步长1/1024有4097点，前者为后者子集。cohort/candidate/law/parent 共24组，故联合坐标数是 `24*(4097+2)=98376`。alpha=1/20，每坐标delta=1/1967520，所需log参数为3935040，预声明76/5有效。独立有理数计算至64阶的正项指数级数已严格超过该参数。共用网格点只计一次的前提是同一组两网格使用同一个candidate冻结阈值。

MP11反向缩放后的下界为

```
sample_mean
- sqrt(2 * sample_variance * log_upper / sample_count)
- 7 * support_width * log_upper / (3 * (sample_count - 1))
```

sample variance分母为n-1。对固定N/2+N/2独立世界，pooled目标是两域等权平均期望，n=N；域内坐标的n=N/2，必须至少2。pooled方差必须包括域间均值差异，不可只合并demeaned域内方差。

跨坐标、跨law及pooled与分层之间可以相关，union bound不要求它们独立。需要的是每个坐标的不同世界相互独立，候选、阈值、历史排除集和N在未来观测前固定。历史排除改变的是条件目标分布；新增批内去重、结果驱动停止或追加样本需要另一个有效论证。

## 混合风险与 J

pooled CVaR应在两个域的等权混合分布上，以同一个eta求最小值。它不是两个域CVaR的均值，也不是世界CVaR的平均。精确反例：两个等权域分别为deterministic loss0和loss2；pooled CVaR=2，域CVaR均值=1。

对同一策略、同一law及cohort，令mean改善、parent减candidate风险、parent减candidate calls的下界分别为 Lmean、Lrisk、Lcalls，则

```
DeltaJ >= Lmean + Lrisk/4 + Lcalls/100
```

权重均为正且三个下界位于同一联合事件，无需再加一次union。联合准入应同时要求三项非退化下界>=0及J下界>0；不能只看J正值而忽略风险或calls退化。

candidate阈值由暴露pilot的精确混合CDF选出、在未来数据前冻结，随后只使用该点作为candidate风险上界，方向正确。不需为该已冻结单点增加candidate-threshold搜索族；未来数据上再挑阈值则另当别论。

## 独立有限数学检查

`TAIL_RISK_REVIEW_math.py` 只运行精确有理数代数案例，不加载任何科学世界/PMF或原实验实现。一次成功，**0.069154402 CPU秒**：

- 20个grid案例，400个配对下界方向案例，64个支持端点案例。
- 实际预声明两网格的锐利例，误差分别19/5120和19/20480。
- parent固定阈值反例、混合CVaR反例、零宽度坐标。
- 4097点并集、98376族、delta/log及64阶指数检查。
- independent nonidentical 样本方差期望恒等式。

这些有限案例补充代数证明，不证明实际未来样本独立性，不是已达成置信保证、power计算或科学实验。

## 实现待核对事项

随后源码审阅将核对：CDF原子/tie及阈值精确固定；两个网格共享坐标；support、mean及calls符号；pooled与stratum样本数；min/max和h修正；零宽度/零方差；候选阈值slack在效应缩小时保持；无正margin时不可宣称有限样本可通过；搜索cap与最小偶数边界；数值planning与严格confidence输出区分；全部输入与source绑定。

当前唯一文档瑕疵为初次DESIGN第36行 `\\mathbb E_W\\!left[` 缺少left前的反斜杠；已在commentary向作者请求修正，未代改文件。

