# R383：保存节点的严格 H 接合、有限 DAG 区间和策略随机化的最优量词

本稿已合入 D8 的共同 continue 时钟、线性 rate 与独立 STOP 比较修订。原文和独立勘误保留于 SOURCE_PACKET.original.json 与 STOP_RATE_ERRATUM_ZH.md；数值 Python 源及其冻结身份不变。

状态：SOURCE_ONLY。本文没有执行新 risk、isqrt、H 逆、Torch、模型、训练或 provider。
已经完成的 v1 42 项标量资格由 Root 单独执行和保留；本文不把它重新计作本批工作。
本文不改 R381 联合过程的冻结源码，也不改原始 F、H、费率和费用顺序。

## D0. 唯一目标与三个数值对象

原目标始终是
\[
 F_{\beta,\delta,p}(Y)=\mu-\beta\delta\{\sqrt{1+v/\delta}-1\},
 \quad \mu=\sum_i p_iY_i,\quad v=\sum_i p_i(Y_i-\mu)^2,
 \tag{1}
\]
其中 \(\delta>0,\beta\ge0,p_i\ge0,\sum p_i=1\)。
不是 \(\mu-\beta(\sqrt{\delta^2+v}-\delta)\)；一般 \(\delta\) 下不能混用。

一个继续节点满足
\[
 H(V)=F_{\beta,\delta,p}(Y)+\delta r,\qquad
 H(x)=Ax+B\log\cosh x,\quad m=A-B>0,\quad B\ge0.
 \tag{2}
\]
原公式的参数实提升是 \(A=1+\delta\rho,B=\delta\lambda\)。
原 Python 源先把 \(1+\delta\rho\) 算成 binary64 系数，再乘 Tensor；
因此 SOURCE_COEFFICIENT_REAL_LIFT 和 PROFILE_PARAMETER_REAL_LIFT 是两个明确不同的实函数。

本次实际保存节点采用前者：\(A=\operatorname{lift}(\mathrm{binary64}(1.02))\)，
\(B=\operatorname{lift}(\mathrm{binary64}(.005))\)，
\(\beta=\operatorname{lift}(\mathrm{binary64}(.1))\)，\(\delta=1,r=0\)。
两 A 的差为 \(5/2^{58}\)，不能靠打印出的十进制“1.02”消去。
在 [-4,0] 上两 H 的差不超过 \(5/2^{56}\)；如要转移逆值界，另除共同正斜率下界。

必须分开以下三个对象：

1. **机器摘要 RHS。** 保存的 torch 运算摘要 rhs 的一个 binary64 字，提升成一个精确有理数。
   严格逆求的是该有理数在指定实 H 下的逆；它本身不证明实际 torch/libm 的根误差。
2. **保存字 law。** 把全部保存的 Y 字提升为精确实数，按完整固定名义 p 计算精确矩，再代入 (1)。
   这不等于把保存 MSE 重新代入一遍 terminal 公式；后者可能改变一 ulp。
3. **未舍入波形、理想神经网络或真实条件分布。** 它们需要另外的误差与模型合同。
   本文及严格 H 原语不提供这种误差，也不把任务混合变成同事件联合生成 law。

名义 p 不是 \(\partial V/\partial Y\) 的 cotangent。保存 replay 的 weights 包含风险密度与 \(H'\) 分母；
把它们归一化作为 p 会改变目标。softmax 数学值、保存 p 字的精确归一化和有限整数 CDF 采样概率也须分开。

## D1. 保存 g002 节点的精确来源

本节点预先固定为 stratified_global_only.g001.trial.1；不依据新 H 结果重新选择 trial。

- 公共元数据包：blob bd9e9091c7fcab1ef5b6b01e24279ba951282d94，
  418086 B，SHA256 d0e7fccde07db2cf059440f21fd4272ffe1850cd37454e826701bdeddbe86d25。
- science/RESULT.json：291941 B，
  618949f7b70e0e5527ed3c8e37b2c69218f6833e3b63293d3ec6975a83d7a87d。
- CURRENT.stratified_global_only.g002.json：7802 B，
  1f474e4aa7292ef01805a585200f5089a39a5ed94bd000c99c560164defa23fb。
- 原 trial 完整状态引用 private/STATE.stratified_global_only.g001.trial.1.pt：
  2850719 B，fb664f453e0ab48748f04ca6af22e3ba57f0548fbe66dcb2a959f356a311949d。
  本批只读其引用，未读取或反序列化 PT。
- 实际参数点 generation：
  9e9f82aaa27b9cf4f261e4cb388dc5d9a983f35e888154fce445d9d172363e5d。
- 原 EVENTS.000.jsonl：875583 B，
  4bfdc14bffa036e35fbdf0a1dac5d6f2f835fbdeea8739c4f12de20a17712632。
- 原 RISK_CERTIFICATES.jsonl：868567 B，
  e3aa1bd2a87d7509b3b34d8c8741a6919018828cecf6ddb354de5de92d972cbb。

本批已全文读公共元数据内 8 成员、RESULT 的完整 128 个保存 continuation，
并已读实际源码对应的 risk/update/runner/replay/law/passes/cotangent 逻辑。
两个原日志仅有固定原索引身份，尚未在本批读其原字；prepare_g002_node.py 因此是 WAIT_INPUT 的源码，
不是一份已执行的节点接合结果。

当前原摘要：mean=-0.2844348137101253，variance=0.0014466040963856883，
rhs=-0.2845071177755552，machine value=-0.27911706473132236。
这些是原机器读数，不是本文新算出的严格端点。

128 atoms 是 image.train.row.0..63，随后 speech.train.row.0..15、64..79、128..143、192..207。
每项名义概率 1/128。它仍是 image64/speech64 各半的任务混合，**不是** image+speech 同事件 law。
final_train.new_forward_for_summary=false：最终摘要复用被接受的原 trial 输出。

原 training_law.summary 调用 moments() 重新计算摘要 rhs；
ndu_backup 内部另行用 softmax(zeros) 与 Tensor 运算计算 rhs。
现有记录未直接保留内核内部 rhs 字，故不能无证据把二者逐位等同。
单独反演“保存摘要 rhs”仍是一个完全明确、可验证的数值问题。

## D2. 同 p 的完整单调盒

令共同 payoff 盒 \([\ell,u]^n\)，跨度 \(D=u-\ell\)，且 \(\beta D\le1\)。
记 \(\psi=\sqrt{1+v/\delta}\ge1\)。在完整盒上
\[
 \frac{\partial F}{\partial Y_i}
 =p_i\left(1-\frac{\beta(Y_i-\mu)}{\psi}\right)=q_i\ge0,
 \qquad \sum_iq_i=1. \tag{3}
\]
零 p 的坐标导数为零，不需要假装所有 atom 均有正质量。
(3) 由 \(Y_i-\mu\le D\) 与 \(\psi\ge1\) 得到；
它是整个连续线段/盒上的性质，不只是两个保存端点的 q 非负。

沿盒内线段积分给出单调性。
又 \(F(Y+c{\bf1})=F(Y)+c\)，故
\[
 |F(Y)-F(Z)|\le\|Y-Z\|_\infty \tag{4}
\]
只要用于比较的完整盒仍满足上述条件。
不要求风险密度严格正；若 \(\beta D<1\) 且 \(p_i>0\)，才有相应严格正下界。

实际 g002 risk 源使用 \([-9/4,-1/4]\)，所以 \(D=2\)，完整盒下界 \(1-2\beta>0\)。
R381 联合原核则要求每个继续节点完整 \([-4,0]\) 盒，\(4\beta<1\)。
单独的原 H 逆域与 payoff 盒不能互相替代。

若去掉共同单调盒，(4) 和递归替换可能失败。
例如 \(\beta=\delta=1,p=(1/4,3/4),Y=(-1,-4)\)，
\(q_1=\frac14(1-9/\sqrt{43})<0\)；
小幅提高第一项 payoff 反而降低 F。它不是当前 \(\beta=.1\) 已检查盒中的反例。

## D3. 单个风险节点的向外区间

固定 p，已知真实 payoff 向量逐坐标满足 \(Y^-\le Y\le Y^+\)，
且整个 \([Y^-,Y^+]\) 处于 D2 的共同单调盒。
分别给出严格端点风险区间
\[
 F(Y^-)\in[L^-,L^+],\qquad F(Y^+)\in[U^-,U^+].
\]
若 \(r\in[r^-,r^+]\)，则
\[
 R^- = L^-+\delta r^-,\qquad R^+=U^++\delta r^+ \tag{5}
\]
包围真实 RHS。这里不能直接对区间均值/方差做未经证明的独立组合；
最简单可靠的方式是对两个完整 endpoint 向量各按同一 p 求严格 F。

令 \(\epsilon_-=F(Y^-)-L^-\ge0,\epsilon_+=U^+-F(Y^+)\ge0\)。
由 (4)
\[
 R^+-R^-\le
 \|Y^+-Y^-\|_\infty+\epsilon_-+\epsilon_+
 +\delta(r^+-r^-). \tag{6}
\]
端点风险原语只需整数/Fraction 的精确矩和有理 sqrt 包围。
若本节点已有原 sqrt 包围，可只验其两端平方关系；无需再求 isqrt。

在 g002 准备器中，所有 128 Y 字、固定 p、精确均值/方差、原 128 density/q 行、
完整归一化和原 F 区间全部接到同一 selected label。
仅验证已有 sqrt 下上端的平方，不新增 sqrt、H 或模型运算。

## D4. 宽 RHS 不能直接套窄逆 API

strict_h.v2.inverse_interval 的输入宽度必须
\[
 R^+-R^-\le m\,2^{-q}/4. \tag{7}
\]
一般递归误差带不满足 (7)，不能删去该门或冒称一次调用成功。

通用正确接法是分别对两个**点**调用原有逆：
\[
 H^{-1}(R^-)\in[a^-,a^+],\qquad
 H^{-1}(R^+)\in[b^-,b^+].
\]
于是
\[
 V\in[a^-,b^+],\qquad
 b^+-a^-\le(R^+-R^-)/m+2\,2^{-q}. \tag{8}
\]
两点都须通过真实域门 \(H(-4)_{\rm upper}\le R^\pm\le0\)，
外部 Fraction 位宽≤2048，且单调用预算完整保留。
域门失败是“未取得此域资格”，不能宣称真实根必在域外。
同一个点可共享一份实际逆结果，但不能提前虚报节省的调用数。

本次后继标量菜单预声明只涉及 3 次 point inverse、0 次新 isqrt：
机器摘要 rhs 一次，精确保存字 F 区间两个端点各一次，q=80，SOURCE_COEFFICIENT_REAL_LIFT。
这不是本批已执行结果，也不新增模型前向。

## D5. 有限 DAG 的完整数据合同

有限无环图按严格下降的 remaining/horizon 排序。每个完整状态含模型所需 prefix、
整数预算、已发生动作/费用及可观测公共信息；状态充分性必须来自实际模型合同，不能从编码维数推断。

在节点 n、动作 a 下，完整联合 atom i 保存
\[
 (p_{nai},\ n_{nai},\ \gamma_{nai},\ b_{nai},\ C_{nai}),
 \quad
 Y_{nai}=\gamma_{nai}V(n_{nai})+b_{nai}-C_{nai}. \tag{9}
\]
要求 p 非负精确归一，\(\gamma\ge0\)；下一节点严格降层或是终端。
b 和随机 C 必须与输出/下一状态放在同一个 atom；不得从各边际自行乘出一个未知 copula。
a 可改变整个 p、b、C、下一状态，但每个被比较动作必须提供它自己的完整核。

本节区间递推固定参数点、固定状态/动作核。
p 不许暗中依赖当前未知 continuation value。
若它确实依赖 critic/价值，必须扩大状态和算子，并重新证明单调性或把 law 误差显式加入。

合法 STOP 直接取该状态的终值，不再误过一个 continue 的 H。
若协议规定 mandatory setup 的独立外层 H，STOP 和继续均按原协议经过它；不能只替某一策略免除。
(0,0) mask 是继续一 tick 而无 refinement，不是 STOP；(1,1) 是两模态同 tick refinement。
这两个动作都不能从真实候选集合省掉。

## D6. 递归区间正确性与误差传播

终端已经有真实终值区间。对每个非终端，先用同一 atom 的 child 区间与费用区间构成
\[
 Y^-_i=\gamma_i V^-_{child}+b^-_i-C^+_i,\quad
 Y^+_i=\gamma_i V^+_{child}+b^+_i-C^-_i. \tag{10}
\]
逐 atom 检查完整 payoff 盒，再执行 D3、D4。
严格无环归纳证明每个固定策略值均在保存区间内。
重复子节点只复用该子节点区间；不同事件使用同一实际参数，不声称区间内任意独立取值可实际实现。

设 child 最大宽度 e，\(\gamma_i\le\bar\gamma\)，
\(e_b=\max_i(b_i^+-b_i^-)\)，\(e_C=\max_i(C_i^+-C_i^-)\)，则
\[
 e_n\le
 [\bar\gamma e+e_b+e_C+\epsilon_-+\epsilon_+
       +\delta(r^+-r^-)]/m+2\,2^{-q}. \tag{11}
\]
有限 horizon 不要求 \(\bar\gamma/m<1\) 才有正确区间；
若要无限期统一收缩/几何误差界，才需统一 \(\bar\gamma/m<1\)、共同不变盒及固定完整算子。

若名义 p 与目标 law 的 TV≤\(\varepsilon_p\)，在同一有界 payoff 盒可另加
\[
 K_D\varepsilon_p,\qquad K_D=D+\beta D^2/2, \tag{12}
\]
到 RHS 误差；\(\delta\) 已在方差导数中抵消。
(12) 的法则与输出/成本必须对应同一事件标签或完整共同耦合，不能用四个边际误差冒充联合误差。
若 H 本身有独立一致函数误差 \(\varepsilon_H\)，再加 \(\varepsilon_H/m\)。
这些项是有来源的外部输入，不从当前摘要/梯度 hash 中猜出。

## D7. 有限动作的最优界与可部署策略

若每状态合法动作集是固定完整有限集、全部动作满足 D2–D6，并且策略类可按状态拼接，
Bellman 的真实最优值满足
\[
 V^*(n)=\max\{G(n),\max_a H^{-1}(F_{p_a}(Y_a(V^*))+\delta r_a)\}. \tag{13}
\]
其区间可取 \([\max_a L_a,\max_a U_a]\)，STOP 作为一个明确动作项。
严格支配 \(L_{a_0}>\max_{a\ne a_0}U_a\) 才排除所有 ties 并确定唯一动作。

只报“最大中点”不是严格最优。
一种有效下界见证是逐状态选最大 L_a，并在下层使用同样构造的见证策略。
单调性及策略拼接归纳给 \(V^{\pi_L}(n)\ge L_n\)，故根 regret≤\(U_n-L_n\)。
若部署规则不是此见证，须再对实际部署策略作固定策略递推，使用 \(U_n^*-L_n^{deploy}\)。

以上量词只对这个完整有限状态/动作/费用合同成立。
连续动作需要全动作覆盖误差；神经网络共享参数约束可能禁止逐状态独立拼接；
不可把有限 table oracle 的上界称作共享神经参数的全局最优证明。
真实机器部署还须绑定参数、状态键、mask、概率采样器和费用合同。

## D8. 随机选择动作的 F 是凸的

固定同一状态和固定 continuation，每个动作 a 有完整条件 law \(P_a\)，
其均值为 \(\mu_a\)，二阶矩为 \(s_a\)。
用策略概率 \(\pi\) 抽一个动作后生成 outcome，得到混合法则
\[
 \mu(\pi)=\sum_a\pi_a\mu_a,\quad
 v(\pi)=\sum_a\pi_as_a-\left(\sum_a\pi_a\mu_a\right)^2. \tag{14}
\]
v 在 simplex 上凹且非负。\(\sqrt{1+v/\delta}\) 是凹函数与递增凹函数的复合，仍凹；
所以原 F 对 \(\pi\) **凸**。从而
\[
 F_{\sum_a\pi_aP_a}\le\sum_a\pi_aF_{P_a}
 \le\max_aF_{P_a}. \tag{15}
\]
这不需要每个 action 的 outcome 是确定值，也不需要当前节点的 q 全局非负。
它需要 \(P_a\) 和其事件 payoff 在改变 \(\pi\) 时保持同一条件合同；
依 \(\pi\) 改变的奖励、decoder、成本或真实 next law 不能藏在 (14) 外面。

H 严格递增，所以它保留 (15) 的动作排序。
**本文不声称 \(H^{-1}\circ F\) 对策略概率仍凸。**
如果策略混合多付非负 gate 费用，而各确定动作无此费用，
在共同 setup/费用时点和已验证单调盒下只会加强确定性替代上界。
不同实际规划费必须先公平记账，不能只靠记账名称相同。

此处只对同一 H、同一 delta、同一 continue 时钟的动作条件 law 比较；
若 rate 随动作改变，必须共同 r 或满足 r(pi)=sum_a pi_a r_a，此时在式(15)两侧加入相应线性 rate 项后，上界仍成立。
每个状态可以确定选择 STOP，或选择 continue simplex 中的一种随机化策略。
先以式(15)把后者替换为不差的确定 continue 动作，再与独立合法 STOP 值比较。
在该策略语义、矩形策略类及共同单调 continuation 盒下，反向归纳给存在确定性 Markov 最优策略。
STOP 直接返回 G，不能无定义地把它塞入 continue law 后额外施加 H；例如 H(-1)<-1 导致 H^-1(-1)>-1，额外 selector H 会改变原时间递推。
它不表示所有最优策略都是确定性的；相同 law/相同值可允许随机 ties。
它也不表示受限 bounded-softmax 参数类能够达到该顶点，或同一共享 NN 能同时实现所有状态的最优动作。
对这种受限类，完整确定 table 值是外部上界，不是已训练策略的等价最优值。

当前 11-state/14-continue-edge comparator 包含 00 和 11，并另有全部合法 STOP。
它使用给定目标输出计算终值，属于回顾的 target-informed oracle；
额外 15 个 scalar/H 调用的离线评估成本不能被当作在线免费规划。
现有数值 80-step H comparator 未经本稿实际严格区间接合前，只是数值 oracle，不能写成严格上界。

## D9. 真实资源组合 alpha 是另一个问题

给定同一完整联合场景 law p 和同事件向量 \(X=(X_1,\ldots,X_m)\)，
同时组合的 payoff \(Y_\alpha=X^\top\alpha-C\) 与“抽一个动作”不同。
固定 law、固定 C 时，
\[
 F(Y_\alpha)=E[X]^\top\alpha-EC
 -\beta\sqrt{\delta}\sqrt{\delta+\|\mathrm{center}(X^\top\alpha-C)\|_{L^2(p)}^2}
 +\beta\delta
\]
是 alpha 的凹函数，因为根式是增广 Hilbert 范数。
若 C 是共同确定性凸费用，则由 cash-equivariance 得到相同凹性结论。
随机 C 随 alpha 非线性变化、或真实 decoder/kernel 随 alpha 变化时，需重新检查，不能自动沿用。

例如两个同事件独立 Bernoulli(1/2) 收益，alpha=(a,1-a)，
均值始终 1/2，方差 \([a^2+(1-a)^2]/4\)。
当 \(\beta>0\) 时唯一最优 a=1/2，方差1/8；
随机挑一个模态的 law 仍是 Bernoulli(1/2)，方差1/4。
因此当前某个有限 fixture 的顶点定理或 softmax gate 的确定性上界，
都不是“多输出 portfolio 普遍应硬路由”的结论。

## D10. 实现与验收边界

prepare_g002_node.py 是纯保存流接合函数，输入仅为三个预固定字节流。
它重验全部成员 pin、CURRENT→原 trial 状态引用、完整128 words/任务键、
原完整 risk 记录与已有 sqrt 平方关系；不打开 PT，不执行候选源码，不求新根。
尚缺的两个日志原字必须补齐，不能从摘要重构它们并称为原件。

随后可在 Root 审核并单独授权的一次有限 scalar 任务中执行 D4 的3个 point inverse。
成功回执应保留三个完整逆 journal、全部初始 identity、端点和实际工作计数；
失败保留已完成 prefix，不自动更换精度、域或目标。
v1 的4096位外部输入反例和 v2 的2048/4096外部/内部界均保持独立历史。

有限 DAG 参考只用于固定完整模型的严格递推。
新 R381 joint 过程尚未完成实际模型采集时，不能从旧 g002 task-mixture 拼造 11-state joint table。
本文没有取得真实未舍入 waveform MSE、encoder 充分性、模型随机分布误差、
共享 NN 全局最优或全模态训练闭合结论。
