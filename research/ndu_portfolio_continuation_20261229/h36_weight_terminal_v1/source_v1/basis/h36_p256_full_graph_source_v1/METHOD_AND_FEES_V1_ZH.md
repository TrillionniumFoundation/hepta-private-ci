# 初始完整图包络的实现对应与费用守恒 V1

所有 pair 端点、raw lower/upper、declared_graph_policy_gap 均以 2^256 为分母解释；raw gap 除以 2^256 后才是效用差。收费 tick 则以 10^10 为分母，二者不可混同。结果、每行与 table 均明列 denominator_bits=256。

本稿只连接已独立审阅的 theorem `449a26cac7306bf67eef88f57bdf7f55e1ba50a1` 与本次九件源码，不重写完整图理论，也不引入新的 NDU 目标。
所继承 independent peer packet 为 `02980913fc14d4fba24f5a15008d1109ac754e16`。当前源码没有科学执行；以下是确定的有限算法与条件证明。

## 1. 原参数、负值方向和不变域

令 S=2^256，原 exact IEEE 参数给出 rho=4 lambda、lambda>1/256、RATE=1/32。a_minus=1+rho-lambda，a_plus=1+rho，均由原 P256 add/sub 得到点区间。
原递归在声明确定成功转移时是 T_c(v)=g(v-c)，g=h^{-1}，h(u)=(1+rho)u+lambda log cosh(u)，u<=0。
由于 0<=log cosh(u)<=-u，有 a_plus*u<=h(u)<=a_minus*u；对可准入负 y，y/a_minus<=g(y)<=y/a_plus。负号是本实现上下方向的关键。
真实 G∈[-4,0]、0<=c<=1/32。原参数满足 h(-4)<-4-1/32，因此 g(G-c) 留在 [-4,0]。后续递归也留在同一盒。
源码首先对全部 raw tick 数据做严格整数和交叉乘积门，然后检查整个转换区间。随后与 [-4,0] 相交仅收紧已证明的数值包围，不替代原始域门。
原 rho/lambda 的十进制近似不参与判断；profile() 绑定原参数 words 和 RATE。

## 2. P/S 两表与真实 TAIL

对任一 a∈{a_minus,a_plus}，q=1/a，P_0=1，S_0=0，P_{n+1}=qP_n，S_{n+1}=q(S_n+1)。
重复 n 次 x↦(x-c)/a 的精确值为 P_n G-c S_n。原 f.div/mul/add/sub 逐步外扩给出包含 P_n、S_n 及该表达式的区间。
源码 numeric.tables 各保存 37 行，n=0 不调用逆函数也不加一步。乘法沿原 signed interval 四角，不把负 G 当成非负量。
TAIL 在某个 progress 上不再服务，故每个 WAIT 的收费均为原 slot_fee(progress,"wait")。剩余 n=36-actual_slot。
lower 取 minus 表表达式的 lo，upper 取 plus 表表达式的 hi，再与不变盒相交。既有 TAIL 使用 snapshot 的实际 slot，而非 graph.layer=sum(progress)。
这样连续 n 次真实 WAIT 和 terminal 一次的费用/时间语义完整保留，没有先把 WAIT 总费合并后只做一次 NDU 风险步。

## 3. 反向 DAG 与可取得下界

完整 graph 经原 read_inputs 与本次 freeze/readback 准入，具有 2,478 个按层排序的服务状态、7,844 条一槽服务边、2,415 个非末 TAIL 候选。
末层 value=G。非末节点先读已经完成的每个 child 区间 [L_child,U_child]，再计算原 fee 的有向外包围。
服务 lower 是 ((L_child-c)/a_minus) 的向下端点，upper 是 ((U_child-c)/a_plus) 的向上端点；代码以完整 rhs Interval 求二者，再分别取 lo/hi。
TAIL 提供同一节点的完整 WAIT 候选。节点 L=max_action lower，U=max_action upper，selected 是原动作顺序中取得最大 lower 的第一项。
归纳假定每个 child 的 L_child 由其保存政策达到或超过，且 true optimal child<=U_child。单调性和第1节不等式给出每个父 action 的对应 lower/upper。
选择最大 lower 并继续该 child 的保存政策，得到一条图中完整可行政策 pi_low，使 V(pi_low)>=L；完整 action family 给出 V*<=U。
共享子节点的同一值和 policy version 可被多个父节点引用，递推只计算一次，不通过复制 subproblem 扩大 action family。
因此当前声明图有 V*−V(pi_low)<=U−L。原件中的 raw gap 是 (U_raw−L_raw)/S 的定点表示，已经包含本次外扩宽度。
这不是对自然未来条件律、实际 owner 附加约束或不同权重/不同目标的统一 regret；不能把当前动作选择视作尚未定义的未来 replan 策略。

## 4. 完整政策版本与首动作

每个 policy row 绑定 scope、node、actual decision slot、progress、selected label、child index/version 或 TAIL 剩余槽数，末层为 TERMINAL。
完整政策文件按所有节点顺序保存这些原字记录及各自 SHA；SHA 只做身份关联。低层测试直接检查共享 child 和完整 path，不依赖 SHA 充当数学证明。
当前全部动作 lower/upper 与所选当前政策均保留。当前 TAIL 的版本额外绑定真正 slot，并单独保留原字记录。
current_path 从实际当前边界走到 slot36，每一步通过原合法动作、quote、slot_fee 和 FrozenPolicy.validate。
这只证明声明图的政策可行性；它没有让原 owner 准入这条新计划，更没有把既有 binary64 owner 的默认选择替换成新政策。

## 5. 费用和误差对象没有换义

graph 的 terminal tick 是已核 I/S recorded reconstruction loss 加原未完成偏好/cleanup 规则。此处不回算浮点分数，也不把 prior native endpoint 当 terminal。
future edge 每槽只扣原 fee tick；terminal 只出现一次。historical setup/slot 已在当前状态之前，保留作审计原件，当前 continuation 不重复扣。
F32 离线质量、tick rounding、实际物理四轴预算、logical Work 和 host wall time 分别保留原含义。当前公式证明针对原 tick 目标，未声称连续无舍入质量或在线 oracle 免费可见。
所有 P256 算术使用原类型与例程；没有 inverse refinement、tree.solve、family lower 合并或 w 分割，所以也没有借用原 family 的 70M/8MiB 资格界。
下一层若要把 lower 用作真实 owner 可取得值，必须整条验证额外 owner 约束；若要合并真实律误差或权重覆盖，必须使用相同完整目标和对应的共同事件，当前包未实施这些步骤。
