# θ 时钟与联合参数场有限编辑：保留物理钟的换时合同

本稿属于本轮 HCSN 的新数学衔接。只作推导与源码文档整理；科学求值、模型前向、资格执行、训练、原生调用和 checkpoint 编辑均为 **0**。既有实验、理论稿、源码、协议与 CI 不在本稿中修改。

## 1. 结论与本稿真正增加的内容

在同一个联合路径模型上，选取对被编辑权重没有额外显式依赖的严格正、有上下界、因果时钟。把操作时间状态扩为“原状态与物理时间”，并保留模型实际使用的历史，则换钟后的漂移和扩散分别为 \(b_\theta/a\)、\(\Sigma/\sqrt a\)。物理漂移编辑的白化方向变为 \(\Xi\delta/\sqrt a\)。

对于同一个物理观察终点，score 与完整参数 Gram 能量是逐路径恒等的。因此现有联合参数场 NDU 有限响应界可以转运到这套增广操作时间表示。此结论包含终点、payoff、reset 与不应期规则的一并转运；仅替换生成元中的时间单位不够。

固定物理终点 \(T\) 对应随机操作终点 \(A_T\)。固定操作终点 \(\tau_*\) 对应停止物理终点 \(C_{\tau_*}\)，是另一个观察合同；它需要停止 payoff 及覆盖 \(H=\tau_*/a_{\min}\) 的物理模型。两种合同不能互换后仍沿用同一终值或同一时间窗能量。

“时钟没有显式权重依赖”不要求不同权重下实现的钟路径相同。时钟可以读取随机状态；要求的是在每条 canonical 路径上使用同一个函数。若时钟函数本身随编辑变化，固定操作窗内的扩散系数通常也变化；第 11 节的二次变差例子说明，此时不能直接以纯漂移 Girsanov 比较两个操作时间 law。

本稿中的 \(a(t,\omega)\) 专指**时钟速率**，不是先前单 cell 仿射漂移 \(a+bt/T\) 中的截距。状态用 \(Y_\tau\)，有界任务收益用 \(\mathsf Y\)，两者不混用。

## 2. 承接来源与证明边界

主要数学来源是 [NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md](NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md)，20,014 B，SHA256 2c74fca409f01dd55f3592db691b4b277f2adba01b5f03d9aecb956fbcb9f1d6。其共同 canonical 路径、固定可逆噪声、可预测参数场、逐路径能量上界、固定 bounded payoff 和联合 NDU 常数，是本稿的物理时间起点。

[THETA_PFT_REVIEW.zh.md](THETA_PFT_REVIEW.zh.md) §2.2，全文 14,593 B，SHA256 608f022f96a360e08ddf100ef99519c89bef3569cbe5be3049778dd0c2d7e4ed，已区分倒钟下的 \(L/a\) 与在原物理钟加速所得的 \(aL\)，并要求延迟和折现一起换单位。本稿把该提醒推进为联合路径编辑的 score、能量和终点定理；没有把一般生成元的形式换写当作参数场界已经成立。

[THETA_LATEST_INCREMENT.zh.md](THETA_LATEST_INCREMENT.zh.md)，9,441 B，SHA256 b9195576fc8ab6c7c667e24a9361ae89616fd2f6079944069ec3b60375e13373，记录的 theta-theory 固定审读版本为 2b18bd0872dbaff354e18c80c4a599be6c37a8e7。其覆盖、规范自由度和机械模型边界保持原义；本稿不声称重新审完 theta 全仓，也不声称本稿补齐原 KR 机械极限、FH 与其他模型之间的识别或共同策略闭合。

以下换钟推导在本稿列出的扩散与可测性假设下独立完成。它不以未经审查的机械源定理为前提，也不给出新的机械实验、首达闭式或 HIA 数值实现。

## 3. 物理时间的共同模型与时钟假设

取有限物理窗 \([0,H]\)，固定初值与可逆矩阵 \(\Sigma\in\mathbb R^{n\times n}\)。在连续联合 canonical 路径空间上，

\[
dX_t=b_\theta(t,X)\,dt+\Sigma\,dW_t^\theta,\qquad
b_\theta=b_0+\Psi\theta,\qquad
\Xi=\Sigma^{-1}\Psi.
\tag{1}
\]

\(\theta\in\mathbb R^d\) 是共享权重。\(b_0,\Psi\) 是固定的非前瞻可预测路径泛函，可读取完整 cell 联合历史及已定义的固定因果 reset 映射，不假定 cell 独立。沿用来源稿的充分条件：

1. 基准方程存在非爆炸、唯一弱 law；漂移积分有意义。
2. \(\Xi\) 统一有界，且在共同路径域上有确定半正定矩阵上界

\[
\Gamma_H(X):=\int_0^H\Xi(t,X)^T\Xi(t,X)\,dt
\preceq\overline G_H.
\tag{2}
\]

3. 初值、噪声、状态含义、reset／不应期映射及所研究的物理 payoff 固定。全部待比较 law 由同一个双向 Girsanov 族构造。基准 law 与固定路径映射的良定义不由换钟替代证明。

新增时钟假设为：在同一原始 canonical 滤过上，固定一个 Borel 可测的可预测泛函 \(a(t,\omega)\)，并在共同路径域上满足

\[
0<a_{\min}\le a(t,\omega)\le a_{\max}<\infty.
\tag{3}
\]

其版本不按 law 或参数重新选择。时钟只使用当前可用历史，不读取未来、不读取待编辑参数的额外显式值。若公式使用 Brownian 驱动的某种重建，也必须确认它仍是一个参数无关的 canonical 泛函；把依赖基点的 \(W^\theta\) 直接写入时钟，不自动满足这一条件。

例如，固定可预测读出 \(\chi(t,\mathcal R(X))\) 后，

\[
a(t,X)=a_{\min}+(a_{\max}-a_{\min})
          \operatorname{sigmoid}\bigl(\chi(t,\mathcal R(X))\bigr)
\tag{4}
\]

可满足式(3)。\(\chi\) 可读取固定 Call／Put 特征或记忆的过去值；含跳跃的读出须选取合适的过去／左极限以保证可预测。编辑后状态分布变化不违反“固定泛函”。若同时编辑 \(\chi\) 的定义或其系数，则需要第 11 节之外的新合同。

本稿只使用**一个共同标量时钟作用于整个联合路径**。对相关 cell 分别采用互不相同的逆钟，不属于本定理；不能逐坐标照抄以下 Brownian 与相关结构公式。

## 4. 逆钟、物理时间状态与 Brownian 构造

逐路径定义

\[
A_t=\int_0^t a(s,X)\,ds,\qquad
C_\tau=\inf\{t\ge0:A_t\ge\tau\},\qquad
Y_\tau=X_{C_\tau}.
\tag{5}
\]

这里只在对应的物理模型已经定义的时间范围内使用逆钟。\(A\) 连续、严格递增、绝对连续，且

\[
a_{\min}t\le A_t\le a_{\max}t,\qquad
\frac{\tau}{a_{\max}}\le C_\tau\le\frac{\tau}{a_{\min}},
\qquad
\frac{dC_\tau}{d\tau}
 =\frac1{a(C_\tau,X)}
\quad\text{几乎处处}.
\tag{6}
\]

由于 \(\{C_\tau\le t\}=\{A_t\ge\tau\}\)，每个 \(C_\tau\) 是物理滤过的停止时刻。用操作滤过 \(\mathcal G_\tau=\mathcal F_{C_\tau}\)，定义

\[
B_\tau^\theta
 =\int_0^{C_\tau}\sqrt{a(s,X)}\,dW_s^\theta.
\tag{7}
\]

在确定操作窗 \([0,\tau_*]\) 上，先要求物理模型覆盖 \(H\ge\tau_*/a_{\min}\)。被换时的积分是连续局部鞅；有界停止时刻与有界 integrand 保证所用区间的平方可积性。其联合二次变差为

\[
[B^{\theta,i},B^{\theta,j}]_\tau
 =\delta_{ij}\int_0^{C_\tau}a(s,X)\,ds
 =\delta_{ij}\tau.
\tag{8}
\]

因此 Lévy 刻画给出 \(\mathcal G\) 下的标准 \(n\) 维 Brownian。若只观察至物理 \(T\)，同一构造在随机操作寿命 \(A_T\) 之前成立；所需的是该 Brownian 的停止过程，不声称在尚未定义的物理未来已经构造了模型。

记

\[
\widehat a_\tau=a(C_\tau,X),\quad
\widehat b_\theta(\tau)=b_\theta(C_\tau,X),\quad
\widehat\Psi_\tau=\Psi(C_\tau,X),\quad
\widehat\Xi_\tau=\Xi(C_\tau,X).
\tag{9}
\]

有限变差积分的换元和随机积分的时间替换给

\[
\boxed{
dC_\tau=\widehat a_\tau^{-1}\,d\tau,\qquad
dY_\tau=\frac{\widehat b_\theta(\tau)}{\widehat a_\tau}\,d\tau
          +\frac{\Sigma}{\sqrt{\widehat a_\tau}}\,dB_\tau^\theta.
}
\tag{10}
\]

这是严格正绝对连续的时间替换，不是对空间状态作 Itô 变换；因此没有另加的空间二阶修正项。即使 \(a\) 随状态随机变化，式(10)仍由式(7)—(8)和积分换元导出。

## 5. 为何必须保留 \(C\) 与实际历史

操作状态至少包含 \((Y_\tau,C_\tau)\)。知道这个增广路径在 \([0,\tau]\) 的历史，就能用 \(C\) 的连续逆重建原路径在 \([0,C_\tau]\) 的历史：

\[
X_t=Y_{A_t},\qquad 0\le t\le C_\tau.
\tag{11}
\]

于是式(9)可以解释为同一增广 canonical 历史上的固定泛函。物理输入的日历时刻、固定边界的时间标签、折现、记忆、reset 和 refractory 读出，都按这一重建解释，而不把 \(\tau\) 直接当作物理 \(t\)。

若原系数确为有限维 Markov 形式 \(b_\theta(c,y),a(c,y)\)，对光滑 \(\varphi(c,y)\)，增广生成元为

\[
\widetilde{\mathcal L}_\theta\varphi(c,y)
 =\frac1{a(c,y)}
   \left[
      \partial_c\varphi+b_\theta(c,y)\cdot\nabla_y\varphi
       +\frac12\operatorname{tr}
          \bigl(\Sigma\Sigma^T\nabla_y^2\varphi\bigr)
   \right].
\tag{12}
\]

原物理记忆若满足 \(dq_t=f(t,X,q_t)\,dt\)，对应操作时间方程为 \(dq_\tau=f(C_\tau,Y,q_\tau)\,d\tau/\widehat a_\tau\)。物理折现累计 \(\int_0^t\rho(s,X)\,ds\) 同样改为 \(\int_0^\tau \widehat\rho_s\,ds/\widehat a_s\)。

对任意历史依赖的 \(a,b_0,\Psi\)，仅增加一个 \(C\) 分量**不证明**过程成为有限维 Markov。需要保留足以重建系数的真实历史，或另外证明某个有限记忆实现等价。

增广扩散在 \(C\) 分量上退化，且在 \(Y\) 分量上随状态变化。它不再字面满足来源稿“固定可逆常矩阵”的形式。因此后续结论通过物理 law 的固定路径变换和明确的 score 恒等式导出，不把原定理在变形后不加检查地重新引用。

## 6. Score 与完整 Gram 的逐路径不变性

在相同增广 canonical 历史上，参数增量 \(\delta\) 引起的操作漂移增量是 \(\widehat\Psi_\tau\delta/\widehat a_\tau\)，时钟分量没有额外的显式漂移增量。将它用 \(Y\) 分量的扩散白化，得到

\[
\left(\frac{\Sigma}{\sqrt{\widehat a_\tau}}\right)^{-1}
   \frac{\widehat\Psi_\tau\delta}{\widehat a_\tau}
 =\frac{\widehat\Xi_\tau\delta}{\sqrt{\widehat a_\tau}}.
\tag{13}
\]

令 \(S\) 是下面实际使用的共同 canonical 停止时刻之一：固定物理 \(T\le H\)，或固定操作 \(\tau_*\) 对应的 \(C_{\tau_*}\le H\)。定义物理停止 score 和矩阵能量

\[
Z_\delta^\theta(S)
 =\int_0^S\langle\Xi(t,X)\delta,dW_t^\theta\rangle,\qquad
\Gamma_S=\int_0^S\Xi(t,X)^T\Xi(t,X)\,dt.
\tag{14}
\]

这里及本文所称 score 的“逐路径恒等”，严格含义是：在基准 law 下选择随机积分的共同连续版本，再用等价测度和来源稿的基点代数关系固定其他参数版本，相关过程等式几乎处处／不可分辨地成立，故可在本稿的停止时刻求值。它不是说每一条任意连续 canonical 路径都已定义 Itô 积分。相比之下，\(\Gamma_S\) 的普通时间积分换元在所列共同路径域内逐路径成立。

由式(7)的随机积分换时以及 \(dt=d\tau/\widehat a_\tau\)，

\[
\boxed{
Z_\delta^\theta(S)
 =\int_0^{A_S}
      \left\langle\frac{\widehat\Xi_\tau\delta}
                         {\sqrt{\widehat a_\tau}},
                    dB_\tau^\theta\right\rangle,
\qquad
\Gamma_S
 =\int_0^{A_S}
       \frac{\widehat\Xi_\tau^T\widehat\Xi_\tau}
            {\widehat a_\tau}\,d\tau.
}
\tag{15}
\]

它保留整个 \(d\times d\) 矩阵，包括交叉方向的内积；不是仅保留某一个方向的期望。具体地，

\[
Q_{\delta,\gamma}(S)
 =\delta^T\Gamma_S\gamma
 =\int_0^{A_S}
       \frac{\langle\widehat\Xi_\tau\delta,
                    \widehat\Xi_\tau\gamma\rangle}
            {\widehat a_\tau}\,d\tau.
\tag{16}
\]

物理模型已经使用 \(\Xi=\Sigma^{-1}\Psi\)，因此此 Gram 是**已经白化的能量**。式(15)之外不再额外乘一个噪声倒平方，也不因为时钟有上下界而平白增加 \(a_{\max}/a_{\min}\) 系数。

来源稿的双向换测度在 \(\mathcal F_H\) 上成立。其真密度 martingale 停于有界 \(S\)，给出

\[
\left.\frac{dP_{\theta+\delta}}{dP_\theta}\right|_{\mathcal F_S}
 =\exp\left(
       Z_\delta^\theta(S)-\frac12\delta^T\Gamma_S\delta
      \right).
\tag{17}
\]

停止指数是对物理终窗密度作条件期望所得，而不是把一个任意随机时间代进仅对确定时刻成立的公式。这里 \(S\le H\) 与式(2)提供一致的能量控制；所需指数可积性由同一个有界能量 Novikov 条件保证。

由于增广换钟是参数无关的可测变换，且其完整停止历史可重建原停止历史，式(17)也正是对应增广操作路径 law 的密度。用式(15)即可在操作表示中写成相同随机指数。反向构造的
\(W_t^\theta=\int_0^{A_t}\widehat a_s^{-1/2}\,dB_s^\theta\)
具有二次变差 \(tI\)，并恢复式(1)。因此，在满足式(10)及同一历史重建规则的非爆炸解类中，弱 law 的存在和唯一性由路径变换及反变换转运；没有额外要求操作表示具有强解唯一性。

若丢弃 \(C\)、物理终点标记或必要历史，得到的只是更小的观测。其 score 一般是完整 score 在该观测下的条件期望，不能不加论证仍称完整 score 与 Fisher 信息原样保留。本文的不变性针对保留时间合同的增广观察。

## 7. 固定物理终点：随机操作终点与完全相同的目标

固定物理 \(T\le H\)。对应的操作终点是

\[
\tau_T=A_T,\qquad
a_{\min}T\le\tau_T\le a_{\max}T,\qquad
C_{\tau_T}=T.
\tag{18}
\]

在增广操作滤过下，\(\tau_T=\inf\{\tau:C_\tau\ge T\}\) 是停止时刻。若时钟依赖路径，\(\tau_T\) 通常随机；它的分布可随 \(\theta\) 改变。但“到 \(C=T\) 停止”仍是同一个增广 canonical 规则，没有显式参数依赖。

令 \(\mathsf Y_T\) 是原来固定的、有界物理路径 payoff。操作表示必须定义为重建原物理历史后使用同一 payoff：

\[
\widetilde{\mathsf Y}_T
   =\mathsf Y_T\circ\text{重建映射}.
\]

因此对每个参数点，

\[
E_\theta\widetilde{\mathsf Y}_T
 =E_\theta\mathsf Y_T,\qquad
\operatorname{Var}_\theta(\widetilde{\mathsf Y}_T)
 =\operatorname{Var}_\theta(\mathsf Y_T).
\tag{19}
\]

固定同一 NDU profile 后，\(F(\theta)\)、\(U(\theta)\) 以及它们存在的一、二阶参数导数也完全相同。联合 score 的一致性来自式(15)，并没有忽略因参数变化而改变的实现钟路径。

若原窗已知 \(\Gamma_T\preceq\overline G_T\)，换钟后仍使用同一个 \(\overline G_T\)。所有基于该矩阵的有限响应界、在共同盒中的实际增量约束、精确线性保护空间，以及对应的最小上界能量提案都可保留。

这是关于同一目标、同一参数方向与同一白化能量的结论。求积误差、离散步长、内存与执行费用没有由式(19)得到等式或优势；严格实数的表示等价也不证明两个浮点实现相等。

一个简单单位核对是常数钟 \(a\equiv c>0\)。此时 \(C_\tau=\tau/c\)、\(B_\tau^\theta=\sqrt c\,W_{\tau/c}^\theta\)，

\[
\int_0^{cT}
   \frac{\Xi(\tau/c,X)^T\Xi(\tau/c,X)}c\,d\tau
 =\int_0^T\Xi(t,X)^T\Xi(t,X)\,dt.
\tag{20}
\]

固定物理 \(T\) 必须积分到 \(cT\)。把操作上限继续写成 \(T\) 会改成观察物理 \(T/c\)，不是式(19)的同一个实验。

## 8. 固定操作终点：有界停止时间的能量与导数界

现在固定 \(\tau_*>0\)，取 \(S=C_{\tau_*}\)。需要在

\[
H=\tau_*/a_{\min}
\tag{21}
\]

上建立第 3 节的全部物理假设。若目前模型只在 \([0,T]\) 上有这些合同，则仅当 \(\tau_*\le a_{\min}T\) 时可以直接使用；否则须先扩展物理模型并证明新窗上的适定性、能量与 payoff 界。

因为 \(S\le H\) 且 integrand 的矩阵平方半正定，

\[
\Gamma_S
 =\int_0^{\tau_*}
   \frac{\widehat\Xi_\tau^T\widehat\Xi_\tau}{\widehat a_\tau}\,d\tau
 \preceq\Gamma_H\preceq\overline G_H.
\tag{22}
\]

如有更紧的统一停止窗矩阵上界 \(\overline G_{\tau_*}^{\rm stop}\)，可以替换 \(\overline G_H\)，但须逐路径、对全部待比较 law 有效。若仅知道
\(\|\Xi(t,\omega)\|_{\rm op}\le L\)，一个明确的充分界为

\[
Q_\delta(S)\le
 \frac{L^2\tau_*}{a_{\min}}\|\delta\|^2,
\qquad
\overline G_{\tau_*}^{\rm stop}
 =\frac{L^2\tau_*}{a_{\min}}I.
\tag{23}
\]

若有共同确定 \(\Lambda(t)\) 使 \(\Xi(t,\omega)^T\Xi(t,\omega)\preceq\Lambda(t)\)，则也可用
\(\int_0^H\Lambda(t)\,dt\)。有限样本中观察到的最大钟时长或最大能量不自动是式(22)—(23)的确定上界。

固定操作窗 payoff 必须是同一个有界 canonical 泛函，例如完整停止历史的固定读出
\(\mathsf Y^{\rm op}_{\tau_*}(X_{\cdot\wedge C_{\tau_*}})\)。
这里 \(C_{\tau_*}\) 虽依赖随机路径，却由同一个时钟规则决定。其基点导数不是对随机实现轨迹逐点求导，而是通过式(17)换测度：

\[
Dm_\theta[\delta]
 =E_\theta[\mathsf Y^{\rm op}_{\tau_*}Z_\delta^\theta(S)],
\]

\[
D^2m_\theta[\delta,\gamma]
 =E_\theta\!\left[
 \mathsf Y^{\rm op}_{\tau_*}
  \{Z_\delta^\theta(S)Z_\gamma^\theta(S)
       -\delta^T\Gamma_S\gamma\}\right].
\tag{24}
\]

这个表达式不遗漏一个另外的“停止时刻路径导数”：停止规则已经固定在 canonical payoff 与停止密度中。若改用强耦合下的路径微分计算 \(C^\theta\)，则必须自行处理其可微性和链式项；本稿没有宣称该路径算法等价或处处存在。

为核对 C2 而非仅写形式导数，可从基准 law 定义共同版本
\(Z^0(S)=\int_0^S\Xi^T dW^0\)、\(\Gamma_S\)。当前 score 为 \(Z^\theta(S)=Z^0(S)-\Gamma_S\theta\)，停止密度是
\(\exp(\theta^TZ^0(S)-\theta^T\Gamma_S\theta/2)\)。
式(22)使停止 score 在各确定方向有一致指数矩；参数紧集内密度及其前两阶导数由可积的指数乘多项式控制。对固定 bounded payoff 可逐项微分，得到式(24)及连续二阶导数，与来源稿同样不需要单路径 spike 的可微性。

令收益范围宽为 \(R\)，\(e_\delta=\delta^T\overline G_{\tau_*}^{\rm stop}\delta\)。停止 martingale 的均值、Itô 等距与中心化给出

\[
E_\theta Z_\delta(S)=0,\quad
E_\theta Z_\delta(S)^2=E_\theta Q_\delta(S)\le e_\delta,
\]

\[
|Dm_\theta[\delta]|\le\frac R2\sqrt{e_\delta},\qquad
|D^2m_\theta[\delta,\delta]|\le R e_\delta.
\tag{25}
\]

第二个界使用
\(E|Z_\delta^2-Q_\delta|\le2E Q_\delta\)，不假定给定随机二次变差后 score 为 Gaussian。即使物理 \(\Xi(t)\) 是确定函数，随机 \(C_{\tau_*}\) 也通常产生停止 score；不得仅凭确定的原 integrand 继续套确定时窗 Gaussian 的 \(\varphi(1)\) 常数。

反过来，在第 7 节的固定物理终点合同中，若原模型确已满足更强的确定特征 Gaussian 定理，则该更强界可凭完整路径恒等式转运。这里的依据是与原 score 相等，不是声称随机操作 integrand 普遍具有条件 Gaussian 分布。

## 9. 联合 NDU 有限响应界的转运

对第 7 或第 8 节各自明确的同一个 bounded payoff，设
\(\mathsf Y\in[\ell,u]\)、\(R=u-\ell\)，并固定

\[
m=E_\theta\mathsf Y,\qquad v=\operatorname{Var}_\theta\mathsf Y,\qquad
F=m-\lambda(\sqrt{1+v}-1),\qquad
\mathcal H(U)=\kappa U+\varepsilon\log\cosh U=F,
\]

\[
\lambda\ge0,\qquad \kappa>\varepsilon\ge0.
\tag{26}
\]

在固定物理 \(T\) 的情况取 \(\overline G=\overline G_T\)；在固定操作 \(\tau_*\) 的情况取式(22)中有效的停止窗上界。记
\(e_\delta=\delta^T\overline G\delta\)。来源稿的联合常数为

\[
L_F=\frac R2+\frac{\lambda R^2}{4\sqrt2},\qquad
B_F^{\rm joint}=R+\frac{\lambda R^2}{2}+\frac{\lambda R^4}{32},
\]

\[
B_U^{\rm joint}
 =\frac{B_F^{\rm joint}}{\kappa-\varepsilon}
    +\frac{\varepsilon L_F^2}{(\kappa-\varepsilon)^3}.
\tag{27}
\]

它们在本合同下适用的原因可逐项跟踪：均值使用式(25)；方差取两份**完整联合路径与其各自时钟**的独立副本，用
\(D=(\mathsf Y^{(1)}-\mathsf Y^{(2)})^2/2\) 表示，得到

\[
|Dv[\delta]|\le\frac{R^2}{2\sqrt2}\sqrt{e_\delta},
\qquad
|D^2v[\delta,\delta]|\le R^2e_\delta.
\tag{28}
\]

两份路径内部的 cell 相关性没有拆分，两个实现钟也不必相同。将式(25)、(28)代入 \(F\) 的完整链式法则，再用
\(\kappa-\varepsilon\le\mathcal H'(U)\le\kappa+\varepsilon\)，给

\[
|DF[\delta]|\le L_F\sqrt{e_\delta},\qquad
|D^2F[\delta,\delta]|\le B_F^{\rm joint}e_\delta,\qquad
|D^2U[\delta,\delta]|\le B_U^{\rm joint}e_\delta.
\tag{29}
\]

沿可行参数线段积分，

\[
|F(\theta+\delta)-F(\theta)-g_F^T\delta|
 \le \frac{B_F^{\rm joint}}2\,\delta^T\overline G\delta,
\qquad g_F=\nabla F(\theta).
\tag{30}
\]

关于 \(U\) 也有用 \(g_U,B_U^{\rm joint}\) 替换后的界。这些是同一 law／payoff 合同上的实数界，不宣称关于权重的全局凹性。

若 \(\overline G\) 正定、\(g_F\ne0\)，指定名义线性响应 \(d>0\) 时，仍可使用

\[
\delta_*=\frac{d\,\overline G^{-1}g_F}
                    {g_F^T\overline G^{-1}g_F},
\qquad
e_*=\frac{d^2}{g_F^T\overline G^{-1}g_F}.
\tag{31}
\]

这是线性等式下最小**上界能量**的提案。实际盒、保护约束与参数量化仍须处理；同一物理目标换钟不会消除这些限制，也不会使保守矩阵自动等于真实期望 Gram。半正定矩阵应在允许值域／保护子空间上处理，不直接声称唯一解。

更贴近实际编辑的合同是：获得同一目标真实基点梯度的严格包含 \(g_{F,j}\in I_j\)，从实际父参数及写后字节解码 \(\delta_{\rm app}\)，向外计算

\[
I_{\rm lin}\supseteq\sum_j I_j\delta_{{\rm app},j},\qquad
\overline e\ge\delta_{\rm app}^T\overline G\delta_{\rm app},\qquad
\overline c\ge B_F^{\rm joint}/2,
\]

\[
B_{\rm resp}
 =\max|I_{\rm lin}-d|+\overline c\,\overline e.
\tag{32}
\]

如果整个参数线段可用、目标与源身份固定且 \(B_{\rm resp}<d\)，则

\[
\Delta F\ge d-B_{\rm resp}>0,\qquad
\boxed{\Delta U\ge\frac{d-B_{\rm resp}}{\kappa+\varepsilon}>0.}
\tag{33}
\]

例如门 \(B_{\rm resp}\le\eta d\)、\(0<\eta<1\)，给
\(\Delta U\ge(1-\eta)d/(\kappa+\varepsilon)\)。它保留实际增量的线性残差，不能对舍入后的参数继续使用未舍入提案的能量。

本稿没有计算相关联合网络的 \(g_F\)，也没有构造新的严格梯度求值器。原单 cell 的解析导数不能直接代替带记忆、相关噪声与反馈的联合梯度。实际 inverse-clock、积分、区间和浮点误差也需要各自的有效控制；一个实数换钟恒等式不自动把普通数值参考变成包含界。

## 10. 物理不应期、事件测度与操作时间等待

设一个 spike 在物理 \(s\) 发生，物理不应期为固定 \(r>0\)。释放时间仍为物理 \(s+r\)。在模型覆盖这段物理时间时，对应的操作时间等待是

\[
\Delta\tau_r=A_{s+r}-A_s
 =\int_s^{s+r}a(t,X)\,dt,
\qquad
a_{\min}r\le\Delta\tau_r\le a_{\max}r.
\tag{34}
\]

一般情况下这段等待随机且依赖路径，不能在操作时间仍写成同一个固定 \(r\)。仅当时钟在该段为已知常数 \(c\) 时，才得到固定等待 \(cr\)；\(c=1\) 才保留数值 \(r\)。

一种直接的状态实现是记录物理年龄 \(\alpha_t\)：在 spike 时置零，随后按 \(d\alpha_t=dt\) 推进，并在 \(\alpha_t=r\) 达到释放条件。操作表示必须使用

\[
d\widetilde\alpha_\tau
 =\widehat a_\tau^{-1}\,d\tau,\qquad
\widetilde\alpha_{\tau_{\rm spike}}=0,\qquad
\text{释放条件 }\widetilde\alpha_\tau=r.
\tag{35}
\]

这也可由 \(C_\tau-C_{\tau_{\rm spike}}=r\) 实现。reset 发生位置、阈值的物理时间标签以及其余状态按固定原映射重建。连续潜在驱动 \(X\) 在不应期仍存在，固定读出映射可忽略其中暂不使用的增量；若改为直接停掉驱动噪声或把 reset 跳跃当作式(1)的 \(X\)，应另外证明相应 law，而不是把它混入本稿的可逆扩散合同。

严格递增的换钟保留单路径事件顺序。若物理事件为 \(t_k\)，操作事件为 \(\tau_k=A_{t_k}\)。因此固定物理终点时的计数满足

\[
N_T^{\rm phys}
 =\#\{k:\tau_k\le A_T\}.
\tag{36}
\]

固定操作终点时则是 \(\#\{k:\tau_k\le\tau_*\}=N_{C_{\tau_*}}^{\rm phys}\)。在原 reset 距离正、首事件严格晚于零且后续事件至少被物理不应期 \(r\) 分隔的合同下，可用

\[
N_{C_{\tau_*}}^{\rm phys}
 \le \left\lceil\frac{\tau_*}{a_{\min}r}\right\rceil.
\tag{37}
\]

这提供一个可用于 bounded payoff 的确定上界；若初始即可计入 spike 或 reset 规则不同，计数上界必须相应重建。不能把式(37)作为所有事件约定的无条件公式。

事件随机测度按单路径推前：

\[
\mathcal N^{\rm op}(D)
 =\sum_k1_{\{A_{t_k}\in D\}},\qquad
E_\theta\mathcal N^{\rm op}(D)
 =E_\theta\sum_k1_{\{A_{t_k}\in D\}}.
\tag{38}
\]

当 \(A\) 随路径随机变化时，不能只用已知的物理平均事件测度，按某个平均钟作确定变量替换就得到式(38)。即便相关密度存在，也须处理事件与时钟的联合分布。固定物理计数的路径恒等式没有推出闭合的操作时间强度公式，更没有把有限随机 cell 的联合边际闭合问题解决。

## 11. 时钟本身进入编辑参数时，为什么旧论证不能直接使用

设现在使用 \(a_\theta(t,\omega)\)，而不仅是固定 \(a(t,\omega)\) 在不同 law 下取不同随机值。操作系数变为

\[
\widetilde b_\theta=\frac{b_\theta}{a_\theta},\qquad
\widetilde\Sigma_\theta=\frac{\Sigma}{\sqrt{a_\theta}},
\qquad
\frac{dC^\theta_\tau}{d\tau}=\frac1{a_\theta}.
\tag{39}
\]

在同一操作 canonical 坐标上，编辑通常改变扩散与物理钟分量的有限变差系数。它不能只由
\(\delta b_\theta/a_\theta\) 的漂移增量描述。参数相关的时间变换也不再是所有参数共用的那一个路径观察映射。

最直接的反例没有任何漂移或反馈。令物理
\(X_t=\sigma W_t\)、\(\sigma>0\)，选常数时钟 \(a\equiv c>0\)。固定操作窗 \([0,\tau_*]\) 上，

\[
Y_\tau^{(c)}=\sigma W_{\tau/c},\qquad
[Y^{(c)}]_\tau=\frac{\sigma^2}{c}\tau.
\tag{40}
\]

取不同 \(c_1,c_2\)。沿同一确定的二进制细分序列取得的 quadratic variation 极限，分别几乎必然等于
\(\sigma^2\tau_*/c_1\) 与 \(\sigma^2\tau_*/c_2\)。这给两个互不相交的可测满概率路径集合，所以两种固定操作窗的 \(Y\) law 互相奇异。增广状态的物理钟 \(C_\tau=\tau/c\) 也直接显示不同支持。

等价测度下改变漂移不能改变连续路径的二次变差。因此不存在一个保持该固定操作坐标、仅通过纯漂移 Girsanov 随机指数把上述两个 law 相互变换的通用办法。式(15)—(17)不能在 \(a_\theta\) 变化后不加修改地继续使用。

这不意味着任何时钟参数都无法研究。可以返回共同物理路径模型，把不同观察窗、读出或时间变换写成新的参数相关泛函；也可以另建满足绝对连续性条件的受限共同模型。但两种做法都需要额外证明。只给 \(a_\theta\) 一个统一正下界，或把它的导数塞入原漂移 score，都不能消除式(40)的反例。

特别要区分两件事：固定函数 \(a(t,X)\) 因为状态 law 改变而呈现不同实现路径，是第 3—10 节允许的；对同一条 canonical \(X\) 也会因权重标签而改变数值的 \(a_\theta(t,X)\)，是本节的新问题。

## 12. Payoff 或其他观察规则显式依赖参数时的额外项

即使时钟固定，若真正目标是 \(\mathsf Y_\theta(X)\) 而不是同一个 \(\mathsf Y(X)\)，只有收益值域有界仍不足以沿用式(25)—(30)。假设另外证明 \(\mathsf Y_\theta\) 的前两阶参数导数存在，并有足够的统一可积支配，令 \(S\) 为本稿允许的固定 canonical 停止规则。

**使用以下停止 score 还要求：** 对全部待比较参数及方向，\(\mathsf Y_\theta\)、\(D\mathsf Y_\theta[\delta]\) 与 \(D^2\mathsf Y_\theta[\delta,\gamma]\) 都对同一个 \(\mathcal F_S\) 可测，即只读取相同停止历史。若 payoff 或参与微分的量读取了 \(S\) 之后的信息，应改用覆盖这些信息的完整物理窗 \(H\) 的密度与 \(Z^\theta(H)\)、\(\Gamma_H\) 及其能量上界，不能继续使用下面的停止 score。共同停止规则、参数可微性与可积支配并不单独保证这一可测性条件。

\[
Dm_\theta[\delta]
 =E_\theta\left[
    D\mathsf Y_\theta[\delta]
     +\mathsf Y_\theta Z_\delta^\theta(S)
   \right],
\tag{41}
\]

\[
\begin{aligned}
D^2m_\theta[\delta,\gamma]
=E_\theta\bigl[
 &D^2\mathsf Y_\theta[\delta,\gamma]
  +D\mathsf Y_\theta[\delta]Z_\gamma^\theta(S)
  +D\mathsf Y_\theta[\gamma]Z_\delta^\theta(S)\\
 &+\mathsf Y_\theta
    \{Z_\delta^\theta(S)Z_\gamma^\theta(S)
                -\delta^T\Gamma_S\gamma\}
\bigr].
\end{aligned}
\tag{42}
\]

这些额外项必须进入均值、方差和 NDU 的复合界。统一的收益范围并不自动给出其参数导数的界。阈值、边界、reset、解码器或评分函数直接随编辑变化时，单路径泛函可能还不具备这里假定的可微性，需要其他方法，不能形式上写一个零的额外项。

同理，若风险系数、隐式 utility profile 或费用随权重改变，式(26)的固定 profile 假设不再成立。所求目标与对应误差预算必须重建。

本稿对 \(S=C_{\tau_*}\) 的式(24)与本节并不矛盾：前者的停止规则是**同一固定时钟泛函**，其随机路径依赖已由 law 导数处理；本节处理的是除路径 law 外又出现的显式参数依赖。

## 13. 对 θ—HCSN 参数场接口的明确含义

这个结果提供了一个可复核的衔接：先在具有共同 canonical law 的联合扩散模型上建立参数场能量和 NDU 响应界，再把它连同物理钟、必要历史与事件规则传到严格正的操作时钟表示中。固定 Call／Put 特征可以参与时钟或漂移，但它们的定义、输入单位与参数依赖必须在该步骤冻结。

对实际接口，至少需要保存或能重建以下内容：

1. 物理与操作时间的对应状态 \(C_\tau\)，以及结束条件究竟是 \(C=T\) 还是 \(\tau=\tau_*\)。
2. 同一个时钟泛函、其严格正上下界与模型真正使用的历史／记忆状态。
3. 完整联合噪声矩阵及已白化参数场能量，不能只保留各 cell 边际方差。
4. 物理年龄或等价的释放时间信息，使不应期按式(34)—(35)执行。
5. 同一个 payoff、profile、原参数身份、真实梯度包含及实际量化后增量。

这些是数学接口要求。现有 HIA 合成双 word 写入与回滚能够记录某些参数字节的身份和替换，但没有执行本稿的随机逆钟、联合 law、停止 score 或积分界。此前正谱核近似的全时间误差也只覆盖其已声明核，不自动包含任意时钟学习、钟状态迁移或上述联合随机积分。

时间替换本身重表达已有路径模型，没有凭此产生新的神经网络训练结果，也没有证明模型规模成本、泛化、参数可辨识性或替代 BP 的优势。若同一物理目标被精确转运，它的 NDU 数值与梯度保持相同；是否降低取得这些量的实际费用，需要另外的算法和实验。

| 项目 | 本稿状态 | 实际仍需提供的条件或证据 |
| --- | --- | --- |
| 正、有界、参数无显式依赖的共同时钟 | 条件下完成换钟与逆钟推导 | 具体时钟满足共同 canonical 可测性、因果性与正下界 |
| 固定物理终点的 score／Gram | 完成逐路径恒等式 | 保留物理钟、终点和重建所需历史 |
| 固定操作终点的停止界 | 完成有限 \(H=\tau_*/a_{\min}\) 上界 | 该物理窗上的 law、能量和 bounded payoff 合同 |
| 联合 NDU 有限响应与正增益 | 条件下转运现有界 | 同一联合真实梯度的有效包含、实际参数与可行域 |
| 物理不应期 | 完成年龄与操作等待换算 | 实现确实使用物理年龄，不能沿用固定操作 \(r\) |
| 时钟本身随权重变化 | 不能直接套纯漂移定理 | 新的共同表示、绝对连续性或显式参数泛函分析 |
| 多 cell 各自时钟、平均强度闭合 | 本稿未证明 | 异步联合模型或事件与时钟的联合分布分析 |
| theta 原机械 KR／其他源闭合 | 不在本稿结论内 | 各机械源自己的极限、相关、尺度与策略合同 |
| 完整 HIA 执行与训练优势 | 未执行、未证明 | 数值实现、实际费用与同任务对照 |

## 14. 范围与冻结说明

全部公式是所列假设下的精确实数／概率论结论。本文未新增 clock 资格样本、采样路径、求积参考、训练或远端任务；没有把浮点输出、有限样本最大值或实验交叉一致解释成严格路径能量包含。

若允许 \(a_{\min}=0\)，逆钟可能出现无限等待或丧失本稿的有界停止控制；若累计钟 \(A\) 本身含跳跃，则连续逆和式(10)也不再自动成立。时钟速率 \(a\) 的可预测跳变则已允许，因为其积分 \(A\) 仍连续。这些被排除的情况需要新合同，不属于本文假设的延伸省略。

本文是对联合参数场和 θ 时钟接口的独立增量稿。旧论文、有限状态模块、renewal 资格、严格漂移编辑及新 boxed NDU 源／协议／CI 均保持原冻结身份。源码未实现本文新钟模型，科学执行为零。



