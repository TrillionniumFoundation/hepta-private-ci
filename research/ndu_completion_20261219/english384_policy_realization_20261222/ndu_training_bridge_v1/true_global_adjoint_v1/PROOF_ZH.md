# 有限共同时间轴 NDU 的真实全局价值伴随

本文区分未舍入数学递归的导数、该导数的有理区间包围、实际模型参数更新。本次实现前两件；没有调用 encoder、Reader、训练器、风险 oracle 或宿主进程，没有产生新部署参数。固定验证属于新的数学计算，不是模型升级，也不是已发生科学实验的重放。

## 1. 已接受的起点

原 FIT64 图有 3368 节点，真实 owner 基线闭包有 400 节点：272 service、72 choice、56 terminal。接回原两段 prefix 的 64 个 service 和一个初始 law 混合根，本次图有 465 节点、336 service。条件节点数不是实际逐世界返回数；原 owner 的 112 queries 与128 task heads 已在旧证据中记账。

固定来源：

- joint envelope blob eb48d890fcb1ed80693181ddb4672977cfb6b835；内层4795858 B，SHA256 a97cce7f51fc7b4e306f5e5bf6fcaba307d79c02231749a7d0ba39d366e0d82a。
- baseline 八输出包79803d36c814c38a4443c267cbdc9a198817a197；1506244 B，SHA25614389ec6575117a63bd0f0b9ecd853743f335764e2e73ddb39a12519c4370f95。
- 前一独立有限law审计0fefdeba6e3f20284f29490483593b3becc2e95b；4775840 B，SHA256 c110555b9cf77cf8c32e8863c3c8be7b1701c3f61f1b9a3ba560811ffa8c34d7。

原根包围为

\[
\left[
-\frac{26542718995022976219458904749}{158456325028528675187087900672},
-\frac{53085437990045952438917809455}{316912650057057350374175801344}
\right].
\]

宽度 \(43/2^{98}\) 是数值包围宽度，不是正regret。完整图的严格动作支配与实际闭包已给出固定law/class内的最优性。该结论不涉及改变law、decoder、预算、架构或任务后的最优性；不能把surrogate下降称作本基线NDU严格提高。

PLAN、REQUEST、源码在首次入口之前冻结；真实失败及完成前缀全部保留。

## 2. 共同信息与可微前件

取有限DAG，每条边对应合法、可观察条件下的后续事件。允许多父共享子节点；隐藏world ID不成为控制信息。所有节点的局部系数来自同一参数 \(\theta\)，共享参数的不同出现位置必须相加，不能把shared public key拆成独立决策。

在所研究邻域内要求：

1. 图拓扑、菜单、观察分区、服务完成与停止语义固定，概率属于同一有限simplex。
2. 终值、条件概率、held driver系数、时长为 \(C^1\)；二阶验证时为 \(C^2\)。
3. \(a_n,d_n\) 在该服务开始前已知。若动作或时长在服务中随机揭示，应按真实揭示时刻拆图，不能平均分支时长后套共同flow。
4. 值保持 \([-4,0]\)，本profile \(a\in[1/128,3/128]\)。形式连续时长的数学扩展另限定区间；不因此改变原owner整数时钟。
5. 局部显式偏导暂把child value视为独立输入，下游导数由链式法则运输，避免双计。

这些前件不由“使用encoder”自动成立。观察分区、支持、菜单随参数改变时，普通导数可能需要边界项。初值 \(x_0(\theta)\) 可以通过局部系数的链式导数接入；本原型没有反向传播真实encoder。一般参数依赖不局限于 actor weights。

## 3. 保留 late-reveal 顺序

终端为 \(V_n=g_n=r_n-c_n\)。原项目将prefix/query/task等费用累计在terminal payoff，本原型保持该位置。成本导数在 \(dg=dr-dc\) 中保留，不重复加到service。

服务节点：

\[
m_n=\sum_{e:n\to c}p_eV_c,\quad E_n=e^{4a_nd_n},\quad
V_n=F(E_n,m_n),
\]
\[
F(E,m)=\frac{4Em}{D},\qquad D=4+(1-E)m.
\]

先求同一完整条件law均值，再flow。零时混合节点为 \(V_n=\sum p_eV_c\)；固定实际动作是 \(p=1\) 的identity节点。随机动作的揭示时间不可随意前移或后移。

两段原prefix各duration1、held P=0，保留I0分组。64世界混合根不是新的可观察决策，也不允许逐隐藏世界分别控制。

令

\[
L=F_m=\frac{16E}{D^2}>0,\qquad
H=F_E=\frac{4m(4+m)}{D^2}\le0.
\]

总微分：

\[
dV_n=L_n\sum_e(p_e\,dV_c+V_c\,dp_e)
 +4E_nH_n(d_n\,da_n+a_n\,dd_n).
\]

普通混合取 \(L=1\) 并去掉H项。这里
\(a=(4-P_L-P_R)/256\) 使用归一化实数P，所以
\(da=-(dP_L+dP_R)/256\)。实际Q32 word必须先按原尺度换算；不能漏尺度或把形式连续 \(da,dd\) 称作已执行的owner服务。

## 4. 全局反向伴随与证明

目标 \(J=V_o\)。初始化 \(\lambda_o=1\)，其余为0，按parent-before-child顺序处理：

\[
\lambda_c\mathrel{+}=\lambda_nL_np_e
\]

用于service，普通混合用 \(\lambda_c\mathrel{+}=\lambda_np_e\)。共享子节点必须累加全部入边，不能覆盖旧值。

terminal贡献

\[
\nabla J\mathrel{+}=\lambda_n(\nabla r_n-\nabla c_n).
\]

service的显式局部贡献

\[
\nabla J\mathrel{+}=
\lambda_n\left[
L_n\sum_eV_c\nabla p_e
+4E_nH_n(d_n\nabla a_n+a_n\nabla d_n)
\right].
\]

普通混合保留 \(\lambda_n\sum_eV_c\nabla p_e\)。所有节点项累加就是完整梯度。

证明：在有限DAG上逐层展开第3节微分，每个child微分前的系数恰为parent传来的 \(\lambda Lp\) 或 \(\lambda p\)。合并入边得到child伴随，剩余叶子与显式局部项相加。没有极限交换或独立优化每个key的假设。该结论对合法固定策略或明确行为策略求值；不证明逐节点最优可以拼接成shared参数策略。

工作量为 \(O(|E|K)\)。本原型K≤6是固定数学方向预算，不是数学理论对真实神经网络维度的限制。完整模型Jacobian须由其真实实现提供。

### 概率、posterior与零质量

直接项 \(\sum V_c\,dp_e\) 不除以p。p=0时先判定方向是否在合法域内；保持双侧邻域非负的仿射零概率，其导数只能为0。实现对整个预定box核查非负与归一。

只有共同正支持及可积条件成立时才能写 \(dp=p\,d\log p\)。不能用除零丢掉支持边界项。初始law和条件posterior的参数变化同样必须保留，不能在全模型训练里冻结。

### 动作随机化与风险

\(\alpha_\theta(a\mid h)\) 若是在声明时刻真实新抽取的行为动作，可作为对应混合节点p，共享参数的历史项相加。只抽一次完整静态shared-key表、重复访问复用同一随机结果、或更早公开lottery，都有不同联合law；不能当成每访独立抽样。

风险仍按原物理p运输，NDU的L不是风险概率。本次不计算风险梯度，也不由灵敏度推出新策略风险可行。

## 5. 包含概率、P、clock的解析例

terminal good=-1、bad=-3，概率为 \(1/2+\theta,1/2-\theta\)，
\[
a=\frac1{64}+\frac{\theta}{256},\qquad d=1+\theta.
\]
先服务再揭示动作，\(\theta=0\) 时 \(m=-2,E=e^{1/16}\)，
\[
J=-\frac{4E}{1+E},\qquad m'=2,\qquad u'=4(da'+ad')=\frac5{64},
\]
\[
J'(0)=\frac{123E}{16(1+E)^2}.
\]
该导数保留概率、driver、duration全部项。

若动作在服务前揭示，值为
\[
\frac12F(E,-1)+\frac12F(E,-3)>F(E,-2),
\]
因为E>1时F在内部区间严格凸。相同terminal lottery而揭示时机不同，NDU不同。这个例子检验mean/flow不能换序。

此例 \(u''=8a'd'=1/32\) 非零。a,d各自仿射不允许删掉乘积项。

## 6. 二阶与中心差商

一般C²一参数路径：
\[
m''=\sum_e(p_e''V_c+2p_e'V_c'+p_eV_c''),
\]
\[
u'=4(da'+ad'),\quad u''=4(da''+2a'd'+ad''),\quad
E'=Eu',\quad E''=E[(u')^2+u''].
\]
另有
\[
F_{mm}=\frac{32E(E-1)}{D^3},\quad
F_{mE}=\frac{16}{D^2}+\frac{32Em}{D^3},\quad
F_{EE}=\frac{8m^2(4+m)}{D^3},
\]
\[
V''=Lm''+HE''+F_{mm}(m')^2+2F_{mE}m'E'+F_{EE}(E')^2.
\]

本次局部概率、reward、cost、a、d均仿射，所以局部p''、a''、d''为0；child curvature和8a'd'仍保留。每轴jet在整个六维box上包围，不假称计算了全部混合Hessian。

若 \(\sup_{[-h,h]}|J''|\le B\)，
\[
\left|\frac{J(h)-J(-h)}{2h}-J'(0)\right|\le Bh/2.
\]
证明是积分 \(J'(t)-J'(0)\)，用B|t|控制。检查器先由两端真实primal区间形成差商区间，再扩Bh/2；端点包围误差已经除以2h。没有把差商当精确导数或用浮点epsilon充当证明。

## 7. hard actor 的局部常数与量化边界

**命题。** 只改变actor参数；初始law、观察和task/P returns、菜单、状态迁移、服务clock、费用、terminal assessment全部固定。若某邻域内，actor在原策略正质量可达闭包上返回同一native slot，则全部路径及概率、成本、payoff、递归值不变，J在该邻域恒定，梯度为0。

按第一次可能分歧归纳：此前状态相同，当前input/mask相同、slot相同，则下一状态与条件law仍相同。对有限闭包继续即可，无需所有从未访问的counterfactual输入也匹配。

连续score严格最大和连续性可以给这样的邻域，但原reader还含参数量化、三RNE、clip、最高分tie→3。**一个点上的严格整数gap不足以给连续参数邻域。**

反例四分数为 \([1,\operatorname{RNE}(2\theta),-2,-2]\)。在 \(\theta=1/4\)，ties-even把1/2舍成0，slot0严格胜1tick；任意足够小的右移让第二分数变1，最高分tie，selector返回3。不是最低索引tie规则。

可用充分条件包括：位于参数量化cell内部的稳定邻域，或覆盖参数RNE与reader RNE的robust margin。实际p/Q master坐标在其参数量化cell内部。但若encoder、task head、P、费用或时间也随θ改变，动作同一不推出J常数，第4节非actor项仍在。

所以sum-hinge梯度通常是surrogate梯度，不是该固定law下NDU梯度。保策略surrogate步能改变表示余量或数值状态；不构成严格NDU收益。改变输出/law的训练则需要真实全项梯度及重新部署/风险评价。

## 8. 固定基线六方向

h=2^-20，各坐标在[-h,h]：

1. 所有terminal reward加θ0。
2. 所有terminal cost加θ1，应给上项相反导数。
3. 原prefix_L顺序第0、第1组初始概率分别加减θ2。
4. 原service gid2的children gid3/gid7概率分别加减θ3。
5. 原service gid0归一化held P_L加θ4，da=-1/256。
6. 原service gid0形式连续duration加θ5。

5、6是数学扩展，不是原整数owner的新执行。1、2明确改变数学payoff，不是actor权重导数；3、4改变数学law，不重估实际数据概率。

原24个二子service的两个保存child区间都相同。本次预定保留gid2方向，不另找“显著”方向。导数区间包围0本身不证明整个邻域的child函数完全一致；结果明确保留这个限制。

## 9. 数值方法与固定工作帽

目标始终是未舍入F递归。primal复用前一独立审计的BigInt有理算术：48项正Taylor及已证明尾界、同Mobius、同向外Q96；conditional mean仍exact rational。原算术数学主体不改，只额外公开既有内部函数。导数不能通过对Q96 rounding或区间中点直接求导获得。

导数用独立Q96区间运算，每乘除向外。原Taylor有理数转区间保留exact的8192/16386-bit帽；固定网格区间端点512bits、乘除中间1026bits。这两个口径不混用。结果另报全部实际计数。

固定执行：

- 基线11次primal：中心1次、预定5轴各正负端点；reverse1次、六方向whole-box jet1次。
- late/early各1primal、1reverse；late另1box jet。
- shared-child DAG1primal、1reverse。
- 一个纯有理量化边界反例。
- 合计14primal、4reverse、2box jet。点flow3699、boxflow337，总4036≤4096。缓存命中仍计logical flow，不冒称新模型返回。

exact帽：4000000 guards、500000 rational results、20000000 GCD steps。interval results≤500000。独立checker另有200000 checks、200000 rational results、2000000 GCD steps、4096/8194bits。这里是各工具内部已列计数，不宣称所有JS原语都被计入。

模型≤600nodes、1200edges、6directions、depth64。遇帽/非法分母/邻域前件失败停止，返回已有前缀，不称通过。没有求根、梯度优化、模型采样或重复调参。

## 10. 源码与检查分工

FINITE_ADJOINT_MODEL.js从已接受graph/owner构造四个固定图，核terminal零误差payoff与原成本一致。FINITE_ADJOINT_EVALUATOR.js用同次point结果给forward tangent和reverse，不为reverse重算primal；box jet另计。多入边adjoint必须累加。

INDEPENDENT_CHECKS.js不调用evaluator或原模型；独立读保存分数，检查：

- 400原节点、64prefix、episode包围逐项与原件相同。
- forward/reverse相容且位于全box一阶包围。
- 五个差商加二阶界包含reverse包围。
- 原prefix值差/root mass恒等式，cost/reward相反、P/时间符号。
- 解析late值与全项导数、early揭示严格不同。
- shared-child单位导数、量化边界反例。
- 固定调用数/返回数/flow帽、隐藏失败。

有限核验不能替代第4、6节证明，也不证明任意encoder可微。首次结果、完整源码/输入定位、work与失败前缀一起交付；不把源码就绪写成实际通过。

## 11. 接到真实训练的具体接口

真实全模型训练仍需提供：

- 实际decoder/terminal utility的参数导数或严格score表达；
- 联合输出/观察law、initial law、posterior及其参数导数；
- actor随机化时机、shared binding与已记账随机性；
- P、服务时间、全部费用的参数依赖；离散截止/菜单/量化边界的相容处理；
- 与NDU区分的风险约束评价，改变law后的独立owner运行。

本次原型接受有限局部仿射系数，可用作方向Jacobian接点；它不含真实3204参数encoder/decoder的自动微分。上述是下一训练接线的数据与语义，不是本次固定数学验证的新许可门槛。
