# 结果后解析解释：高 hazard 家族的 oracle 为何恒选当前观察

## 身份与范围

这是一份**看到本轮汇总结果后写出的独立代数推导**，不是预注册假设或追加实验。原预数据METHOD_INTERPRETATION_ZH.md（SHA256 3c8b64e3493d0ef356663eedc1c4ad49191f3ecbedf5b89700da51e9d3344f4e）保持原字。本文不运行oracle、滤波、随机生成、评分或任何数值遍历。

依据冻结PROTOCOL.json及frozen_oracles.py的markov_high_hazard名义生成律：隐态 \(S_t\in\{-1,+1\}\)，初态正负各半；第一步不转移，其后对称翻转概率 \(h=1/4\)；对称发射正确率 \(p=4/5\)。这里的概率命题依赖该名义随机模型和规定信息集，不是关于固定PRNG字节的独立性证明。

令 \(q_{t-1}=P(S_{t-1}=+1\mid X_{\le t-1})\)。在 \(t>0\) 的观察前，
\[
r_t=P(S_t=+1\mid X_{<t})
=h+(1-2h)q_{t-1}
=\frac14+\frac12 q_{t-1}\in\left[\frac14,\frac34\right].
\]
第一步直接有 \(r_0=1/2\)，也在此范围内。

## 严格后验阈值

当当前观察 \(X_t=+1\) 时，
\[
q_t=\frac{p r_t}{p r_t+(1-p)(1-r_t)},\qquad
q_t>\frac12\iff r_t>1-p=\frac15.
\]
由于 \(r_t\ge1/4>1/5\)，oracle严格选正类。更具体地，最小后验为 \(4/7>1/2\)。

当 \(X_t=-1\) 时，
\[
q_t=\frac{(1-p)r_t}{(1-p)r_t+p(1-r_t)},\qquad
q_t<\frac12\iff r_t<p=\frac45.
\]
由于 \(r_t\le3/4<4/5\)，oracle严格选负类；最大正类后验为 \(3/7<1/2\)。

因此对**每一条合法观察历史、每一个时点**，包括首步，
\[
a_t^{\mathrm{oracle}}=X_t=a_t^{\mathrm{last}}.
\]
没有并列阈值。该结论来自冻结生成律的代数，而不是从accuracy或terminal汇总相等倒推逐条动作相同。本轮oracle类别判断使用Fraction与 \(1/2\) 的严格比较；在原源码/输入资格成立的前提下，同一结论适用于该程序的oracle决策。此处未读取或重算逐条动作。

这项证明**没有证明prior_edit或continuous逐条选择last**。即使其他方法的汇总accuracy恰好相同，也不能推出它们逐条动作相同。markov_iid的 \(h=1/8\) 不满足这里的严格区间包含，亦不能直接套用本结论。


## 期望 0/1 上限与有限样本结果

信息集固定为 \(\mathcal H_t=\sigma(X_0,\ldots,X_t)\)，可以附加与隐态/发射独立的私有随机数，但不能给某个分类器额外真隐态、未来观察或识别并反解模拟器种子的能力。初始 law、转移和发射 law 完全相同，动作不影响生成律。

逐历史 Bayes 动作最大化条件正确率。上节证明在高 hazard 律下它始终为 \(X_t\)，故每个时点的总体最优正确率为
\[
\sup_{a_t}P(a_t=S_t)=P(X_t=S_t)=p=\frac45.
\]
固定终点和逐时点平均正确率具有相同的期望上限。这里不需要假设跨时点损失独立；线性期望足够。该上限不限制某个有限样本实现的经验正确率。

保存 RESULT.json 中，高 hazard 的 continuous 经验正确率为 0.775390625，oracle/last 为 0.771484375。前者在这批样本稍高，不能推翻上面的总体 Bayes 上限，更不能证明 continuous 总体优于已知真实参数的 Bayes 分类器。这里直接抄录原汇总，未重新评分、枚举历史或调整任何参数。

## 硬类别相同仍有概率与控制层面的区别

后验数值 \(q_t\) 仍依赖过去观察，并非只由当前符号确定。Bayes 的硬类别恒选当前观察，不表示硬 0/1 概率适合 NLL/Brier：将最后观察直接当概率 0 或 1，会在错误时产生无限 NLL，而原 oracle 输出有限的后验概率。

对于下一步观察，完整历史决定的预测概率为
\[
P(X_{t+1}=+\mid\mathcal H_t)
=(1-p)+(2p-1)\{h+(1-2h)q_t\}
=\frac7{20}+\frac3{10}q_t.
\]
这是**未来观察概率**对历史的依赖，不是在声称该律下未来硬分类一定需要与 last 不同的类别。当前置信度、对数损失、Brier、概率预测，与二元 0/1 动作应分别讨论。

如果停止、成本、持仓或路径收益依赖历史，后验仍可能改变最优控制；这需要另有已绑定的奖励/成本、信息时点和动作转移语义。本文没有建立 HeptaTrader 的交易收益、First-Passage/Reset、Continuation Q 或 NDU 改善，也没有把概率预测的改进升级为动作收益。


## 一个受限的终点 NDU 推论

本节同样是结果后纯推导，不是新实验或普遍的新 NDU 定理。固定一个时点 \(T\) 和完整初始/转移/发射 law；所有分类器看到同一合法历史 \(\mathcal H_T\)，选择两个类别之一，动作不改变 law。唯一收益为
\[
G=-C\,\mathbf1\{a_T\ne S_T\},\qquad C>0.
\]
没有任何其他奖励、交易费用、停止或 Reset。随机化只能使用独立私有随机数。

记 \(\eta=P(S_T=+\mid\mathcal H_T)\)，\(m=\min(\eta,1-\eta)\)，Bayes 总体误率 \(e=E[m]\in[0,1/2]\)。若某个随机化分类器在给定历史时选择正类的概率是 \(\alpha\in[0,1]\)，它的条件误率为
\[
u(\mathcal H_T)=\alpha(1-\eta)+(1-\alpha)\eta
\in[m,1-m].
\]
对历史积分得到其总体误率 \(u\in[e,1-e]\)。因损失仅有 0 与 \(-C\) 两点，
\[
\mu(u)=-Cu\le-Ce,\qquad
v(u)=C^2u(1-u)\ge C^2e(1-e).
\]
方差不等式可直接由
\[
u(1-u)-e(1-e)=(u-e)(1-e-u)\ge0
\]
得到，不需要样本独立性或对模型的数值试验。

对 \(\beta\ge0,\Delta>0\)，
\[
F(\mu,v)=\mu-\beta\Delta
\left(\sqrt{1+v/\Delta}-1\right)
\]
关于 \(\mu\) 单调递增、关于 \(v\) 单调不增。Bayes 同时取得最大均值和最小方差，因而全局最大化本受限策略域的 \(F\)。由于 \(C>0\)，若 \(u>e\)，均值已严格降低，\(F\) 也严格低于 Bayes 值；不同的分类器仍可在 \(u=e\) 时并列。

对本文高 hazard 律，上节已证明 \(e=1/5\)，所以
\[
F^*=-\frac C5-\beta\Delta
\left(\sqrt{1+\frac{4C^2}{25\Delta}}-1\right).
\]
这是名义 law 下的总体值，不是把本轮 NLL、经验误率或某个 32 流统计量代入得到的估计。

### 可用于 planner 的精确边界

只有目标明确是“同一信息集、固定终点、二元误判惩罚 \(-C\)、动作不改 law、无其他收益成本”的总体 NDU，且以上 law 和信息条件全部成立时，planner 才能把大于 \(F^*\) 的要求判为该域内不可达，或停止寻找严格优于已实现 Bayes 规则的分类器。

此推论不覆盖：

- 多时点累计错误；其方差包含时点间协方差，不能用单个 Bernoulli 方差替代。
- 非对称支付、置信度相关收益、交易费用、仓位或额外奖励。
- 自适应停止、First-Passage/Reset、动作影响观察或状态转移。
- 未知参数下的另一先验、不同初始 law、额外信息或不同信息核。
- NLL/Brier/概率校准目标；硬类别最优不能拒绝这些目标的改善。
- 当前 Pocket checkpoint 或实际 Call/Put/Continuation/NDU 执行链；本合成律尚未映射到其真实收益。

## 绑定与执行声明

- 科学 source tree：316b63fb6bc367c559f8f76ec169204db55e3463。
- PROTOCOL.json：blob 2dfbf23614e02bd0250a3572e7baca974fe0dd52，SHA256 25d85a201014123f79f6e3f9f41674ed083882ce31c287cc603d6bcbd5f1ad17。
- quality_contract.py：blob 04f29b9d741213cc08869e498a3c845c912cb081，SHA256 59efa59a2b6cdf934650142d6ee4f18a637762f1629bae24d66df9c87111f46e；其中固定生成 law、样本角色及 Fraction 类别比较。
- frozen_oracles.py：blob f2129e1f8c937304e82ffa24022330f9f7ae6769，SHA256 76a42a70e6850a8b15c759de8895c2fcafd1cc8db682552ebf7a97cc539426d1；原 oracle_step 的转移和发射公式。
- 实际 SOURCE_FREEZE：SHA256 42dc9b68609a7f0139639394d2a1fdaf69342fe6876b137e33b6344c790697ce。
- 已保存 RESULT.json：128511 B，SHA256 c5e1a085ba670d17f1ee243f128d7898973d94c429b985647a9531704189add0。
- 本文只作符号推导及原汇总引用：新增模型、consumer、DP、oracle、RNG、指标计算、拟合、候选和策略枚举全部为 0。
