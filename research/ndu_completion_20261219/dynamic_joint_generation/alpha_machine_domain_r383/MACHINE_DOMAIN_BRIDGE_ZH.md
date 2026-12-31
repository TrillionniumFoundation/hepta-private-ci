# R381 allocation 的真实机器合法域：独立舍入分区与原 NDU 桥

状态：SOURCE_ONLY。未 import/AST/执行相邻候选，未运行 Torch、模型、风险、H、provider 或参数搜索；不改 R381、已资格 fixed14 或任何原准入门。本文接根节点已采纳的 allocation 实数延拓稿，解决其“数学区间不等于机器可执行域”的具体缺口。

## M0. 本轮只完成什么

本轮给出三个可检查接口：精确 binary64 RNE 分区；保持原门的数值准入记录；在明确目标间传递的严格误差界。相邻 alpha_control_cells.py 只实现第一个。它不会把纯几何成功写成实际 gate、log、NDU、运行时或部署成功。二次系数与全局 cover 聚合由根节点另行实现，本包不重复。

所有断言固定同一 context、完整 prefix table、模型/门参数代、同事件费用、rate、H/profile、状态和动作语义；不得从四原子边际或旧 task-mixture 推断新的真实联合数据。原当前 learned gate 定义的是受控生成 law。

## M1. 已逐字读取的实际调用链

原 joint/composite_training.py 的顺序是：
1. allocation 为两个 exact Fraction，非负且精确和为 1。
2. JointGate 计算六个有限 CPU float64 logits，逐个绝对值 <=4；前两个经 softmax 得 latent weights，后四个经 sigmoid 得 2×2 rates。
3. 分别计算 float(allocation[0]) 和 float(allocation[1])，再写入相同 dtype 的 tensor；不是先舍入 x 再计算 1-x。
4. hard budget、active 与 allocation[i]==0 决定结构支持。这里的零判断发生在 Fraction 层。
5. 同一 latent 下两模态 Bernoulli 概率相乘，跨 latent 求和；用实际 raw.sum() 归一；要求每个保留的 p finite 且 >0。
6. 求实际 torch.log(p)，拒绝任何 abs(log_p)>32；再求 backup_p=softmax(log_p)。不能把 p 与 backup_p 逐字相等当成源码事实。
7. 以 backup_p、真实 child 与同事件 mask_cost 计算 signed_density，要求 finite 且 >=0；进入未修改的原 ndu_backup。
8. 原核再核 CPU float64、1..128 个原子、y∈[-4,0]、logits绝对值<=32、rate域；在 [-4,0] 做80步机器 H 二分并核残差<=2e-12。
9. 完整图另有 table.COMPLETE、参数 fence、gate versions、Trace 容量、独立 setup backup 与收尾条件。BACKWARD_CONSUMED 表不能重用作新 forward。

原核的 RHS 是 F_delta+delta*rate，不是泛化时可省略 delta 的 F+rate。
原 H 的机器表达式使用 log1p(2*sinh(u/2)^2)；严格实提升目标须声明 SOURCE_COEFFICIENT 或 MACHINE_EXPRESSION 系数合同，不能仅给字符串“H原状”。
实际 residual<=2e-12 仍是机器诊断，不是严格真逆区间。

## M2. 三个目标，不把机器输出改名数学真值

以下名字是本包字段标签：
- REAL_COEFFICIENT_EXTENSION：将已声明系数提升为精确实数，latent weights 精确归一，x 与 1-x 保持精确，按完整同事件索引形成 q(x)/Z(x)，再用原 F_delta/H。若 rates/weights 来自保存 words，这仍不是未经舍入的神经网络实数输出。
- NORMALIZED_BACKUP_WORD_LAW：将实际 backup_p words 提升并精确归一，与同次 actual payoff words 一起构造原 F_delta/H。它与机器 mean/variance/RHS 分步舍入通常不同。
- OBSERVED_MACHINE_VALUE：未修改原 evaluator 的实际返回 word；只有完整运行和原门通过才是部署候选的数值观察。固定实际环境不表示物理费用、未来服务可用或真实未舍入波形误差已经识别。

严格带必须标明属于哪一目标。只知数学延拓的上界，不能把其 lower 所对应非法点作为机器部署见证。只有相应桥同时成立，才可在不同目标间使用上界/下界。

## M3. 两个独立 RNE 的精确分区

先作条件数学定义 RN：非负实数舍入为最近 binary64，二进制中点取偶数尾数。它不是本包对所有宿主 Python/Torch 版本正确舍入的实测结论。

令 N=0x3ff0000000000000，v(w) 为 word w 的精确值，0<=w<=N。编码在这个非负域内严格递增。对 w 的 RNE 原像 C(w)：
- 下端为 [v(w-1)+v(w)]/2，上端为 [v(w)+v(w+1)]/2；
- word 0 的下端裁到0，word N 的上端裁到1；
- 内部中点当且仅当 w 为偶数时属于 C(w)；域端点0、1属于相应 cell。

这是最近邻距离与尾数偶性直接给出的分区；跨 subnormal、normal 和 binade 连接仍使用相邻真实 words，不能假设全域等间距。

对 0<x<1，
K(u,v)=C(u) ∩ {1-y:y∈C(v)} ∩ (0,1)。                         (M1)
精确控制 key 是
(u,v, x==0, (1-x)==0)，u=RN(x), v=RN(1-x)。                  (M2)
端点 x=0、1 独立成为 singleton。所有非空 K 与两个 singleton 构成无遗漏、不重叠的分区；端点闭合位保存偶数 tie 的归属。每个非空正宽 cell 的有理中点属于它，singleton 用自身。
每个 word cell 端点分母至多 2^1075；中点代表分母至多 2^1076。因此每个非空数值类都有外部2048位预算内的代表，不需搜索任意巨大分母来发现新数值类。

独立舍入的两词通常不精确和为1。具体：
x=1/2-5/2^56，
u=1/2-2^-54，v=1/2+2^-53，
u+v=1+2^-54。                                                   (M3)
所以原实数定理 Z>=3/4 不能仅凭“两个机器控制分量之和精确1”直接搬到实际算术。它仍可作为 REAL_COEFFICIENT_EXTENSION 的界，机器差另包围。

另 x=2^-1076>0 与 x=0 都给 words (0,1)，但前者的 image-success masks 仍属于结构支持，后者删除它们。若该 active 分量实际成功概率变为0，前者会在 p>0 门拒绝。这解释 exact-zero flags 不可省略。
x=2^-1075 是0与最小正 subnormal的中点，RN仍为0；源内它仍是非零 Fraction。

原源码确实分别 float 两个 Fraction。若未来改为 v=RN(1-RN(x))，(M1)必须重写，不能继承当前 cell。

## M4. 数值等价定理与其运行时前件

固定完整源码、所有输入 words、shape/device/dtype、算子与线程/确定性配置；要求这次宿主 Fraction→float 与本包 RN 合同一致，且每个确定性算子对相同完整输入 words 产生相同输出/数值异常。固定策略除本控制外一致；或者同时变动的每个状态控制都保存自己的 key。假设同一 COMPLETE 状态、fence、Trace 初值、generation 等调用前件分别成立。

则同一 key cell 中的控制产生相同结构 masks、两 tensor words、后续 raw/p/log/backup words，及相同的数值准入结果。若 child continuation 固定，则同一阶段的机器输出相同。若全有限 DAG 每态的 key 都相同，按拓扑归纳，全图值、支持计数及依赖这些计数的 setup 同样相同。证明只代入原源码的依赖关系，不对浮点程序假设连续或可微。

因此，一个真实代表点的完整、同源、同配置数值观察，可传给该数值 cell；不需要先假定 log 或 softmax 正确舍入。但以下均不能由一个代表点推出：
- 改参数/输入/context/child值后仍通过；
- 任意 future runtime、耗尽 Trace、已经 backward 的 table 或部分失败状态仍可调用；
- stochastic live 轨迹相同，或规划与执行总硬件费用相同；
- 仅 log 门通过就代表 H/最终 fence/setup/完整调用通过。

这里“等价”只限确定性的数值函数与原数据分支，不把资源故障、线程调度或操作系统异常当稳定数学分类。对于没有绑定确定性算子与转换语义的环境，结果保持 UNBOUND，不从一例成功升级为整个 cell。

固定数值合同下，NORMALIZED_BACKUP_WORD_LAW 与 OBSERVED_MACHINE_VALUE 的像是有限集合；若合法类非空，最大数值在某合法类达到。数量可能极大，本包不声称穷举实用。
REAL_COEFFICIENT_EXTENSION 在同一 cell 内仍随 x 变化；将它限制到带开边界的机器合法集合，一般只可保证 supremum。有限机器像的最大值存在性不能反过来补上连续目标的紧致性。

## M5. 在不放宽 log 门下取得合法内区

对一段闭区间 I⊂(0,1)，结构支持先由固定物理状态确定。若无 uniform libm/算子误差资料，可保守保留 UNKNOWN，并细分至 exact word cell 后按 M4 接实际代表；不得用理想 exp(-32) 替代实际 log 门。

若已有全段向外算子界，按真实计算顺序包围 raw、normalizer、p、log_p 和 backup_p：
- ALL_NUMERICALLY_VALID 要求所有原数值门对全段均成立，包括 finite、保留 p>0、实际 log_p⊂[-32,32]、payoff/rate、signed_density、H 和最终 setup；
- ALL_INVALID 要求有一个真正对全段失败的必要门，例如某保留 p恒为0，或其实际 log严格小于-32；
- 其余仍 UNKNOWN。只在不相容已经证明时删叶；单点失败不能删更大区间。

一个严格但有条件的安全内区例：若真实运算 enclosure 证明所有保留实际 p∈[2^-40,1]，并有 |log_machine(p)-ln p|<=1，则 log_machine p∈[-31,1]，因 ln2<3/4。因此原 abs(log_p)<=32 有余量。这里的1是须外部证成的误差上限，不能由 Torch 版本号或常识填入。

固定精确 w_h>=0、sum w=1、rates a_h,b_h∈[0,1]，若 x∈[ell,1-ell]、0<ell<=1/2，则名义未条件化概率有下界：
q00>=Σw(1-a)(1-b)，
q10>=ell Σw a(1-b)，
q01>=ell Σw b(1-a)，
q11>=ell(1-ell)Σw ab。                                          (M4)
只对保留 masks 使用，且以 inactive rate=0接合；conditioning除Z<=1不会降低名义概率。把这些下界减去已证明的运算误差后，才可接实际正值/log门。
logits abs<=4 是原门，并未在本包中独立证明其机器 sigmoid/softmax 有上述统一误差。

## M6. 实际 log→softmax 的可计算误差拆分

定义 p^R 为声明精确目标 law；实际 p words 为 p^w_i>0，令 bar p^w=p^w/Σp^w。实际 log words 为 l_i，实际 backup words 为 b_i>0，令 bar b=b/Σb。
令
epsilon_pre=TV(p^R,bar p^w)，
|l_i-ln p^w_i|<=epsilon_log，
epsilon_sm>=TV(softmax_real(l),bar b)。
则
TV(p^R,bar b) <= min(1,epsilon_pre+epsilon_log/2+epsilon_sm)。    (M5)
证明设 e_i=l_i-ln p^w_i。沿 softmax(log p^w+t e)，其导数为 p_i(t)(e_i-E_t e)；半L1导数至多 oscillation(e)/4<=epsilon_log/2，积分并用三角不等式。
无需把 Σp^w=1作为实数事实，softmax实数平移不变性已经处理归一。

各 epsilon 必须来自完整同输入的严格界或明确统一误差合同。保存 p/log/backup words 只是定义这些量，并不自动证明 log/softmax 的误差上界。若逐点直接用 bar b 定义目标，可以不估 M5，但必须把目标标签改为 NORMALIZED_BACKUP_WORD_LAW，而不能继续称 p^R。

## M7. 接原 F_delta/H 的阶段与全图严格带

原参数化固定为
F_delta(p,Y)=mu-beta*delta*(sqrt(1+Var_p(Y)/delta)-1)，
H(u)=(1+delta*rho)u+delta*lambda*logcosh(u)。
beta>=0、delta>0，费率/偏好不能在桥内更改。共同完整 payoff 盒宽度 D 且 beta D<=1时，原 F 对固定 law 的 payoff 保序且 sup-norm 1-Lipschitz。
任意同盒两个 law 的界是
|F_delta(p,Y)-F_delta(p',Y)| <= K_D TV(p,p')，
K_D=D+beta D^2/2。                                             (M6)

若完整同事件 payoff 误差<=epsilon_Y，law TV误差<=epsilon_P，
rate误差<=epsilon_r，H函数误差<=epsilon_H；
相关两个真根的连接区间上 H_u>=m>0、RHS均在相应逆域，则
|Delta V| <= (epsilon_Y+K_D epsilon_P
              +delta epsilon_r+epsilon_H)/m。                 (M7)
epsilon_Y包含 continuation 与同事件随机费用，不能再重付一次费用误差。若 delta/beta 也变化，必须另加其明确项，不能沿用(M7)。
独立 setup 与直接 STOP 分别传播；STOP不再过continue H。

机器旧 value c 的“残差门通过”不提供(M7)所需严格带。可用独立已资格的同target严格 H(c)∈[hL,hU] 与 RHS∈[rL,rU]，在上述根域内得到
|c-H^{-1}(RHS)| <= max(|hL-rU|,|hU-rL|)/m。                    (M8)
也可直接使用已资格 seeded inverse；必须记真实新调用及原失败前缀。此包没有调用任何一个严格 evaluator。

逐节点对固定策略的同一目标作(M7)与 STOP 的后向传播；最优与部署策略若需不同continuation正则性/误差，沿用已修订的两套误差 e*、e_pi，regret 为 e*+e_pi+优化gap。仅有同一统一界时才写2e。
不得把32/64个不同context扁平合成一次风险。

## M8. cover 接口与真实 DAG 的量词

根节点 cover 聚合可接每个叶：
interval及开闭端点、target、context/state/代/profile/费用/child绑定；
numeric_classification及其证明范围；upper_band；
合法见证 x、其 exact pair、两words与zero flags；
完整原门 admission 状态；见证严格 lower；
若跨目标，bridge各项与总误差；UNKNOWN原因。

三条合法路线：
1. 对 REAL_COEFFICIENT_EXTENSION 的整个[0,1]有独立严格上界，并有它到所有待比较机器目标的统一桥；上界加桥后可界实际合法子集。lower必须来自完整合法部署见证。
2. 对一个 exact key cell，M4前件和真实代表点完整观察成立；其 NORMALIZED_BACKUP_WORD_LAW严格带可覆盖整个 cell 的同一word目标。若最大化 REAL_COEFFICIENT_EXTENSION，仍须加入原实数模数乘 cell 半径。
3. 对粗区间，有全段 operation/error bounds；保留 UNKNOWN 的上界，只有全段无合法点的证明才能删除。预算耗尽返回未决gap，不能输出不存在的max或将错误改为STOP。

不要求 UNKNOWN 叶有一个已通过的 anchor。其 upper可以来自完整实数域、公共值盒或别的已证明外包围；若没有有效 upper则整体gap未定义，而非将叶删去。开端点与 singleton不能在相邻叶交接时遗漏。

原入口后面的 signed-density、y域、H和setup门依赖 child continuation，故完整数值可行集一般是 D_num(s,W,setup,profile)，不只是由 x/log 门决定的固定 D_s。
只在一个 incumbent W 下失败，不能据此删除另一个待优化 continuation下可能合法的控制。要把 cell 收缩作为全DAG的合法动作限制，需对整个相关 child盒统一准入；否则最优upper用不受机器准入限制的合法数学松弛，lower保留一个整体通过的可拼接策略。
若同一个共享 x 影响所有后继，需给全图 key 或全段一致依赖，不能拿固定 W 的阶段模数假称其全图曲率。

分支上 FixedMask 是确定执行，Fraction端点仍调用 gate，费用与概率不同。mask00是继续tick，STOP直接终止；不同clock、operator与setup不能塞入同一随机化 simplex。

## M9. 精确几何参考的成本与资格边界

alpha_control_cells.py 只用 stdlib integer/Fraction。外部 Fraction 分子/分母<=2048 bits；内部明确4096位工作门。对[0,1]的非负 binary64 words按编码二分，N+1<2^62，所以每次最多62轮，两次最多124轮。每轮完整保留比较来源与前缀，所有word用字符串/hex输出避免 JSON 大整数损失。

word值分母至多2^1074；cell端点分母至多2^1075；代表至多2^1076。外部输入与cell比较的交叉乘积至多3124bits，纯dyadic加法/中点的未约简积与carry可粗界到2154bits，均低于4096。二分整数索引只需63bits。算法不涉及风险求根或任何数值 log。
2048位门是这个新参考的资源合同，不修改原生产 Fraction 门。它保留每个非空数值 key 的一个有界代表，但不替任意超大输入承诺资源行为。

GEOMETRY_SPEC.json 给出预声明8个正例、一个不相容word对和4个拒绝；这是待审输入与期待，不是已运行资格。全部真实运行计数为0。后续若资格该纯几何模块，应另保留其实际输出；不能从这些数学期待声称原 Torch 端点已接受。

本包不派 provider、不改 ordinary ref、不变旧14固定菜单。下一真实可闭合项是绑定当前运行时独立 Fraction转换与同输入确定性、接完整保存gate/backup/child记录，并取得每个最终见证的原门结果与严格目标带；没有这些数据时保持 WAIT_BINDING/WAIT_INPUT。
