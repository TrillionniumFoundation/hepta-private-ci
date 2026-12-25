# 由源码损失集合构造总体 CVaR 阈值族

这一版只改未来独立评估的阈值族与相应置信预算。两个候选、候选阈值、世界生成器及两种 law 不变。现有512世界已经暴露，只用于资源规划；旧96项primary结果及v1/v2历史保留。

## 有限支持与浮点覆盖

已证明的状态机不变量为 repairs≤failed READ completions≤READs≤3、continuing≤6。READ、REPAIR和WAIT占不同continuing步，因此给定t次continuing，r次READ和k次REPAIR满足r+k≤t。枚举所有满足这些计数的价格、持续时间组合，得到包含全部可行路径的费用集合；可能不可达的额外组合只扩大支持，不损害有效性。

将冻结源码里的十进制常量读为Fraction(str(value))，枚举名义费用c。终端支付只能为−1、0、1，因此名义损失为c−z。IID包含160个费用、480个损失；OOD包含102个名义费用、300个不同损失；合并集合729个损失。

二进制输入相对名义常量的累计误差被

3 max|read_float−read_nominal| +3|repair_float−repair_nominal| +6 max|latency_float·duration_float−latency_nominal·duration_nominal|

控制。再加已审阅的24·2^-52运算误差，严格小于e=2^-39。每个真实损失x都落在某个名义损失l的[l−e,l+e]。阈值取l+e，于是存在向右距离至多2e的固定网格点。

## 不使用最大网格间距

令F(η)=η+20E[(loss−η)+]。对任意d≥0，有F(η+d)−F(η)≤d。有限支持分布的CVaR最小值可在一个损失原子取得。因此此特殊支持网格G满足

CVaR ≤ min_{g∈G}F(g) ≤ CVaR+2^-38。

网格不必覆盖整个区间，也不把相邻点的大间距错当作误差。结论依赖全部总体损失原子都被源码集合覆盖；仅使用pilot观察到的原子集合不满足这个前提。

对固定候选阈值ηc，候选CVaR≤Fc(ηc)。故parent−candidate风险改善下界为min_{g∈G}LCB(Fp(g)−Fc(ηc))−2^-38。区间宽度继续由v2源码上界U计算：20((U−g)+ +(U−ηc)+)。均值与调用下界、J组合及Maurer–Pontil独立非同分布论证均保持。

## 族大小与未来冻结

每个cohort有2候选×2law×2parent=8组比较。唯一阈值数分别为pooled729、IID480、OOD300。连同每组mean和calls两个坐标，总M=8(729+480+300+6)=12120。α=1/20；δ=1/242400；log(2/δ)<131/10由正项exp级数精确核验。该未来协议使用这一组阈值，不在观察新结果后择优切换到旧v1/v2网格。

现有512世界的完整条件PMF用于重新计算这一族的pilot矩；它们不是新样本。新总量仍由pilot effect/half/quarter三情景和原始方差规划，不保证power，不构成已取得的总体准入。
