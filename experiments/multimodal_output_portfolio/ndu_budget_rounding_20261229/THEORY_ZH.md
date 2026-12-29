# 连续 NDU 策略到 u32 预算：有限模型的量化误差

本阶段连接已冻结的连续分配器与已有 HIA `remaining` 预算核。结论只覆盖四个同构 HCSN 过程、两阶段截止事件和固定标量 NDU；不把预算核当作效用求解器，也不把研究策略当作正式 Cell 执行策略。此前解析 1D 源与全部失败记录保持不变。

## 1. 模型、可行域与比较门

写策略为 \(q=(x,y_1,\ldots,y_4)\in\mathbb R_+^{20}\)，其中 \(x\) 是早期份额，\(y_j\) 是观察到目标 \(j\) 后的晚期份额。完整可行域是
\[P=\{q:\ \|x\|_1+\|y_j\|_1\le1,\ j=1,\ldots,4\}.\]
四个晚期行互斥，不能把其服务加总为同一轨迹成本。每个过程的冻结流为 \(g(s)=(1-e^{-\alpha s})/(1-e^{-\alpha})\)，\(\alpha=51B/160\)、\(B\in[1/4,2]\)。令价格 \(p\in[0,1]\)、\(d=pB\)，终点分数 \(G_j(s)=-\|g(s)-e_j\|_2^2\)。截止概率 \(\delta\in[.2,.8]\)，目标均匀四值。

\(H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u\)，固定 \((\Delta,\rho,\lambda,\beta)=(1/2,2/5,3/20,3/10)\)。晚期 \(L_j=H^{-1}(G_j(x+y_j)-d\|y_j\|_1)\)。八事件的后继向量 \(Y\) 由四个 \(G_j(x)\) 和四个 \(L_j\) 组成；使用冻结的完整七维标准化 Hadamard 创新与真实协方差投影，根值
\[F(q)=H^{-1}\{E[Y]-d\|x\|_1-\Delta\beta(\sqrt{1+\|Z(Y)\|_2^2}-1)\}.\]
完整创新的全域单调门为 \(\beta\sqrt\Delta\sqrt{3+4\max(\delta/(1-\delta),(1-\delta)/\delta)}<1\)，本区间最坏值为 \(.3\sqrt{9.5}<1\)。因此根算子的各后继导数非负，和为 \(1/H'(F)\le C=8/9\)。沿任意后继线段积分可得 sup 范数 Lipschitz 常数 \(C\)；加性根 RHS 的变化也由 \(C\) 控制。晚期无随机性，独立使用同一 \(H^{-1}\) 上界；这里没有把退化协方差强行求逆。

## 2. 任意两个可行策略的误差

对 \(q,\widehat q\in P\)，记 \(\epsilon_x=\|x-\widehat x\|_1\)、\(\epsilon_y=\max_j\|y_j-\widehat y_j\|_1\)。因为 \(0\le g\le1\)、\(0<g'\le L_g=\alpha/(1-e^{-\alpha})\)，有 \(\|\nabla G_j\|_\infty\le2L_g\)，所以
\[
|G_j(x)-G_j(\widehat x)|\le2L_g\epsilon_x,\qquad
|L_j-\widehat L_j|\le C\{2L_g\epsilon_x+(2L_g+d)\epsilon_y\}.
\]
早期价格项的差不超过 \(d\epsilon_x\)。先固定该加性项比较后继，再固定后继比较价格，得到
\[
|F(q)-F(\widehat q)|\le E(\epsilon_x,\epsilon_y)
:=C\left[d\epsilon_x+\max\{2L_g\epsilon_x,\ C(2L_g\epsilon_x+(2L_g+d)\epsilon_y)\}\right].
\]
这是一般可行策略对的界，不要求对称性、不要求策略最优，也不要求量化误差同号。最大项来自截止与非截止事件的 sup 比较，不能误写成把四个互斥目标的晚期成本相加。

## 3. 严格可行的整数转换

对 \(1\le K\le2^{32}-1\)，逐坐标定义 \(n_i=\lfloor Kx_i\rfloor\)、\(m_{ji}=\lfloor Ky_{ji}\rfloor\)。令 \(R=K-\sum_i n_i\)。由向下取整有 \(\sum_i n_i+\sum_i m_{ji}\le K\)，故所有整数都在 u32 范围且每条轨迹可行。早期取整多出来的余额保留为 idle；不按新余额放大原晚期份额。因此 \(\epsilon_x<4/K\)、\(\epsilon_y<4/K\)，只有一个非零目标坐标的晚期行还满足 \(\epsilon_y<1/K\)。实现优先使用每条策略的实际误差，不用最坏界代替它。

输入 F64 数视为其精确二进制有理数。若原文件的晚期行仅因表示误差超出余额至多 \(2\times10^{-13}\)，实现显式按比例缩小该晚期行并记录改变量；更大的超支、任何负值或早期超支均拒绝。之后的定理与 \(\Gamma\) 必须绑定修复后的规范策略，不得把不可行原策略的残差搬来使用。所有整数除法、预算差与误差和使用有理数/任意精度整数计算。

为给出可审计的量化项，令 \(P_4(\alpha)=\sum_{i=0}^4\alpha^i/i!\)。由 \(e^\alpha\ge P_4>1\) 及 \(t/(t-1)\) 递减，
\[L_g=\alpha e^\alpha/(e^\alpha-1)\le\overline L=\alpha P_4/(P_4-1).\]
对精确有理 \(B,p\)，将 \(\overline L\) 代入 \(E\) 全程为有理运算；最终显示 F64 向上转换并用有理比较再核验。该项是给定实数模型的严格上界；它不自动把浮点求根、梯度或模型实现误差变成严格上界。

## 4. 与控制残差合并

已冻结理论给出本 profile 的 \(F\) 在完整 \(P\) 上联合凹，以及线性支撑 \(h_P\)。设 \(\Gamma(q)=h_P(\nabla F(q))-\nabla F(q)\cdot q\)，则 \(F_P^*-F(q)\le\Gamma(q)\)。整数可行集 \(P_K\subset P\)，向下取整策略 \(q_K\in P_K\)，故
\[0\le F_K^*-F(q_K)\le\Gamma(q)+E(\epsilon_x,\epsilon_y).\]
也可直接使用 \(\Gamma(q_K)\)，并取两个有效上界较小者；这不需要枚举所有整数动作。若数值梯度有独立证明的 \(\ell_\infty\) 误差 \(\varepsilon_g\)，因 \(\mathrm{diam}_{\ell_1}(P)\le8\)，支撑残差需加 \(8\varepsilon_g\)，还须计入实际求值误差。当前源码只报告 F64 残差观测与根贡献，未给全舍入误差界；样本差分误差不充当全域 \(\varepsilon_g\)。不将网络参数目标或任意动作 max 称为凹。

## 5. HIA 接口与边界

为每条整数策略导出五个已有 `remaining(budget,text,audio,image,video)` 调用：早期参数 \((K,n)\) 应返回 \(R\)，四个互斥晚期参数 \((R,m_j)\) 应各自返回 \(R-\sum m_j\)。全非负使中间加法不超过最终和，最终和不超过预算，故该 profile 不应触发 checked add/sub trap。K 允许 u32 最大值，避免有符号整数替代无符号语义。

导出的 workload 先是预期结果，必须与真实 HIA/native 执行回执区分。即使五个纯函数测试全部通过，也只说明这些确定输入的预算守卫正确；要证明动态 host 真正把早期返回余额传给目标对应的晚期调用，还需要状态/事件接线测试。它不证明生成质量、未知自然 decoder 的凹性或正式 Cell 已采用 NDU 策略。
