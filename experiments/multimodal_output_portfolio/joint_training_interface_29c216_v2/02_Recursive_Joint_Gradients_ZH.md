## 5. 归一化 CE：三条偏导与耦合链

固定有限非空支持、η>0、有限 logits ℓ_i 和值 q_i，令

\[
 A=\operatorname{LSE}(\ell-\eta q),\quad
 B=\operatorname{LSE}(\ell),\quad
 C=\frac{B-A}{\eta},\quad
 \pi_i=\frac{e^{\ell_i}}{\sum_j e^{\ell_j}},\quad
 \widetilde\pi_i=\frac{e^{\ell_i-\eta q_i}}{\sum_j e^{\ell_j-\eta q_j}} .
 \tag{11}
\]

由 \(d\operatorname{LSE}(v)=\sum_i\operatorname{softmax}(v)_i\,dv_i\)：

\[
 dC=\sum_i\widetilde\pi_i\,dq_i+
 \frac1\eta\sum_i(\pi_i-\widetilde\pi_i)\,d\ell_i+
 \frac{\widetilde{\mathbb E}q-C}{\eta}\,d\eta .
 \tag{12}
\]

所以固定其他显式输入时，

\[
 C_{q_i}=\widetilde\pi_i,\qquad
 C_{\ell_i}=\frac{\pi_i-\widetilde\pi_i}{\eta},\qquad
 C_\eta=\frac{\widetilde{\mathbb E}q-C}{\eta}.
 \tag{13}
\]

另由
\(\log(\widetilde\pi_i/\pi_i)=-\eta q_i+\eta C\)，得

\[
 C_\eta=-\frac{\mathrm{KL}(\widetilde\pi\Vert\pi)}{\eta^2}\le0
 \tag{14}
\]

（仍固定 ℓ、q）。若 η 也被当作自由可优化“效用参数”，单靠降低风险厌恶就能提高 C，再次说明偏好应校准后固定。

若 \(\ell_i=\eta m_i+\log p_i^0\)，则

\[
 d\ell_i=\eta\,dm_i+m_i\,d\eta+d\log p_i^0,
\]

m 的 bar 为 \(\pi-\widetilde\pi\)，η 的总偏导除(13)外还要加
\((\pi-\widetilde\pi)\cdot m/\eta\)。m、q、prior 若共享 θ/ψ/φ，全部路径累加。特别地 m=q 时，q 的总导数为 \(\widetilde\pi+(\pi-\widetilde\pi)=\pi\)，不能只保留第一条。

归一 CE 对 q 单调、正权，固定 ℓ/η 下
\(|C(q)-C(q')|\le\|q-q'\|_\infty\)，且 \(C(q+c\mathbf1)=C(q)+c\)。证明是沿线段积分，权重非负且和为 1。该性质不等于整个 nonlinear F 的现金平移性。

训练时 π 由当前参数生成，需计算其 logit 链；做某个已实施策略的 true/approximate 值比较时，则须冻结那一个 π，不能在“真值”一侧重新用另一套 Q 计算策略。这两个问题不得混为同一个 fixed-policy 导数。

η→0 有连续极限 \(C\to\sum_i\pi_i q_i\)，但带 1/η 的实现需要独立稳定分支/误差分析。支持 mask 改变、−∞ logit、概率为零也超出上述固定有限支持微分；必须明确分支或重定义 law。实际 retained F64 logword 的双 LSE/双返回是不同于忽略归一分母的计算图，数学恒等式不能自动声明两种 F64 程序逐字相同。

## 6. 隐式 NDU 层、费用与总微分

将某一层写成

\[
 F_\nu(Y+c;\ s,u,h)=C+hr,\qquad F_y>0.
 \tag{15}
\]

C 是该层**实际指定**的 certainty/risk 聚合返回；它可以是动作 CE，也可以是两原子统计均值减 risk，不能把二者默默替换。c 是此层逆运算之后的费用。对显式独立输入求微分：

\[
 \boxed{
 dY=\frac{dC+d(hr)-F_s\,ds-F_u\,du-D_\nu F\,d\nu-F_h\,dh}{F_y}-dc
 },\quad d(hr)=h\,dr+r\,dh .
 \tag{16}
\]

若 h 固定且 F 不显含 h，去掉两项 dh，得到
\([dC+h\,dr-F_sds-F_udu-D_\nu Fd\nu]/F_y-dc\)。

所有 F 偏导都在 (Y+c;s,u,h,ν) 处取值，并固定其余显式输入。若 \(\nu=\Psi_\nu(s)\)，可以将 \(D_\nu F\,D_s\Psi_\nu\) 并入总 state 导数，也可以保持两条边分别反传；**只能选择一种计账，不能加两次或都漏掉**。已经进入 C/child Q 的费用不能再通过 c 重扣。

例如 \(F(v)=(1+\rho)v+\kappa v^3\)，则

\[
 F_y=1+\rho+3\kappa(Y+c)^2,\qquad
 F_\rho=Y+c,\qquad F_\kappa=(Y+c)^3.
\]

若 \(\rho=h\beta\)、\(\kappa=h\bar\kappa\)，h 导数还包含
\(\beta(Y+c)+\bar\kappa(Y+c)^3\)。若 risk −A R(Z) 位于 C，dC 必须包含
\(-R(Z)dA-A\nabla R(Z)\cdot dZ\)。不能在 F_s 和 dC 中重复放这项。

给定输出 cotangent λ，该层的原始 VJP 是

\[
 \bar C\!+\!=\lambda/F_y,\quad
 \bar r\!+\!=h\lambda/F_y,\quad
 \bar c\!+\!=-\lambda,\quad
 \bar s\!+\!=-(\lambda/F_y)F_s,\quad
 \bar u\!+\!=-(\lambda/F_y)F_u,\quad
 \bar\nu\!+\!=-(\lambda/F_y)D_\nu F,\quad
 \bar h\!+\!=\lambda(r-F_h)/F_y .
 \tag{17}
\]

这里 h 的直接 bar 固定其余显式输入；C、r、c、s、u、偏好若也依赖 h，再沿各自实际图累加，不在 F_h 中重复计账。其余输入通过 dC、dr、dc 的真实计算图继续反传。后置费的**直接系数是 −1**，不是 −1/F_y。若 c 同时影响状态/可行集/其他输入，则总导数还含那些独立路径；“直接系数 1”不是忽略其他成本作用。

已付 prefix cash 应留在其发生位置；不能穿过后续 cubic inverse 或逐层重复扣。根外 preparation、child-side price、event/reset cash、critic/actor fee、终端 emit 各自需要唯一账目和父子引用。H2 当前明确的 placement 是 child_W−P、C0−refine−entry0、CE−critic、root−preparation，它是一个特定 profile，并非所有连续模型的自动离散化。[E4]

## 7. 完整 child-Q adjoint：不能只训练“最后一层选择”

### 7.1 每条真实边都必须有来源

在固定有限图上，设节点 n 的实际 forward 为

\[
 a_n=\pi_\omega(s_n),\quad s_{na}=T_\theta(s_n,a,\xi_{na}),\quad
 Q_{na}=\mathcal A_\nu(s_n,a,Y_{na},s_{na},k_{na}),\quad
 Y_n=\mathcal C_\nu(\ell_n,Q_n).
 \tag{18}
\]

这只是接口记号：\(\mathcal A\) 可包含一个真实 native C0、隐式逆、费用和 terminal；不能用一段未执行的抽象 T 替代原 physical/raw/codec 路径。若同时采用 §6 的外层 F，则先将父 seed 乘 \(1/F_y\)，再沿 CE 分支传播。

对式(11)的 CE，给定 \(\bar Y_n=\lambda_n\)，

\[
 \bar Q_{na}\!+\!=\lambda_n\widetilde\pi_{na},\qquad
 \bar\ell_{na}\!+\!=\frac{\lambda_n}{\eta}
              (\pi_{na}-\widetilde\pi_{na}).
 \tag{19}
\]

然后必须逐个展开

\[
 dQ_{na}=Q_Y\,dY_{na}+Q_s\,ds_n+Q_{s'}\,ds_{na}
          +Q_a\,da+Q_\theta\,d\theta+Q_\nu\,d\nu+Q_k\,dk_{na},
 \quad
 ds_{na}=T_s\,ds_n+T_\theta\,d\theta+T_a\,da+T_\xi\,d\xi .
 \tag{20}
\]

式(20)的 Q_a 固定其余显式输入；固定枚举动作可令 da=0。若聚合器另显含 t 或 h，分别补 Q_t dt、Q_h dh；后继、费用及偏好路径不可重复计入 Q_a。

完整 generator 梯度既有“当前输出直接影响 terminal”的路径，也有“当前状态改变下一层 feature、law、actor、偏好、后续输出和费用”的路径。把 child Q 当成常数，只得到局部 policy-only 梯度，不是联合梯度。将未消费的 owner block 枚举出来并给零数组，也不证明整图 VJP 已发生；必须记录实际参数使用集合。

Context 层若也是 CE，同样应用(19)，再把每行 seed 传入该行完整图。不能先将每行普通梯度平均，再声称等于风险倾斜的 context CE 梯度。

### 7.2 raw、已激活 output 与 full physical state 是不同 cotangent

若 \(o=\tanh r\)，下游同时直接使用 r 和 o，则

\[
 \bar r_{\rm total}=\bar r_{\rm direct}
       +\operatorname{diag}(1-\tanh^2r)\,\bar o .
 \tag{21}
\]

不能给 direct raw bar 再乘一次 tanh 导数，也不能漏掉 output bar。若一个 readout tape 被四个模态共享，先合并各模态对相同 feature 的 bar，再对该 tape 执行一次 readout pullback；同一节点另有 physical carry 时，其 bar 另行相加。“一次”由实际 tape/alias 身份确定，不是要求所有不同节点只能反向一次。

目前 Joint 的 raw 混合为

\[
 r'=(1-\alpha)r+\alpha r^{\rm cand},\qquad \alpha=1-e^{-g\tau}.
\]

给定合并后 \(\bar r'\)，直接链为

\[
 \bar r=(1-\alpha)\bar r',\quad \bar r^{\rm cand}=\alpha\bar r',
 \quad \bar g=\tau e^{-g\tau}\langle\bar r',r^{\rm cand}-r\rangle,
 \quad \bar\tau=g e^{-g\tau}\langle\bar r',r^{\rm cand}-r\rangle .
 \tag{22}
\]

若 candidate 本身依赖原 r、physical state 或 g/τ，还需加其真实内部路径。原 Joint source 中四个 candidate 来自同一 parent physical/readout，raw mixing 和 readout adjoint 采用这个分账；不意味着 actor/driver/encoder 参数均已消费。[E5] 本文未重新运行其 forward 或 VJP。

### 7.3 encoder 与共享参数

若所有输入依赖 φ 只发生在 \(s_0=E_\phi(x)\)，则

\[
 \nabla_\phi J=(D_\phi E_\phi(x))^\top\lambda_0 .
 \tag{23}
\]

如果 φ 还用于后续新观测编码、prior、初始 raw 或共用 readout，应加上这些显式路径。共享 θ 在多个时间、分支或模态使用时，

\[
 \nabla_\theta J
   =\sum_{\text{实际使用位置 }v}(D_\theta F_v)^\top\bar y_v
     +\nabla_\theta J_{\rm explicit}.
 \tag{24}
\]

共享意味着累加，不能只保留最后一次，也不能对同一 aliased tape 重复反向。应保存 node ID、parent ID、owner hash、tape ID、原始输入与返回、参数切片映射及 bar 的来源。

仅保存 embedding、hard byte 或旧 owner 的任务可以验证其后段；它没有发生当前 encoder/generator forward，就不能补作相应梯度。所有训练候选必须绑定当前 owner 及完整实际前向来源。

## 8. 抽样、支持改变与 approximate actor 的边界

### 8.1 分布 score 不能遗漏，也不能和路径导数重复

对共同、固定、可微支持上的归一分布 \(P_\vartheta\)，在可交换微分与积分的条件下，

\[
 \nabla_\vartheta \mathbb E_{P_\vartheta}L_\vartheta
 =\mathbb E_{P_\vartheta}
   [\nabla_\vartheta L_\vartheta
    +L_\vartheta\nabla_\vartheta\log P_\vartheta].
 \tag{25}
\]

若轨迹概率是各节点 action law 的乘积，log path law 是各节点 log probability 的和；概率又依赖真实状态，因此状态链仍存在。使用连续噪声重参数化时应按同一概率模型推导，不可把等价的分布导数既当 score 又当重参数路径重复相加。离散动作没有天然的逐样本普通导数。

对单个明确的终端 entropic path functional，η 固定：

\[
 C_\vartheta=-\eta^{-1}\log
       \mathbb E_{P_\vartheta}e^{-\eta R_\vartheta},\qquad
 \nabla C_\vartheta
  =\mathbb E_{\widetilde P_\vartheta}[\nabla R_\vartheta]
   -\eta^{-1}\mathbb E_{\widetilde P_\vartheta}
                      [\nabla\log P_\vartheta],
 \quad
 d\widetilde P_\vartheta
 =\frac{e^{-\eta R_\vartheta}}{\mathbb E e^{-\eta R_\vartheta}}
      dP_\vartheta .
 \tag{26}
\]

Policy-only、固定 hard terminal 时可以令第一项为零；学习 generator/encoder 后不能沿用这个省略。一般 NDU 含 cubic inverse、不同层风险和后置费用，通常不能塌缩成一个终端 CE，必须按 §7 逐节点传播。式(26)不把整个 H2 重新解释为一个 path CE。

### 8.2 支持、mask、codec 与事件拓扑

有限枚举可免去 Monte Carlo 抽样误差，但须完整枚举实际支持。以下改变不受固定光滑图证明覆盖：动作允许集合改变、原零概率分支出现；EOS/argmax/round/clamp/first passage 改变控制流；预算边界改变后续动作；encoder 更新改变 observation/cache；评价数据参与模型或阈值选择。

相同有限支持上严格正 softmax 有常规导数；支持切换处需相应分段/广义导数或有限候选实际比较。硬算子几乎处处导数为零，不表示跨边界没有影响；替代梯度也不自动等于真实硬目标导数。

### 8.3 内层 actor 近似求解不能无条件用 envelope

对当前 actor 输出 \(\widehat u(\vartheta)\)，实际组合函数全导是

\[
 \frac{d}{d\vartheta}J(\vartheta,\widehat u(\vartheta))
   =J_\vartheta+J_u D_\vartheta\widehat u .
 \tag{27}
\]

仅在确切最优化、适当可微性/稳定性及约束正则性下，才可使用相应 envelope/Danskin/KKT 结论；参数依赖的可行集还会带约束乘子项。近似 actor、有限步内层求解器、shared-115 网络和固定 softmax 不满足“点态已最优”的前提。

小 value residual 不控制导数误差：函数可以幅值很小而高度振荡。若训练中 stop-gradient 穿过 actor，应明示近似规则，并用同一完整 NDU 的实际候选返回检验；不能说省略的链已由理论消除。



