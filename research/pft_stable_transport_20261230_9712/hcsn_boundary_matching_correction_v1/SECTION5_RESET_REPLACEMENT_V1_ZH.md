例如，最小化费用下的固定强制 reset 只在触发边界 \(\Sigma=\{(t,x):g(t,x)=0\}\) 上要求
\[
V^-(t,x)=c(t,x)+V^+(t,R(t,x)).
\]
**固定 reset 函数不等于固定跳时。** 本段令 \(\lambda^\pm=\nabla_xV^\pm\) 表示正号价值梯度；将其认作特定 FBSDE 的伴随，仍须该问题相应的正则性与验证条件。若 \((g_t,n)\ne0\)、两侧有所需 \(C^1\) 迹，并取 \(c,R\) 的 \(C^1\) 延拓，边界恒等式仅确定时空切向导数。记 \(n=g_x,A=R_x\)，一般只能写成
\[
\lambda^-=c_x+A^\top\lambda^++\nu n,\qquad
V_t^-=c_t+V_t^++(\lambda^+)^\top R_t+\nu g_t.
\]
这里同一标量 \(\nu\) 不能仅凭 value matching 设为零：给 \(V^-\) 的延拓加上任意 \(a(t,x)g(t,x)\) 不改边界值，却会改变法向导数。实际价值函数的法向导数还受域内方程约束。原来不带 \(\nu n\) 的全梯度等式，在匹配于状态开邻域内成立时可由普通链式法则推出；当外部跳时固定且匹配对所有邻近状态成立时，即属于这一合同。在仅有边界匹配时，该式精确成立当且仅当 \(\nu n=0\)，不能以“可微”代替这个附加条件。

对已知光滑确定性两侧流、固定局部模式序列和孤立横截事件，令
\[
\gamma=g_t+n^\top f^-\ne0,\quad
v=f^+-Af^--R_t,\quad
b_c=L^--L^++c_t+c_x^\top f^- .
\]
事件时钟与完整成本给出闭合关系
\[
\nu=\frac{(\lambda^+)^\top v-b_c}{\gamma},\qquad
\lambda^-=S^\top\lambda^++c_x-\frac{b_c}{\gamma}n,\quad
S=A+\frac{vn^\top}{\gamma}.
\]
等价的正号 Hamiltonian \(\mathcal H=\lambda^\top f+L\) 满足
\[
\mathcal H^-=\mathcal H^+-(\lambda^+)^\top R_t-c_t-\nu g_t.
\]
这包括 moving guard、running/junction cost 和显式时间 reset，不能只乘 \(DR^\top\)。若使用已发布 reset 稿及单事件核的最大化符号 \(H=p^\top f-L\)，则 \(p=-\lambda,\ \mu=-\nu\)，须整体转换。以上只覆盖共同参考时刻的确定性局部变分，不保证一般最优解、事件拓扑或数值定位已经验证。[Pakniyat–Caines 2024, Theorem 2, (19)–(22)](https://pakniyat.github.io/Publications/Pakniyat-MCSS2024.pdf)

对扩散 first-passage，边界匹配在过程定义良好、强 Markov、即时强制 reset、费用可积及边界迹条件下仍适用，但不能照搬 ODE 的 pathwise saltation。对 \(C^{1,2}\) guard，Itô 公式含
\[
dg=\left(g_t+n^\top f+\tfrac12\sigma\sigma^\top:D_x^2g\right)dt
+n^\top\sigma\,dW.
\]
法向扩散非零时，不能把最后一项当普通时间导数使用隐函数公式；即使 \(g_t+n^\top f\ne0\) 也不够。法向梯度须结合相应二阶 generator/PDE、正则性与边界问题求取；value matching 不自动给出法向 smooth fit 或通用随机伴随跳跃。法向扩散退化也须单独证明可微性与适用条件。[Bect–Baili–Fleury 2005, §2](https://arxiv.org/html/math/0504583v1)
