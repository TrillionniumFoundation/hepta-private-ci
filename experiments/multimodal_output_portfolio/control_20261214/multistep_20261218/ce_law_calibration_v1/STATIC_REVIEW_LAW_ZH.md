# CE 条件 law 统计误差：独立静态数学审阅

审阅对象：DERIVATION_ZH.md，Git blob ae2d92e6f995f1dedcdcbcedae8a6c0fa3ce8f75。
本记录来自全文静态复核；没有样本生成、模型调用、拟合、数值实验或旧结果重算。
结论：在正文登记的支持、条件 iid、冻结 child、有限覆盖域与物理合法集假设下，
未发现阻塞数学问题。

## 1. CDF 到 CE

对带端点原子的概率 law，Stieltjes 分部积分中边界项由总概率质量相同消去。
因此 KS<=epsilon 给 exp(-gamma x) 期望差上界
epsilon[exp(-gamma a)-exp(-gamma b)]，不需要连续 CDF。
每个 moment 至少 exp(-gamma b)>0，较大与较小 moment 的比值
至多 1+epsilon[exp(gamma L)-1]，故正文 log1p/gamma 方向正确。
epsilon<=1 同时保证 B_gamma<=L；无需另加 min(L,...)。
gamma 趋零由 expm1/log1p 的一阶展开得到 L epsilon。
L=0 与 epsilon=0 均给精确零。

同一个 scalar law 的同一个 KS 事件可以同时用于全部 gamma。
正文正确区分了改变 eta 时 X_eta 的 child eta D 通常也改变，
不能把这条同时性移植为任意 Bellman risk 曲线的统一抽样保证。

## 2. 浓缩与覆盖域

已核对 Massart 原论文的出版社摘要：
P. Massart, The Tight Constant in the Dvoretzky–Kiefer–Wolfowitz Inequality,
Annals of Probability 18(3),1269–1283 (1990),
https://doi.org/10.1214/aop/1176990746 。
摘要明确未加权 iid 经验 CDF 的双侧系数 2，无须额外 lambda 范围限制。

固定 n_j 和 alpha_j 的 epsilon_j 截到 1 是合法的：
超过 1 的情形直接由 CDF 距离<=1 保证，不能理解为把样本支持估小。
联合界不要求不同单元相互独立，故共同随机数不构成额外问题；
每个单元内的条件 iid 仍不可放松。
先冻结 child/sigma-field 再抽新样本，条件尾概率经全期望与 union 传递，逻辑正确。
正文已覆盖 state/action/child/risk 身份、连续状态缺口、
自适应 stopping 和带权经验 CDF 的额外证明要求。

## 3. 拟合、统计、数值与策略损失

delta_h<=kappa_h+s_h+nu_h 为逐动作三角不等式。
beta Lipschitz 需要相同法则、相同可行动作集合及全部后继值域覆盖；
正文条件齐备，不因负 reward 而改变此性质。

令 S_0=E_0，S_h=delta_h+beta S_(h-1)。
最优值与 Vhat 的误差不超过 S_h。
对实际 greedy pi，Vhat_h=Qhat_h^(pi_h)；
同一个 selected-action 残差再加 beta 后继误差，
也给 Vhat_h 与 V^pi_h 的误差不超过 S_h。
所以 V_H^*-V_H^pi<=2S_H，展开即正文公式，包括 2 beta^H E_0。
不是仅比较最优 action 的残差，也没有把经验优化残差当作统一函数逼近保证。

动作区间的 viable 集包含真正 backup 最优动作；
L_a>max_(b!=a)U_b 是严格唯一最优的充分条件。
所选动作的当前 backup regret<=max_b U_b-L_a 正确；
它不是对未知真实最优后继的总 regret，正文已另留 child 传播项。

## 4. Potential 与负尾

固定当前 state 的共同势 P 使真实和经验 CE 同平移，
支持跨度、CDF 距离及统计 CE 误差完全不变。
这排除了把指数数值范围改善直接称为采样复杂度改善。

负尾二点例的全零观察概率 (1-p)^n 与 CE 公式正确；
正 gamma 公式的 gamma=0 连续值为 -pL。
由 B_gamma<=t 解得所需 epsilon，再代入 DKW 的 n 下界，
给出的充分样本数因子、平方与 log(2J/alpha)/2 均正确。
这只是本界的充分条件，不是任意结构化模型的必要样本下界。

## 5. 结论边界

该审阅通过的是假设明确的解析连接。
支持证据、真实条件抽样、state 充分性、连续域覆盖、observer 和采样费用仍需实际合同。
旧8、新8固定内容与确定性 oracle 没有因此获得 iid 或外部质量证据。
无需为通过本静态审阅修改数值容差或启动额外实验。
