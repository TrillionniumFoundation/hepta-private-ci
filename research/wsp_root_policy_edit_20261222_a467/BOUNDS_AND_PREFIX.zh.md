# 原AST的效用/调用界与精确费用前缀

本说明补充未执行的确认协议，模型与候选不变。绑定原joint_task.py的initial、legal、successor，以及planning.enumerate_states(full_state=True)。源码身份在PROTOCOL.json与CLOUD_MATERIALS_RECEIPT.json。

initial令tick=0、charges=0。legal只在tick<6允许WAIT/READ/REPAIR，每次非终点successor恰令tick加1，终点不再调用后续策略。因此每条路径有0至6次Continuation，含终点调用N严格在[1,7]。两law只改变边概率。

协议域单步action费用最多.18，latency乘积最多.04×1.5=.06。费用非负。原费用用binary64乘、加及after.charges-before.charges减法；在声明的IEEE-754最近舍入且无溢出/下溢算术下，只要charges<2，四次基本运算的绝对误差可保守包于2^-40内：操作量绝对值<4，四次舍入误差合计远小于该界。

按输入F64字的精确有理值，F(.18)+F(.04)F(1.5)+2^-40<1/4。按最多6步归纳，state charges及累计已存边费用均<6/4=1.5，故charges<2的前提自洽。终点实际支付为±1或STOP的0，所以扣费R在[-2.5,1]；确认采用更保守R∈[-3,1]。因此成对收益差在[-4,4]、调用差在[-6,6]、任意两模型CVaR95(loss=-R)差保守在[-4,4]。这些界不从确认观测的极值推断。

legacy public_features第4值(index3)为state.charges，joint public43和X85保留它；完整状态canonical key也含charges。省略费用的markov_key不是本协议的枚举路径。

但F64 edge fee经差分再舍入，Fraction累计已存边费用不必等于Fraction(state.charges)。开发177×两law的全合法正概率路径核查发现6,252个state/law节点有多个精确前缀。例如development_000、learned、state43、tick4：state.charges=3/16，前缀可为108086391056891905/576460752303423488或108086391056891913/576460752303423488。

最大前缀与state.charges差为3/144115188075855872≈2.08e-17。经济量很小，但严格共同eta风险DP仍应增广exact fee-prefix或显式带入舍入界。现有complete_pmf逐状态保留cost→mass，不用剩余支付分布替代根总支付。

fee_prefix_check.py及fee_prefix_v1/RESULT.json保留全部核查，CPU11.360秒、wall11.416秒，零forward/参数更新/新世界。实测用于语义核查，不替代全域范围推导。
