# 多 Cell 连续保持执行：风险余额与可积全域梯度界

2027-01-02。本件是执行器重置后建立的后继理论工作源，固定物理来源为 hepta-private-ci@19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0。先前较宽的 sum 保持稿没有运行资格，本次不把它重建为历史通过记录。首次保持实现采用本件的 sharp max 界。

## 1. 固定根模型与参考风险

活动 Cell 满足 \(dX_i=(-\beta_i+u_i)dt+\sqrt{2D_i}dW_i\)，\(D_i>0\)，\(|u_i|\le U_i\)。首达 0 后确定等待 \(r_i>0\)，再从 \(a_i>0\) 释放。独立被动噪声、所有 reset/等待、根费用与资源历史、非负整数资源权重、原绝对截止 T 和事件 \(A=\{b+\sum_iw_iM_i(T)>B\}\) 保持。实际动作可以依赖全部已见历史。

令 \(Q_U\) 是每个活动 Cell 恒取 \(+U_i\) 的律，\(f(t,S)=Q_U(A\mid S_t=S)\)。完整 renewal 计数分布独立卷积给 f。首达尾关于活动距离递减，故 \(f_{x_i}\le0\)；生成元比较
\((\partial_t+\mathcal L^{u})f=\sum_i(u_i-U_i)f_{x_i}\ge0\)
表明 f 的根值是全部有界适应控制的精确最小风险，由 \(+U\) 达到。实际策略之间的 Cell 不需要独立。

命中前 x 趋于 0 的计数律等于立即增加一次事件后从 age=0 续接；更新真实资源与费用历史后，f 的迹相同。释放迹等于 active reset a，没有重启 T。正等待保证有限事件数；停止局部化可沿全部物理边界拼接。主理论文稿给完整证明。

## 2. 风险梯度是尾导数的概率混合

记 s=T−t>0，d=β−U，\(d_+=\max(d,0)\)、\(d_-=\max(-d,0)\)。一个活动 Cell 的完整尾为
\[
G_k(s,x)=F_d(s-(k-1)r,\ x+(k-1)a),\qquad k\ge1,
\]
有效余时非正时取 0。固定其他 Cell 的未来计数后，资源事件是本 Cell 的一个尾事件，或确定 0/1。因此
\[
s_i(t,S):=-\partial_{x_i}f
\]
是 \(-\partial_xG_k\) 的非负混合，系数总和不超过 1，不额外乘计数层数。w_i=0 时梯度恰为 0。

对有效余时 v>0、距离 y>0，原首达公式给
\[
-\partial_yF_d(v,y)
=\frac{\exp[-(y-dv)^2/(4Dv)]}{\sqrt{\pi Dv}}-\frac dD B_d(v,y),
\quad
B_d=e^{dy/D}\Phi\!\left(\frac{-dv-y}{\sqrt{2Dv}}\right).
\tag{2.1}
\]
这是 CDF 的空间导数，不是时间首达密度。d≥0 时第二项非正；d<0 时 \(0\le B_d\le1\)。所以 k=1 有全距离界
\[
-\partial_xG_1(s,x)\le\frac1{\sqrt{Ds}}+\frac{d_-}{D}.
\tag{2.2}
\]

## 3. 高计数层的更紧统一界

k≥2 时 y=x+(k−1)a≥a。定义
\[
\boxed{H=\frac1a+\frac{d_+}{6D},\qquad k_0=\frac{d_-}{D}.}
\tag{3.1}
\]
对全部有效余时 v>0 与 y≥a，有 \(-\partial_yF_d(v,y)\le H\)。

**d≤0 的证明。** 置 b=−d≥0。Gaussian 项由 \((y+bv)^2\ge a^2\) 和对 v 的极大化，至多为
\[
\frac1a\sqrt{\frac2{\pi e}}.
\]
正 B 项至多为 \((b/D)e^{-ba/D}\le1/(ea)\)。两者之和小于 1/a；例如 π>3、e>8/3 已足以证明和小于 7/(8a)。b=0 的第二项为零。这个界不再需要额外加 b/D。

**d>0 的证明。** 对固定 v，Gaussian 项的最大 y 为 a（v<a/d）或 dv（v≥a/d）。后一区域的上界为 \(\sqrt{d/(\pi Da)}\)。前一区域在
\[
v_*=\frac{a^2}{D+\sqrt{D^2+d^2a^2}}<a/d
\]
达到唯一极大；去掉不超过 1 的指数因子，再用
\(\sqrt{D^2+d^2a^2}\le D+da\)，得到共同上界
\[
\sqrt{\frac2{\pi a^2}+\frac d{\pi Da}}
\le\frac1a+\frac d{2\pi D}
\le\frac1a+\frac d{6D}.
\]
第一个比较可将非负两边平方核对，使用 π≥2；最后用 π≥3。式 (2.1) 的第二项在 d>0 时非正，故得到 (3.1)。∎

由概率混合，所有可达活动状态的风险梯度满足
\[
\boxed{0\le s_i(t,S)\le
S_i(s)=\max\!\left\{\frac1{\sqrt{D_i s}}+k_{0,i},H_i\right\}.}
\tag{3.2}
\]
不应期无活动风险漂移。若根时长 \(T-t_0\le r_i\)，任一未来活动状态最多再命中一次，直接使用 (2.2)，不需要 H。高层尾在有效余时趋于 0 时距离至少 a>0，导数趋于 0，没有额外终端奇点。

## 4. max 式的解析分段积分

固定有限绝对网格 \(t_0<\cdots<t_m=T\)，根时域是 \(T-t_0\)。第 j 段的剩余时间为
\(s_a=T-t_j\ge s_b=T-t_{j+1}\ge0\)。需要包住
\[
C_{ij}=\int_{t_j}^{t_{j+1}}S_i(T-t)\,dt.
\]
令 h=H−k_0，\(\Delta=s_a-s_b\)。当 h≤0，或者该 Cell 是根单事件域时，
\[
C=k_0\Delta+\frac2{\sqrt D}(\sqrt{s_a}-\sqrt{s_b}).
\tag{4.1}
\]
h>0 时，唯一切换点为 \(s_*=1/(Dh^2)\)，并有
\[
C=k_0\Delta+
\begin{cases}
\frac2{\sqrt D}(\sqrt{s_a}-\sqrt{s_b}),&s_a\le s_*;\\
h\Delta,&s_b\ge s_*;\\
\frac2{\sqrt D}(\sqrt{s_*}-\sqrt{s_b})+h(s_a-s_*),&s_b<s_*<s_a.
\end{cases}
\tag{4.2}
\]
证明仅需在 \(1/\sqrt{Ds}\ge h\) 与相反区域积分。末段 s_b=0 时积分仍有限。数值实现可用等价形式
\[
\frac2{\sqrt D}(\sqrt v-\sqrt u)
=\frac{2(v-u)}{\sqrt D(\sqrt v+\sqrt u)},\qquad v>u\ge0,
\]
避免根号相消。分母严格正。w_i=0 时整段 C 设为数学上的结构零；其他 C 使用向外区间的上端 \(\overline C\)，按其精确十进制有理值保存。

### 与较宽 sum 设计的关系

旧设计的数学上界是
\(S_{\rm sum}=1/\sqrt{Ds}+5/(2a)+d_+/(2D)+d_-/D\)。
因为 \(H\le5/(2a)+d_+/(2D)\)，(3.2) 逐点不超过该 sum 界。多事件、正权重、正长度区间的精确积分更小；根单事件或零权重无需声称严格改善。

因此在相同原风险余额下，以精确 C 定义的动作允许域包含旧 sum 的动作域。实现若比较向外系数，还应核验实际保存的上界顺序；不能只凭真实积分顺序宣称任何精度的数值上界都保持相同顺序。更大允许域使同一点的最小平方偏离不增加，不推出原随机总费用必改善。旧 sum 稿未运行，本比较不赋予它历史资格。

## 5. 逐路径只扣不补的风险余额

先用完整 root minimum-risk 卷积获得 \(f_{hi}\ge f(t_0,S_0)\)。仅在 \(\varepsilon\ge f_{hi}\) 时准入，置 \(\rho_0=\varepsilon-f_{hi}\)。原 ε 与根 δ 均固定。

第 j 段开始，根据当时信息选择 allowance_j∈[0,ρ_j] 和 held 动作 u_ij∈[−U_i,U_i]，满足
\[
charge_j=\sum_i\overline C_{ij}(U_i-u_{ij})\le allowance_j,\qquad
\rho_{j+1}=\rho_j-charge_j\ge0.
\tag{5.1}
\]
余额可依赖实际历史，但逐路径只扣不补。动作只在 active 相位施加；进入不应期关闭，释放后恢复同一个 held 动作。事件触发新动作必须另开合法段并记账，不能在原扣款下任意更换动作。

**风险保证。** 沿实际律的局部化过程，
\[
df=\sum_{active}\sqrt{2D_i}f_{x_i}\,dW_i^{\widehat Q}
+\sum_{active}(U_i-u_{ij})s_i(t,S_t)\,dt.
\]
每段的非负漂移积分逐路径≤charge_j，物理边界迹相等。因此
\(f(t,S_t)-\int_{t_0}^t\text{漂移}\)
是局部鞅，并因 0≤f≤1、总漂移≤ρ_0 而有界，是真鞅。终端 f(T,S_T)=1_A，得到
\[
\boxed{\widehat Q(A)
=f(t_0,S_0)+E_{\widehat Q}\int\text{漂移}
\le f_{hi}+\rho_0=\varepsilon.}
\tag{5.2}
\]
该证明覆盖段内全部连续 Brownian 轨迹、多 reset 以及跨 Cell 适应名义动作。有限轨迹测试不能替代全状态梯度界与逐路径账本。

## 6. 投影、向上舍入和原子记账

选择正对角度量，把名义动作投影到幅度盒与 (5.1) 的一个半空间。恒 +U 的扣款为零，始终在允许集内。名义动作可来自同一原 δ 的森林反馈；名义求值拒绝时 +U 是本余额合同内合法的零扣款回退。

由于 \(\overline C_i\ge0\)，将动作朝 +U 移动只会减少扣款。首次实现准入 U 必须是可精确执行的有限非负 binary64。QP 输出有理数先舍入到不小于它、且不超过原 U 的 binary64，再根据该实际保存值的精确 Fraction 扣款；不得把原 U 向上放宽。

先验证原绝对时刻、余额、向量、QP、实际舍入和完整扣款，再推进 step/ledger。任何 stale 时间、超额 allowance 或非法数值的拒绝必须保持先前状态不变。外部执行回执与函数返回不同：代码给动作和数学账本，不自动证明物理时钟已经推进或 owner 已执行。

## 7. 原费用与资格边界

沿用完整路径身份
\(J_C(\widehat Q)-J_C(Q_\delta)=\lambda D(\widehat Q\Vert Q_\delta)-\delta[\widehat Q(A)-Q_\delta(A)]\)。
余额保证根机会约束，不能自动声称原费用改善。保持族可交给主理论的停止熵误差界或独立全费用评价。偏向 +U 可能牺牲原能量或名义反馈效果，应如实比较。

首次实施应冻结源码、协议与原六文件依赖身份，分别核对异号漂移、分段积分三分支、多 reset、末段、零权重、负名义动作、零余额、stale/超额拒绝和实际 binary64 扣款。不存在时间离散 SDE 近似；本族的连续保证来自以上解析推导。实际 owner、联合 WAIT、完整外部费用、NDU 和任务采用仍是独立条件。
