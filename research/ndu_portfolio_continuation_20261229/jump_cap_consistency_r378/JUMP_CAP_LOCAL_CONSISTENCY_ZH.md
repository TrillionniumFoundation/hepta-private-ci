# R377：单调 NDU 的 bulk/jump 截顶极限与受控生成元

状态：SOURCE_ONLY；本轮候选、风险求解、整数平方根、H 逆、模型、训练、provider 执行均为 0。本文是数学推导，不改 R377 动态联合反馈的 17 件冻结科学源或其菜单。

## 0. 与已有原件的关系及结论

候选命题在下述有限支持、归一化、余项和时钟假设下成立。核心非局部 Hamiltonian 和唯一标量方程已在 R372 N6、C1–C3 完整证明；本稿不把同一算子重新称为新发现。本次补的是从有限步长最小单调包络出发的阈值紧性/收敛、jump 截顶的 primal 最大化表示、controlled continuous-latent/discrete-prefix/budget 的完整生成元和适用边界。

本轮全文重读：

- NONLOCAL_RESET_CONSISTENCY_ZH.md：blob 1737f42b47787eb18ef969b0df2dee1969a067b6，13134 B，SHA256 af43b4815e03863de95680d332a9eaaa19fb2cf8c4677832269394f03bed2fe4。
- JUMP_HAMILTONIAN_CLOSED_FORM_ZH.md：blob 9f5949882c1e6b26ff7937a3c67208e6b0e23d9f，6441 B，SHA256 40624690cffa7fd432d52f34944feea35091e64f3ff8d305b9fe3b7077bb2e51。
- MONOTONE_ENVELOPE_ZH.md：blob 83c605b9b55512f435c19e4aca1ff9b9b52027c1，21081 B，SHA256 492fb76c3cb71976da757765d4739c5558b9b5ef158939439d87db5df9bca578。

前两件来自固定 ref ef9618e5c3971773bd519a7315f03999842d9232 的 research/ndu_portfolio_continuation_20261229/nonlocal_reset_r372/。R372 原文中 SOURCE_ONLY 是其封存时状态；Root 后续执行的原结果不由本稿重写，也没有在本轮重跑或重新接受其实际菜单。

## 1. 精确单步合同

使用已经无量纲化的时间步长 h；风险方差尺度明确取 delta=h。beta>=0 固定。若风险 delta 固定为 1，就是另一极限，不能仅因符号相近套用本文。

有限 regular 索引 l=1,...,L，r_l>0，sum r_l=1。有限 jump 索引 j=1,...,K，lambda_j>0，Lambda=sum lambda_j。取 h>0 且 h Lambda<1，定义完整名义 law：

\[
 p_l^h=(1-h\Lambda)r_l,\qquad p_j^h=h\lambda_j. \tag{1}
\]

所有分支属于同一条件 law；不是先按模态分别评价再平均。K=0 时删除 jump 坐标，Lambda=0。零强度的具体处理见第7节。

固定有限实数 x0,z_l,a_l,d_j，要求 sum r_l z_l=0。payoff 为

\[
 Y_l^h=x_0+\sqrt h\,z_l+h a_l+e_l^h,\quad
 \max_l|e_l^h|=o(h);
 \qquad Y_j^h=x_0+d_j+f_j^h,\quad \max_j|f_j^h|=o(1). \tag{2}
\]

有限支持上的余项必须按这些统一阶成立。记

\[
 v=\sum_l r_lz_l^2\ge0,\qquad m=\sum_l r_la_l. \tag{3}
\]

对每个固定 h，定义

\[
 F_{0,h}(Y)=E_{p^h}Y-\beta h\left(\sqrt{1+\operatorname{Var}_{p^h}(Y)/h}-1\right),
 \qquad \bar F_h(Y)=\max_{X\le Y}F_{0,h}(X). \tag{4}
\]

这是有限名义 law 的逐坐标单调包络。最大化 X 不是 actor 在真实环境中重写输出，而是风险评价函数的等价数学表示。

对 beta>0，它也等于同一 law 上的非负概率对偶：

\[
 \min_{\substack{q\ge0,\ \sum q=1\\ \chi^2(q\Vert p^h)\le\beta^2h}}
 \left\{q\cdot Y+
 \beta h\left(1-\sqrt{1-\chi^2(q\Vert p^h)/(\beta^2h)}\right)\right\}. \tag{5}
\]

其中 chi²=sum q_i²/p_i−1。该对偶包括完整非线性 penalty；风险对手 q 不是 nominal decoder law，也不是 output allocation。beta=0 时两目标都为 E Y。

由(5)，barF 对 Y 全局单调、现金平移等变、凹和 sup 范数 1-Lipschitz。原 F0 没有无条件全局单调性。两者只在原无约束最优 q 非负的区域相等。

## 2. 有限 h 的阈值事实

令 epsilon_i^h=Y_i^h−x0。beta>0 时存在唯一阈值 k_h>min epsilon^h。定义

\[
 A_h(k)=E_{p^h}(k-\epsilon^h)_+,\qquad
 B_h(k)=E_{p^h}(k-\epsilon^h)_+^2 .
\]

唯一根满足

\[
 B_h(k_h)+h=(1+\beta^2h)A_h(k_h)^2. \tag{6}
\]

其绝对阈值为 tau_h=x0+k_h；有限 h 的 density 系数为 t_h=1/A_h(k_h)，不是在有限 h 时就写成 1/k_h。最优截顶变量和风险概率为

\[
 X_i^{h,*}=x_0+\min(\epsilon_i^h,k_h),\qquad
 q_i^{h,*}=p_i^h t_h(k_h-\epsilon_i^h)_+ . \tag{7}
\]

自包含核对如下。对 k>min epsilon，(B_h+h)/A_h² 连续且严格下降；在任一固定正支撑前缀质量 P 上，其导数为
2{A_h²−P(B_h+h)}/A_h³<=−2Ph/A_h³<0。左端趋无穷，右端趋1，所以等于1+beta²h的根唯一；穿过 tie 时连续。

令 U_h=min(epsilon^h,k_h)，mu_h^c=E U_h。则

\[
 A_h=k_h-\mu_h^c,\quad
 \operatorname{Var}(U_h)=B_h-A_h^2,\quad
 1+\operatorname{Var}(U_h)/h=\beta^2 A_h^2. \tag{8}
\]

q 的归一化由 t_h A_h=1 给出，且
chi²(q||p^h)=h(beta²−t_h²)<beta²h。
它满足非负约束 KKT；相应有限 penalty 严格凸，故 q 唯一。其值为 F0,h(X*)。用该非负 q 在原无约束对偶中测试任意 X<=Y，得到 F0,h(X)<=q·X+penalty<=q·Y+penalty=barF_h(Y)。所以(7)确实实现(4)，并非一个猜测截断。

阈值 tie 的 q 为0；严格正支撑采用 epsilon_i<k_h。概率面可以活动，范数球面不活动；没有把这两个边界混为一谈。

## 3. 阈值的正紧性：不用预设 jump 活动集合

由(2)直接展开：

\[
 E\epsilon^h=h\left(m+\sum_j\lambda_jd_j\right)+o(h),\qquad
 \frac{\operatorname{Var}(\epsilon^h)}h
 \longrightarrow v+\sum_j\lambda_jd_j^2,\qquad
 E|\epsilon^h|=O(\sqrt h). \tag{9}
\]

均值平方除 h 为 O(h)，不能将 jump 的 h*lambda*d² 丢掉。

由(8)，A_h>=1/beta。另一方面
A_h(k)<=k_+ +E|epsilon^h|。故

\[
 (k_h)_+\ge1/\beta-O(\sqrt h),
\]

从而充分小 h 下 k_h>=1/(2beta)>0。

截顶映射 u↦min(u,k) 为1-Lipschitz。取 epsilon 和同 law 的独立副本 epsilon'，有
Var(min(epsilon,k))=(1/2)E|min(epsilon,k)−min(epsilon',k)|²<=Var(epsilon)。
结合(8)、(9)，A_h 统一有界。再由 (k−epsilon)_+>=k−epsilon，得
k_h<=A_h+E epsilon^h，因此 k_h 也统一有界。

于是存在与 h 无关的 0<c<C<∞，使 c<=k_h<=C。这个结论没有假定 q_jump>0，没有忽略 jump cap 的边界，也没有在可能活动的分支上作错误的光滑展开。

由于 regular epsilon_l^h=O(sqrt h) 逐分支统一成立，所有 regular 分支在充分小 h 时严格小于 k_h，因此它们最终完全不被截顶。仅有总体 Var epsilon=O(h) 本身不足以得到这条逐bulk结论。

## 4. 阈值收敛和一步极限

取任意 h_n→0。由第3节再取子列使 k_h→k>0。有限 jump 上的 min 连续，且 regular 最终不截，因此

\[
 \frac{E U_h}{h}\to m+\sum_j\lambda_j\min(d_j,k),\qquad
 \frac{\operatorname{Var}(U_h)}h
 \to v+\sum_j\lambda_j\min(d_j,k)^2 . \tag{10}
\]

这里 jump 的 o(1) 足够，是因为其完整名义质量为 h lambda；regular 余项仍必须是 o(h)。mu_h^c=O(h)，所以 A_h=k_h−mu_h^c→k。将(10)代入(8)：

\[
 \beta^2 k^2=1+v+\sum_j\lambda_j\min(d_j,k)^2. \tag{11}
\]

令 t=1/k，等价于

\[
 f(t):=t^2(1+v)+\sum_j\lambda_j\min(td_j,1)^2=\beta^2. \tag{12}
\]

f 在[0,∞)连续且严格递增。d_j<=0 时相应项为 lambda_j t²d_j²；d_j>0 时先递增至 lambda_j 后恒定；第一项保证严格性。f(0)=0，f(beta)>=beta²，所以存在唯一 t∈(0,beta]。

因此每个子列极限相同，完整序列满足

\[
 k_h\to k=1/t,\qquad t_h=1/A_h(k_h)\to t. \tag{13}
\]

不能把有限 h 的 t_h=1/A_h 与极限 t=1/k 在推导中提前混同。事实上
t_h−1/k_h=mu_h^c/[k_h(k_h−mu_h^c)]=O(h)。

代入 F0,h(X*)，得到所求极限

\[
 \boxed{\lim_{h\downarrow0}\frac{\bar F_h(Y^h)-x_0}{h}
 =m+\sum_j\lambda_j\min(d_j,k)
   -\beta\left(\sqrt{1+v+\sum_j\lambda_j\min(d_j,k)^2}-1\right).} \tag{14}
\]

d_j<k 或 d_j>k 时相应 finite-h 截顶分支最终稳定。d_j=k 时不要求也一般不能保证有限步支撑最终固定；任意允许的 tie 扰动仍给同一 cap/value/intensity 极限。

还有完整风险概率极限：

\[
 \frac{q_j^{h,*}}h\to\eta_j^*=\lambda_j(1-td_j)_+,\qquad
 \frac{q_l^{h,*}/p_l^h-1}{\sqrt h}\to-tz_l. \tag{15}
\]

其 regular 加权能量为 t²v，jump 能量为 sum lambda min(td,1)²；总能量 beta²−t² 严格小于 beta²。eta_j 可以恰为0。这与 R372 的 compactness/recovery 对偶极限逐项一致。

## 5. Primal 最大化表示、唯一性与解析前缀

定义在 x_j<=d_j 上的函数

\[
 J_\beta(v,d;\lambda)=
 \max_{x\le d}\left\{\sum_j\lambda_jx_j
 -\beta\left(\sqrt{1+v+\sum_j\lambda_jx_j^2}-1\right)\right\}. \tag{16}
\]

正 lambda、beta>0 下，sqrt(1+v+sum lambda*x²) 严格凸。其 Hessian 对任意非零 w 满足

\[
 w^\top D^2\sqrt{1+v+\sum\lambda x^2}\,w
 \ge \frac{(1+v)\sum\lambda_jw_j^2}
 {(1+v+\sum\lambda x^2)^{3/2}}>0.
\]

所以(16)严格凹。所有坐标有固定上界；当某坐标向负无穷走时，线性和趋负无穷且风险扣项非负，因此最大值取得且唯一。零强度坐标须删去才可声称坐标解唯一。

令 S=sqrt(1+v+sum lambda*x²)，偏导为 lambda_j(1−beta*x_j/S)。凹最大化的上界约束 KKT 立即给

\[
 x_j^*=\min(d_j,S/\beta)=\min(d_j,1/t). \tag{17}
\]

(11)–(12)正是其自洽方程。因此(14)严格等于 m+J_beta，候选 primal 命题成立。

可计算范围为

\[
 \frac{\beta}{\sqrt{1+v+\sum\lambda d^2}}
 \le t\le\frac{\beta}{\sqrt{1+v}}\le\beta. \tag{18}
\]

令 I={j:td_j>=1}，J 为补集，B=beta²−sum_I lambda，D=1+v+sum_J lambda d²，则 B=t²D>0，且

\[
 t^2=B/D,\qquad
 J_\beta=\beta+\sum_{j\in J}\lambda_jd_j-\sqrt{BD}. \tag{19}
\]

只排序正 d 的阈值 1/d，按相等 d 整组扫描；在下一阈值 q 处精确比较 sum_I lambda+q²D 与 beta²，选择唯一前缀。tie 可统一归入 I。没有标量根二分的必要；有限有理输入用有理比较和一次 sqrt 区间即可实现。该算法已经在 R372 C3 和 jump_hamiltonian.py 中有参考实现，本稿没有新增或重跑它。

旧参考入口接收向量 z 并使用 ||z||²；本稿以标量 v=sum r_l z_l²表述。数学等价不等于已自动资格了一个新 scalar-v 软件接口。若需要新接口，应单列适配源码和资格，不能把 sqrt(v) 的浮点值塞进旧精确有理输入冒称同义。

## 6. 原 F0 极限、何时相等及给定例子

不作单调包络时，(9)直接给

\[
 \lim_{h\downarrow0}\frac{F_{0,h}(Y^h)-x_0}{h}
 =m+J_{0,\beta},\qquad
 J_{0,\beta}=\sum_j\lambda_jd_j
 -\beta\left(\sqrt{1+v+\sum_j\lambda_jd_j^2}-1\right). \tag{20}
\]

bar 的极限至少为原极限。令 S0=sqrt(1+v+sum lambda*d²)，则两者相等当且仅当

\[
 \lambda_j(1-\beta d_j/S_0)\ge0\quad\text{对所有正强度分支}. \tag{21}
\]

这是 x=d 满足(16)边界 KKT 的条件。若某个正强度分支严格违反，严格凹性给 J_beta>J0,beta。jump 概率虽趋0，其影响仍是生成元的一阶项；不能把 h lambda 误当 o(h)。

取 beta=1、v=0、lambda=1/4、m=0：

\[
 J_{0,1}(d=1)=\frac{5-2\sqrt5}{4},\qquad
 J_{0,1}(d=2)=\frac32-\sqrt2. \tag{22}
\]

d=1 未截顶；d=2 时 t=sqrt3/2、k=2/sqrt3、x*=k，故

\[
 J_1(d=2)=1-\frac{\sqrt3}{2}. \tag{23}
\]

原(22)从 d=1 到 d=2 严格下降。等价于4sqrt2>2sqrt5+1；两边平方后为11>4sqrt5，再平方为121>80。单调包络从 d=1 到 d=2 则严格上升：sqrt5−sqrt3>1/2，等价于7/4>sqrt3，后者由49>48给出。这些是纸面精确代数，不是执行结果。

必须明确：(22)–(23)是 scaled generator limits，不是任意有限 h 的 F0,h 数值。若 regular payoff 恒 x0、jump payoff=x0+d，则有限 h 精确为

\[
 \frac{F_{0,h}-x_0}{h}
 =\lambda d-\beta\left(\sqrt{1+\lambda d^2-h\lambda^2d^2}-1\right). \tag{24}
\]

例如 d=1 为5/4−sqrt(5/4−h/16)，d=2 为3/2−sqrt(2−h/4)。遗漏(24)中的 h 修正会把极限虚写成有限步资格。

## 7. beta=0、零强度和 uniformity

beta=0 时 barF_h=F0,h=E Y，故极限为 m+sum lambda*d；(16)以 x=d 取得该线性最大值。此时不定义1/t、k、球内部或 beta 导数。

lambda_j=0 时该 nominal 分支质量恒0，删除它，风险 q_j也固定0。若全部为0，则(12)给t=beta/sqrt(1+v)，J_beta=−beta(sqrt(1+v)−1)。零强度不应代入旧对偶的1/lambda。

在状态/动作紧集上可得到一致版本：有限索引数固定，r_l连续且统一正、lambda_j非负且有共同有限上界，beta固定正；z_l,a_l,d_j有界连续，(2)余项一致，sum r_l z_l=0逐点成立。零 lambda 可按其0贡献保留在阈值方程中，有限-h 风险仍只在正 nominal 支撑上定义。

第3节给共同正紧阈值区间。若一致收敛失败，取坏点序列并在紧参数域取收敛子列；(10)–(12)和极限根唯一性产生矛盾。这证明一致阈值和一致值极限，包括强度趋0及 tie。若 beta也变化，本证明可直接覆盖共同 beta_min>0；beta→0需要另论，不能依赖1/beta界自动声称已经证明。

这段要求固定有限 branch labels 和一致余项。无限跳强度、越来越多分支、无界 jump payoff、只有单个已选动作的误差或未经验证的 learned law，均不在该一致定理内。

## 8. 受控连续 latent 与离散 prefix/budget

完整状态写作 s=(x,e,b)，其中 x∈R^n 是连续 latent/可观察物理状态，可包含 age；e 是离散 prefix/完成标志；b 是整数硬预算。控制 a∈A(t,s)，可为连续 simplex allocation，但必须通过完整 kernel 系数影响真实 next state，而不是定义 alpha·V 为“下一状态”。

对每个固定(t,s,a)，regular 更新为

\[
 (x,e,b)\mapsto(x+h b_a+\sqrt h\,\sigma_a\xi_l,\ e,\ b),
 \quad\sum r_l\xi_l=0,\quad\sum r_l\xi_l\xi_l^\top=I.
\]

jump j 以概率 h lambda_j 转移到完整 reset state

\[
 R_j(t,s,a)=(R^x_j(t,s,a),\ e_j(t,s,a),\ b-q_j^{\rm phys}(t,s,a)),
 \quad q_j^{\rm phys}\in\{0,1,\ldots,b\}. \tag{25}
\]

q_j^phys 是物理整数 charge，不是风险概率 q_i；实现必须采用不同字段名。可行动作必须保证所有正强度分支落在预定真实状态域和预算内。不能靠丢掉超预算结果后重新归一化来保留原 law。

若 age 随普通时间流逝，包含在 x 并给 drift1；reset 时年龄、prefix、budget及必要 belief 都必须由R_j完整更新。persistent hidden latent 若未观测，必须使用足够的 posterior/belief 状态；一个 learned encoder 并不会因本公式而自动满足 Markov 充分性。

定义 gamma_h=e^{−kappa h}，kappa>=0，并保真实阶段次序：

\[
 T_h^a\phi
 =H_h^{-1}\left\{
 \bar F_{p^h,h}\big(\gamma_h\phi(t+h,S_h')-C_h\big)+h r_a
 \right\},\quad
 H_h(u)=(1+\rho h)u+h\lambda_H\log\cosh u. \tag{26}
\]

本定理中的 beta、rho、lambda_H、kappa 是固定、预先定义的偏好/折现参数，不是可免费提高数值的控制变量。lambda_H 不是 jump 强度。状态依赖偏好若要另加，须另声明统一合同，不默默扩张本条。

假设phi在每个离散component上C^{1,2}，并在所有reset目的地有连续定义。regular cost为h c_a+o(h)，jump cost为C_j+o(1)，都与同一情景共同保存；随机费用不能先换成均值。这里ordinary c_a为确定running rate；若其bulk条件差异非零，应按完整payoff重新形成z_l/a_l，不省略相关项。确定running reward r_a按(26)位于风险后、H逆前。

对充分小h，若1+h(rho−|lambda_H|)>0，H_h全实域严格递增。对于紧值域上x0+hA+o(h)，直接由H_h和其逆的Lipschitz界得到

\[
 H_h^{-1}(x_0+hA+o(h))
 =x_0+h[A-\rho x_0-\lambda_H\log\cosh x_0]+o(h). \tag{27}
\]

这不允许把一个固定未缩放H当作H_h。

## 9. 完整生成元与 STOP 障碍符号

令phi0=phi(t,s)。由Taylor展开，regular一阶量为

\[
 z_l=D_x\phi\cdot\sigma_a\xi_l,\quad
 v_a=\|\sigma_a^\top D_x\phi\|^2,
\]
\[
 m_a=\phi_t+b_a\cdot D_x\phi+
 \tfrac12\operatorname{tr}(\sigma_a\sigma_a^\top D_x^2\phi)
 -\kappa\phi_0-c_a.
\]

jump量为

\[
 d_{a,j}=\phi(t,R_j(t,s,a))-\phi_0-C_j(t,s,a). \tag{28}
\]

jump折现修正为O(h)，再乘h lambda只影响o(h)；生成元中没有额外重复的−kappa*jump差项。random jump fee已在d内，不能再在外部重复扣除。

因此

\[
 \frac{T_h^a\phi-\phi_0}{h}
 \longrightarrow \phi_t+\mathcal G^a[\phi], \tag{29}
\]
\[
 \mathcal G^a[\phi]=
 b_a\cdot D_x\phi+
 \tfrac12\operatorname{tr}(\sigma_a\sigma_a^\top D_x^2\phi)
 +r_a-c_a-(\kappa+\rho)\phi_0-\lambda_H\log\cosh\phi_0
 +J_\beta(v_a,d_a;\lambda_a). \tag{30}
\]

G不再包含phi_t。J已含完整nominal jump平均效应，不再另加sum lambda*d。它不是“diffusion风险项”和“jump风险项”独立相加；两个部分共享同一个sqrt和截顶阈值。

若立即STOP值g(t,s)直接输出，定义T_h phi=max{g,sup_a T_h^a phi}。在共同动作集合与第7节一致性条件下，

\[
 \min\left\{\phi-g,\frac{\phi-\sup_aT_h^a\phi}{h}\right\}
 \longrightarrow
 \min\{\phi-g,-\phi_t-\sup_a\mathcal G^a[\phi]\}. \tag{31}
\]

相应形式障碍方程为

\[
 \boxed{\min\{V-g,-V_t-\sup_{a\in A(t,s)}\mathcal G^a[V]\}=0.} \tag{32}
\]

STOP-only或budget耗尽且禁止继续的状态直接V=g，不对空集写未声明的sup，也不把g再送进H。终端需要独立G及g(T,s)<=G(s)等兼容合同；它们不能由局部展开推得。

对于真正非局部粘性解，远端reset值一般用实际候选函数的非局部部分处理，不能只靠在当前点局部相切的phi替换所有远端值。本稿(29)–(31)是在完整可评价的光滑测试函数上的算子一致性，不直接声称已经完成全nonlocal viscosity定义和comparison。

## 10. proper性与一个可用的共同值盒条件

对于固定其它状态值和当前点导数，J对每个d_j的偏导为eta_j>=0。若把每个reset值视作独立的非局部坐标，则当前自身值u的生成元零阶导数为

\[
 -(\kappa+\rho)-\lambda_H\tanh u-\sum_j\eta_j.
\]

若某reset恰是当前同一状态，自身两处变化应抵消对应eta项；这不会破坏下列充分条件。因此kappa+rho−|lambda_H|>=0是形式proper性的一个充分条件。局部一致性本身不需要strict proper；全局比较/稳定需要另列前件。

有限h精确sup范数收缩因子至多 gamma_h/m_h，其中m_h=1+h(rho−|lambda_H|)>0。若kappa+rho−|lambda_H|=0，只能由一阶展开得到极限proper，不能自动推出每个有限h均有m_h>=gamma_h。例如rho−|lambda_H|=−kappa<0时1−kappa*h<exp(−kappa*h)。

以下给一个不把O(1) jump成本错当每tick必付成本的稳定盒充分条件。假设统一r_a∈[−R,0]、regular C_h∈[0,h cmax]、jump C_h∈[0,Cmax]、Lambda<=Lmax、beta<=betamax、g∈[−G,0]，且0<h<=h0。令

\[
 K=R+c_{\max}+L_{\max}C_{\max}
 +\beta_{\max}\{\sqrt{1+h_0c_{\max}^2+L_{\max}C_{\max}^2}-1\}. \tag{33}
\]

若m_h−gamma_h>=h*zeta，zeta>0，则任意B>=max(G,K/zeta)给共同不变盒[-B,0]。证明：对V>=−B，单调性使T_h^aV>=T_h^a(−B)。对常值continuation，E C_h<=h(cmax+Lmax*Cmax)，Var C_h/h<=h0*cmax²+Lmax*Cmax²。使用barF>=F0，再用H逆的m_h界，得到
T_h^a(−B)>=[−gamma_h B−hK]/m_h>=−B。上界0由费用非负、reward非正、barF<=E及H_h(0)=0给出。独立STOP由B>=G接合。

若kappa+rho−|lambda_H|>0，则(m_h−gamma_h)/h趋于这个正数，故足够小h可取得zeta>0。该推论只提供此特定成本/符号合同下的稳定性；不等于已经证明全HJB收敛。

## 11. 必须保留的反例和未闭合接口

1. bulk均值未中心化：只有一个确定regular分支，Y=x0+sqrt h，则barF=Y，scaled增量发散。sum r*z=0不能漏。
2. bulk余项过弱：Y=x0+h^(3/4)虽是o(sqrt h)，scaled增量仍发散。需要平均至少o(h)或本文更强的逐分支统一o(h)合同。
3. 罕见jump并不恢复原F0全局单调。第6节严格反例在lambda=1/4、beta=1时保留至生成元阶。
4. 每tick固定扣一个整数budget单位不符合(25)的稀有事件时钟。固定budget B经过B个tick在物理时间Bh→0就耗尽；不能将这种模型称为固定有限强度jump-diffusion的连续极限。固定非零每tick费用同样会导致cost/h发散。
5. first passage边界层：两个等权regular增量±sqrt h，初始距guard为a sqrt h、0<a<1，单步越界概率为1/2，而不是h*有界lambda。Poisson interior模型不替代触边核、首达时间、reset boundary condition或native HCSN事件语义。
6. 若p或可行动作集暗中依continuation值，固定law的barF单调性不能自动证明整个算子单调。控制可依完整状态，风险对手可依payoff，但二者角色不能交换。
7. 在全部动作上的一致误差才允许sup通过极限。仅当前选中动作的o(h)、只有经验矩或一次已保存端点，不给全控制的一致性。
8. 正插值必须先形成每个regular/jump payoff。一般sup范数o(h)误差足够；本文jump的o(1)更弱条件依赖h级质量和完整阈值证明，不能用于regular分支。
9. 对真实reset、硬budget边界、非局部比较原理、终端屏障、动作逼近、尾概率、数值根误差累计及稳定性，仍须各自给完整合同。每步近似误差eta_h要对所用一致性满足eta_h=o(h)，或另证明累计误差趋0，不能把固定数值误差当作消失。
10. learned encoder需要证明保留控制相关充分状态/完整初值，或提供已知的模型与状态误差界。此处没有证明全模态decoder、总体law识别、全NN最优或Merton式闭式策略。
11. 策略sup是对每个状态合法动作和可拼接的矩形策略类；shared-NN参数化策略类可能更小，不能据此宣称神经参数全局优化。
12. (32)是逐节点递归风险/H目标的局部极限，不是整个episode终端law一次性F0或barF的自动等价。

## 12. 与当前 R377 固定有限实验的精确关系

R377 dynamic_joint_feedback_r377 的17件源保持不动，其完整包为922896764eace636f923556fffef03c25187d256，213293 B / 750b99e260bbdeeccd2a19c5f60bf557b320778eb6aed9ea79a66f5d26769e9a。

该实验已经定义真正同情景联合next-state、整数budget和随机费用，并采用递归barF/H；全continuation盒内原F0与barF相等。但是它固定delta=1、有限horizon2、每次continue必扣1预算，并有与新h无关的正Bernoulli成功概率。它没有定义一族h→0核，所以不能把本稿称为那个固定实验的已证明连续极限。

如果未来构造h时钟模型，需真实声明：regular latent drift/diffusion、哪些prefix/budget事件以h*lambda出现、完整reset及费用、共同action域和全支撑余项。这样的新模型可以使用本稿，而原固定模型继续使用其有限DP证明；两者并存，不能通过改名把一个改成另一个。

本稿只提供完整数学说明和来源映射。没有新增科学菜单或接受任何未执行数值。既有R372 closed primitive、R376单调包络、R377有限动态源及它们的全部负结果均保持原样。
