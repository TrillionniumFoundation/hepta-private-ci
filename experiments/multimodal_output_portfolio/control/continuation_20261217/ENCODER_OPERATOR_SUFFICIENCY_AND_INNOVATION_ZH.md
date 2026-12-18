# Encoder 决策充分性：一般递归算子的商状态、误差与创新配对

状态：条件性数学草稿，待 ROOT 独立数学审阅；本稿没有执行新实验、候选代码或模型。
沿用最大化效用约定；BSDE 的 Z 是创新积分系数，指数 partition 另记 P_eta。
新增的是有限历史上的算子级充分性定理及明确反例，不另证明一般连续 Brownian 编码的 DPP。
一般 g 的受控 forward/HJB/变分及同策略类误差已分别在 [1]、[2] 推导，本稿不重写其连续估计。
既有稿件中的“未执行”是各自冻结时的状态；本稿不据其推断目前的实验状态。

## 1. 精确对象：压缩可观察历史，不可偷看隐藏状态

固定有限时域 H，有限可观察历史集合 H_t，非空有限动作集合 A_t(h)，t=0,…,H−1。
历史包含动作前已知的信息；动作后的反馈、隐藏状态、未来创新与目标标签不得提前进入 actor。
终端效用 G:H_H→R 固定且有限；若终值仍隐藏，先用所声明风险算子定义正确的条件完成值。
用 phi_t:H_t→S_t 编码，S_t=phi_t(H_t)；时刻 t 明确保留，不以相同向量跨时刻混用模型。
对压缩 continuation u:S_{t+1}→R，定义提升 I_{t+1}u=u∘phi_{t+1}。

对每个 h,a，真实一步条件风险算子 T_t^{h,a} 把下一层历史函数送到一个有限实数。
它只依赖该条件下合法后继的函数值，并满足
\[
 v\le w\Longrightarrow T_t^{h,a}v\le T_t^{h,a}w,\qquad
 |T_t^{h,a}v-T_t^{h,a}w|\le L_t\|v-w\|_\infty,\quad 0\le L_t<\infty. \tag{1}
\]
规定值域须包含下文全部递推值；对全空间有限值的算子即可直接使用。
L_t 可是对该层所有历史和动作的统一上界，不默认等于 1。
费用、动作完成过程及 decoder 的随机输出都属于算子或明确终端边界，不能事后改目标。

Pi_H 是所有可按合法历史分别选择动作、可拼接后续子策略的确定反馈策略。
给定 pi，V_H^pi=G，V_t^pi(h)=T_t^{h,pi_t(h)}V_{t+1}^pi。
有限性、单调性及逐历史拼接给
\[
 V_H^*=G,\qquad V_t^*(h)=\max_{a\in A_t(h)}T_t^{h,a}V_{t+1}^*. \tag{2}
\]
任何策略下一层值不超过 V_{t+1}^*，由单调性得上界；逐历史选择最优子策略同时达到它。
共享神经权重一般不允许这样的任意拼接，故不能把 (2) 直接称为共享参数训练的最优值。
若动作本来是 T16 概率计数向量，可把每个合法向量作为有限动作，使用其真正混合算子。
本稿不将未声明的随机策略扩张、任意 simplex 或物理多输出权重自动加入 A_t。

## 2. 精确商状态定理

给定压缩模型 barT_t^{s,a}，在全部所声明历史和合法动作上要求
\[
 A_t(h)=\bar A_t(\phi_t(h)),\qquad G=I_H\bar G,
\]
\[
 T_t^{h,a}(I_{t+1}u)=\bar T_t^{\phi_t(h),a}u
 \quad\hbox{对每个允许的 continuation }u. \tag{3}
\]
“全部”指共同控制模型的历史；若只取可达域，该域须对比较策略的合法动作与后继封闭。
不能只取当前行为策略的数据支持后声称覆盖新策略。phi 不能合并不同合法菜单。
(3) 是 action-conditioned 算子相容性，不只是某个已拟合 critic 数值相同。

**定理 1。** 在 (1)–(3) 及上述可拼接类下，
\[
 V_t^*(h)=\bar V_t^*(\phi_t(h)). \tag{4}
\]
存在只按 (t,phi_t(h)) 选动作的最优策略，它在原完整可观察历史类中也最优。
任一固定压缩 Markov 策略 barpi 的提升 pi_t(h)=barpi_t(phi_t(h)) 同样逐层保值。

**证明。** 终端由 (3) 成立。若下一层最优值为 I_{t+1}barV_{t+1}^*，则
\[
 V_t^*(h)=\max_{a\in\bar A_t(s)}T_t^{h,a}(I_{t+1}\bar V_{t+1}^*)
         =\max_{a\in\bar A_t(s)}\bar T_t^{s,a}\bar V_{t+1}^*
         =\bar V_t^*(s).
\]
每个有限菜单选一个最大动作，得到同一 s 使用同一动作的策略。
压缩算子的单调性由 (3) 和真实单调性继承，其反向归纳确为该反馈类最优。
固定 barpi 时去掉 max，逐层同证。证毕。

(3) 是可迁移的充分条件，不是某一任务的两个最优值偶然相等的必要条件。
不同 action-conditioned 算子可能被其它动作覆盖而有相同 max；两种量词不能混用 [3]。
只有一个测试函数时尤其弱：T_1u=u(0)、T_2u=u(1) 对 u≡0 相同，却对 u=(0,1) 相差 1。
拟合一个旧 V、一次终值分布或一个 scalar loss，均不能独自建立 (3)。

## 3. 近似商状态与真实 regret

允许终端误差 ||G−I_H barG||∞≤epsilon_H。
每层的 continuation 类 U_{t+1} 至少包含压缩最优值以及待比较的固定压缩策略值。
要求
\[
 \sup_{h,a}\left|T_t^{h,a}(I_{t+1}u)-\bar T_t^{\phi_t(h),a}u\right|
 \le\epsilon_t,\qquad u\in\mathcal U_{t+1}. \tag{5}
\]
相同菜单、真实算子的 (1) 继续成立；压缩算子另要求单调且合法策略可拼接，使模型 Bellman 递推确为其最优值。
令
\[
 e_H=\epsilon_H,\qquad e_t=\epsilon_t+L_t e_{t+1},\qquad
 e_0=\Big(\prod_{i=0}^{H-1}L_i\Big)\epsilon_H+
      \sum_{t=0}^{H-1}\Big(\prod_{i=0}^{t-1}L_i\Big)\epsilon_t. \tag{6}
\]
空乘积为 1；某个 L_i=0 时该式仍有效。

**定理 2。** ||V_t^*−I_t barV_t^*||∞≤e_t。
对 (5) 覆盖的每个固定 barpi，也有 ||V_t^pi−I_t barV_t^{barpi}||∞≤e_t。
若输出 barpi 在压缩模型的指定起点满足 barV_0^*(s)−barV_0^{barpi}(s)≤delta_opt，则
\[
 0\le V_0^*(h)-V_0^\pi(h)\le 2e_0+\delta_{\rm opt},\qquad s=\phi_0(h). \tag{7}
\]

**证明。** 对相同动作先换 continuation，再用 (5) 换算子：
\[
 |T_t^{h,a}V_{t+1}^*-\bar T_t^{s,a}\bar V_{t+1}^*|
 \le L_t\|V_{t+1}^*-I_{t+1}\bar V_{t+1}^*\|_\infty+\epsilon_t.
\]
相同有限集合上两个 max 的差不超过逐动作最大差，给 (6) 的归纳。
固定策略使用同一动作，省去 max。再在 V_0^*−V_0^pi 中插入两个压缩值，
三项分别≤e_0、delta_opt、e_0，得到 (7)。证毕。

只验证压缩最优 continuation 可支持第一项，未必支持输出策略的第二个 e_0。
覆盖全部 barpi 必须覆盖它们的 continuations；一个 fitted V 不是该函数类。
若两边分别有 e_0^*、e_0^pi，可用 e_0^*+delta_opt+e_0^pi。
若压缩算子另有 Lipschitz 常数 barL_t，模型内逐层动作误差 tau_t 传播为
sum_t(product_{i<t}barL_i)tau_t；只有该常数可取 L_t 时才用原 L_t，不能无条件直接相加。
随机初始任务的 pooled CE 须加入同一初始风险算子并传播其常数；平均条件 CE 是另一目标。
只在 pooled 起点证明的 delta_opt 不能回填为每个输入分别成立。

没有 (5) 时，真实编码类 Pi_phi 与完整历史类的根值差必须独立保留：
\[
 \Delta_\phi=J_{\rm full}^*-J_{\rm encoded}^*\ge0. \tag{8}
\]
共享参数类还可能更窄；其表示差和参数优化误差不能用模型拟合误差替代。
若 (5) 真正覆盖完整历史与输出策略，(7) 已控制该压缩损失，不再重复加同一 Delta_phi。

## 4. 固定 eta 的 entropic 实例：必须是联合 law

声明一步算子
\[
 T_t^{h,a}v=-\eta^{-1}\log E[\exp\{-\eta(R_t+\gamma_t v(H_{t+1}))\}\mid h,a],
 \quad\eta>0,\quad\gamma_t\ge0. \tag{9}
\]
同一目标、净收益单位、eta 与 gamma_t 规则固定；随机费用包含在 R_t。
若联合 law L(R_t,phi_{t+1}(H_{t+1})|h,a) 只依赖 s=phi_t(h)，且菜单/终端相容，
则 (3) 对全部 u 成立。须保留影响 joint reward、后继状态及成本的关联。
同 law 下单调性和现金平移给 |T v−T w|≤gamma_t||v−w||∞，故 L_t=gamma_t。
这是声明的递归目标；gamma≠1 时，不自动等于单一固定 eta 的折现总回报 CE [3]。

设两个联合核 P,Q 的 TV 使用 half-L1 约定，TV(P,Q)≤d_t≤1。
同一 q=R+gamma_t u(s') 在真实和模型 support 上的共同跨度≤W_t，则
\[
 |\mathcal C_\eta^P(q)-\mathcal C_\eta^Q(q)|
 \le K_\eta(d_t,W_t):=\eta^{-1}\log[1+d_t(e^{\eta W_t}-1)]. \tag{10}
\]
**证明。** f=e^{-eta q}，m=min f>0，M=max f。
同质量概率核有 |E_Pf−E_Qf|≤d_t(M−m)，两个期望均≥m，
故较大/较小≤1+d_t(M/m−1)。取 log/eta 即得。证毕。
d=0 或 W=0 时界为0，eta→0 时为 dW，d≤1 时界不超过 W。
将 K_eta 作为 (5) 的 epsilon_t 即可用 (6)–(7)；独立 reward 数值误差≤epsilon_r 时另加 epsilon_r。
若 reward 分布差已计入联合核，就不能把同一误差再算一次。
W_t 须覆盖所用 continuations，不用样本最大最小值冒充总体范围 [2]。

四边缘不足的精确例：A/B 都有输出 X_1,X_2 各为 Bernoulli(1/2)，其它两模态恒定。
A 中 X_2=X_1，B 中 X_2=1−X_1；固定 joint reward R=1{X_1=X_2}。
四个边缘全相同，但 R 在 A 恒为1、B 恒为0，任意 eta>0 的 CE 分别为1、0。
匹配边缘不能推出 joint TV 小、(10) 小或同一最优 portfolio。
同时执行物理加权组合与先抽一个动作的 lottery 也有不同 law，不因权重向量相同而等价。

## 5. 一般 g_z：终端边缘甚至 forward 路径边缘仍不够

取 T>0、一维标准 W 及其通常增广自然滤过，固定 g(t,x,y,z,a)=kappa z、G(x)=x。
两个 forward 为 X_t^+=W_t、X_t^−=−W_t；初值均为0，没有控制动作。
它们终端均为 N(0,T)，作为 X 路径的边缘 law 也相同；与同一 W 的配对却相反。
对 dY=−kappa Z dt+Z dW、Y_T=G(X_T)，直接代入得
\[
 Y_t^\pm=\pm W_t\pm\kappa(T-t),\qquad Z_t^\pm=\pm1,\qquad
 Y_0^\pm=\pm\kappa T. \tag{11}
\]
Y、Z 属于平方可积解类；g 全局 z-Lipschitz，规定策略唯一性域成立 [1]。
所以同终端 law、同 forward 边缘 law、同 G 和同 g，不保证同根 NDU。
终值无界但平方可积；这是一般 Lipschitz BSDE 例，不是第4节有界跨度例。
差异来自 (X,W) 的联合关系，不能删掉其创新配对后仍使用原 g。

这不是坐标符号的伪差异。令 Q 正交、W'=QW、Z'=QZ（Z 为列向量），
则 Z^T dW=Z'^T dW'；同一问题必须同步变换
\[
 g'(t,x,y,z',a)=g(t,x,y,Q^Tz',a),\qquad \sigma'=\sigma Q^T. \tag{12}
\]
同步变换后原 Y 不变。一维 Q=−1 时，原 kappa z 变成 −kappa z'。
(11) 在同一 W 基底保持 g 不变并改变 forward，是不同联合模型，不是同模型重命名。

还有完全有限且保序的版本。Delta t=1、xi=±1 各半，0<kappa<1：
\[
 z(U)=E[U\xi],\qquad T(U)=EU+\kappa z(U)
 =\tfrac{1+\kappa}{2}U(+1)+\tfrac{1-\kappa}{2}U(-1). \tag{13}
\]
两权严格正、和为1，T 单调且 sup 范数 1-Lipschitz。
U^+=xi、U^−=−xi 都在 ±1 等概率，T(U^±)=±kappa。
离散比较性完全成立时，仅保留 U 边缘仍不足以确定 z-dependent 算子。

## 6. 唯一隐式根、离散比较与鞅表示是三项条件

有限噪声下固定 h,a，令 Delta W 均值0、协方差 C 可逆，
z(U)=C^{-1}E[U Delta W]，定义
\[
 y=EU+\Delta t\,g(h,a,y,z(U)). \tag{14}
\]
若 g 对 y 在全实线统一 L_y-Lipschitz，g(h,a,0,z) 有限，Delta t L_y<1，
右侧是 R 上压缩映射，Banach 给唯一有限 y。
有限 y 域或局部斜率还须另给自映射域或括根/存在性，不能仅凭正分母断言有根。

唯一性不推出单调性。Delta t=1、xi=±1、g=2z（L_y=0），
U(−1)=1、U(+1)=0 时 U≥0，却 T(U)=−1/2<T(0)。
在 C1 且根及比较线段都留在有效域时，原子 j 的概率为 p_j、Delta W 值为 xi_j，有
\[
 \frac{\partial y}{\partial U_j}
 =\frac{p_j[1+\Delta t\,g_z^T C^{-1}\xi_j]}
        {1-\Delta t\,g_y}. \tag{15}
\]
正分母之外，分子还须在全部相关原子/线性化位置非负，或有另一真实离散比较证明。
Gaussian 创新无界且 g_z 是非零常向量时，线性权在尾部变负；减小正步长不能使其逐原子全正。
本稿不把连续 comparison 移植成未经证明的 Euler comparison，也不用 entropic 正权替原 g 背书。

有限多原子噪声未必有由 Delta W 张成的完整鞅表示：
\[
 U=EU+z(U)^T\Delta W+\Delta M,\qquad
 E\Delta M=0,\quad E[\Delta M\,\Delta W]=0. \tag{16}
\]
(16) 由正交投影得到；通常 Delta M 不为0。
例如 xi∈{−1,0,1} 等概率、U=xi^2，有 z=0 而 U−EU 非零。
二点标量例 (13) 的中心化空间只有一维，恰无该残差。
一般离散 BSDE 只存 Z Delta W 时须证明残差为0或保留正交鞅；奇异协方差另须声明有效子空间。
Brownian 模型也要满足 [1] 的鞅表示滤过，扩大信息后不得遗漏额外创新。

对 (14) 的一个可核充分接口是：同 fibre 的 h,a 具有相同联合 (R,s',Delta W) 核，
相同 clock、协方差/回归规则及同一个 g(t,s,y,z,a)，以 U=R+gamma_t u(s') 求 z。
于是每个 u 的 EU、E[U Delta W] 都相同；若唯一根和比较域已证明，就得到 (3)。
只有 (R,s') 的旧经验表没有这些 innovation 配对字段，不能靠另外拼一个噪声边缘补齐。
这里仅给该明确离散 scheme 的条件接口；连续一般 g 的编码 DPP 仍须另证。

## 7. 压缩别名的损失与低秩所能说明的范围

完整输入 h_0、h_1 在动作前可观察，却有 phi(h_0)=phi(h_1)，动作均为 A,B。
奖励为 h_0 下 (A,B)=(1,0)，h_1 下 (A,B)=(0,1)，同费用、一步终止。
完整历史策略两个条件最优值都为1；任一确定编码策略至少有一个输入的 regret 恰为1。
若只依据该编码以概率 p 选 A，两输入期望奖励为 p、1−p，最坏 regret≥1/2。
固定 eta>0 的实际 action lottery CE 不超过其期望，故最坏 CE regret 同样≥1/2。
这是期望/entropic 子类的反例；不把 Jensen 推广给任意满足 (1) 的风险算子。
若 h_i 本来未被控制器观察，full-history 基准也不得访问它；那是另一 partial-observed 问题。

当前 typed 初值 [6] 每模态使用 768→4 仿射投影、tanh 与 mask，按固定模态顺序拼成16维。
理想实数下每路矩阵秩≤4、核维数≥764；合法特征若沿核方向相差，激活前后会合并。
但实际 encoder 支持可能是有限集合或低维子集，核方向未必对应两个合法输入，更未必改变正确动作。
低秩既不是实际损失已发生的证明，也不是充分性证明；有限样本可分不能推出支持外 (3)。
实际 F32/量化还须比较真实返回字，不能从理想实数等式直接推机器逐位相等。
typed 结构消除一类强制模态交换对称性，未消除后续 flow/反馈摘要/量化的所有信息合并。

## 8. 部分观察：普通 belief 与风险质量的职责不同

latent hidden state S 不可见时，H_t 是可观察历史，不能以 S 的全信息最优值冒充可实现基准。
固定 eta、隐藏累计净收益 C_t 下，普通 b_t(s)=P(S_t=s|H_t) 一般不足。
既有有限联合 K(s',r,o|s,a) 条件下还需
\[
 \nu_t(s)=E[e^{-\eta C_t}1_{\{S_t=s\}}\mid H_t]. \tag{17}
\]
[5] 已证明：物理观测更新用真实 p(o)，加权转移 T_{a,o} 保留 r,s',o 的配对；
参考 rho/q 坐标不能当物理观测概率；风险质量 m=sum nu 须保留以还原目标值。
只有菜单与模型满足相应缩放不变性时，归一化风险 belief 可决定 action；物理约束仍可能需要 b。
C_t 已观察时 nu_t=e^{-eta C_t}b_t；隐藏过去收益与未来相关时，删掉其质量/关联会改变目标。
这是 [5] 的固定 eta 有限模型条件，不是一般 g_y/g_z 已存在有限维过滤状态的结论。
T 必须本来就表示被比较的真实目标，不能将方便的纯未来 CE 冒充含隐藏过去收益的完整 root 目标。

## 9. 生产、研究 encoder 与 HIA 的明确接口边界

[7] 的实际生产约束是 input_feature_dimension∈1,…,512，不是固定每次512维。
Q24 标度为 2^24，逐输入 raw 值限制在 ±8·2^24，向量非空且长度≤512，并核 canonical feature digest。
[8] 的 model_request 另要求实际长度等于配置 dimension。
这些是实际形状、数值及身份校验；没有验证 (3)、(5)，也不证明 768 输出已合法接入。
不能因 typed h 的长度16≤512，就跳过量化、model/encoder/head/normalization 身份、状态解释与 owner 准入。

| 对象 | 本稿要求的可核合同 | 单独不能推出的结论 |
|---|---|---|
| encoder 初值/递归态 | phi_t 版本、观测时序、mask/时钟/预算、模态类型和更新 | cosine、重复前向或维数合法意味着充分 |
| joint kernel | 净 reward、下一态、真实输出/失败/随机费用；一般 g_z 另有创新配对 | 分模态边缘、均值或旧 reward-next-state 表已给一般 NDU |
| decoder/cache | 未来所需 bytes 或已证明等价摘要、持久 cache、生成/完成状态 | 短 h 自动替代全部 public history |
| STOP/reset | 同目标完成核、reserve 与实际计费一次、吸收约定 | 未解码 latent 已完成，reset 可恢复已耗预算 |
| 量化/数值 | 映射/舍入/溢出域及算子误差；未知保持未知 | Q24/F32 身份本身控制效用误差 |
| 优化/策略类 | 完整反馈、T16菜单、共享参数类分别列出 | 局部驻点或一轮下降是全参数全局最优 |

STOP 若尚需生成/decoder/写出，应先走真实完成核，再进入吸收状态；不凭当前 proxy 结算未来输出。
一般 y-dependent g 不默认现金平移不变，不能无推导地从根减一个平均费用替代轨迹收费 [1]。
reset 的时间、真实已耗预算和持久输出不能因内部 h 重置而丢失；它们须影响菜单、状态或事件算子。

已冻结 HIA risk_terminal_numerator [9] 是两次 checked u64 add 和一次 select。
在其无溢出的声明整数域内，reward_state0=true 返回 u0+2u1，false 返回 2u0+u1。
它可计算给定正确风险质量的有限终值分子；质量来源、分母/创新/费用/充分性仍由上游提供。
它不执行一般 BSDE Z 回归或 exp/log，也不自行证明 (3)–(7)。
编译行为等价保持既定核语义；训练更改 policy 参数后的价值接受须另按同目标核验。
本稿没有新 HIA/native 运行，也不把历史执行结果改写成新证据。

## 10. 可执行验收条件与结论分层

A. 冻结参照：完整可观察 history、目标/单位、完成边界、菜单、策略类、encoder/decoder 及量化版本。
B. 精确有限模型逐 fibre 核菜单/终端并证明算子相容；有限测试 u 只有在另证覆盖/表示结构时才足够。
C. 近似声明给出 (5) 的函数类、共同 support/跨度及统一 epsilon/L，另列终端、统计和数值误差。
D. 一般 g_z 保存同次 joint row 的 reward/state/innovation/clock 关系，核根存在、比较及残差鞅合同。
E. 输出策略须有模型内 delta_opt 或可验证 Bellman residual；共享参数局部训练只支持实际候选比较。
F. 全局近优使用 (7) 全部前提；只评新旧两策略可分别给完整值误差，作 pairwise 改善门。
G. 生产准入核身份/预算/owner 权限，科学充分性核模型/统计/误差；二者不能替代。
没有统一误差或完整目标证据时保留 unknown，不填虚构样本、自然 bank 或训练收益。

本稿有限定理、有限正权例及 Brownian 解析例由上面等式直接证明。
不为常量身份新增实验门，不产生数据、权重、policy 或运行回执。
自然输入、前向及训练的实际状态由其原件决定；本文只绑定数学和所列静态源码范围。

## 来源与本次实读范围

以下仓内数学稿不是外部已发表论文；本稿新增定理和反例按所列假设自导。

[1] [GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/051a882d35226ae4ac8fff761a7729cf34faa8e5/experiments/multimodal_output_portfolio/control/continuation_20261217/GENERAL_RECURSIVE_NDU_FORWARD_HJB_VARIATION_ZH.md)。
提交 051a882d35226ae4ac8fff761a7729cf34faa8e5，blob 36379dc312b6d3b3e73d632354f23522c8493995，全文309行。
[2] [NDU_MODEL_ERROR_AND_PORTFOLIO_REGRET_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3715dd2a5141750d542feabbdd003e03c36310b8/experiments/multimodal_output_portfolio/control/continuation_20261217/NDU_MODEL_ERROR_AND_PORTFOLIO_REGRET_ZH.md)。
提交 3715dd2a5141750d542feabbdd003e03c36310b8，blob 72ff1b2d2f92cf35dabba316bebf6d54072f4739，全文233行；复用其同类 regret 与 TV 约定。
[3] ndu_canonical_source_review/NDU_CANONICAL_BRIDGE_ZH.md，blob 1d197431fdf8206e484fd130f4d109c3f46ed6a5，全文；canonical 原文归属、时间尺度和算子量词沿其源表。
[4] ENCODER_INFORMATION_STATE_NDU_ZH.md，blob c6d8b4f9d456f376c14b4dfc2e0024ad5586b5a1，全文；本稿推广其有限固定eta信息条件。
[5] FINITE_RISK_WEIGHTED_FILTER_CONTROL_ZH.md，blob f1c8589028a296b8593b0430174042c6c0fb8d7c，全文252行；继承明确的有限joint模型条件，不复制旧执行状态。
[3] 位于 continuation_20261217 的 ndu_canonical_source_review 子目录，[4]、[5] 位于该研究目录根层。

[6] neural_media_worker_typed_v2/neural_media_model.py，blob 91620b4daa31f7d36a7846b03a01f93424516f66，全文（含末空行209行）；本次引用 SHAPES、initial、advance、checkpoint 接口。
[7] codex-rs/hepta-neuron/src/runtime_types.rs，blob 79eb64c6dbbcb8cf09f6178352fc73c626eae2f4；本次核22–27、149–196、459–504的维数/Q24/身份门，不冒称新全文语义审计。
[8] codex-rs/hepta-neuron/src/runtime.rs，blob 2495a6f7ade8534c8a144e592d83171d78194311；本次核185–205的 model_request 精确维数条件。
[9] hia_dyadic_terminal_v1/risk_terminal_numerator.core.json，blob febda1d67eaf556e09b4ad69b0c9ea88a0dbc81a，全文；未重读或重跑其全部历史执行包。
[6]、[9] 在同一 continuation_20261217 下；[6]–[9] 固定于研究 fc46c116600bc1e40e1c3308d6c57624887a4213。
源码可达不等于当前生产激活、状态充分性或自然收益。没有 AST/import/编译/科学/H/ref 操作。
