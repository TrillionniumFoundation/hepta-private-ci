# 有限递归 NDU 的近似误差、critic 选择与 physical promise 余量
版本：recursive_ndu_approximation_margins_v1。状态：纯数学与接口准备；没有执行新科学程序、模型、求解器、AST、采样或远程进程，未修改任何既有接受门或 ref。

## 0. 固定范围和三个不能混用的对象

本稿把已审 adjoint 的局部连续算子接到有限公开事件树的近似评价，不宣称当前已测得任何统一误差常数。保持同一完整初态先验、费用、STOP/FAIL/UNKNOWN 结算、合法动作、控制记忆、评价者公开过滤族 \(\mathcal G_t\) 与 \(J\) 揭示时点。控制器私有信息可另含 \(J\)，不得因此把评价者也改成观察 \(J\)。
效用递归、终端质量条件期望、共享参数策略类是三个不同对象：效用可收缩；品质塔式法则使用 physical law；共享 NN 不自动允许逐历史拼接。现有 CE/profile/source/32 个原有理阈值均不被本稿替换。
令 \(x_i\in[0,1]\)，physical 条件 law \(P=(p_i)\)，以及
\[
m_P(x)=\sum p_ix_i,\quad v_P(x)=\sum p_i(x_i-m_P)^2,\quad
R_{\theta,P}(x)=h_\theta^{-1}(m_P-\alpha v_P),\quad h_\theta(y)=ay+by^3,
\]
\[
a=1+\beta\Delta\ge1,\quad b=\Delta c\ge0,\quad0\le\alpha\le\tfrac12 .
\tag{1}
\]
当前 implicit profile 为 \((\alpha,\beta,c,\Delta)=(1/4,1,1/8,1/8)\)。对其它 \(h\)，只有在相同闭合值域上另证 \(h'\ge a>0\) 时，后文值/law 界才可同样使用；cubic profile 的参数误差式不自动照搬。
TV 固定定义为 \(\operatorname{TV}(P,Q)=\tfrac12\sum_i|p_i-q_i|\)。概率定义、完整 successor 对应和可观察分组必须先冻结。

## 1. 局部值误差与 law 误差

**命题 1（固定 law）。** 对同一 \(\theta,P\) 和 \(x,z\in[0,1]^n\)，
\[
|R_{\theta,P}(x)-R_{\theta,P}(z)|\le L_\theta\|x-z\|_\infty,\quad L_\theta=1/a .
\tag{2}
\]
证明：由 \(0\le v\le m(1-m)\)，\(0\le m-\alpha v\le m\)，故唯一 \(Y\in[0,1]\)。已审隐函数公式给
\(\partial_{x_i}R=p_i[1-2\alpha(x_i-m)]/(a+3bY^2)\ge0\)，且偏导和为 \(1/(a+3bY^2)\le1/a\)。沿 \(x\) 与 \(z\) 间线段积分即得。此处 \(P,\theta\) 固定。

**命题 2（条件 law）。** 同一 \(x,\theta\) 满足
\[
|R_{\theta,P}(x)-R_{\theta,Q}(x)|
 \le C_\theta\operatorname{TV}(P,Q),\qquad C_\theta=(1+\alpha)/a .
\tag{3}
\]
证明：令 \(P_s=(1-s)P+sQ,\ m_s=E_{P_s}x\)。右端 \(B(P)=E_Px-\alpha\operatorname{Var}_P(x)\) 的方向导数为
\[
\frac{dB(P_s)}{ds}=\sum_i(q_i-p_i)A_{m_s}(x_i),\quad
A_m(x)=(1+2\alpha m)x-\alpha x^2 .
\]
在 \([0,1]\)，\(A'_m(x)=1+2\alpha m-2\alpha x\ge0\)，所以
\[
\operatorname{span}_{[0,1]} A_m
=A_m(1)-A_m(0)=1-\alpha+2\alpha m\le1+\alpha .
\]
零总质量的 signed difference 满足
\(|\sum(q_i-p_i)f_i|\le\operatorname{span}(f)\operatorname{TV}(P,Q)\)。
再用 \(h^{-1}\) 的 Lipschitz 常数 \(1/a\) 并积分，得 (3)。零概率项不破坏此线段论证。
系数不能普遍换成 \(1/a\)：取 \(a=1,b=0\)，\(P=\delta_1\)、\(Q=(1-\varepsilon)\delta_1+\varepsilon\delta_0\)，则值差为 \((1+\alpha)\varepsilon-\alpha\varepsilon^2\)，TV 为 \(\varepsilon\)。当 \(\alpha>0,\varepsilon\downarrow0\)，比值趋近 \(1+\alpha\)。

由三角不等式，
\[
|R_{\theta,P}(x)-R_{\theta,Q}(z)|
 \le L_\theta\|x-z\|_\infty+C_\theta\operatorname{TV}(P,Q).
\tag{4}
\]

| profile | 继续值系数 \(L\) | 条件 law 的 TV 系数 \(C\) |
|---|---:|---:|
| mean | \(1\) | \(1\) |
| mean-variance，\(\alpha=1/4\) | \(1\) | \(5/4\) |
| 当前 implicit cubic | \(8/9\) | \(10/9\) |

收缩 \(8/9\) 只控制继续效用误差；它不把 law 误差、quality error 或未知 kernel 变成零。上表也不声称 variance/implicit 估计器已校准。

**profile 与数值误差。** 若两套 \((\alpha,a,b)\) 仍满足 (1)，在同一 \(P,z\) 上，
\[
|R_{\alpha,a,b,P}(z)-R_{\hat\alpha,\hat a,\hat b,P}(z)|
\le\frac{|\alpha-\hat\alpha|/4+|a-\hat a|+|b-\hat b|}
{\min(a,\hat a)} .
\tag{5}
\]
沿参数线段用 \(|R_\alpha|\le1/(4a)\)、\(|R_a|\le1/a\)、\(|R_b|\le1/a\) 即得。应比较 \(a=1+\beta\Delta,b=c\Delta\) 的真实变化；不能漏乘 \(\Delta\)。独立数值算子 \(\widetilde R\) 还须有统一误差证据 \(\eta^{num}\)，不能把几个保存 residual 或差分样例的最大值代作这个常数。

## 2. 有限事件递推与 STOP 的深度

在同一已声明策略/候选和合法后继对应下，令 \(e_h=|V(h)-\widehat V(\widehat h)|\)。条件 law TV 不超过 \(\delta_h\)，数值/profile/即时结算误差合为 \(\eta_h\)。若后继真实值与所用近似值误差不超过 \(E_h\)，则
\[
e_h\le \eta_h+C_h\delta_h+L_hE_h .
\tag{6}
\]
若 \(E_h\le\max_{o}e_{ho}+\sigma_h\)，其中 \(\sigma_h\) 是另行证明的状态表示残差，定义 \(d_h=\eta_h+C_h\delta_h+L_h\sigma_h\)，可写 \(e_h\le d_h+L_h\max_o e_{ho}\)。若 \(e_{ho}\) 已直接包含表示误差，不再重复加 \(\sigma_h\)。

终端/STOP/不可逆结算处直接以已证 \(\varepsilon_\ell\) 为界。对任意根到结算的实际递归路径 \(p\)，令祖先乘积为空时为 1；归纳得
\[
e_{\rm root}\le
\max_p\left[
 \varepsilon_{\ell(p)}\prod_{v\in p}L_v+
 \sum_{v\in p}d_v\prod_{u\prec_p v}L_u
\right].
\tag{7}
\]
\(p\) 只数原模型真正调用 \(R\) 的节点。begin、act、observe、promise 更新或最后无动作质量审计不自动增加一个 \(R\) 层，更不自动增加正 \(\Delta\)。
全部路径恰有 \(H\) 个 implicit 层、统一 \(d,\varepsilon\) 时，(7) 化为
\[
e_0\le(8/9)^H\varepsilon+9[1-(8/9)^H]d .
\tag{8}
\]
含提前 STOP、最长仅为 \(H\) 时，应取 \(0\le k\le H\) 的上述表达式最大值；安全较粗界为 \(\varepsilon+9[1-(8/9)^H]d\)。不能把所有终端误差都乘最长深度的 \((8/9)^H\)。
纯条件-law 误差的统一贡献可取 \(10[1-(8/9)^H]\delta\)，仍不是实测值。若根任务按原先验 \(1/8\) 平均八个输入值，则根误差为至多 \(\tfrac18\sum_c e_c\)；不得另插一个跨数据的非线性 risk 层。

## 3. critic、argmax 与可行集

**命题 3（同一候选集）。** 对同一非空有限集合 \(A\)，若所有候选满足 \(|Q(a)-\widehat Q(a)|\le\epsilon\)，且
\(\widehat Q(\hat a)\ge\max_{a\in A}\widehat Q(a)-\xi\)，则
\[
\max_{a\in A}Q(a)-Q(\hat a)\le2\epsilon+\xi .
\tag{9}
\]
证明是依次用 \(Q\le\widehat Q+\epsilon\)、近最优条件、\(\widehat Q\le Q+\epsilon\)。这也适用于完整共享参数候选目录，不要求 NN 可逐状态拼接。
若 \(\widehat Q\) 由近似继续 critic 和近似 kernel 构造，则应先用 (6) 得到 \(\epsilon_Q\)，再将 \(2\epsilon_Q+\xi\) 放入 (9)；不能仅使用 critic 拟合残差并忽略 law/model/数值项。

对于逐历史 Bellman 贪心，还须共同合法菜单、同一履约 promise 状态、可观察后继拼接封闭，以及近似/真实 Bellman 使用同一可行集。此时局部 \(g_h=2\epsilon_{Q,h}+\xi_h\) 的策略损失按
\(L^{pol}_h\le g_h+L_h\max_o L^{pol}_{ho}\) 递推，沿 (7) 累计。共享 NN、固定持久列、跨 feature 相等约束通常不满足任意拼接；矩形 Bellman 的局部解仅是相应松弛中的结果。
同样，若 \(|\widehat V_h-\widehat T_h\widehat V|\le\rho_h\)，并有统一算子偏差 \(\eta^T_h\)，则同集合、同域的值误差满足
\(e_h\le\rho_h+\eta^T_h+L_h\max_o e_{ho}\)。有限样本上的 residual 不能自动提供这里的统一 \(\rho_h\)。

**可行集扰动单独计算。** 写原约束 \(C_r(a)=E[Q_r]-\kappa_r\ge0\)。有 \(|C_r-\widehat C_r|\le\varepsilon_r\) 时，定义
\[
A_{\rm in}=\{a:\widehat C_r(a)\ge\varepsilon_r,\ \forall r\},\quad
A_{\rm out}=\{a:\widehat C_r(a)\ge-\varepsilon_r,\ \forall r\};
\quad A_{\rm in}\subseteq A_{\rm true}\subseteq A_{\rm out}.
\tag{10}
\]
在 inner 集上的近最优选择只有相对该集的 (9)。若 inner 非空，且 critic 界覆盖 outer，原 true 最优损失另有可核上界
\[
2\epsilon+\xi+
 \max_{A_{\rm out}}\widehat Q-\max_{A_{\rm in}}\widehat Q .
\tag{11}
\]
不能无证删去最后一项。反例：两个候选效用 1、0；前者真实质量恰为 floor，后者有 \(2\varepsilon\) slack。即使 critic 完全准确，统一 quality 误差门 \(\varepsilon>0\) 也可能只认证后者，损失仍为 1。
promise \(b\) 本身的近似也不自动按 \(8/9\) 衰减：在有限纯动作菜单下，\(V(h,b)\) 可在一个可行阈值跳变。必须使用 (10) 型履约内外集，或另证关于 \(b\) 的连续性/误差界。

## 4. physical 质量误差：系数为 1

对 \(f,\hat f\in[0,1]\)，
\[
|E_Pf-E_Q\hat f|
 \le\|f-\hat f\|_\infty+\operatorname{TV}(P,Q).
\tag{12}
\]
证明仍为三角不等式和 span-TV 界。嵌套质量条件均值因此满足
\(e^Q_h\le\eta^Q_h+\delta^Q_h+\max_o e^Q_{ho}\)，而不是 \(8/9\) 递推。最长 \(H\) 条 physical 条件转移给安全界
\(\varepsilon^Q_T+\sum_{t<H}(\eta^Q_t+\delta^Q_t)\)，双方均在 [0,1] 时可再与 1 取最小。
确定性链上终端 quality 误差 \(\varepsilon\) 会原样传到根；用 \((8/9)^H\varepsilon\) 会低估。效用 adjoint、risk tilt 或某边的零效用敏感度都不能剪掉 positive-physical 的品质义务。
每个输入/模态须以自己的原阈值核 \(\widehat E[Q_{cm}]-e^Q_{cm}\ge\kappa_{cm}\)。总体平均通过不能替代 32 行。候选 own law 的误差不由旧 baseline 的频率或误差自动给出。
当 \(\kappa_{\rm text}=1\) 且近似均值最多为 1，任意严格正的对称误差预算都无法通过该充分门。其含义是“当前误差证明不足”，不是实际不可行；可能需要精确支持上的全 text=1 证明或更强的一侧界。不得下调原 \(\kappa\)、用条件成功 law、或把 ties 任意舍到 Q32 来制造通过。

## 5. 可执行的 promise margin

固定每行真实 promise \(K_h\) 与存储 promise \(\widehat K_h\) 均属于同一声明区间 \([\ell_r,u_r]\)，物理 child law \(P_h\) 与模型 law \(\widehat P_h\) 的 TV≤\(\delta_h\)。存储的 \(\widehat K\) 与实际预算误差分别≤\(\epsilon_h^K,\epsilon_{ho}^K\)。保存求和 \(\widehat M_h\) 满足
\(|\widehat M_h-\sum_o\widehat p_o\widehat K_{ho}|\le\nu_h\)。
令 \(s_h=\operatorname{span}_o\widehat K_{ho}\le u_r-\ell_r\)，则
\[
E_{P_h}K_{ho}-K_h\ge
 \widehat M_h-\widehat K_h-
 \underbrace{(s_h\delta_h+\nu_h+\max_o\epsilon^K_{ho}+\epsilon^K_h)}_{\mathcal M_h}.
\tag{13}
\]
证明：先把 child 与 parent 的表示误差分别扣除；再对固定存储 child 值用 span-TV 界；最后扣求和误差。预算本身为已核 exact rational 时两个表示误差为 0；但真实 conditional-quality 预测误差仍须在 terminal/履约证明中单独处理。
因此局部门为 \(\widehat M_h-\widehat K_h\ge\mathcal M_h\)。原 nonnegative 四维 [0,1] promise 用 span≤1；只声明 signed API 数据域 [-1,1] 时通用 span≤2。若某 signed 行已证明属于 \([-\kappa_r,1-\kappa_r]\)，可使用宽度 1；不能仅凭名字 signed32 就授予该收紧。

**终端信息必须对应。** 若真实 quality \(Q\) 属于执行者/所声明 promise 的终端 \(\sigma\)-代数，可用 \(K_T\le Q\)。若 Q 只在训练私有评分中、并非 \(\mathcal G_T\) 可测，则改为
\[
K_T\le \bar Q_T:=E[Q\mid\mathcal G_T].
\tag{14}
\]
若只有预测 \(\widehat{\bar Q}_T\) 且真条件 law 的误差界≤\(\epsilon_T^Q\)，足够条件是 \(K_T\le\widehat{\bar Q}_T-\epsilon_T^Q\)。另一合法方式是在最后动作后增加不可反馈给 actor 的终端评价披露，再核 \(K_T\le Q\)；它不增添效用 \(R\) 或物理 \(\Delta\)。
终端支持 membership、表中的条件均值或一次 caller 提交的评分，不自动构成真实 conditional-law/target 误差证据。当前 monitor 草稿也明确标注 caller-provided truth 未独立认证。

**允许缺口时的总责任。** 假设 \(\sigma(I)\subseteq\mathcal G_0\)。若实际 \(E[K_{t+1}\mid\mathcal G_t]\ge K_t-d_t\)，终端 \(K_T\le\bar Q_T+d_T\)，且 \(d_t\ge0\) 适应，则
\[
E[Q\mid I]\ge E[K_0\mid I]-
 E\!\left[\sum_{t=0}^{T}d_t\mid I\right].
\tag{15}
\]
由塔式法则逐步累加即得；这里没有 \(8/9\)。局部门 (13) 令全部 \(d_t=0\) 即恢复原 promise 定理。若保留正缺口，根必须有相应真实 slack；不能据低效用误差略过它。
若 \(\mathcal G_0=\sigma(I)\)，可固定 \(K_0=\kappa(I)\)。初始信息更细时应核 \(E[K_0\mid I]\ge\kappa(I)\)，不能把原粗条件 floor 无声改成每个更细原子同 \(\kappa\)。
隐藏类别行 \(F_{cm}=1_{\{C=c\}}(Q_m-\kappa_{cm})\) 沿原 physical prior 使用 signed promise 和 \(EF_{cm}\ge0\)。从 joint signed 误差转成条件均值误差需除以固定 \(P(C=c)>0\)；当前若为 1/8，不能漏掉该 8 倍因素。隐藏标签不进入执行 actor。

## 6. state alias 与 hidden-J 条件 law

状态压缩 \(s(h)\) 的误差必须基于同一完整公开后继对齐；只匹配一个 h16 特征分布不足以控制未来 quality、fee、status、观测或后验。若两个历史被压成同一个 state，则任何共同 critic/kernel 都满足必要下界
\[
\max(|V(h_1)-\hat V|,|V(h_2)-\hat V|)
 \ge\tfrac12|V(h_1)-V(h_2)|,
\quad
\max(\operatorname{TV}(P_{h_1},\hat P),\operatorname{TV}(P_{h_2},\hat P))
 \ge\tfrac12\operatorname{TV}(P_{h_1},P_{h_2}).
\tag{16}
\]
这只是三角不等式，不是当前数值测量。当前 promise 设计已明确 full-public key 与 actor-feature key 分开；同 counts/feature 不足以推出相同 promise。

若真实隐藏 belief 为 \(b_h(j)\)，近似为 \(\hat b_s(j)\)，且共同 latent/support 对齐，取
\(P_h^a=\sum_j b_h(j)K_{h,j}^a,\ \hat P_s^a=\sum_j\hat b_s(j)\hat K_{s,j}^a\)，则
\[
\operatorname{TV}(P_h^a,\hat P_s^a)
 \le\operatorname{TV}(b_h,\hat b_s)
   +\sum_j\hat b_s(j)\operatorname{TV}(K_{h,j}^a,\hat K_{s,j}^a).
\tag{17}
\]
这是 mixture 的线性性与 TV 凸性；latent 变量只用于证明，不授权 actor 读取 J/C/σ。

只有全局 joint TV≤\(\delta\) 时，若一个共同观测事件 H 的两边 reach 均≥\(r>0\)，保守后验界为
\[
\operatorname{TV}(P(\cdot\mid H),\hat P(\cdot\mid H))
 \le\min(1,2\delta/r).
\tag{18}
\]
把 H 上两个未归一化 measure 的 L1 差、质量差分别除以一个 reach，即得此界。两侧条件事件都须正概率；某侧 reach=0 时该条件 law 未定义，须 UNKNOWN，不能用截到 1 来替代定义。
没有正 reach 下界时不能从小 joint TV 推小 conditional TV：两分布在概率 \(\varepsilon\) 的 rare 事件中分别集中于 J=0、J=1，其余完全相同，joint TV=\(\varepsilon\)，rare posterior TV=1。
同 terminal law 也不能填补过滤族变化：已发布早/晚揭示 Bernoulli 例 terminal TV=0，但两层 mean/MV 值为 1/2 与 7/16。信息时点不相容时应标 comparison incompatible，不能把 \(\delta=0\) 填进 (3)。

## 7. 后续实现的最小验收契约

每个近似评价记录应联合绑定 kernel/checkpoint/codec/质量定义、完整事件 framing、合法菜单、原根 prior、原 \(\kappa\)、controller 与 evaluator 的信息结构、J 可见时点、原费用/STOP/FAIL/UNKNOWN 和 R 节点。原 source-result / 动作票条件 law 及附加费用仍属独立执行合同。
逐节点至少记录：比较的 successor 对应；\(\delta_h\) 的证据与适用动作/历史域；child/状态误差边界；profile 与 numerical uniform error；utility 递推界；每行 physical promise margin；terminal truth/conditional-mean 证据。没有证据的量是 unknown/null，不是 0。
critic 选择只在已认证同一可行菜单中使用 (9)；若菜单来自近似 floor，则同时公开 inner/outer 与 (11) 的 conservatism。运行轨迹的 promise 只在真实 observation 后更新，不把未发生结果/target 送进决策。
新旧固定控制器的 recursive gain 只有在 \(\widehat J_{\rm new}-\widehat J_{\rm old}>e_{\rm new}+e_{\rm old}+\tau\) 时，才可保证对应真实 gain>\(\tau\)。\(\tau\) 必须属于该新目标的显式门；本稿不搬用旧 CE 的阈值或把不同 g 的收益混称同一接受。
输入/状态/terminal 数值域要闭合；必要的投影或截断必须显式定义并分析，不默默修剪。utility 的小值误差不自动给 adjoint/NN 梯度误差界；后者还需额外正则性、归一化质量下界与参数 Jacobian 证据。

## 8. 阻断清单（任一未满足则相应结论未知）

| 门 | 缺项造成的具体后果 |
|---|---|
| 同一过滤族、J 时点、公共 alias | 同终端 law 仍可能改变递归值；现有 TV 界无法直接应用 |
| 完整 physical law 与原 1/8 | 条件成功/遗漏失败会改变根 prior 和 32 行义务 |
| successor 对齐与候选 own-law 统一误差 | baseline 或少数已见节点不保证新候选/argmax 菜单 |
| [0,1] 闭合及 profile 条件 | 单调性、span 和 Lipschitz 证明可能失效 |
| uniform numerical/critic/model 误差 | 12 个解析验证样例或点 residual 不能代替统一常数 |
| 真实终端质量或真条件均值 | 私有训练评分、support membership 不证明执行者终端 promise |
| exact 原 \(\kappa\) 与 32 分行余量 | 把 rational ties 量化/平均或漏 prior 因子会换约束 |
| physical promise 的 span 与求和界 | utility contraction/tilt 不能代替品质塔式责任 |
| 同可行集或显式 inner/outer | \(2\epsilon+\xi\) 不能自动比较原可行最优值 |
| 可拼接域/真实共享参数实现 | 局部 Bellman 解不自动是同一共享 NN |
| 成本、UNKNOWN 结算及真实随机源 | 未定义完整过程时没有完整 NDU 或质量可行结论 |

## 9. 阅读来源与当前事实边界

S1：修后 adjoint 源 12d44ff17840810bf24348e1d89343cb5563cf9f；理论 aeb8d4138c60654e17a82b7ddb59134a1b1385b9；独审 DELIVERY 6224ad8b733a579a89d15974a41d26f400224953。当前任务不重跑它的 validation；已有 finite difference 数字不作为本稿 \(\eta^{num}\)。
S2：finite promise 定理 d1078c32e8c511cdf62fc4807628fad6fcc26297，本轮完整读回；保留其初始粗/细信息、隐藏终端 Q、同法则 Bellman 与共享 NN 条件。
S3：promise-flow 设计 a006fe866f98245c1b5e588afb8acc8e52fbfee6，本轮完整读回；此文件含早期接口状态，不用它覆盖后续真实 T 已执行的事实，只引用 public/feature key、physical tower 与阶段/经济时点分离的设计。
S4：monitor 草稿 a13708f1c3035d8c10f5fe42c2e7bb135b868025，本轮完整读回；其 metadata 明列 saved conditional mean、terminal_truth_observed=false、source_cost_and_physical_duration=null。草稿不是本稿授予的已运行新接口。
所有新误差数值、状态充分性、训练外校准、共享 NN 可达性与后续近似优化结果均未填充。本稿仅给条件命题、证明、未来数据门和明确无法推出的结论。
