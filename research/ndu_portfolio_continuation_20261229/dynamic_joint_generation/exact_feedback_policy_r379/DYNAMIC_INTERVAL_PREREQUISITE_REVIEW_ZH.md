# R378 动态风险及 H 反函数区间的独立源级复核

## 结论与本轮工作范围

在实际使用的有限有理模型、固定 profile、完整后继值盒和成功返回条件下，原动态程序输出的风险区间与 H 反函数区间有完整数学依据。本次全文复核未发现会使这些区间向内收缩、漏掉真值的缺陷。因此，原 GRID_OPTIMUM / FIXED_POLICY 区间可作为后继严格动作间隔与逐层最优性归纳的前件。

本轮只读原 ZIP、原结果和固定源码，没有调用或导入风险求解器、H 反函数、原 runner，没有新增 isqrt、模型前向、训练、原生执行或 provider 请求。原动态执行的工作量仍属于先前那一次运行。

训练保存审计的 H_inverse_interval_proof=false 保持原意：它没有为训练中原浮点 H 求根轨迹建立严格区间证明。本文审查的是明确使用 Fraction、正项级数尾界和整数平方根包围的动态实现，不修改训练结果，也不把其能力回填到训练审计。

## R1. 完整读取的来源与身份

固定仓库前缀：research/ndu_portfolio_continuation_20261229/dynamic_joint_feedback_r377/

已发布源码 ref：fddd47805b0468ac3543df4124255d40fadf2242

本轮实际读取的原件容器：

/workspace/scratch/282018167c22/ndu_r378_recovered_inputs_v2/ndu_r378_dynamic_full_original.private.zip

容器为 3,195,335 字节，SHA256 为 31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0。下表路径位于 ZIP 的 source/；同名源码已在上述仓库前缀发表。全部下列文件均全文读取，未改写。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| interval_h.py | 6722 | 3b767d7333657f512f3b541accfd180f9fb93545fa48a82e54d6d4aa04bd2ae6 |
| simplex_reference.py | 8690 | 0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a |
| finite_backup.py | 11670 | cf361d0c307f092fc5a9d9d3e3d5167c1e69faefd77340c1c628bdca567e5633 |
| finite_joint_kernel.py | 8457 | 408331a9832a32a9c5a64d8e95ce845cf8b0aec89554208aa2624f808f4a268e |
| finite_fixture.py | 3033 | 7d8aa68f87e4783ec1b1295b49dfe6ed0798152da39f84d97ce69c3a5f6c456b |
| NUMERICAL_BACKUP_PROOF_ZH.md | 6535 | e68aa62a0426a3c7d1165340f744a34abaccae59bba82212b01ee39ae715938f |
| SOURCE_FREEZE.json | 2406 | 7dccedcf93a0e9dd15c6bc87d9cb2aaa4d3cb7737bf7cdfbe9b84bd451d07e2d |

另读取同一容器 result/RESULT.json：16,879 字节，SHA256 为 3e7564322c5ceffdd854ef4d3123d81da2c24381e0c85f856eea4e88424f495f。它提供原执行状态与工作量；本次没有重算其中的科学结果。完整文件级身份另列 SOURCE_IDENTITY.json。

## R2. 风险原语包围的数学对象

本实现对固定有限名义 law p、β≥0、δ>0，计算单调扩展

barF(Y) = inf_q { Σ_i q_i Y_i + βδ[1−sqrt(1−χ(q,p)/(β²δ))] },

其中 q_i≥0、Σq_i=1、q_i=0 当 p_i=0，且 χ(q,p)=Σ_{p_i>0}(q_i−p_i)²/p_i≤β²δ。β=0 单列为 EY。p 是给定节点的同事件联合 law；q 是风险对偶变量。

对 β>0，目标在可行凸集严格凸，故有唯一 q。极小点不会落在 χ=β²δ 的球边界：向 p 移动比例 ε，线性项只改变 O(ε)，惩罚中的平方根项带来严格 O(sqrt ε) 下降。故 χ<β²δ，可用球内部梯度条件；概率非负约束仍可活动。

令 s=sqrt(β²−χ/δ)>0。KKT 给 q_i=p_i s(τ−Y_i)_+。严格正 q 的集合 A 必为 Y 的严格低值前缀，并列值作为一组处理。令

P=Σ_A p_i，μ_A=Σ_A p_iY_i/P，
D_A=Σ_A p_i(Y_i−μ_A)²，k=1+β²δ。

归一化给 sP(τ−μ_A)=1，而 χ=1/P−1+s²D_A，因此

s²=(kP−1)/[P(D_A+δ)]，
τ=μ_A+sqrt[(D_A+δ)/(P(kP−1))]，
barF(Y)=μ_A+βδ−(D_A+δ)s.

必须 P>0、kP>1，且 max_{i∈A}Y_i<τ≤min_{i∉A,p_i>0}Y_i。τ 等于下一并列值时，该组 q=0，保留在活动集外。simplex_reference.solve 按此约定选择第一组满足条件的前缀，没有用近似 radical 决定活动集。零名义质量先剔除，β=0 分支不除 β。

源码 sign_quad 对 a+b sqrt(h) 的符号先区分同号、零项；仅在 a,b 异号时比较 a² 与 b²h。平方没有丢失原符号，前缀选择和每项 q 非负性均由有理比较完成。

## R3. 一次整数平方根如何给完整风险区间

确定唯一活动前缀后，h=s² 为正有理数。令 L=2^b，源码取 j=isqrt(floor(h L²))。整数平方根定义给 j²≤hL²<(j+1)²，因此

j/L≤sqrt(h)≤(j+1)/L.

若精确比较 j² denominator(h)=numerator(h)L² 成立，上端等于下端。所有 q、τ、barF 写成同一个 sqrt(h) 的仿射表达式，interval_quad 对两个端点取 min/max；负系数不会导致端点颠倒。归一化由精确的 Σq常数项=1、Σq根系数=0 检查，不是取区间中点再归一化。

源码还检查 χ=δ(β²−h)、χ≥0、球余量 δh>0。这核对公式并排除球边界奇异情形。

由单调性、常数保持，minY≤barF(Y)≤maxY；finite_backup._risk 把 radical 包围与此区间相交是安全的。空交集触发失败。本轮没有重算任何 isqrt 或风险节点；这是原函数成功返回时的数学保证。MAX_SUPPORT、MAX_BITS、MAX_PRECISION 是失败边界，不是任意规模都能成功的断言。

## R4. cosh / log / logcosh 的尾界

interval_h._cosh 在 total=Σ_{j=0}^n x^(2j)/(2j)!、term=t_n 时，下一项为 t_{n+1}=t_n x²/[(2n+1)(2n+2)]。其后项比率均不大于 r=x²/[(2n+3)(2n+4)]。只有 r<1 时才使用

0≤cosh x−total≤t_{n+1}/(1−r).

源码先检查完整尾界，再决定是否加入下一项，没有漏掉 t_{n+1} 或把首漏项当整个尾部。

对 1≤y≤2，t=(y−1)/(y+1)∈[0,1/3]，log y=2Σ_{j≥0}t^(2j+1)/(2j+1)。累加至 n 后余项不超过

2t^(2n+3)/[(2n+3)(1−t²)].

_log_unit 使用该式。_log_ge_one 把 y 写成 2^k z，1≤z<2；给 log z 与 k log2 分配 tolerance/(k+1)，总宽度不超过 tolerance。

logcosh_interval 先给 cosh 区间 [cL,cU]，再分别给 log(cL)、log(cU) 包围。因 cL≥1，log 在该域为1-Lipschitz；cosh 宽和两端 log 误差各不超过 share=min(tolerance,1)/4，总宽≤3share≤tolerance。再与 [0,|x|] 相交，利用真不等式 0≤logcosh x≤|x|。

全程没有浮点 libm、经验残差或未经证明的迭代误差。|x|≤8、正 tolerance、128项 / 32次范围折半 / 32768位上限均检查；耗尽即失败。

## R5. H 非正反函数区间

令 H(u)=a u+b logcosh u，a=1+δρ，b=δλ≥0，m=a−b>0。

全实轴 H′(u)=a+b tanh u≥m，故 H 严格递增且逆唯一。对 u≤0，a u≤H(u)≤m u。因此给 [rL,rU] 且 rL≤rU≤0，全部 H^{-1}(r) 落在 [rL/m,rU/a]。inverse_h 的初始区间正是该式，且先检查端点位于 [-8,0]。λ=0 时直接精确除以 a，H(0)=0 也精确处理。

设当前中点 c 的严格点值包围为 [HL,HU]。若 HU<rL，所有目标根在 c 右侧；若 HL>rU，全在左侧。其余情况用 H′≥m 得

newL=max(oldL,c−max(0,HU−rL)/m)，
newU=min(oldU,c+max(0,rU−HL)/m).

例如 H(c)≥rL 时，H(c)−rL≥m(c−H^{-1}(rL))，给出下端安全性；若 H(c)<rL，下端候选本就不超过 c<目标根。上端同理。两式使用真实点值包围，不能用浮点 H(c) 的符号替代。

重叠分支宽度最多 (rU−rL+HU−HL)/m。代码把点值宽限制为 m tolerance/4，所以一次重叠更新即达到

输出宽≤(rU−rL)/m+tolerance.

不重叠则至少二分。每次检查交集非空；96步耗尽抛错。tolerance 指超过输入 RHS 宽度传播项的附加宽度，不是声称总宽≤tolerance。

实际 fixture 的逆调用前 RHS 已与 [−mB,0] 相交，B=1；初始区间宽≤1、tolerance=2^-32。不重叠最多32次二分即可满足宽度；重叠更新也立即满足。通用接口允许更小 tolerance，其固定96步不保证所有极端合法输入成功；这不影响成功返回时的包围性质。

## R6. 有符号舍入、值盒与两个动态表

dyadic_outer 下端为 floor(2^b lo)/2^b，上端为 ceil(2^b hi)/2^b。有符号整数整除配合 upper=-floor(-2^b hi) 给正确负数方向，每端增宽≤2^-b。

设后继真值逐事件位于 [VL,VU]⊂[-B,0]，γ≥0。完整相同的节点 law、next_state 与随机 cost C 给

YL=γVL−C≤Ytrue≤γVU−C=YU.

单调 barF 使低端风险求值下界和高端风险求值上界包住真实阶段风险；代码保存两次完整风险记录。风险后才加 δ reward，再给 H^{-1} 包围。它没有把 α·V 替代真实 next_state 的 V，也没有把随机费用只减去均值。

共同域条件为 (m−γ)B≥Cmax−δ reward、reward≤0。因 barF≥minY，真实 RHS≥−γB−Cmax+δ reward≥−mB；对 RHS 先外向舍入再与 [−mB,0] 相交合法。H^{-1}(RHS) 属于 [-B,0]，所以逆区间外向舍入后与该盒相交也合法。这些真界由独立前件推出，不是根据欲得结论裁剪数值。

Kernel.atoms 的每项从同一 latent/联合 Bernoulli 事件产生概率、下一状态、随机效用费用及整数物理 charge；零概率原子略去，保留概率精确和为1。remaining 严格减一，实际 charge 恒1，归纳无循环。

GRID_OPTIMUM 表的下界、上界分别对全部候选取 max，包围同一精确网格 Bellman 最优值。FIXED_POLICY 表另用已选策略的后继表再做 backup，包围该策略的真实递归值；两表没有相互冒充。直接 STOP 返回冻结 g(s)，不经过 H；remaining=0 或预算不足的状态只有 STOP。

## R7. 实际固定 profile 的完整前件

finite_fixture.py 定义 β=1/4、δ=1、ρ=1、λ=1/4、γ=1、reward=−1/64、B=1，故 H(u)=2u+(1/4)logcosh u，a=2、b=1/4、m=7/4、γ/m=4/7。STOP=−未完成模态数/4，属于 [-1,0]。

latent 权重为 (1/3,2/3)，未完成模态成功率是 base+rate×allocation，整个 simplex 上落在 [0,1]。已完成模态的新增成功率置0，事件表示本次增量；不是把已完成位在每步当作新成功事件。物理 charge 为1，不依连续 allocation。

完整 fee 最大为12/128+3/256=27/256，因此

Cmax−δ reward=31/256≤3/4=(m−γ)B.

这给所有状态、所有 simplex allocation、整个后继盒的共同值域，不是只检查已选动作。

所有风险输入落在 [−283/256,0]，宽 D=283/256。原未截断 F0 的自由密度满足

1−β(Y_i−EY)/sqrt(1+Var(Y)/δ)≥1−βD=741/1024>0.

所以整个共同盒内 barF=F0，而不是仅检测已算632节点的 qfree 标志。原递归目标与单调扩展在本有限模型全域同一，原始 F0 在任意更大 payoff 域上全局单调的说法仍不成立。

上述条件均由完整有限表、固定 profile 推出并与 validate/backup 检查接合。不需从实测均值猜总体、把 critic AD 当真导数，或假设 learned encoder 已满足充分状态条件。

## R8. 原实际与本次审阅边界

原 result/RESULT.json 记录 COMPLETE_FINITE_REFERENCE、primary_failure=null、cleanup_failures=[]、两个 case started=completed，源 before=after：

- direct_stop：48状态，0风险、0 H inverse。
- two_tick_joint_feedback：144状态，316 backup started/completed，632 risk started/completed及632原 isqrt，316 H inverse started/completed。
- 原 H 共7798点包围/逆步、26319已累加cosh项、37982log项、0范围折半；risk_partial_work_unknown=false。
- 原 initial policy interval 为 [−877443123/4294967296,−54840195/268435456]；原 coarse continuous upper=0 保留不改。

本次只是读取既有状态字段。保存行没有逐项保留每次 cosh/log 级数的内部项，本文不声称独立重放7798个 H 点包围，也不把源码审阅伪装成另一轮数值资格。数学保证依赖精确整数/Fraction/isqrt 的标准算术语义、固定源码执行及成功返回，未提供形式化证明器核验的机器码语义。

在明确前件下，严格动作间隔可使用原区间，Bernstein/pipage 连续动作归约可使用原后继区间。H/risk 包围本身不推出连续最优、唯一策略或零 regret；后者仍分别依赖完整顶点证明、64非强制状态严格候选间隔与逐剩余步归纳。

本文不改变原17件科学源、风险 profile、菜单、执行次数、训练审计 false 字段或任何普通 Git ref。
