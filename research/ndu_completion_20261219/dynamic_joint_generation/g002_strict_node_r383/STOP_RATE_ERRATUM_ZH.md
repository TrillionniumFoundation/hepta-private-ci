# R382 D8 勘误：共同 continue 时钟、动作 rate 与 STOP 的分开比较

这是对原主稿 blob 72ef8a2e9f6d7ae6269650763da1601dc8e2f880（16507 B，
SHA256 60872d57a0e59d4ee9f386d2118d69abd7803ef07dc068aafd7aa1c31a679e19）的追加勘误。
原稿保留；本件不修改任何模型/费率/科学菜单，也未执行新运算。

## 1. D8 的正确适用域

式(14)–(15)只对采用**同一 continue H、同一 delta、同一时钟**的动作条件 law 成立。
若 rate 随动作 a 改变，必须共同 r，或
\[
r(\pi)=\sum_a\pi_a r_a.
\]
此时
\[
F_{\sum_a\pi_aP_a}+\delta r(\pi)
\le\sum_a\pi_a(F_{P_a}+\delta r_a)
\le\max_a(F_{P_a}+\delta r_a).
\]
同一个严格递增 H 的逆保序；仍不声称逆后目标对 pi 凸。
如果 r(pi)、费用、解码器或时钟随混合概率非线性改变，该不等式不是已证明结论。

r 的限制有实际意义。例如两分支均为常数 Y=-1，
取 r(pi)=-(pi-1/2)^2/64，则内部 pi=1/2 的 rate=0，
两个顶点 rate=-1/256。两者均为非正且在原 rate_bound 内，
但内部值严格更高。不能把这个非线性 rate 丢掉后引用(15)。

## 2. STOP 不作为共同 continue 混合法则的一个 atom

原 STOP 直接返回 G，continue 返回 H^-1(F+delta r)。
它们不是同一个 backup 算子的两项条件 law。
故原 D8 中“完整 simplex、含所有确定 mask+STOP”应替换为：

“每个非终端状态，可以确定选择 STOP，或确定选择一个 continue
随机化策略；continue 随机化仅在同 H、同 delta、共同/仿射 rate 的完整
continue 动作 simplex 上。先证明其中存在一个确定 continue 动作
不差于该随机化，再将它与独立合法 STOP 值作 max。”

有限 DAG 的确定性 Markov 最优性需另外保持完整共同单调 continuation 盒、
状态动作可拼接和同一费用合同。
它不覆盖未定义的“先把 STOP 与 continue 混成 law，再多套一次 H”的新策略类。

反例说明额外 selector H 不能免费添加：对 x=-1，
原 A-B=m>1、B>=0 且 logcosh(1)<1 给
H(-1)=-A+B logcosh(1)<-1，所以 H^-1(-1)>-1。
即使唯一候选是常值 STOP，额外 selector H 也能制造负值的 idle bonus；
它改变递归时钟，不能当原 STOP 随机化的无增益证明。

若另行定义为简单抽取并平均两个已经完成的策略值，均值当然不超过其最大值；
若定义为不含 H 的一次风险聚合，F<=max 也成立。
这些是另行明确的 selector 语义，不是本源当前实现。

## 3. 冻结 R381 源的真实对应

joint/composite_training.py：
10670 B，SHA256 136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9。

- PROFILE 固定 (delta=1,rho=.02,lambda=.005,beta=.1,bound4,rate_bound=.02)。
- TICK_RATE=-1/64，所有 continue mask 共同；没有 action-dependent r。
- joint_probabilities 仅枚举 MASKS=(00,10,01,11)，按预算和结构支持筛选后归一化。
  它没有 STOP atom 或 STOP probability。
- visit 的 forced_stop 或 choice=="STOP" 直接使用 table.terminal_value。
- 其他 choice 仅产生 continue masks，递归后减同事件费用，再调用原 ndu_backup。
- 最后 mandatory setup 是独立的一次共同协议层；仍要公平绑定各策略的实际/setup参考费用。
- 00 消耗一 tick 但无 refinement；它不是 STOP。11 同时 refinement 两个输出。

joint/composite_costs.py：
4332 B，SHA256 a5e6bd85b13e32e1f488d2f59ddcf2e8c91d02516e87cd1f471dcb0626cefa24。
deterministic mask 不收 learned gate 的1944 dense-MAC费用；比较时同事件模型费保持相同。
setup 是否计入完整规划工作仍由显式合同决定；不能把不同实际规划费强行当共同常数。

主稿 D7 式(13)本来就把 STOP 作为独立的 max 项，未混入 H 内；该部分无需改动。
g002 固定节点三个未来 scalar inverse、输入身份、4个 Python 源和原 freeze 均不受此勘误影响。
