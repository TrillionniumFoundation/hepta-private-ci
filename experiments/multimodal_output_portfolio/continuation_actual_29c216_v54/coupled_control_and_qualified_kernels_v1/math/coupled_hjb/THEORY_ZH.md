# 共同噪声下的联合输出控制：闭式有限例、局部 HJB 一致性与训练接口

## 0. 结论、对象与边界

本稿独立推导两件不同的事：

1. 在线性终值、两个同时生成的输出、同一二点场景下，得到完整的有限步最优份额公式，包含端点、等号和退化情况。这是该有限例的全域最优解。
2. 在条件联合噪声具有指定一、二阶矩、测试函数光滑、系数一致有界时，证明概率约束 moment-NDU 的单步局部一致性，并写出有限 reset rank 的候选 HJB/QVI。本文不证明完整 PDE 比较、边界稳定或离散方案收敛，也不证明神经参数空间全局最优。

本稿中的 \(G^+\) 是已经明确区分身份的概率约束 moment 算子，不是早期固定 paid-cubic \(J\)。冻结 c886 的全部源码、mixture 动作、费用、原实验和接受门均不修改。本稿的新联合增量模型与 c886 的随机 kernel 混合模型有不同的受控转移；不能把本稿的内点解填入 c886 的实际结果。

所有新模型执行、数值求解、训练、FD、Colab、HIA 和独立科学 reader 的 actual 均为 null。本包只形成数学证明与后续实现合同。实际有限时域/reset/budget producer 和独立 reader 由另一独立包实现，不在本文中冒认已完成。

## 1. 固定的概率约束算子

令 \(h>0,\beta\ge0\)，\(p\) 是有限归一化概率，除法仅在 \(p_i>0\) 的支持上进行。定义

\[
D_p(q)=\sum_{i:p_i>0}\frac{(q_i-p_i)^2}{p_i},\qquad
\mathcal Q_{p,h,\beta}
=\{q\ge0:\ \mathbf1^\top q=1,\ q\ll p,\ D_p(q)\le\beta^2h\},
\]

\[
G^+_{p,h,\beta}(v)
=\min_{q\in\mathcal Q_{p,h,\beta}}
\left\{q^\top v+h\left[\beta-\sqrt{\beta^2-D_p(q)/h}\right]\right\}.
\tag{1.1}
\]

当 \(\beta=0\)，它就是 \(p^\top v\)。对 \(\beta>0\)，去掉 \(q\ge0\) 后的唯一最优解为

\[
q_i^0=p_i\left[1-\frac{\beta(v_i-\bar v)}
{\sqrt{1+\operatorname{Var}_p(v)/h}}\right],
\qquad
G^0(v)=\bar v-h\beta
\left[\sqrt{1+\operatorname{Var}_p(v)/h}-1\right].
\tag{1.2}
\]

若 \(q^0\ge0\)，则 \(G^+=G^0\)。以下两段证明各自核实这个条件，不把未约束的负权重当作概率。

算子 \(G^+\) 对值向量单调、现金平移不变、sup-norm 1-Lipschitz；其最优 \(q^*\) 对有限 \(v\) 唯一，值导数为 \(D_vG^+=q^*\)。这些是 (1.1) 的性质，不是对任意旧实现删除单调门的许可。

## 2. 两个同时输出的精确有限步问题

### 2.1 模型与费用

取同一个 \(\eta\in\{-1,+1\}\)，各以 \(1/2\) 发生：

\[
\Delta X_1=h\mu_1+\sqrt h\,\sigma_1\eta,\qquad
\Delta X_2=h\mu_2-\sqrt h\,\sigma_2\eta.
\]

对 \(a\in[0,1]\)，两个输出在同一场景中同时进入组合：

\[
Y_a=w+a\Delta X_1+(1-a)\Delta X_2.
\]

费用为 \(h c(a)\)，其中 \(c(a)=a c_1+(1-a)c_2\)。这里 \(w\) 与各输出已经处于一个事先固定的共同效用标度；真实文字、音频、图像、视频质量并不天然线性可加，接入实际生成系统时必须独立定义并验证这个 readout 假设。

假设 \(h>0,\ \beta\ge0,\ \sigma_1,\sigma_2\ge0\)，并令

\[
C=\sigma_1+\sigma_2,\quad
\delta(a)=Ca-\sigma_2,\quad
d_2=\mu_2-c_2,\quad
k=(\mu_1-c_1)-(\mu_2-c_2).
\]

当 \(\beta>0\) 时采用充分条件 \(\beta^2h<1\)。该条件足以覆盖整个 \(a\in[0,1]\)，不是仅在候选点检查。

### 命题 2.1：完整支持与精确目标

\[
\boxed{
G^+(Y_a)-h c(a)=w+hH(a),\qquad
H(a)=d_2+ka-\beta\left[\sqrt{1+\delta(a)^2}-1\right].
}
\tag{2.1}
\]

证明：场景均值为
\(m=w+h[a\mu_1+(1-a)\mu_2]\)，两个中心化值为
\(\pm\sqrt h\,\delta(a)\)，方差为 \(h\delta(a)^2\)。故

\[
q_\pm^0=\frac12
\left[1\mp
\frac{\beta\sqrt h\,\delta(a)}{\sqrt{1+\delta(a)^2}}\right].
\]

由于
\[
\frac{\beta\sqrt h\,|\delta(a)|}{\sqrt{1+\delta(a)^2}}
\le\beta\sqrt h<1,
\]
两个权重都严格正；当 \(\delta=0\) 时偏离项恰为零。于是 (1.2) 等于 (1.1)，代入均值、方差并扣除完整固定费用即得 (2.1)。\(\beta=0\) 的等式直接由期望成立。

费用既没有因选择内点而调低，也没有在验证后重定偏好。相关性来自同一 \(\eta\)：两路增量协方差为 \(-h\sigma_1\sigma_2\)。若改为独立噪声，组合方差及本解都会改变。

### 2.2 完整最优份额，包括边界

先设 \(\beta>0,C>0\)。直接求导：

\[
H'(a)=k-\frac{\beta C\delta(a)}
{\sqrt{1+\delta(a)^2}},
\qquad
\boxed{H''(a)=
-\frac{\beta C^2}{(1+\delta(a)^2)^{3/2}}<0.}
\tag{2.2}
\]

因此 \(H\) 在整个紧区间严格凹，唯一最大点存在。定义

\[
k_L=-\frac{\beta C\sigma_2}{\sqrt{1+\sigma_2^2}},
\qquad
k_R=\frac{\beta C\sigma_1}{\sqrt{1+\sigma_1^2}}.
\]

完整分类为

\[
a^*=
\begin{cases}
0,&k\le k_L,\\
1,&k\ge k_R,\\
\dfrac{\sigma_2+\delta^*}{C},&k_L<k<k_R,
\end{cases}
\qquad
\delta^*=\frac{k}{\sqrt{\beta^2C^2-k^2}}.
\tag{2.3}
\]

端点证明：\(H'(0)=k-k_L\)，\(H'(1)=k-k_R\)，且 \(H'\) 严格递减。若 \(H'(0)\le0\)，任何 \(a>0\) 的函数值严格小于 \(H(0)\)；等号时仍由后续导数严格为负得到唯一最大点 \(0\)。右端同理。不能把等号端点记为内部最优。

内点证明：严格不等式保证 \(H'(0)>0>H'(1)\)，因此只有一个根，且在 \((0,1)\)。又有 \(|k|<\beta C\)，所以 \(\beta^2C^2-k^2>0\)。从
\(k=\beta C\delta/\sqrt{1+\delta^2}\) 保留符号后平方，得到 (2.3)。严格端点导数条件同时保证 \(-\sigma_2<\delta^*<\sigma_1\)，故所得份额严格可行。不得先开方一个非正分母再用 clip 掩盖条件错误。

退化情况：

- \(\beta=0\)：\(H=d_2+ka\)。\(k<0\) 选 \(0\)，\(k>0\) 选 \(1\)，\(k=0\) 则所有份额并列。
- \(C=0\)：在非负波动假设下 \(\sigma_1=\sigma_2=0\)，风险项为零，同上。
- \(\sigma_1=0\) 或 \(\sigma_2=0\)、但 \(C>0\)：(2.2)–(2.3)仍适用，某一端阈值可能为零。
- 若允许有符号 \(\sigma_i\)、负风险系数、份额不在 \([0,1]\)，本节的分类合同不适用；必须另行写清可行域和相关结构。

严格凹性证明的是这个给定线性终值有限例的份额最优，不是一般 decoder、一般多阶段神经策略或共享参数的全局解。共同严格递增的 \(F_h^{-1}\) 作用于所有 flow 候选时保留本节 flow 内的排序；Stop/reset 与 flow 的比较仍须另算完整目标。

### 2.3 精确可检验的两个纸面实例

令 \(h=1/4,\beta=1/2,\sigma_1=\sigma_2=1,c_1=c_2=1/20,w=-1\)。

零净均值、纯对冲：取 \(\mu_1=\mu_2=1/20\)。唯一 flow 最优为 \(a=1/2\)，净值恰为 \(w\)，两纯端点均较差。若 Stop 也为 \(w\)，严格改进接受门应为 HOLD。内点分散不保证胜过不调用生成器。

不等净均值：取 \(\mu_1=13/20,\mu_2=1/20\)，则 \(k=3/5\)：

\[
\delta^*=3/4,\quad a^*=7/8,\quad H(a^*)=2/5.
\]

右端 \(H(1)=11/10-\sqrt2/2\)，故
\(H(a^*)-H(1)=\sqrt2/2-7/10>0\)，严格性只需
\(2>(7/5)^2\)。左端更低。该例的 paid 值为 \(-9/10>-1\)，可严格胜过预先固定的 Stop。以上是代数证明，未作为任何新 actual 运行。

## 3. 为什么随机 kernel 混合不等于这种分散配置

固定 continuation 向量 \(v\) 时，概率约束算子关于基准概率 \(p\) 凸：

\[
G^+_{\sum_m a_mK_m}(v)
\le\sum_m a_mG^+_{K_m}(v).
\tag{3.1}
\]

一个证明是使用与 \(p\) 无关的单调包络
\(G^+_p(v)=\max_{\min(v)\mathbf1\le z\le v}G^0_p(z)\)；
对固定 \(z\)，均值线性、方差对 \(p\) 凹，故负平方根风险表达式对 \(p\) 凸，再取同域上确界。

因此，若费用线性、所有纯顶点都合法、各动作共用 \(h,\beta,F_h\)，则随机 kernel mixture 的一个 flow 候选必被某个纯顶点支配。对具有矩形逐状态可行动作和有限 reset rank 的 Bellman 系统，可逐层保留全部顶点而不改变最优值。共享神经 actor 的非矩形参数约束不自动满足这个前提。

本节核对了独立新定理的完整证明；它不要求删除 c886 的六个混合格点。那些格点确实改变 joint law，也仍然可以用于固定策略训练/FD，但并不证明 Merton 式内部同时分散。

本稿第2节则固定场景概率，改变同一场景中的组合值：
\(aX_1(\eta)+(1-a)X_2(\eta)\)。方差包含实际交叉协方差，因而可严格内部最优。

取同一有限有界场景 \(\xi\)，满足 \(E\xi=0\)、\(E\xi\xi^\top=I\)。四路线性共同场景的对应有限例为
\[
Y_a=w+h\sum_m a_m\mu_m+\sqrt h
\left(\sum_m a_m s_m\right)^\top\xi,\qquad a\in\Delta_4.
\]
在已证完整支持时，
\[
H(a)=\sum_m a_m(\mu_m-c_m)
-\beta\left(\sqrt{1+\|Sa\|^2}-1\right),
\quad S=[s_1,\ldots,s_4].
\]
其 Hessian 为
\[
-\beta S^\top
\left[\frac{I}{\sqrt{1+\|Sa\|^2}}
-\frac{(Sa)(Sa)^\top}{(1+\|Sa\|^2)^{3/2}}\right]S\preceq0.
\tag{3.2}
\]
括号内正定；在单纯形切向上是否严格凹还取决于 \(S\) 是否有零方向。对超过二点的噪声不能仅由 \(\beta^2h<1\) 推出完整支持，应逐项使用第5节的振幅条件或直接检查 \(q^0\)。一般神经生成状态和非线性质量读数不满足这个线性终值例的凹性合同。

## 4. 真实联合状态、可行动作与非预见性

采用状态
\[
s=(z^{\rm text},z^{\rm audio},z^{\rm image},z^{\rm video},
m_{\rm cell},B,P).
\]

其中 \(B\) 为剩余资源预算，\(P\) 为已提交前缀及必要的承诺记录。需要额外包含影响未来 law、费用或最终质量的历史摘要、共享噪声状态、目标盲的缓存与版本。若这个状态尚不是充分统计量，应使用完整必要历史或 belief state；encoder 维度小、训练 loss 小都不证明充分性。

一次控制至少包含：

- 实际份额 \(\alpha\in\Delta_4\)，进入各路共同执行的 drift/diffusion 或真实有代价动作；
- 路由选择及其可行 mask；
- flow/Stop/commit-reset 类别、剩余 rank 和完整收费规则；
- 对共同条件场景的全部输出变换，不能为每个 modality 私下重新抽一个不一致的场景。

以下扩散表达式只作用于状态的连续坐标 \(x=(z^{1:4},m_{\rm cell},B,\ldots)\)，在一个固定离散前缀/路由 regime 内：

\[
x_i'=x+h b_u(t,s)+\sqrt h\,\Sigma_u(t,s)\xi_i,\qquad
P_i'=P.
\tag{4.1}
\]

前缀 append、token commit、离散 codec 和不可逆发布没有自然的“加上 \(\sqrt h\)”语义，应进入第7节的干预映射。允许路由本身是离散动作不影响对连续坐标测试函数的局部推导，但必须在相同邻域中有一致的系数界。

在实际滤过 \(\mathcal F_t\) 下，控制 \(u\) 必须 \(\mathcal F_t\)-可测，条件场景满足
\[
\sum_i p_i\xi_i=0,\qquad
\sum_i p_i\xi_i\xi_i^\top=I,\qquad
\|\xi_i\|\le L_\xi.
\tag{4.2}
\]
这些是给定当前状态/必要历史和实际控制后的联合条件矩。不同噪声各自与输入边际独立，不能替代整个共享外生系统的联合条件 law；为了分析而条件化完整未来外生路径，也不赋予 actor 未来信息。

预算 flow 可取 \(b_B=-\kappa_u,\ \Sigma_B=0,\ \kappa_u\ge0\)，并要求每个实际分支预算非负。离散提交另有资源扣除和固定费用。资源预算扣除与效用中的费用可以同时存在，但二者的单位、映射和是否相同必须事先写清，不能漏扣、重复扣费或后验变更费率。

## 5. 扩散节点下 \(G^+=G^0\) 的统一小步条件

固定一个离散 regime 和连续状态的紧集，其扩大邻域包含以下所有线段。令
\[
v_i=\phi(t+h,x+h b_u+\sqrt h\,\Sigma_u\xi_i,P).
\]

假设 \(\phi\in C^{2,3}\)，本文明确使用的导数界为
\[
|\phi|\le M_0,\quad |\phi_t|\le M_t,\quad
|\phi_{tt}|\le M_{tt},\quad
\|D_x\phi_t\|\le M_{tx},
\]
\[
\|D_x\phi\|\le M_1,\quad
\|D_x^2\phi\|\le M_2,\quad
\|D_x^3\phi\|\le M_3.
\]
范数采用相容 Euclidean/operator 范数。系数界对所有实际可行动作和考察点一致：
\[
\|b_u\|\le B_*,\quad\|\Sigma_u\|\le S_*,\quad
0\le\beta_u\le\beta_*.
\]

对同一动作，两分支有相同的 drift，因此

\[
\boxed{
\operatorname{osc}(v)
\le2 M_1 S_*L_\xi\sqrt h.
}
\tag{5.1}
\]

证明是对 \(\phi(t+h,\cdot,P)\) 使用线段上的均值定理：
\(\|x_i'-x_j'\|
\le\sqrt h\|\Sigma_u\|\|\xi_i-\xi_j\|
\le2S_*L_\xi\sqrt h\)。该界没有遗漏额外 drift 差，因为这里比较的是同一 \(u\) 的分支，而非两个不同动作。

令 \(K_{\rm osc}=2\beta_*M_1S_*L_\xi\)。取 \(h\le1\)，并且当 \(K_{\rm osc}>0\) 时取
\(K_{\rm osc}\sqrt h\le1/2\)。由 \(|v_i-\bar v|\le\operatorname{osc}(v)\) 和分母至少为1，

\[
q_i^0
=p_i\left[1-\frac{\beta_u(v_i-\bar v)}
{\sqrt{1+\operatorname{Var}_p(v)/h}}\right]
\ge\frac12p_i.
\tag{5.2}
\]

所以所有 \(p_i>0\) 的分量最终严格正；零概率分量仍为零。于是对全部考察动作一致有 \(G^+=G^0\)。不需要统一 \(p_{\min}\) 来证明这个结论，但没有 \(p_{\min}>0\) 就不能声称 \(q_i\) 有统一正的绝对下界。若 \(K_{\rm osc}=0\)，无须额外缩小 \(h\)。

(5.1)–(5.2) 不覆盖固定大小跳跃、不光滑测试函数、不同分支采用不同未入状态 drift，或不随 \(h\) 收敛的 codec 误差。

## 6. 显式余项阶与隐式效用左端

### 定理 6.1：统一 \(O(\sqrt h)\) 局部生成元

在第4–5节的条件下，令 \(Q=\|\Sigma_u^\top D_x\phi\|^2\)。则

\[
\begin{aligned}
\frac{G^+_{p,h,\beta_u}(v)-\phi(t,x,P)}h
={}&\phi_t+b_u^\top D_x\phi
+\frac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D_x^2\phi)\\
&-\beta_u\left(\sqrt{1+Q}-1\right)
+O(\sqrt h),
\end{aligned}
\tag{6.1}
\]
误差对上述全部动作一致。

下面给出可审的常数，避免只写形式 Taylor。置
\[
D_*=B_*+S_*L_\xi,\qquad A_*=M_1S_*L_\xi,
\]
\[
E_*=M_1B_*+\tfrac12M_2D_*^2+M_t,
\]
\[
K_m=\tfrac12M_2B_*^2+\tfrac16M_3D_*^3
+M_{tx}D_*+\tfrac12M_{tt},
\quad K_v=2A_*E_*+E_*^2.
\]

均值：记 \(d_i=hb_u+\sqrt h\,\Sigma_u\xi_i\)。先对空间作二阶 Taylor，再对时间作一阶 Taylor。余项满足
\[
|R_i|\le\tfrac16M_3\|d_i\|^3
+hM_{tx}\|d_i\|+\tfrac12M_{tt}h^2.
\]
由 \(\|d_i\|\le D_*\sqrt h\)、(4.2)，
\[
\left|
\bar v-\phi-h\left(\phi_t+b_u^\top D\phi+
\tfrac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D^2\phi)\right)
\right|\le K_m h^{3/2}.
\tag{6.2}
\]
其中 drift 二次项 \(\frac12h^2 b_u^\top D^2\phi b_u\) 已包含在 \(K_m\)，并未丢掉。所有 \(h^2\) 项用 \(h\le1\) 归入 \(h^{3/2}\)。

方差：写
\(v_i=\phi+\sqrt h\,a_i+e_i\)，
\(a_i=D\phi^\top\Sigma_u\xi_i\)。
一阶空间展开和时间界给出 \(|e_i|\le E_*h\)；
\(E_pa=0,\ E_pa^2=Q,\ |a_i|\le A_*\)。因而
\[
\frac{\operatorname{Var}_p(v)}h
=Q+\frac{2\operatorname{Cov}_p(a,e)}{\sqrt h}
+\frac{\operatorname{Var}_p(e)}h,
\]
\[
\left|\frac{\operatorname{Var}_p(v)}h-Q\right|
\le2A_*E_*\sqrt h+E_*^2h\le K_v\sqrt h.
\tag{6.3}
\]
这里使用 \(E_pa=0\)，所以
\(|\operatorname{Cov}(a,e)|=|E(ae)|\le A_*E_*h\)；
同时 \(\operatorname{Var}(e)\le E(e^2)\le E_*^2h^2\)。
没有用两个端点割线或单点梯度替代统一界。

函数 \(r\mapsto\sqrt{1+r}\) 在 \(r\ge0\) 上 Lipschitz 常数不超过 \(1/2\)。结合完整支持等式、(6.2)–(6.3)，(6.1) 中误差绝对值至多
\[
\boxed{(K_m+\tfrac12\beta_*K_v)\sqrt h.}
\tag{6.4}
\]

### 定理 6.2：加入 \(F_h^{-1}\)

固定 \(\rho>|\lambda|\)，允许 \(\lambda\) 为任意实数，定义

\[
F_h(y)=(1+h\rho)y+h\lambda\log\cosh y
=y+h f(y),\quad f(y)=\rho y+\lambda\log\cosh y.
\]

其导数满足
\[
F_h'(y)\ge1+h(\rho-|\lambda|)>0,
\]
且两端趋于 \(\pm\infty\)，故反函数全局存在，Lipschitz 常数为
\(\gamma_h=[1+h(\rho-|\lambda|)]^{-1}\)。

冻结 flow 合同为
\[
(\mathcal T_h^u\phi)(t,s)
=F_h^{-1}\left(
G^+_{p,h,\beta_u}
\big((\phi(t+h,s_i'))_i\big)+h r_u
\right),
\qquad |r_u|\le R_*.
\tag{6.5}
\]
完整 running fee 已计入 \(r_u\)，此处不得再额外减一次。

由 (6.1)，记其右端不含误差的部分为 \(\mathcal A_u\phi\)。反函数保序及 Lipschitz 性给出
\(|\mathcal T_h^u\phi-\phi|\le hD_F\)，其中可取
\[
D_F=\sup_u|\mathcal A_u\phi|+R_*+
\sup_{|y|\le M_0}|f(y)|+K_m+\tfrac12\beta_*K_v.
\]
这里所有 sup 同样覆盖被考察的时空紧集；一致有界性使 \(D_F\) 有限。于是 \(f\) 的 Lipschitz 常数 \(\rho+|\lambda|\) 给出
\[
\boxed{
\frac{\mathcal T_h^u\phi-\phi}h
=\phi_t+b_u^\top D\phi+
\tfrac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D^2\phi)
-\beta_u(\sqrt{1+\|\Sigma_u^\top D\phi\|^2}-1)
+r_u-\rho\phi-\lambda\log\cosh\phi
+O(\sqrt h).
}
\tag{6.6}
\]
具体余项界可取 (6.4) 加上
\((\rho+|\lambda|)D_Fh\)。证明只需把
\(\mathcal T_h^u\phi+h f(\mathcal T_h^u\phi)
=G^+(v)+hr_u\)
减去 \(\phi+h f(\phi)\)，并使用上述距离界。

这解释了为何左端必须随 \(h\) 缩放。原先每步固定的
\(17y/16+y^3/32\) 不具有 \(h\to0\) 零步恒等性质，不能不改合同就用本定理细分时间。\(G^+\) 现金平移不变也不意味着 \(F_h^{-1}\circ G^+\) 现金平移不变。

## 7. Stop、有限 rank 干预与候选 QVI

设最多剩余 \(k=0,\ldots,K\) 次零时长干预。一次合法 reset/commit 采用事先定义的确定性映射 \(\Gamma_a(s)\)，扣除已声明资源并将 rank 降为 \(k-1\)，费用 \(c^{\rm imp}(t,s,a)\ge0\)：

\[
\mathcal M_k V_{k-1}(t,s)
=\sup_{a\in\mathcal A_k^{\rm imp}(t,s)}
\{V_{k-1}(t,\Gamma_a(s))-c^{\rm imp}(t,s,a)\}.
\tag{7.1}
\]

空集合取 \(-\infty\)。这里不添加 flow 时间折扣；若 reset 自身有随机 law，必须另行定义其条件聚合器，不能把含 \(1/h\) 的公式直接代入 \(h=0\)。固定调用费用属于此干预算子或明确的离散阶段，而不是未经缩放的连续 running fee。

离散动态规划候选为
\[
V_k^h(t,s)=\max\left\{
g_k(t,s),\
\mathcal M_kV_{k-1}^h(t,s),\
\sup_{u\in\mathcal U_h(t,s)}
(\mathcal T_h^u V_k^h)(t,s)
\right\}.
\tag{7.2}
\]
(6.5) 已把下一层时间设为 \(t+h\)；(7.2) 不再次前进时间。

其零集等价于把最后一项差值除以正数 \(h\)，而不缩放两个障碍差值。因此 (6.6) 给出的候选 QVI 为

\[
\boxed{
\max\left\{
g_k-V_k,\quad
\mathcal M_kV_{k-1}-V_k,\quad
\partial_tV_k+
\sup_{u\in\mathcal U(t,s)}
\left[
b_u^\top DV_k+
\tfrac12\operatorname{tr}(\Sigma_u\Sigma_u^\top D^2V_k)
-\beta_u\bigl(\sqrt{1+\|\Sigma_u^\top DV_k\|^2}-1\bigr)
+r_u-\rho V_k-\lambda\log\cosh V_k
\right]
\right\}=0.
}
\tag{7.3}
\]

本稿主合同：终点禁止再 reset。
在 \(t=T\)，所有 rank 均为 \(V_k(T,s)=g_T(s)\)，无 flow、无 terminal reset。若另一个任务允许终点瞬时提交，必须改成独立合同
\(V_0(T)=g_T\)、\(V_k(T)=\max\{g_T,\mathcal M_kV_{k-1}(T)\}\)；
它和主合同可能有不同终值，不能混用。

在预算边界，所有 flow 分支和干预目的地必须合法。内部紧集上的一致性不能自动延伸到 \(B=0\)；若 \(\mathcal U_h\) 随 \(h\) 变化，还需要它与极限可行动作集的近似条件。直接 clip 预算或前缀会改变转移，应单独列入边界方案。

有限 rank 阻止零时长 reset 无限串联，但仍不替代每层连续控制的适定性、可测选择、Stop 首次接触取得性或 PDE 比较定理。共享 \(\theta\) 的策略类通常不是逐状态可拼接的矩形类；全控制 Bellman 值可以是训练 oracle/上界，不能直接标成一个未实现的 shared-actor 值。

## 8. 尚未闭合的连续定理条件

本文完整证明的是流算子的局部一致性。将它升级为真正连续控制解或数值收敛结论，至少还需要逐项建立：

1. 条件联合 law、状态/encoder 充分性和闭环非预见性；在实际数据 law 下验证，而非用合成 law 自证。
2. 连续动力学的存在、唯一性或适当的弱解合同，控制可测性及每条路径的预算/域可行性。
3. 各层 obstacle、reset 映射、边界和终值的兼容性，以及相应退化 PDE/QVI 的比较原理。
4. 全域稳定与值域界、合法动作离散化、单调插值以及网格/时间共同极限。
5. 硬解码、离散提交和固定大跳跃的独立合同；它们未满足 \(O(\sqrt h)\) 小增量条件。
6. 机器误差相对于 \(h\) 的尺度。若每步值误差只知 \(\epsilon_h\)，由 \(G^+\) 的 1-Lipschitz 性，生成元误差可达 \(\gamma_h\epsilon_h/h\)。仅固定字长误差很小并不证明随 \(h\to0\) 一致；一般需要 \(\epsilon_h=o(h)\) 或更精细的已证明弱误差。
7. 可部署 shared actor 的表示/拟合误差，以及其自身 lower-rank 值；不能以全策略 Bellman oracle 代替部署策略。

两个直接反例说明缩放不是形式问题：

- 若每次 flow 都收固定费用 \(P>0\)，则每单位时间费用项为 \(P/h\)，随 \(h\to0\) 发散。它应保持离散调用或进入有限干预 QVI。
- 若保持 \(\Delta X=\pm c\) 的固定二点增量、\(c\ne0,\beta>0\)，取线性测试函数和零漂移，则
\((G^+(\pm c)-0)/h=-\beta(\sqrt{1+c^2/h}-1)\to-\infty\)
（足够小 \(h\) 时旧权重确实为正）。它不是本稿有限扩散生成元。稀有跳跃需独立概率/时间缩放和非局部算子；不能把固定两事件换名为 Brownian 增量。

## 9. 训练接口：状态路径项、law 项与硬边界

### 9.1 固定 law 的局部路径导数

令 \(z_i(\theta)\) 是第4节的真实下一状态，\(v_i(\theta)=V_\theta(t+h,z_i(\theta))\)。在固定正概率支持、相关函数可微的邻域，固定 \(p,h,\beta\) 时

\[
\boxed{
\partial_\theta G^+(v(\theta))
=\sum_i q_i^*
\left[
(\partial_\theta V_\theta)(t+h,z_i)
+D_zV_\theta(t+h,z_i)\,\partial_\theta z_i
\right].
}
\tag{9.1}
\]

这是唯一最优概率的包络导数；不额外重复计算 \(\partial_\theta q^*\) 项。完整支持时 \(q^*\) 为 (1.2)，否则必须用实际概率约束解。对于固定离散 route/commit，\(\partial_\theta z_i\) 只在所声明的连续参数域中定义。若连续份额 \(u_\theta\) 也训练，其作用经实际 \(z_i(u_\theta,\theta)\) 和 \(r_u,p_u\) 的链式导数计入一次。

### 9.2 law 也训练时不能只保留 \(q\)

若 \(p_i=p_i(\theta)>0\)，\(\sum_i\partial_\theta p_i=0\)，还要加入

\[
\sum_i g_i\,\partial_\theta p_i.
\tag{9.2}
\]

完整支持时可取
\[
g_i=v_i-\frac{\beta(v_i-\bar v)^2}
{2\sqrt{1+\operatorname{Var}_p(v)/h}}.
\]
一般 active set 下，令 \(w_i=\min(v_i,\vartheta)\) 为正确 KKT 截断值，使用相同公式但把 \(v,\bar v\) 替为 \(w,\bar w\)。当 \(\beta>0\) 时也可使用等价切向代表
\[
g_i^{\rm dual}=-\frac{(q_i^*)^2}{2p_i^2t_*},\qquad
t_*=\sqrt{\beta^2-D_p(q^*)/h}>0.
\]
不同代表仅相差共同常数。对 softmax logits，
\[
\partial_\theta G^+\big|_{\rm law}
=\sum_i p_i(g_i-\bar g)\partial_\theta\ell_i,\quad
\bar g=\sum_i p_i g_i.
\tag{9.3}
\]

完整支持下的 (9.2) 可直接验证：在 \(\sum_i\dot p_i=0\) 的切向上，
\(\dot{\bar v}=\sum_i\dot p_i v_i\)，
\(\dot{\operatorname{Var}}=\sum_i\dot p_i(v_i-\bar v)^2\)；
风险项对方差的导数为
\(\beta/[2\sqrt{1+\operatorname{Var}/h}]\)。
一般支持时则使用正确 KKT 解的包络导数，不能继续使用未截断负权重的旧式。

因此 \(q_i^*=0\) 不蕴含该类别的 logit 梯度为零；生成概率的导数不能冒充 continuation 的 \(q\) 导数。

对固定效用参数的 flow 备份，完整局部导数为
\[
\partial_\theta\mathcal T_h^u
=\frac{
\sum_iq_i^*[(\partial_\theta V)(z_i)+DV(z_i)\partial_\theta z_i]
+\sum_i g_i\partial_\theta p_i
+h\partial_\theta r_u
}{F_h'(\mathcal T_h^u)}.
\tag{9.4}
\]
费用若依赖动作/参数，其导数计入 \(r_u\)；不能为了增加梯度收益而改变收费合同。reset 行使用真实目的地的 lower-rank 导数、映射导数和费用导数，且无额外 flow 折扣。共享 \(\theta\) 在全部状态、模态和 rank 的贡献必须聚合到同一 owner；有限 DAG 可逆拓扑传播，含同层 flow 循环则使用已证明的固定策略敏感度/伴随线性系统。

### 9.3 条件与接受门

- 值路径必须可微。硬 decoder、argmax、support 开启/关闭、Stop/flow/reset 切换不保证普通链式导数存在；固定 active policy 下的导数与重新选择最优策略后的导数不同。
- \(G^+\) 对值的唯一最优概率可以支持更广的包络导数，但这不自动使硬 codec 或离散路径可微。训练 law 的切向式需要固定正支持邻域；边界应另做方向导数或离散候选检验。
- score-function 需要可微的真实概率 law、正确条件值和完整 recursive adjoint。直接把普通终端 REINFORCE 套进非线性 NDU，会漏掉 (9.1)–(9.4) 的非线性和跨层关系。
- critic 近似误差、encoder 抽象误差和 law 误差须进入有效值界。没有这些界时，FD 吻合只是一项对照，不能宣称严格全局目标改善。
- 候选和旧策略必须对同一参考输入、同一完整硬质量、费用、Stop 和递归目标比较。只有新部署值下界严格高于旧部署值上界才接受；若要声称控制最优值也改善，需超过旧最优值上界或包含旧策略最优性缺口。否则 HOLD。

### 9.4 三种初始输入合同

1. 确定 encoder：\(z_0=E_\theta(x)\)，目标为 \(V_\theta(t_0,z_0)\)，导数含 \(D V\,\partial_\theta E_\theta\)。
2. 明确规定的外层初态期望：\(J=\sum_i\nu_{\theta,i}V_{\theta,i}\)，导数为 \(\sum_i\nu_i\partial_\theta V_i+\sum_iV_i\partial_\theta\nu_i\)。c886 使用的是这种定义内的合成 \(\nu\)。
3. encoder 的随机性属于内部递归风险：必须事先定义初始聚合器，例如带明确参数的 \(G^+_{\nu,h_{\rm enc},\beta_{\rm enc}}(V)\)，若需要时间折扣再明确相应 \(F\)。它的权重和 law 导数按 (9.1)–(9.3) 计算，通常不等于外层期望。不能事后把 \(h_{\rm enc}\) 当作已确定的物理耗时或把 \(h=0\) 代入含除法的公式。

## 10. HIA 的具体用途与当前证据界限

HIA 可用于已经固定语义、输入范围和预算的内核：精确支持判定、有限 joint 场景的共享参数读取、数值区间/有界开方、预算与合法动作 mask、VJP 汇总和不可重用的状态/输出承诺。

每个新内核仍需要自己完整的 ABI、溢出/舍入界、源与 native 字节绑定、reference 对照及资源关闭合同。现有 support2 原生通过记录只覆盖其已声明的两状态支持掩码问题和有限实际 workload；它不直接实现本稿的 \(G^+\) 值、连续 HJB、四路 joint dynamics、hard decoder、encoder 训练或完整伴随。

通用状态生成器、真实多模态联合 law、完整 QVI 求解器和共享神经训练仍为后续实现。不能把文稿、源码冻结或有限例成功互相替代。独立后继可先用本稿的闭式线性有限例作为核对对象，再实现真正 finite-horizon 的状态/预算/reset 图；该图的实际输出及 reader 仍需自己的完整资格。

## 11. 已完整静读并保全的来源

以下材料以完整原字和 SHA 保存在本包 provenance 中：

- 概率约束算子原定义、KKT、单调包络：GPLUS_THEORY.original.md。
- 生成 law 切向导数与跨 rank 伴随：TRAINING_ADJOINT_THEORY.original.md。
- 随机 kernel mixture 顶点化与共同场景区别：MIXTURE_VERTEX_THEOREM.original.md。
- c886 原数学实现和冻结 manifest：只读定位其身份，不执行、不修改。

正文第2、5、6节给出独立推导与显式余项。来源文件不授予新执行权限，来源已有 actual 也不填入本包的新 actual。



