# 共享静态漂移 HCSN 的局部耦合伴随接口

状态：纯推导与静态接口稿；没有新科学运行、候选导入、真实观察来源或 owner 执行。本文绑定原模型和来源身份，给出局部条件性数学接口，不把尚未求解的全局价值场当成已有解析解。

## 0. 继承与新增范围

仓内已经区分标量价值 BSDE 与 SMP 伴随量，已经推导噪声—控制费用匹配条件，也明确了随机首达和 reset 需要额外边界处理。[S1–S3] 共享静态漂移的准确后验、后验方向与物理动作的匹配障碍，以及可达坐标 K 的控制依赖也已有专项推导和独立审阅。[S4–S6]

本文只将这些结果落实成当前同一模型的局部耦合梯度系统：保留原物理动作、原 CountPotential 及活动能量、原绝对终点和观察滤过；输出 n+1 维伴随 P、相应矩阵 Q，以及另一个 n 维标量价值创新系数 Z。这里的有界反馈使用有界问题自身的真实价值，不能把无界解析价值截断后改名为有界最优价值。

## 1. 同一模型、概率律与原目标

隐藏环境 Θ∈{0,1} 在整段物理时间内固定，共享于全部 cell。环境只改变 β_iθ；D_i>0、reset 位置 a_i>0、确定不应期 r_i>0 与动作上限 U_i≥0 在环境间相同。所有实际活动位置、活动/不应期相位、年龄、首达事件、实际动作及其时间均可观察。策略只能适应这份实际观察滤过 G，不能读取 Θ。共同环境下的 cell 在条件于 Θ 和确定常值动作时可独立；一般观察适应反馈下不能使用该独立性。

记 Q^u 为给定原先验、实际策略 u、原 reset/年龄规则所诱导的观察路径律。以下条件期望、创新 Brownian 运动与最优性均指各自实际 Q^u，不混用被动律或已知环境律。后验为

\[
p_t=Q^u(\Theta=1\mid\mathcal G_t),\quad
q(p)=p(1-p),\quad
\Delta_i=\beta_{i1}-\beta_{i0},\quad
\bar\beta_i(p)=\beta_{i0}+p\Delta_i,\quad \sigma_i=\sqrt{2D_i}.
\tag{1.1}
\]

真实观察合同与准确过滤来自 [S4]：累计连续位移减去实际动作积分形成 S_i；A_i 只累计活动时间。已知 reset 跳跃与不应期不得计入连续位移或信息时钟。完整路径首达截停已经包含在过滤中；不额外漏记生存信息，也不重复增加一次命中 Bayes 因子。

在一个全部活动、没有事件的开域内，分离状态 Y=(X_1,…,X_n,p) 的创新表示为

\[
\begin{aligned}
dX_i&=(u_i-\bar\beta_i(p))\,dt+\sigma_i\,dI_i,\\
dp&=\sum_{i=1}^n\gamma_i(p)\,dI_i,\qquad
\gamma_i(p)=-\frac{q(p)\Delta_i}{\sigma_i}.
\end{aligned}
\tag{1.2}
\]

I 是实际 Q^u 下、该活动模式中的观察创新 Brownian 运动。动作已在过滤中扣除，所以 dp 没有独立可选的控制漂移；它仍通过未来实际路径和信息状态与控制耦合。

定义

\[
B=\begin{pmatrix}I_n\\0\end{pmatrix},\quad
\Sigma(p)=\begin{pmatrix}\operatorname{diag}(\sigma_i)\\
\gamma(p)^\top\end{pmatrix},\quad
b(y,u)=\begin{pmatrix}u-\bar\beta(p)\\0\end{pmatrix}.
\tag{1.3}
\]

原活动能量是

\[
\ell(u)=\sum_i\frac{\lambda}{4D_i}u_i^2
       =\frac12u^\top Ru,\qquad
R=\operatorname{diag}\!\left(\frac{\lambda}{2D_i}\right),\quad \lambda>0.
\tag{1.4}
\]

原事件费用沿用 [S7] 的完整有符号费用

\[
C(n)=\sum_i c_i n_i+\sum_{i<j}a_{ij}n_in_j,\qquad
\Delta C=C(n+M)-C(n).
\tag{1.5}
\]

n 是已经发生的历史计数，M 是余下事件数；历史费用不能重复收取。若 b 是原已用非负资源、每次 i 事件增加 w_i，原 overflow 事件为 b+Σ_i w_iM_i>B。

固定有限原根 δ≥0、原截止 T，定义有界固定罚项的剩余价值

\[
V_\delta^U(t,y,n,b)=
\inf_{\substack{u\ {\cal G}\text{-适应}\\ |u_i|\le U_i}}
E^{Q^u}\!\left[
 \int_t^T\ell(u_s)\,ds+
 C(n+M)-C(n)+\delta\,1_{\{b+\sum_iw_iM_i>B\}}
 \mid (t,y,n,b)\right].
\tag{1.6}
\]

积分实际只在对应 cell 活动时收费。该式是原固定 δ 的拉格朗日子问题；单独解它不证明原机会约束 Q^u(A)≤ε 已满足，也不证明有界、部分观察问题仍沿用无界完全信息的解析 δ 公式。实际原 J 仍需扣除该策略的 δ Q^u(A)。原 ε 和既有风险账本独立保留，后续不能按局部后验重新指定根 δ 或 ε。

## 2. 有界 HJB 与正确的物理反馈

固定计数和资源的全活动开域内，若 V=Vδ^U 足够光滑，其 HJB 为

\[
0=V_t+\frac12\operatorname{Tr}(\Sigma\Sigma^\top D_y^2V)
       -\bar\beta(p)^\top V_x
       +\min_{u\in{\cal U}}
         \left\{\frac12u^\top Ru+u^\top V_x\right\},
\quad {\cal U}=\prod_i[-U_i,U_i].
\tag{2.1}
\]

扩散部分明确展开为

\[
\sum_iD_i V_{x_ix_i}
-q(p)\sum_i\Delta_iV_{x_ip}
+\frac{q(p)^2}{2}\sum_i\frac{\Delta_i^2}{\sigma_i^2}V_{pp}.
\tag{2.2}
\]

这里是 Itô 生成元；不能把含状态依赖 γ_i 的向量场平方当成同一个算子而漏掉或额外加入漂移项。

因为 R 是正对角阵，局部唯一最小动作是

\[
u_i^*(t,y)=
\operatorname{clip}_{[-U_i,U_i]}
       \left(-R_{ii}^{-1}V_{x_i}(t,y)\right)
=\operatorname{clip}_{[-U_i,U_i]}
       \left(-\frac{\sigma_i^2}{\lambda}V_{x_i}(t,y)\right).
\tag{2.3}
\]

只有未触及动作边界时才可省略 clip。式 (2.3) 不等于“先求原无界森林解析反馈再裁剪”，因为两者通常对应不同的价值场。

## 3. 局部耦合梯度 FBSDE

### 3.1 条件性命题及停止范围

取全活动开域中的一个紧局部补丁，离 x_i=0、p=0/1、终端角点及其他不规则边界保持正距离。假设：

- 有界问题自身的 V 在该补丁具有 C^{1,3} 正则性及推导所需混合导数，相关导数局部有界；
- 式 (2.3) 的闭环 SDE 在补丁退出前适定；
- τ 不迟于补丁首次退出、首个物理事件或指定局部终点，所需局部化和平方可积条件成立。

沿该反馈与该停止范围定义

\[
P_t=\nabla_y V(t,Y_t)\in\mathbb R^{n+1},\qquad
Q_t=D_y^2V(t,Y_t)\Sigma(p_t)
 \in\mathbb R^{(n+1)\times n}.
\tag{3.1}
\]

局部 Hamiltonian 为

\[
H(y,u,P,Q)=\ell(u)+P^\top b(y,u)
             +\operatorname{Tr}(Q^\top\Sigma(y)).
\tag{3.2}
\]

则

\[
\begin{aligned}
dY_t&=b(Y_t,u^*(P_{x,t}))\,dt+\Sigma(p_t)\,dI_t,\\
dP_t&=-\left[
 b_y(Y_t,u^*)^\top P_t
 +\sum_j(\Sigma_{\cdot j})_y(Y_t)^\top Q_{\cdot j,t}
 +\ell_y(Y_t,u^*)\right]dt+Q_t\,dI_t,\\
P_\tau&=\nabla_yV(\tau,Y_\tau).
\end{aligned}
\tag{3.3}
\]

本模型在此开域内没有位置或后验运行费用，R 也不随状态变化，因此 ℓ_y=0。前向物理漂移依赖后向 P_x；后向漂移依赖前向后验 p 及 Q 的后验行，构成局部耦合系统。

### 3.2 显式后验耦合及符号

b 对 p 的导数为 (-Δ_1,…,-Δ_n,0)ᵀ，其他状态导数为零；Σ 只有后验行依赖 p，且

\[
\gamma_i'(p)=-\frac{(1-2p)\Delta_i}{\sigma_i}.
\]

于是

\[
\boxed{\quad
dP_{x_i,t}=\sum_jQ_{x_i j,t}\,dI_{j,t},\qquad
dP_{p,t}=
\left[\sum_i\Delta_iP_{x_i,t}
 +(1-2p_t)\sum_i\frac{\Delta_i}{\sigma_i}Q_{p i,t}\right]dt
 +\sum_iQ_{p i,t}\,dI_{i,t}.
\quad}
\tag{3.4}
\]

P_x 没有局部漂移只适用于当前常数物理参数、常数动作费用和原 count/pair 事件费用的活动开域。加入位置运行费用、状态依赖扩散/费用或其他未声明模型后，该结论不再直接成立。

### 3.3 推导

对 (2.1) 求 y 梯度。最小化项由严格凸二次目标和固定紧 box 给出唯一最小动作；用包络公式对最小值求导，不需要把反馈 u*(y) 的导数额外加进梯度方程。扩散项的一阶系数导数满足

\[
\frac12\,\partial_{y_k}(\Sigma\Sigma^\top):D_y^2V
 =\sum_j\bigl(\partial_{y_k}\Sigma_{\cdot j}\bigr)^\top
              D_y^2V\,\Sigma_{\cdot j}.
\]

再对 ∇V(t,Y_t) 应用 Itô 公式，二阶混合导数合并成 Q=D²VΣ，得到 (3.3)，代入 b_p 与 γ' 得到 (3.4)。此推导条件于光滑真实价值；没有由公式本身证明全局 C^{1,3}、任意时长 FBSDE 唯一性或解析可解性。

SMP 给出的相应伴随系统至多在其适用假设下提供必要条件。若没有真实解耦场或额外充分条件，不能只因一组 (Y,P,Q,u) 满足 (3.3) 就宣布全局最优。

## 4. 标量价值创新 Z 与矩阵伴随 Q 必须分开

令标量价值过程 \(\mathcal V_t=V(t,Y_t)\)。在同一局部最优闭环内，

\[
d\mathcal V_t=-\ell(u_t^*)\,dt+Z_t^\top dI_t,\qquad
Z_t=\Sigma(p_t)^\top P_t\in\mathbb R^n.
\tag{4.1}
\]

因此

\[
Z_i=\sigma_iP_{x_i}-\frac{q(p)\Delta_i}{\sigma_i}P_p,
\qquad
u_i^*=
\operatorname{clip}_{[-U_i,U_i]}
\left(-\frac{\sigma_i}{\lambda}Z_i
      -\frac{q(p)\Delta_i}{\lambda}P_p\right).
\tag{4.2}
\]

Q 是 n+1 维伴随的矩阵创新系数；Z 是一个标量价值的 n 维创新系数，两者不是同一接口。Σᵀ 将 n+1 维 P 映到 n 维 Z，通常缺少一个方向。只提供 Z 并按已知环境公式 u_i=−σ_i Z_i/λ 取动作，会遗漏后验梯度项。

作为纯代数检查，另行声明的终端支付 κp_T、原活动能量且无 count 费用的诊断问题有 V=κp、u*=0、P_x=0、P_p=κ、Q=0。此时 Z_i=−qΔ_iκ/σ_i 通常非零，但 (4.2) 的两项严格抵消。该诊断支付不是原 signed-count J，也不自动继承原 ε 可行性；它只检查分离接口和符号。[S5–S6]

## 5. 可达坐标 K 的一致性检查

这部分复用独立审阅 [S6] 的坐标计算，不将它重新认作新的匹配障碍。仍限定全活动、无 reset 的一段，令

\[
c_i^\beta=\frac{\Delta_i}{\sigma_i^2},\qquad
K=\operatorname{logit}(p)+\sum_i c_i^\beta X_i.
\tag{5.1}
\]

对 logit(p) 应用 Itô 公式，并代入 (1.2)，噪声严格抵消：

\[
dK=
\left[\sum_i c_i^\beta u_i
-\sum_i\frac{\beta_{i1}^2-\beta_{i0}^2}{4D_i}\right]dt.
\tag{5.2}
\]

K 在某个固定策略下可能位于特定可达面，但不同物理动作会改变 K 的漂移。因此不能固定某一策略的可达面后，删除控制问题仍需要的这个方向。

若 \(\widetilde V(t,x,K)=V(t,x,p)\)，则

\[
\widetilde V_{x_i}=V_{x_i}-c_i^\beta qV_p,\qquad
\widetilde V_K=qV_p,\qquad
V_{x_i}=\widetilde V_{x_i}+c_i^\beta\widetilde V_K.
\tag{5.3}
\]

于是 \(Z_i=\sigma_i\widetilde V_{x_i}\)，而物理最小化项仍给出

\[
u_i^*=\operatorname{clip}_{[-U_i,U_i]}
\left[-R_{ii}^{-1}
  \left(\widetilde V_{x_i}+c_i^\beta\widetilde V_K\right)\right].
\tag{5.4}
\]

改坐标没有消除缺失梯度；它把后验方向写成了可观察历史方向。该方向不要求访问隐藏 Θ。跨模式继续使用原 p 坐标与明确事件映射，不能把 (5.2) 不加修订地贯穿 reset 或活动集改变。

## 6. 不应期模式中的同维接口

对每个 cell 使用一个连续坐标 z_i：

- 活动时 z_i=x_i>0；
- 不应期时 z_i=η_i∈(0,r_i)，满足 dη_i=dt。

再加入 p，任一固定模式的连续状态仍是 n+1 维。设当前活动集为 A；对 i∈A 使用 (1.2)，对 i∉A 无物理动作、无该 cell 的观察噪声，年龄按物理时间推进。后验仍由全部当前活动 cell 的创新共同更新。因此一个 cell 等待时，其他 cell 的观察仍可改变它所在系统的共同后验。

该模式的 Σ_A 只含 i∈A 的列，列向量为 σ_i e_i+γ_i e_p。相应

\[
P\in\mathbb R^{n+1},\quad
Q=D_{(z,p)}^2V\,\Sigma_A\in\mathbb R^{(n+1)\times|A|},\quad
Z=\Sigma_A^\top P\in\mathbb R^{|A|}.
\tag{6.1}
\]

只在活动动作子空间使用正定 R_A，不把 inactive 坐标填成零费用后再对奇异全矩阵求逆。局部伴随的 posterior 漂移中只保留 i∈A 的求和：

\[
dP_p=
\left[\sum_{i\in A}\Delta_iP_{z_i}
 +(1-2p)\sum_{i\in A}\frac{\Delta_i}{\sigma_i}Q_{p i}\right]dt
 +\sum_{i\in A}Q_{p i}\,dI_i.
\tag{6.2}
\]

在当前常数模型且没有额外运行费用时，每个 P_{z_i} 仍只有局部鞅项。等待坐标的 P_{η_i} 不必为零：释放时间影响未来费用，它的值由解耦场和边界决定。全部 cell 均等待时，系统只有确定年龄传输，p 固定，Q 与 Z 为零列对象；这不意味着全部梯度为零。

## 7. 首达、reset、释放和终端条件

### 7.1 剩余价值与总值

当活动 cell i 首次到 x_i=0 时，原事件计数由 n 变成 n+e_i、资源由 b 变成 b+w_i，进入年龄 η_i=0 的确定不应期。设 R_i 是这份已声明映射。原事件增量为

\[
c_i^{\mathrm{hit}}(n)
=C(n+e_i)-C(n)
=c_i+\sum_{j<i}a_{ji}n_j+\sum_{j>i}a_{ij}n_j.
\tag{7.1}
\]

边界迹必须满足

\[
V^-(t,x_i=0,z_{-i},p,n,b)
=c_i^{\mathrm{hit}}(n)
+V^+(t,R_i(z,p,n,b)).
\tag{7.2}
\]

真实连续观察在首达停止时已经给出 p_{τ-}=p_τ；已知 reset 映射本身不再提供一个未入账的环境观察。这里沿用 [S4] 的完整观察合同，不是对仅离散端点观测的新过滤结论。

在确定年龄释放 η_i=r_i 处，cell 转回活动位置 a_i，计数与资源不变：

\[
V^{\mathrm{wait}}(t,\eta_i=r_i,z_{-i},p,n,b)
=V^{\mathrm{active}}(t,x_i=a_i,z_{-i},p,n,b).
\tag{7.3}
\]

绝对终端是原 T：

\[
V_\delta^U(T,z,p,n,b)=\delta\,1_{\{b>B\}}.
\tag{7.4}
\]

终端不重复收取已经发生的 C(n)；原剩余事件增量此时为零。原合同若规定同刻事件/终点的先后顺序，应依该顺序采用前驱态和后继态。不能为求光滑方便而改变判定端点。

定义总值 \(W=V_\delta^U+C(n)\)。由 (7.2)–(7.3)，W 在固定物理 hit/reset 和释放处连续。剩余价值 V 在命中时下降 c_i^{hit}(n)，正好由实际 count 费用补偿；这对有符号 pair 费用也成立。

### 7.2 哪些伴随边界可以直接推出

若两侧迹足够可微，(7.2) 对边界切向变量给出相应链式法则。当前固定 reset 的连续切向变量是其他 cell 的位置/年龄与 p；事件费用只依赖离散历史，所以这些费用导数为零。相应切向 P 与后继迹按映射匹配。

但是 x_i=0 只是一个边界超曲面。仅知道超曲面上的价值等式，不能推得其法向导数 P_{x_i}。将边界 reset 映射任意延拓后套用整个向量式 P^-=DR_iᵀP^+，会把缺失的首达时间敏感性强行设成某个未证明值。Brownian 路径不光滑，不能直接借用确定 ODE 的 saltation 公式解决这一点。

同理，释放边界上的年龄法向梯度 P_{η_i} 不等于活动空间法向梯度 P_{x_i}(a_i)。前者还受剩余等待时间、其他 cell 演化和传输/HJB 兼容条件约束。这里提供应满足的价值迹和切向梯度条件，没有声称已经构造完整随机首达伴随跳跃条件。

### 7.3 为什么全局只给 P_T=0 会错误

在终端固定离散计数与资源的一块开域，(7.4) 对连续坐标确实给出 P_T=0。但若把局部式 dP_x=Q_x dI 不加边界项地拼成全区间鞅，再只用 P_T=0，就会错误推出 P_x≡0、u≡0，丢失所有未来 count 费用的激励。

正确的局部停止终值是到达补丁/物理边界时的 \(\nabla V\) 迹，而非随意置零。完整全局伴随问题仍须说明首达法向信息、模式转换的梯度或跳跃处理、释放兼容、终端角点与同刻事件规则。r_i>0 保证有限窗口内事件数有限，有助于拼接标量价值；它本身不证明这些导数条件或全局 FBSDE 适定性。

## 8. 必要条件、局部表示与验证充分条件

三个层次须分别使用。

1. 条件于光滑真实 V，(3.3)–(3.4) 是严格的局部梯度表示。
2. 在适用的 SMP 假设下，相应伴随方程与 Hamiltonian 最小化可给必要条件。退化扩散、非凸全局状态依赖与 hybrid 边界意味着不能省略那些假设。
3. 若所有模式有一份正确的 V，满足自己的有界 HJB、原终端及事件迹，且反馈可实施、闭环适定、分段 Itô/局部化与极限可交换，则 Bellman 验证给固定 δ 问题的充分最优性。

第三层的证明可直接在总值 W 上完成。任意可行实际动作 u 的 HJB 不等式给

\[
dW_t+\ell(u_t)\,dt
=\text{非负漂移}\,dt+\text{局部鞅项},
\]

模式拼接时 W 无额外跳差。分段积分、使用 (7.4)、再取实际 Q^u 期望，就得到 V≤该策略的固定 δ 剩余费用；达到 HJB 最小值的反馈取等号。

固定有限 T、有限 caps、有限初始历史与正不应期使未来计数支持有限，活动能量有确定上界，原有符号事件费用和有限 δ 支付也有界。这有助于标量值过程的可积性和局部化极限，但不能据此宣称 D V、D²V 有界或全局伴随平方可积。若只有数值近似价值，需要另行给出全可达域的 PDE 残差、边界差和终端差控制；有限点面板不能替代这些界。[S3]

特别地，上述内容不构成“任意耦合 FBSDE 存在解析解”的定理。仓内已经给出全局 Lipschitz 系数下长时耦合系统仍可无解的反例。[S1,S3] 当前边界价值和梯度场仍是待求解对象，符号方程不消除该计算与证明负担。

## 9. 实际保持或风险投影动作的原费用缺口

设仍使用有界问题自身的真实 V 和最小动作 u*。执行器实际施加 \(\widehat u\in{\cal U}\)，可为分段保持、风险投影或朝 +U 舍入后的动作；后验和以下过程均须用这份实际动作。

在当前状态记

\[
g(y,\widehat u)=
\ell(\widehat u)-\ell(u^*)+
P_x^\top(\widehat u-u^*).
\tag{9.1}
\]

它正是两个可行实际动作的 Hamiltonian 差。令 \(u_{\rm free}=-R^{-1}P_x\)，有两种等价精确形式：

\[
\begin{aligned}
g&=\frac12\!\left[
(\widehat u-u_{\rm free})^\top R(\widehat u-u_{\rm free})
-(u^*-u_{\rm free})^\top R(u^*-u_{\rm free})
\right],\\
g&=\frac12(\widehat u-u^*)^\top R(\widehat u-u^*)
 +(Ru^*+P_x)^\top(\widehat u-u^*).
\end{aligned}
\tag{9.2}
\]

凸 box 的一阶最小化条件使第二行交叉项非负，所以

\[
g\ge \frac12(\widehat u-u^*)^\top R(\widehat u-u^*)\ge0.
\tag{9.3}
\]

只有未饱和且 u*=u_free 时，或者该具体偏离恰好使交叉项为零时，g 才退化为纯二次偏离；不能在一般有界控制中删掉这个交叉项。

沿实际 Q^{û} 的局部路径，Itô 恒等式为

\[
dV(t,Y_t)
=-\ell(\widehat u_t)\,dt
 +g(Y_t,\widehat u_t)\,dt
 +Z_t^\top dI_t.
\tag{9.4}
\]

因此在满足可积性的同一局部停止 τ，

\[
E^{Q^{\widehat u}}\!
 \left[V(\tau,Y_\tau)+\int_t^\tau\ell(\widehat u_s)\,ds\right]
 -V(t,Y_t)
=E^{Q^{\widehat u}}\int_t^\tau g(Y_s,\widehat u_s)\,ds.
\tag{9.5}
\]

只有在完整 hybrid 验证条件也满足时，才能把它延伸成全截止的固定 δ 性能恒等式。若 u* 是该固定 δ 问题真正的全局最优策略，记两策略原 overflow 概率为 q_hat、q_star，则原业务 J 差还应扣除罚项变化：

\[
J_{\rm orig}(\widehat u)-J_{\rm orig}(u^*)
=E^{Q^{\widehat u}}\int_t^T g\,ds
 -\delta(q_{\rm hat}-q_{\rm star}).
\tag{9.6}
\]

这说明原 J、罚项价值和风险不能混作一个改进数值。该恒等式也不保证任何指定保持策略一定优于 +U。

还有一个实现约束：把真实 V 的梯度沿实际 û 路径求值时，P 不再满足原最优闭环的同一漂移。实际为

\[
dP_t=
\left[-H_y(Y_t,u_t^*,P_t,Q_t)
 +D_y^2V(t,Y_t)\,B(\widehat u_t-u_t^*)\right]dt
 +Q_t\,dI_t.
\tag{9.7}
\]

其中额外 Hessian 项来自实际前向漂移偏离，不能用“只是投影一下”忽略。Q=D²VΣ 通常不足以单独恢复 D²VB：令

\[
k=\left(\frac{q\Delta_1}{\sigma_1^2},\ldots,
        \frac{q\Delta_n}{\sigma_n^2},1\right)^\top ,
\quad \Sigma^\top k=0.
\]

给任一对称 Hessian 增加 αkkᵀ 不改变 Q，却一般会改变 D²VB，因为 \(k^\top B\ne0\) 在至少一个 Δ_i≠0 的后验内点成立。除非另行证明该实际动作偏离处于所需零方向，不能从 Q 硬推出遗漏项。对实际策略应使用它自己的评价场/BSDE，或显式保留 (9.7) 的缺口。

## 10. 可实施的重构合同及下一步

建议将接口分为当前模型下有明确定义的量：

| 接口项 | 必须绑定的含义 |
| --- | --- |
| 原问题身份 | β 的有限环境、D、reset/不应期、caps、λ、signed fees、历史和资源、原 T、δ、ε |
| 观察状态 | 实际当前时刻、每 cell 的活动位置或年龄、完整事件/计数、共同后验 p |
| 解耦场 | 当前有界问题的 Vδ^U 及适用模式/局部域；近似时另附误差和边界状态 |
| 伴随量 | 每 cell 的 P_z，以及单独的 P_p；不能只返回 scalar Z |
| 噪声量 | 矩阵 Q 与标量价值创新 Z，形状和活动列身份明确 |
| 动作提案 | 基于 P_x 的有界反馈，仅作为该价值场下的提案 |
| 执行回路 | 风险/保持规则输出的实际动作、舍入值、完整时间窗口及观测消费 |
| 原费用报告 | 原 J、overflow 概率、固定 δ 罚项分别报告；不混合不同原问题 |
| 边界状态 | 首达/释放/终端迹是否已提供，局部停止是否发生，缺失时不能宣称全局闭环最优 |

现有 posterior hold consumer 可以接收这种提案作为 nominal，再按自身根风险账本和保持规则形成实际动作；过滤必须消费保存的实际动作。该组合没有授予 FBSDE 求解器读取隐藏标签的权限，也不把任意合成记录当真实观察来源。

连续适应控制的 Vδ^U 优化的是比固定保持实现更大的策略类。若要证明某个 held controller 本身最优，必须把 pending 动作、最大结束时间、余额、已用段数等执行状态纳入其控制问题；不能把当前 n+1 维活动开域公式直接宣称为完整 held 策略最优解。

本稿提供的是保留同一物理和费用语义的正面求解接口。一个可直接推进原费用比较的有限方向，是在共同静态 Θ 下优化共同常值动作 v：对每个环境评价完整联合 count/pair Jθ(v) 和 qθ(v)，再按原先验形成 ΣθpθJθ、Σθpθqθ。它不会把环境分别最优策略当成可实施的共同策略，也不会把混合边际的乘积当成联合概率。该方向可复用已验证的条件费用原语与盒下界，另行冻结优化协议；它尚不是本稿已执行的结果。

## 11. 完成范围

完成：当前共享静态漂移模型的局部有界 HJB—梯度 FBSDE、P/Q/Z 分离、后验方向反馈、活动/不应期接口、必要 hybrid 价值迹、饱和动作的精确费用缺口，以及条件性验证路径。

未由本文证明：全状态光滑真实价值存在、全局 hybrid adjoint 适定或解析闭式、原机会约束对偶强对偶性、一般 held 策略最优性、实际观察来源正确性或真实设备收益。新科学运行、候选导入与 owner 执行均为零。

## 来源身份

[S1] CONTINUOUS_BELIEF_THEORY_ZH.md，blob 98a669bd2bc14d5daf90b24e27bf12064242c1ba。
[S2] FBSDE_MATCHING_CONDITION_ZH.md，blob 224aad29a05363fb8816d04ee6843c0261ea5b5b。
[S3] FBSDE_RECONSTRUCTION_REVIEW_ZH.md，blob fb166b316e8835f5099a3d937c08bb7198bd6253。
前三者在固定提交 893cf5e69616e0a426e938cf20d7a82da5cb21ef 全文读取。
[S4] STATIC_DRIFT_OBSERVATION_ZH.md，blob 2bec8b96b3eb07ee023b5097e51d05410a59f33a。
[S5] PARTIAL_OBSERVATION_MATCHING_OBSTRUCTION_ZH.md，修订稿 blob 9524c349745f55ff0f00e166080aa1f34892543b。
[S6] PARTIAL_OBSERVATION_MATCHING_STATIC_REVIEW_ZH.md，独立审阅 blob 4f04c5de35adc9ddd847e51a970ee4d3f0a78633。
[S7] 原 count_potential.py，blob 3296bdcc1d5b56fb491e41ed03634f15ab452b9f，SHA256 42c5a7ad242649a1b4cc212bdef1f7585820af180d078e17cdb73e4631165546。
