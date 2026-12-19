# 未知执行费用与递归 NDU：ROOT 独立数学复核

绑定正文：1881ee4fe2cfd11dcfbd3442b0444767fe8b0273，210 行、16,670 B，SHA256 1dd260b90038a2d80cc24d73e925398a68fee6aefce83dc0169dbfd8f2fcc6b7。
ROOT 完整读正文，并对以下论证逐式复核。本次为证明及源语义审阅，没有新增采样、训练或数值实验。

## 证明检查

1. 固定策略比较的 forward、driver、滤过、动作、停止规则和共同可行域必须相同；费用仅进入声明的终端项，不能把费用改变资源约束的过程偷换为这一比较。
2. 费用越高终端值越低，故 lower=Y(u)、upper=Y(l)；单位系数 lambda 非负，同一费用不重复计入。
3. 标量全局 Lipschitz BSDE 与 L2/H2 输入支持 S2×H2 解；扩大创新滤过时不能删除额外鞅项。
4. 先 y 后 z 的差商给 |a|<=Ly、|b|<=Lz；差 BSDE 的负漂移与正 Brownian 项符号一致。
5. D=exp(integral b dW - 1/2 integral |b|²) 的正号正确。Itô 交叉项抵消负 b·deltaZ，Gamma 正权给比较。
6. 有界 b 给 Novikov 与所需 Gamma 最大值二阶矩。Gamma(deltaZ+b deltaY) 的二次变差平方根可由 Gamma 最大值乘 deltaZ 的 H2 范数及 deltaY 的 S2 范数界住；Cauchy–Schwarz 给 H1，未偷加四阶终端假设。
7. Et D=1 加几乎处处的固定宽度给 exp(Ly(T-t))*lambda*||u-l||infinity；gz 已进入倾斜测度，宽度不显含 Lz 不表示 gz 被忽略。
8. g=Ly*y、常数费用宽度达到该系数；不能一般改成仅 lambda*width。
9. 有限类同时有效区间下，max U-L(selected)<=max(U-L)+delta；不需额外错误地乘2。真实类外表示差和统计同时覆盖另计。
10. running cost 的线性化含 integral Gamma*lambda*(u-l)；直接把费用积分移到终点通常更换递归目标。
11. T=log3、g_A=0/R_A=2 与 g_B=y/R_B=1 的共同费用 c=0、1 给 (2,3)、(1,0)，准确反转排序，说明一般 driver 没有统一现金平移性。
12. 只有 C>=0 时确定 C=M 族已使 g=0/R=0 的值趋向负无穷；已请求的资源数字不自动证明未知执行的实际有限成本上界。
13. 费用超界概率 p 小仍可有 p*M 任意大；必须另给尾界，不能把高概率条件冒充几乎处处界。
14. 有限树的 robust DPP 以原声明的矩形局部模型、合法拼接、单调算子与固定观测顺序为前提；没有交换 max/min。
15. 固定 theta 的成本 (theta,1-theta) 总为1；逐期独立扩大成(1,1)后最坏成本2，和确定1.5的比较确实倒置。pending 状态需保留联合可能性。
16. Bernoulli 同边际的反相关/同向 entropic 值分别为 -1 与 -1-log(cosh eta)/eta；该独立解析例未借全局 Lipschitz gz 假设。
17. 同步 OwnerAfterControl payload 保留两个返回，不构成新 durable journal、费用结算或执行授权；真实 source 在3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183，尚待固定新源码工程门。
18. 本结论未证明共享参数的全局训练最优、自然数据收益、所有四模态 decoder 完成或未知历史已经清零。

## 主源核对

Pardoux–Peng, Adapted solution of a backward stochastic differential equation, Systems & Control Letters 14(1), 55–61 (1990), DOI 10.1016/0167-6911(90)90082-6。ROOT 正常搜索取得出版社摘要及书目信息；直接页面打开失败另留为工具观察，未声称取得付费全文。
出版社链接：https://www.sciencedirect.com/science/article/abs/pii/0167691190900826

Epstein–Schneider, Recursive multiple-priors, Journal of Economic Theory 113(1), 1–31 (2003), DOI 10.1016/S0022-0531(03)00097-8。ROOT 正常打开出版社页面，核对递归结构、动态一致性与矩形集合的主张；本页有限树命题自行给出完整归纳，不以摘要代替证明。
出版社链接：https://www.sciencedirect.com/science/article/abs/pii/S0022053103000978

源文只作为理论背景；本次新公式的假设、证明和反例均保存在正文，不以其他项目测试数量替代验收。
