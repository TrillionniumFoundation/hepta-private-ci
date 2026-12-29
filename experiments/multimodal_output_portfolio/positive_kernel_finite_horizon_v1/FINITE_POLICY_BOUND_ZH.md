# 有限策略损失：同一动作表的误差不会重复四次

本文沿 THEORY_ZH.md 的精确正核问题。全部界是条件定理，没有声称当前 critic 已有统一误差，也没有新的数值执行。

## 1. 同一近似表的三个量

保留同一状态的动作表 \(\widehat Q_t(s,a)\)、critic \(U_t(s)\)、实际动作 \(\pi_t(s)\)，定义
\[
d_t(s)=|U_t(s)-\max_a\widehat Q_t(s,a)|,\quad
\xi_t(s)=\max_a\widehat Q_t(s,a)-\widehat Q_t(s,\pi_t(s))\geq0.
\]
每动作还须有可信 \(|\widehat Q_t-\mathcal T_{t,a}U_{t+1}|\leq\epsilon_t(s,a)\)。d 是该表的 Bellman 残差，xi 是实际选择缺口。训练平均损失、参数数目或方向导数不等于这些量的全域界。

## 2. 完整有限状态的逐点递推

所有状态层和可达核均完整枚举。继续动作定义
\[
\mathcal D_{t,a}e(s)=\ell_t(s,a)
\max_{\alpha,\beta}\sum_{s'}K_{t,s,a,\alpha,\beta}(s')e(s').
\]
Stop 定义 \(\mathcal D e=0\)。终端有 \(|U_N-g|\leq e_N\)，置 \(E_N^*=E_N^\pi=e_N\)。向后计算
\[
E_t^*(s)=d_t(s)+\max_a\{\epsilon_t(s,a)+\mathcal D_{t,a}E_{t+1}^*(s)\}, \tag{A}
\]
\[
E_t^\pi(s)=d_t(s)+\xi_t(s)+\epsilon_t(s,\pi_t(s))
+\mathcal D_{t,\pi_t(s)}E_{t+1}^\pi(s). \tag{B}
\]
则
\[
|V_t-U_t|\leq E_t^*,\quad |W_t-U_t|\leq E_t^\pi,\quad
0\leq V_t-W_t\leq E_t^*+E_t^\pi. \tag{C}
\]

证明：终端成立。对 (A)，每动作的 continuation 差由 \(\mathcal D E^*\) 控制，加该动作的 epsilon，再取 max，最后加 d。对 (B)，先用
\[
|U_t-\widehat Q_t(\pi_t)|\leq d_t+\xi_t,
\]
再加该动作 epsilon 和 continuation 差。逆深度归纳完成。Bellman 最优定义给 \(V\geq W\)，三角不等式给 (C)。这是上界，不声称与真实 regret 相等；终端的真实 regret 为0。

## 3. 通用统一界

若 \(d_t\leq r_t,\xi_t\leq\zeta_t,\epsilon_t(s,a)\leq\varepsilon_t,\ell_t(s,a)\leq\lambda_t\leq1,e_N\leq e\)，设
\[
\Lambda_{it}=\prod_{j=i}^{t-1}\lambda_j,\quad\Lambda_{ii}=1.
\]
展开 (A)/(B) 得
\[
V_0-W_0\leq2\Lambda_{0N}e+
\sum_{t=0}^{N-1}\Lambda_{0t}(2r_t+\zeta_t+2\varepsilon_t). \tag{D}
\]
同一表分别比较最优值和策略值，epsilon 只出现两次。先转换真实残差再另界真实贪心误差会重复算某些表误差，产生不必要的4epsilon。若策略用另一张或过期表，其差必须另加，不能沿用此较紧式。

有限时域允许lambda=1，此时是有限求和，不推出无限时域收敛。lambda恒定小于1时用几何和；不是所有中间误差都预乘完整深度衰减。

## 4. 直接动作表策略界：删去无关的初始残差

对于任意起点 \(t<N\)，定义
\[
R_t(s)=\xi_t(s)+
\max_a\{\epsilon_t(s,a)+\mathcal D_{t,a}E_{t+1}^*(s)\}
+\epsilon_t(s,\pi_t(s))+\mathcal D_{t,\pi_t(s)}E_{t+1}^\pi(s). \tag{E}
\]
则
\[
0\leq V_t(s)-W_t(s)\leq R_t(s)
=E_t^*(s)+E_t^\pi(s)-2d_t(s). \tag{F}
\]
证明不经过 \(U_t\)。直接在
\[
\max_a\mathcal T_{t,a}V_{t+1}
-\mathcal T_{t,\pi_t}W_{t+1}
\]
中插入同一 \(\max_a\widehat Q_t(a)\) 和 \(\widehat Q_t(\pi_t)\)。第一项由最优 continuation 的证书界定，中间项恰为 xi，最后项由策略 continuation 的证书界定，即得 (E)。

因此 \(N\geq1\) 时，更紧的初始式为
\[
V_0-W_0\leq
2\Lambda_{0N}e+\zeta_0+2\varepsilon_0+
\sum_{t=1}^{N-1}\Lambda_{0t}(2r_t+\zeta_t+2\varepsilon_t). \tag{G}
\]
初始 \(U_0\) 的任意常数平移不影响同一动作表和实际选择，因此不该凭其残差产生损失预算。未来 \(r_1,\ldots\) 控制父节点所用 critic 与后续策略值的不一致，不能一并删除。若 N=0，无决策，真实 regret 直接为0。

本式对在该表上有证书 xi 的实际选择成立；精确贪心时 xi=0。如果算法把 U0 用于另一个未经误差绑定的门或修改动作/费用，那些影响必须进入动作表和局部证书，不能以此式省略。

## 5. 严格动作间隙和安全 Stop

若另有 \(|U_{t+1}-V_{t+1}|\leq E_{t+1}\)，定义
\[
\omega_t(s,a)=\epsilon_t(s,a)+\mathcal D_{t,a}E_{t+1}(s).
\]
最优 continuation 下的真实动作值在
\[
[\widehat Q_t(s,a)-\omega_t(s,a),\widehat Q_t(s,a)+\omega_t(s,a)].
\]
若 a 对所有 b 满足
\[
\widehat Q_t(s,a)-\widehat Q_t(s,b)>
\omega_t(s,a)+\omega_t(s,b), \tag{H}
\]
则 a 严格最优。Stop的continuation误差为0，不能给Stop/继续比较机械套两份未来误差。

(H)不是部署读取目标的许可。开发集已评分表上的证书只涉及该表；目标侧oracle不会因此成为可见critic。新输入需独立覆盖其信息域的证书。

## 6. 随机动作与共享参数限制

若实际策略算子使用归一概率CE
\[
\mathcal C_\pi(q)=-\eta^{-1}\log\sum_a\pi_a e^{-\eta q_a},
\]
其单调、1-Lipschitz且不超过max q。可将它整体作为策略算子，保留同一表上的
\[
\xi_t=\max_a\widehat Q_t(a)-\mathcal C_{\pi_t}(\widehat Q_t)\geq0,
\]
再用该策略算子的误差和continuation包络。不能把softmax可微性当作xi小；critic完全准确也可能有随机路由损失。

若最佳动作概率至少p、跨度至多R，则
\[
\max q-\mathcal C_\pi(q)\leq\eta^{-1}\log[p+(1-p)e^{\eta R}].
\]
无跨度条件，没有只靠p的统一常数界。概率floor、有限logit、共享网络可达集与预算限制应留在xi或显式的受限最优比较中。

raw log词的质量和若为M而非1，则raw CE等于规范化CE减 \(\log M/\eta\)。使用“CE≤max”及归一策略比较前须规范化或另证该项误差；不能因F64 softmax曾归一便把保存log词自动当精确规范律。


