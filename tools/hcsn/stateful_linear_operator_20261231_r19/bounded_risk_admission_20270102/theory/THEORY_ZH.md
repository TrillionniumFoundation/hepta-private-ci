# 多 Cell 有界执行：最小风险、单侧保持与停止熵误差界

2027-01-02；固定审阅源：TrillionniumFoundation/hepta-private-ci@19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0。本件为执行器重置后的明确后继稿，不冒充此前文稿字节或原 RESULT。SOURCE_PROVENANCE.json 保存七份固定全文来源，Git blob 均已重新重算一致。

原森林理论已有完整计数资源消息和固定根反馈；path_edit_admission 第 5 节已有一般路径 KL；SINGLE_EVENT_THEORY 已有单 Cell 风险下限、裁剪缺口和平方误差；CONTINUOUS_ENCLOSURE_THEORY 已有单 Cell 向外算术和占用运输。本件不重复认领费用振幅平方界或平方根合成界。新增是多 reset 风险下限、单侧保持的完整局部化、能量可积性、正确方向风险转移及停止余项。连续保持余额另见 HOLD_RISK_BUDGET_ZH.md。

## 1. 完整路径与概率律

原绝对截止 T、完整确定初态、独立被动 Brownian 噪声、首达顺序、reset 与确定不应期固定。活动相位为
\[
dX_i=(-\beta_i+u_i)dt+\sigma_i dW_i,\quad
\sigma_i=\sqrt{2D_i},\ D_i>0,\qquad
\ell(u)=\lambda\sum_{i\,active}u_i^2/(4D_i).
\]
命中后等待 \(r_i>0\)，再从 \(a_i>0\) 释放；不应期没有活动动作或噪声。完整未来计数支持有限，不以样本最大计数代替。费用历史 n 与资源账 b 分开，\(w_i\ge0\)，原事件是
\(A=\{b+\sum_iw_iM_i(T)>B\}\)。
原费用 \(C=F(n+M)-F(n)+g_0\) 允许 signed 系数，在完整支持上有界。额外观察、owner、设备费用仍需接入合同。

P 是原被动完整路径律。固定根 \(\delta\ge0\)，令
\[
G=C+\delta1_A,\quad L_T^\delta=e^{-G/\lambda}/Z_\delta,\quad
Z_\delta=E_Pe^{-G/\lambda},\quad V_\delta=-\lambda\log Z_\delta,\quad
dQ_\delta=L_T^\delta dP.
\]
Q0 是同一原费用且 δ=0 的律。实际律 \(\widehat Q\) 使用可预见 \(|\widehat u_i|\le U_i<\infty\)，可依赖全部过去及控制器记忆。默认完整 Brownian 驱动滤过；状态路径丢弃创新或增添随机化时，应另核 KL 等式，不能用终端计数 KL 替代路径 KL。

保持执行应固定动作、时刻、相位门控和记忆转移，必要时纳入锚点、持有动作和 pending。所有期望的概率律下标不可互换。

## 2. 多 Cell、多 reset 的最小越界风险

**定理 1。** 全部有界适应策略的最小原越界风险由每个活动 Cell 恒取 +Ui 达到，记为 QU。它的完整计数独立，因而
\[
\boxed{\inf_{|u_i|\le U_i}Q^u(A)=Q_U(A)
=\sum_m1_{\{b+\sum_iw_im_i>B\}}\prod_i p_i^U(m_i).}
\]
费用图耦合不改变此风险下限；+U 未必最小化原费用。

**证明。** 置 \(d_i=\beta_i-U_i\)。活动位置 x 的尾计数为
\(F_{d_i}(s-(k-1)r_i,x+(k-1)a_i)\)；不应年龄 z 时先等 \(v_i=r_i-z\)，改成
\(F_{d_i}(s-v_i-(k-1)r_i,ka_i)\)。
有效余时非正时为 0。身份由首达 Laplace 变换
\[
E[e^{-\eta\tau_x};\tau_x<\infty]
=\exp\{[d-\sqrt{d^2+4D_i\eta}]x/(2D_i)\}
\]
的距离相加证明，包含缺陷分布。F 对初始距离递减。固定其他节点计数后，原事件是本节点的尾事件，所以
\(f(t,S)=Q_U(A\mid S_t=S)\) 满足 \(f_{x_i}\le0\) 与
\((\partial_t+\mathcal L^U)f=0\)。沿任意实际耦合适应动作，
\[
(\partial_t+\mathcal L^{\widehat u})f
=\sum_{active}(\widehat u_i-U_i)f_{x_i}\ge0.
\]
在正余时、有限坐标且离边界有正距离的停止域使用 Itô。命中前 x→0 的律等于立即增加一次事件后从 age=0 续接，更新 n、b 后 f 迹相同；释放迹等于 active reset a，没有重启 T。正等待保证有限事件数，可拼接为有界局部次鞅，故是真次鞅。

原首达/renewal 时刻在确定 T 无原子，有界 Girsanov 律与 P 等价，终端为原 1A；恰好 T 的确定释放不新增事件。取期望给下界。+U 使漂移为零，且其各节点独立，达到等号。∎

实际 Cell 不必独立；不能把跨 Cell 停时切出的 Brownian 段未经证明便称为联合独立。若向外结果为 [f−,f+]，ε<f− 严格不可行，f+≤ε 证明 +U 可行，其余未分辨。正尾部不能设零。

## 3. 固定根对偶的一侧风险条件

令 \(r_t=Q_\delta(A\mid\mathcal F_t)\)，在 Qδ 下是连续有界鞅，终端为 1A。内部令 \(g_i=\partial_{x_i}r\)，\(u_i^\delta=2D_i\partial_{x_i}\log h_\delta\)。

**定理 2。** 若实际执行器在 \(dt\times\widehat Q\) 几乎处处满足
\[
\boxed{\sum_{active}(\widehat u_i-u_i^\delta)g_i\le0,}
\]
并保持原物理迹与截止，则实际风险不大于根参考风险。

**证明。** 局部化后，
\[
dr_t=\sum_i\sigma_i g_i\,dW_i^{\widehat Q}
+\sum_i(\widehat u_i-u_i^\delta)g_i\,dt.
\]
命中前分区与风险分子有相同即时费用因子，在比值中消去，故风险迹粘合；释放也粘合。保持时刻只改漂移，不使 r 跳跃。上述条件使 r 为有界局部超鞅，升级为超鞅，取终端期望即得。无需先假设梯度全域有界。∎

数值重构场须另包残差、接口、末端和远场。真系数一点的幅度盒与半空间相交当且仅当
\(-\sum_iU_i|g_i|\le\sum_i g_i u_i^\delta\)。
对名义 v 最小化 \(\sum_i(u_i-v_i)^2/(4D_i)\)，唯一投影为
\(u_i(\eta)=\operatorname{clip}_{[-U_i,U_i]}(v_i-2D_i\eta g_i)\)，配合半空间与互补条件；乘子方程单调分段线性。它不授予全域或保持段资格。区间梯度须用鲁棒约束。

根可行不保证该半空间处处可行；本过滤器失败后任意切 +U 不自动继承定理 2。一般耦合费用不能假设 gi≤0。例如二元计数 w=(1,2),B=1，事件只依赖第二节点，正 J n1n2 可使节点 1 命中的条件倾斜压低节点 2 风险，从而第 1 位置偏导为正。

## 4. 完整路径能量可积性

记 \(v_i=1_{active}\widehat u_i/\sigma_i\)、\(A_U=\sum_iU_i^2/(4D_i)\)。
实际密度 \(\widehat L_t=\mathcal E(\int v\,dW^P)\) 是真鞅，且
\(E_{\widehat Q}\log\widehat L_T=E_{\widehat Q}\int|v|^2/2\le A_UT\)。
G 有界使 \(L_t^\delta=E_P[L_T^\delta\mid\mathcal F_t]\) 一致有正上下界。写
\(dL_t^\delta=L_t^\delta\theta_t\,dW_t^P\)，活动方向 \(u_i^\delta=\sigma_i\theta_i\)。

**定理 3。** 同一完整驱动空间与原可实施性合同下，
\[
\boxed{K:=D(\widehat Q\Vert Q_\delta)
=E_{\widehat Q}\int_0^T\sum_{active}
(\widehat u_i-u_i^\delta)^2/(4D_i)\,dt<\infty.}
\]
不要求理想反馈在吸收终端角点有统一幅度上界。

**证明。** \(\log L_T^\delta\) 有界，故 K 有限。在使 \(\int|\theta|^2\) 有界的递增停止时刻 τn 前，
\[
\log(\widehat L_{\tau_n}/L^\delta_{\tau_n})
=\int_0^{\tau_n}(v-\theta)\,dW^{\widehat Q}
+\tfrac12\int_0^{\tau_n}|v-\theta|^2dt.
\]
随机积分均值为零。\(\log L^\delta_{\tau_n}\) 一致有界，
\(\log\widehat L_{\tau_n}=\int v\,dW^{\widehat Q}+\int|v|^2/2\)
一致 L² 有界。左侧 L¹ 取极限，右侧非负积分单调收敛，得到身份和可积性。有限 T、密度正下界与 Brownian 表示使局部化趋于 T。∎

改变扩散、噪声像、reset、不应期、初始原子或截止时须先重做路径准入。隐藏零空间动作的费用不能被状态路径熵消掉。

## 5. 正确方向风险转移及原成本

设 p=Qδ(A)、qhat=Qhat(A)。事件链式法则为
\[
K=d_{Ber}(\widehat q\Vert p)+K_{within},\qquad K_{within}\ge0,
\]
其中 Kwithin 为 A 与补集内条件路径 KL，按实际组质量加权。若独立证明 K≤κ，
\[
d_{Ber}(\widehat q\Vert p)\le\kappa,\quad
d_{Ber}(q\Vert p)=q\log(q/p)+(1-q)\log[(1-q)/(1-p)].
\]
该函数在 [0,p] 递减、[p,1] 递增，反演得 [q−,q+]；两端对 p 单调非减。端点饱和阈值为 −log(1−p)、−log p。有限 KL 下结构 p=0/1 强制实际风险相同。

p<ε 时 κ≤dBer(ε∥p) 足以保证风险；p=ε∈(0,1) 时任意正 κ 的允许区间都含高于 ε 的点。零余量需另证方向，不暗改 δ。反向 KL 不可代入：p=.01、qhat=.1 时
\(d(p\Vert\widehat q)<.08<d(.08\Vert p)<d(\widehat q\Vert p)\)，错用会误判风险≤.08。

原目标 \(J_C(Q)=E_QC+\lambda D(Q\Vert P)\) 精确满足
\[
\boxed{J_C(\widehat Q)-J_C(Q_\delta)
=\lambda K-\delta(\widehat q-p).}
\]
其上界为 \(\lambda\kappa+\delta[p-q_-(p,\kappa)]\)，独立更高风险下界可替换 q−。同风险时差为 λK；实际风险更低时原费用差非负，风险降低不是免费原费用提升。令 p0=Q0(A)，固定对偶保留组内条件律，另有
\[
J_C(\widehat Q)-V_0=\lambda[d_{Ber}(\widehat q\Vert p_0)+K_{within}].
\]
未核对给定计数的条件路径律时，计数 KL 只是完整 KL 的下界。有限轨迹平均动作误差不自动成为所需期望上界。

## 6. 停止熵余项

对有界停时 σ，令 \(e_t=\sum_{active}(\widehat u_i-u_i^\delta)^2/(4D_i)\)，则
\[
K=E_{\widehat Q}\int_0^\sigma e_tdt+E_{\widehat Q}K_{future}(\sigma),\quad
K_{future}=E_{\widehat Q}[\int_\sigma^T e_tdt\mid\mathcal F_\sigma].
\]
始终按实际前缀律平均。真实历史下剩余原费用与同一罚项记为 Gfuture，则
\[
K_{future}=
\{E_{\widehat Q}[G^{future}+\int_\sigma^T\ell(\widehat u)dt\mid\mathcal F_\sigma]
-V_\delta(\sigma,S_\sigma)\}/\lambda.
\]
已支付费用为条件共同常数而消去。可用
\[
B(\sigma,S)=A_U(T-\sigma)+[G^{future}_{max}(S)-V_\delta(\sigma,S)]/\lambda
\]
上界；统一粗界是 \(A_UT+\operatorname{osc}(G)/\lambda\)。

短窗 s<min ri 时每 Cell 最多新增一次命中。活动时取 si=s,yi=xi；不应期取 si=(s−ri+zi)+,yi=ai。任何实际耦合控制都有
\(P_{\widehat Q}(M_i=1\mid\mathcal F_\sigma)\le p_i^+=F_{\beta_i+U_i}(s_i,y_i)\)。
若 \(\bar\kappa_i=\kappa_i+\sum_jJ_{ij}n_j\)，则
\[
E_{\widehat Q}\Delta F\le
\sum_i(\bar\kappa_i)_+p_i^+
+\sum_{ij}(J_{ij})_+\min(p_i^+,p_j^+).
\]
丢去负项只是上界，没有删除实际费用。已越界罚项确定；未越界可用
\(P(A\mid\mathcal F_\sigma)\le\min(1,\sum_{w_i>0}p_i^+)\)，或原资源完整支持线性规划界。它们替代最坏未来费用可收紧 B。所有 CDF、分区与算术须向外。切掉的是验证区域，真实末段策略、罚项和截止保持。

## 7. 全域误差实现路线

取 t0=T−s0、s0>0 和远场 Li>max(root 活动距离,ai)，σ 为 t0 与首次出远场的较小者。内部按完整 phase/count/resource 与执行记忆分区，向外森林求值或完整接口重构给 e≤ej。覆盖全部计数层、相位、边界与 slab。

对 p>1、q=p/(p−1)，\(E_P\widehat L_t^p\le e^{p(p-1)A_Ut}\)。
若 Mj 包住 slab [a,b] 内被动完整状态的单元占用，
\[
E_{\widehat Q}\int_a^b e_t1_{t<\sigma}dt
\le e^{(p-1)A_Ub}(b-a)^{1/p}
\left(\sum_jM_je_j^q\right)^{1/q}.
\]
可与 (b−a)max ej 取小者。被动矩形质量可用独立完整核相乘，年龄/释放原子与尾部不能漏。实际律不要求独立；没有记忆被动核时，应覆盖全部兼容持有记忆。t0 的 B 用固定时间 Hölder 包住。

若 Ki 是确定最大命中数，mi=max(root 活动距离,ai)，初态不应期取 mi=ai，则
\[
Q_{\widehat u}(\text{有坐标出远场})
\le\min\{1,\sum_i(K_i+1)F_{U_i-\beta_i}(T,L_i-m_i)\}.
\]
每个 episode 条件起点≤mi、向上漂移≤Ui−βi，首达上界后有限 union bound 允许跨 Cell 适应控制。远场概率乘统一条件熵余项，加内部与短窗项，得到真正 K≤κ。宽界保持未分辨；森林求值不自动消除连续分区的维度灾难。

另一验证路线是在实际混合状态上构造非负 W，满足
\((\partial_t+\mathcal L^{\widehat u})W+e\le0\)，终端 W≥0，每个物理/记忆转移 Wpre≥Wpost。停止 Itô 给 \(E_{\widehat Q}\int e\le W(root)\)；停止面以 B 代替零继续值即可避开奇异末段。

## 8. 算术归属与资格边界

二元 KL 可以完全有理的对数反演。x=2^k y,1≤y<2，z=(y−1)/(y+1)∈[0,1/3]，
\[
\log y=2\sum_{j=0}^{N-1}\frac{z^{2j+1}}{2j+1}+R_N,\quad
0\le R_N\le\frac{2z^{2N+1}}{(2N+1)(1-z^2)}.
\]
log2 同理，负 k 保持端点方向。符号无法分辨时保留宽区间，不给假通过。原 binary64 先转成自身的精确有理数。

原 69/34 项检查只按可见摘要登记，不从摘要制造原 RESULT。新的保持 V1 原失败与 V2 成功各有固定源、原 RESULT 和 Git blob，不回填旧运行。

熵与 Brownian 漂移是已有工具。已核对 Lehec (2013) 第 2 节、命题 1、定理 2 的原文及证明：[出版方全文](https://www.numdam.org/article/AIHPB_2013__49_3_885_0.pdf)，DOI 10.1214/11-AIHP464。本稿给 HCSN 合同的局部化和误差连接，不把弱路径律结论升级为任意强反馈实现。

连续保持余额的具体全域合同见 HOLD_RISK_BUDGET_ZH.md。风险通过、原成本改善、真实联合 WAIT、全部外部费用、owner/receipt、NDU 与任务采用分别验收，不合并为全部 B7 或全面能力提升。
