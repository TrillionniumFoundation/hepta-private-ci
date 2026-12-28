# 多输出组合的局部配置：NDU Hamiltonian、受约束二次求解与动态误差

## 1. 结果与范围

固定当前公共状态、参数版本和离散执行模式后，若真实控制 Hamiltonian 对连续资源配置是严格凹二次式，则可以求得唯一配置，并把求解误差和执行量化误差传递到动态 NDU 性能界。四个坐标可表示文字、声音、图片、视频的已准入连续算力或服务速率；启动、完成、重置、切换、观察和收费仍按原公共事件处理。

本文连接同仓已审的 encoder 参数伴随、stopped recursive verification 和 finite-public-mark jump verification。它不修改 canonical NDU，不把 advisory task probabilities 当物理 law，不把局部配置最优当作大模型全局训练最优。状态：已完成作者复核和独立全文同行审阅，两个范围补丁已并入；本版本尚无数值参考、Rust、HIA 或云执行。

## 2. 增广状态及精确二次展开

公共状态 \(x=(z,r,\ldots)\) 保留生成状态、公开 belief、pending outputs、时钟和费用；\(r\) 为剩余资源。固定合法模式 \(m\)，选择

\[
 a\in\mathcal P_m(x)=\{a\in\mathbb R^n:a\ge0,\ A_m(x)a\le b_m(x)\},\quad n\le4. \tag{1}
\]

至少一个可行配置存在。通常 \(A_m\ge0,b_m\ge0\)；非负矩阵条件用于后面的向下量化，不是一般二次规划最优性的必要条件。零预算、禁止通道和上界可保留为精确约束。

考虑局部动力学

\[
 dz=(b_0+Ba)dt+\left(S_0+\sum_i a_iS_i\right)dW,\qquad
 dr=-\left(c_0+c_1^\top a+\tfrac12a^\top C_c a\right)dt, \tag{2}
\]

其中 \(C_c=C_c^\top\)，系数在当前 \((t,x,m)\) 求值。其他状态的控制项若存在，必须一起展开；(2)没有覆盖的非线性项不能丢掉。式(2)的漂移约定为相邻跳跃之间的漂移，发生标记时整个增广状态由 \(x\) 更新为 \(R_k(x)\)。若原模型采用补偿跳积分，必须先把补偿漂移换成这一口径，或在生成元中使用 \(v(R_k(x))-v(x)-\nabla v(x)^\top(R_k(x)-x)\) 并配套保留原补偿漂移；两种口径不能混用。有限公开标记强度可为

\[
 \lambda_k(a)=\lambda_{k0}+\ell_k^\top a\ge0
 \quad\forall a\in\mathcal P_m(x), \tag{3}
\]

且当前模式的 reset 映射 \(R_k(x)\) 与 \(a\) 无关。控制依赖 reset、非线性费用和服务率不能直接套用这个特例。

对光滑标量候选 \(v(t,x)\)，记 \(p_z=\nabla_zv,p_r=v_r,H=\nabla^2_{zz}v\)。取本子问题的原递归 generator 不额外依赖 \(a,Z,K\)，例如固定 held preference 和固定时间单位的 \(f(v)=\kappa v(1+v/4)\)。如果实际配置改变 \(\kappa\)，必须另加入其控制项。

Itô generator 的全部控制相关项为

\[
 \mathcal H_m(a)=h_0+q^\top a-\tfrac12a^\top R a, \tag{4}
\]
\[
 q_i=B_i^\top p_z-p_rc_{1i}
 +\operatorname{tr}(S_iS_0^\top H)
 +\sum_k\ell_{ki}[v(t,R_k(x))-v(t,x)], \tag{5}
\]
\[
 R_{ij}=p_r(C_c)_{ij}-\operatorname{tr}(S_iS_j^\top H). \tag{6}
\]

这是对 \(\frac12\operatorname{tr}[(S_0+\sum_i a_iS_i)(S_0+\sum_j a_jS_j)^\top H]\) 的精确展开；对称 \(H\) 保证 \(R\) 对称。共享噪声和跨模态曲率均保留，不能用四个独立对角风险替换。预算影子价值 \(p_r\) 是动态值的导数，不是新增惩罚权重。实际费用按原状态/终值位置扣一次。

## 3. 严格凹性的前件

要求当前点有

\[
 R\succeq\mu I,\qquad\mu>0. \tag{7}
\]

一个充分情形是 \(p_r\ge0,C_c\succeq0,H\preceq0\)，且合成后有严格正下界。因为任意 \(u\) 有
\(\sum_{ij}u_i u_j\operatorname{tr}(S_iS_j^\top H)
=\operatorname{tr}(S(u)S(u)^\top H)\le0\)，其中 \(S(u)=\sum_i u_iS_i\)。

NDU、模态名称或 encoder 的存在都不保证这些曲率条件。若(7)不成立，应使用原有限动作枚举、具有有效全局误差界的非凸求解或另行证明的子问题。对 \(R\) 随意加正则改变了原优化问题，其偏差必须另计。

在(7)下，\(F(a)=q^\top a-\frac12a^\top Ra\) 严格凹且在无穷远趋于负无穷，故任意非空闭多面体上的最大值存在且唯一，包括无界或没有内部点的多面体。

## 4. 含退化约束的有限 active-set 求解

把(1)写成 \(Da\le d\)：前 \(n\) 行为 \(-I\)，其余为 \(A_m\)，右侧为 \((0,b_m)\)。最优解满足

\[
 q-Ra_*-D^\top\lambda_*=0,\quad Da_*\le d,\quad
 \lambda_*\ge0,\quad\lambda_{*j}(D_ja_*-d_j)=0. \tag{8}
\]

充分性来自凹性。必要性不要求 Slater：若 \(q-Ra_*\) 不在活动法向量生成的锥中，有限维分离给出 \(u\)，满足活动 \(D_ju\le0\) 且 \((q-Ra_*)^\top u>0\)。足够小正步长也保留全部非活动约束，与最优性矛盾。

法向锥表示可以删到线性无关集合。若正系数对应向量相关，取非零关系 \(\sum_j\eta_jD_j=0\)，反号后使某个 \(\eta_j>0\)，令 \(t=\min_{\eta_j>0}\lambda_j/\eta_j\)。把系数换成 \(\lambda-t\eta\) 后仍非负、总法向量不变、至少一个正系数变零。有限次后至多剩 \(n\) 个独立约束。

枚举全部 \(J\subseteq\{1,\ldots,n+r_c\}\)、\(|J|\le n\)，其中 \(r_c\) 为资源及上界约束行数；对行满秩 \(D_J\) 解

\[
 \begin{bmatrix}R&D_J^\top\\D_J&0\end{bmatrix}
 \begin{bmatrix}a\\\lambda_J\end{bmatrix}
 =\begin{bmatrix}q\\d_J\end{bmatrix}. \tag{9}
\]

因 \(R\succ0\) 和行独立，Schur 矩阵 \(D_JR^{-1}D_J^\top\succ0\)，故(9)可逆。保留满足所有原约束且 \(\lambda_J\ge0\) 的解，补零其余乘子。至少一个集合产生最优解；全部保留解的原始配置相同，乘子可不唯一。\(J=\varnothing\) 对应 \(a=R^{-1}q\)。

候选集合上界为 \(\sum_{j=0}^n\binom{n+r_c}{j}\)。四模态、三条资源约束时至多99个集合，含秩不足者；增加通道上界后不能仍报99。

非负约束必须一起纳入枚举。先固定全部零坐标，再只容许不超过正坐标数的活动资源乘子，可能漏掉需要多个乘子的退化最优点。最终判断始终是完整原约束与(8)。

## 5. 实际可行近似解的误差

对任何原可行 \(\widehat a\) 和非负 \(\widehat\lambda\)，定义

\[
 e=q-R\widehat a-D^\top\widehat\lambda,\qquad
 s=d-D\widehat a\ge0. \tag{10}
\]

令 \(u=a-\widehat a\)。精确二次展开和
\(\widehat\lambda^\top Du\le\widehat\lambda^\top s\) 给出

\[
 F(a)-F(\widehat a)
 \le e^\top u-\tfrac12u^\top Ru+\widehat\lambda^\top s
 \le\tfrac12e^\top R^{-1}e+\widehat\lambda^\top s
 \le\frac{\|e\|^2}{2\mu}+\widehat\lambda^\top s. \tag{11}
\]

右侧是原 Hamiltonian 的有效求解误差上界；它不依赖优化器成功标记。必须验证原可行性、乘子非负、有效 \(\mu>0\)，并用精确算术或有效区间包住数值误差。

有限合法模式各有下值 \(L_m\) 和有效上值 \(U_m\) 时，选择下值最大的实际可执行候选，总误差不超过 \(\max_mU_m-\max_mL_m\)。模式特有启动费、clock、reset 和可行集必须已进入同一 Hamiltonian/干预问题；不能混比不同状态或付款时点。

## 6. 连续配置到执行格点

仅当模式可行集按坐标向下封闭，例如 \(a\ge0,Aa\le b,A\ge0\)，向下取整

\[
 a_i^\Delta=\Delta_i\lfloor a_{*i}/\Delta_i\rfloor,\quad\Delta_i>0 \tag{12}
\]

才自动保持资源约束。最低服务量、等式约束和不可分割同时启动不满足这个前提。

令 \(u=a_*-a^\Delta\)，则 \(0\le u_i<\Delta_i\)，且

\[
 F(a_*)-F(a^\Delta)
 =(q-Ra_*)^\top u+\tfrac12u^\top Ru
 \le\|q-Ra_*\|\|\Delta\|+\tfrac12\|R\|\|\Delta\|^2. \tag{13}
\]

绑定预算一般保留一阶项，不能普遍称为 \(O(\Delta^2)\) 损失。内部点等额外条件消去该项时才有二阶缩放；也可对格点重新用(10)–(11)。整数开始/完成、token 选择和硬并发事件继续走真实离散模式。

## 7. 传递到整个动态 NDU

沿用已审 stopped/jump verification。真实同类最优值为 \(V\)，候选 \(v\) 在实际停止边界（含 Done/reset 后终端 trace 和期限）误差至多 \(\varepsilon_B\)。其最优 Hamiltonian residual 满足 \(|R_*|\le\varepsilon_H(t)\)，实际公共策略的 Hamiltonian 选择误差至多 \(\delta(t)\)。这些界须统一覆盖同一公共可行策略类的全部可达历史、状态及停止 trace；\(\varepsilon_B,\varepsilon_H(t),\delta(t)\) 取确定的非负统一上界，\(T<\infty\) 是所有停止时刻的确定上界。

保留该验证证明的可积性、比较和正乘积条件，并取确定常数 \(L\ge0\) 上界于全部相关的平均 \(y\) 偏导。若手中只有可能为负的上界 \(L_0\)，使用 \(L=\max\{L_0,0\}\)。写 \(\Gamma_t=\exp(\int_0^t\alpha_sds)M_t\) 时，\(M\) 须为从1出发的非负一致可积真鞅；于是随机停止处有 \(E[\Gamma_\tau\mid\mathcal F_0]\le e^{LT}\)，且 \(E[1_{\{t\le\tau\}}\Gamma_{t-}\mid\mathcal F_0]\le e^{Lt}\)。不需要停止时刻与乘子独立。本节的二次特例中 \(f\) 不依赖 \(Z,K\)，故 \(M=1\)；保留更一般 jump verification 时不能仅凭正局部鞅跳过上述可积性前件。非平凡 \(\mathcal F_0\) 下，\(V_0\) 采用同一条件可行类的本质上确界，证明中的期望均为相应条件期望，(14)按几乎处处解释。

则在同一公共可行策略类内

\[
 0\le V_0-J(\widehat\pi)\le
 2e^{LT}\varepsilon_B+
 \int_0^T e^{Lt}[2\varepsilon_H(t)+\delta(t)]dt. \tag{14}
\]

沿各策略使用
\(v_0-J(\pi)=E[\Gamma_\tau\xi-\int_0^\tau\Gamma_{t-}R_\pi dt]\)。
最优 residual 与选择差给
\(-\varepsilon_H-\delta\le R_{\widehat\pi}\le\varepsilon_H\)；
分别上界 \(V-v\) 与 \(v-J(\widehat\pi)\) 即得(14)。

(11)、模式上/下值差和(13)可在明确分工下组成 \(\delta\)，不得重复计入或漏掉实际模式。若 Hamiltonian 只是模型值，还须加入同一可行策略类的真实过程/评价误差。共享参数 actor 相对任意反馈类的表示缺口仍需单列。

## 8. 训练中的局部可微范围

固定一组独立活动约束；若这些乘子严格为正、其余约束严格有余量、问题数据光滑，则活动集合局部稳定。(9)的方向微分为

\[
 \begin{bmatrix}R&D_J^\top\\D_J&0\end{bmatrix}
 \begin{bmatrix}\dot a\\\dot\lambda_J\end{bmatrix}
 =
 \begin{bmatrix}\dot q-\dot R a-\dot D_J^\top\lambda_J\\
 \dot d_J-\dot D_Ja\end{bmatrix}. \tag{15}
\]

stationarity 和活动等式消去 \(\dot a\)，得最优二次值

\[
 \dot F_*=
 a^\top\dot q-\tfrac12a^\top\dot R a+
 \lambda_J^\top(\dot d_J-\dot D_Ja). \tag{16}
\]

完整 Hamiltonian 的常数 \(h_0\) 若依赖参数，再加 \(\dot h_0\)。活动切换、退化乘子或不可微模式处不能套用此局部导数。它不替代 encoder、生成 law、费用和 terminal evaluator 的实际 VJP。

## 9. Hepta 实现接口

配置层接收同一状态/模型/偏好版本的 \(q,R,D,d\)、模式身份和预算。已有 graph/cohort 坐标反传还需接到实际控制的 drift、噪声、强度、reset、费用和资源映射。只提供四个模态 score 不足以形成该优化问题。

有界有理数 active-set 可作为四模态参考：保留完整求解前缀、实际工作量、所有约束/乘子、(11)上界和可执行配置。当前 HIA 整数能力可承载已证明范围内的定点内核，但不自动提供任意精度线性代数或浮点区间求解；位数或运算预算耗尽必须保留未完成结果。

端到端出口仍是实际输出组合、独立任务评价、等资源比较及固定参数版本。本稿完成局部最优条件、误差传递和参数微分，不代表大模型已经达到全局最优。
