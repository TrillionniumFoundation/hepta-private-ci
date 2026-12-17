# 固定 gap 的结构消去、初始参数化与可选随机 STOP

## 1. 结果与对象

对本仓已冻结的瞬时 reset 联合律，移除统一条件 `b-v >= delta` 有两条不同路线。
**主路线保留原继续生成策略**：在共同的 count/gap 历史坐标中，跨步共享同一个
barrier 函数，末端更新为 `v_next=b-U_next`，则后续步的 gap 参数导数恒为零；
初始 gap 使用带固定尺度的 softplus，可以控制首步奇异方向。
**可选路线改变 termination 策略**：以 gap 的三次函数决定是否继续，继续后仍用
原 Brownian reset 律，STOP 吸收。它控制一般 gap 导数下的 Fisher，但会改变效用。

这里先从原密度证明：物理五坐标的真实 Fisher 奇异阶是 `1/g`，而非旧逐点 score
界可能暗示的 `1/g^2`。奇异项只有一个方向，不能不经完整神经 Jacobian 拉回就
宣称模型梯度必然发散。两条路线都保留负电压尾部，不截断 Brownian 样本。

依据是仓内 [reset_gap_law.py](../../renewal/reset_gap_law.py)，冻结 blob
`1025ab7e0a86d3debfec16744fbcaca5a9070d0f`，及
[既有紧域包络](../../neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md)
`80374c311746618651f51b800f58ff17ec0b8046`。
负状态矩的推导见 [reset_fisher_moments](../reset_fisher_moments/README.md)。
它们讨论的是瞬时 first-passage reset；不能由此认定其他 Core 的区间末 soft-write
已经实现同一概率律。

## 2. 固定坐标与参数域

物理参数写成 \(\xi=(v,\mu,\sigma,b,t)\)，令
\(g=b-v>0\)、\(q=\sigma^2t\)、\(U=b-V>0\)。所有 score 固定
\((N,U)\) 及此前完整 count/gap 历史。参数取

\[
|\mu|\le M,\quad 0<s\le\sigma\le S,\quad
0<\ell\le t\le T,\quad 0<b_*\le b\le b^*,\quad v<b.
\]

不要求 v 的下界，也不要求 g 的统一正下界。记
\(q_*=s^2\ell\)、\(A\ge S\sqrt T\)、\(K=MT+4A/5\)。
每一 active 区间内物理参数冻结，区间间可对过去历史可测地变化。
共同参考测度是 count 的计数测度乘正 gap 的 Lebesgue 测度；`n>0,u=b`
是零概率分支界面，保留冻结 API 的导数拒绝语义。

这个 Fisher 属于固定 gap 的概率律。\(V=b_\theta-U\) 是参数相关变换，不能
直接宣称物理 V 分布具有相同 Fisher 或 TV 界。物理 payoff 必须写为
\(R_\theta(N,U)=\widetilde R_\theta(N,b_\theta-U)\)，并保留

\[
\nabla_\theta R_\theta
=(\nabla_\theta\widetilde R_\theta)_{N,V}
+\partial_V\widetilde R_\theta\nabla_\theta b_\theta. \tag{1}
\]

其余 decoder、控制器与 encoder 路径也要计入；固定参考坐标不等于删除这些导数。

## 3. 真实奇异阶与规则部分的显式包络

### 3.1 零次 reset 分支

对 \(N=0\)，令 \(z=g-u-\mu t\)、\(k=2gu/q\)、
\(f(k)=k/(e^k-1)\in(0,1]\)。原密度及两个相关 score 为

\[
p_0(u)=\phi_q(z)(1-e^{-k}),\qquad
S_v=z/q-f(k)/g,\qquad S_b=-S_v. \tag{2}
\]

其余三坐标没有 `1/g` 项。由 \(1-e^{-k}\le k\)，

\[
P_0:=P(N=0)\le {2g\over q_*}(g+K). \tag{3}
\]

因为相应积分是 \(E(g-\mu t-Z)^+\)，\(Z\sim N(0,q)\)，可用
\(E|Z|\le4A/5\)。另外 \(E[1_{N=0}z^2]/q^2\le1/q_*\)，所以零次
分支 v/b 二阶矩之和至多

\[
4/q_*+4P_0/g^2\le12/q_*+8K/(q_*g). \tag{4}
\]

这个阶数是实际的。固定 b、mu、sigma、t，令 g 向零趋近，定义

\[
C_0={2\over q}\int_0^\infty u\phi_q(-u-\mu t)\,du
={2\over q}\left[\sqrt q\,\phi(\mu t/\sqrt q)
-\mu t\,\Phi(-\mu t/\sqrt q)\right]>0.
\]

由 \(p_0/g\to(2u/q)\phi_q(-u-\mu t)\)、\(gS_v\to-1\)、\(gS_b\to1\)
及 Gaussian 多项式支配收敛，取 \(a=(-1,0,0,1,0)^\top\) 有

\[
gI_{\rm reset}\longrightarrow C_0aa^\top,\qquad
g\,\operatorname{tr}I_{\rm reset}\longrightarrow2C_0. \tag{5}
\]

正 count 分支和其余坐标的统一有限矩见下一节，故不会贡献另一个极点。

### 3.2 正 count 分支及四次多项式

若 \(n\ge1,u<b\)，image 指数为 \(2(nb+g)u/q\)，其 log 导数满足
\(|\partial_v\log k|\le1/b_*\)、\(\partial_b\log k\le2/b_*\)。
若 \(n\ge1,u>b\)，记 \(d=(n-1)b+g\)、\(w=u-b\)，则
\(k=2b(u+d)/q\)、\(c=2dw/q\)，且

\[
\partial_v\log k=-1/(u+d),\quad
\partial_b\log k=1/b+n/(u+d),\quad
\partial_vc=-2w/q,\quad\partial_bc=2(nw-d)/q.
\]

由于 \(u+d>nb\)，同一 `1/b_*`、`2/b_*` 界成立，c 项仍是状态/Brownian
最大值的多项式。sigma、time 的 image 导数分别为 \(-2/\sigma,-1/t\)。

令 \(r=|v|\)、\(D=r+MT\)、\(B=\sup_{0\le s\le1}|W_s|\)。沿用既有
pathwise 包络，只把 v 的 image 常数改成 \(1/b_*\)，b 的改成 \(2/b_*\)。
记 \(P_i(B)=\alpha_i+\beta_iB+\gamma_iB^2\)，系数如下。

| i | alpha | beta | gamma |
|---|---|---|---|
| v | \(4D/q_*+1/b_*\) | \(5A/q_*\) | 0 |
| sigma | \(3/s+8D(D+r)/(q_*s)\) | \(8A(2D+r)/(q_*s)\) | \(9A^2/(q_*s)\) |
| b | \(4D^2/(b_*q_*)+2(D+r)/q_*+2/b_*\) | \(3A/q_*+9DA/(b_*q_*)\) | \(5A^2/(b_*q_*)\) |
| t | \(3/(2\ell)+4D(D+r)/(q_*\ell)\) | \(MA/q_*+4A(2D+r)/(q_*\ell)\) | \(9A^2/(2q_*\ell)\) |

v/b 两行用于正 count；sigma/time 两行对全部分支有效。令
\((m_0,m_1,m_2,m_3,m_4)=(1,8/5,2,16/5,6)\)，即既有反射原理所得
\(E B^j\le m_j\)，并定义

\[
F_i=\alpha_i^2+2\alpha_i\beta_i m_1+
(\beta_i^2+2\alpha_i\gamma_i)m_2+2\beta_i\gamma_i m_3+\gamma_i^2m_4,
\quad B_{\rm base}(r)=T/s^2+\sum_iF_i.
\]

drift 项使用精确 \(ES_\mu^2=t/\sigma^2\)。因此

\[
B_R(r)=B_{\rm base}(r)+2/q_*,\qquad
B_P(r)=B_{\rm base}(r)+12/q_*,\qquad C=8K/q_*,
\]
\[
E\|R\|^2\le B_R(|v|),\qquad
\operatorname{tr}I_{\rm reset}\le B_P(|v|)+C/g, \tag{6}
\]

其中 \(R=S-1_{N=0}(f/g)a\)。额外 \(2/q_*\) 计入零次分支规则 v/b 项；
这是保守记账。两个 B 都是非负系数四次多项式，不再含最小 gap 常数。

## 4. 主路线：先拉回 Jacobian，再判断是否需要终止策略

令 \(J=\partial\xi/\partial\theta\) 为固定共同历史时的**完整**参数 Jacobian，
\(J_g=J^\top a=\nabla_\theta(b-v)\)。条件于历史，

\[
E\|J^\top S\|^2
\le2B_R(|v|)\|J\|_{\rm op}^2+
{4\over q_*}\left(1+{K\over g}\right)\|J_g\|^2. \tag{7}
\]

证明是对 \(J^\top R+1_{N=0}(f/g)J_g\) 用平方和不等式，再代入 (3)。
若 \(J_g=0\)，先消去而不使用该不等式，得到更强的

\[
E\|J^\top S\|^2\le B_R(|v|)\|J\|_{\rm op}^2. \tag{8}
\]

### 4.1 跨步共享 barrier

如果同一 b 作为参数/历史函数跨步共享，而且只以瞬时 reset 末端接下一步，则
\(v_k=b-U_k\)，固定 gap 历史时

\[
g_k=b-v_k=U_k>0,\qquad J_{g_k}=0\quad(k\ge1). \tag{9}
\]

这里要求两个 b 在参数邻域内是同一个函数；在一个参数点上数值相等不足够。
中间若另加电压写入、换 neuron、改变 barrier 或改变 reset 规则，必须重算 J。
之前各步的 score 仍然负责 gap 历史的分布导数，不能因为当前 Jg 为零将它们删除。
这条结构性质本身不加入 STOP，也不替换原来的 continuation 决策。

### 4.2 首步 scaled-softplus

初始 gap 取 \(g_0=s_g\log(1+e^{h_\theta})\)，固定尺度 \(s_g>0\)。令
\(x=g_0/s_g\)，则 \(\partial_h g_0=s_g(1-e^{-x})\)。利用
\(1-e^{-x}\le\min(x,1)\)，

\[
\|J_{g_0}\|^2/g_0\le s_g\|J_h\|^2,\qquad
\|J_{g_0}\|^2\le s_g^2\|J_h\|^2. \tag{10}
\]

所以 (7) 的首步 gap 项至多
\(4(s_g^2+Ks_g)\|J_h\|^2/q_*\)。仍需
\(E[\|J\|_{\rm op}^2B_R(|v|)]<\infty\) 与 \(E\|J_h\|^2<\infty\)。
由 \(v_0^-\le g_0\le s_g(\log2+(h_\theta)^+)\)，初始正 h 的四阶矩
是负电压四阶矩的一个充分条件。实际 encoder 是否满足这些矩条件须另验收。

### 4.3 有限 horizon 的矩账本

沿用原 reset pathwise 不等式，
\(v_{k+1}^-\le v_k^-+2MT+2AB_k\)、\(v_{k+1}<b^*\)，从而

\[
\|v_k\|_4\le C_k:=b^*+\|v_0^-\|_4+2k(MT+8A/5).
\]

后续步需累计 \(\sum_kE[\|J_k\|_{\rm op}^2B_R(|v_k|)]\)。若完整 J 的
上界 L **对 horizon 统一**，则它至多 \(L^2\sum_kB_R(C_k)=O(H^5)\)，
再加 (10) 首步项。若只有每个 H 的 \(L_H\)，保留 \(L_H^2O(H^5)\)，不能
隐藏循环网络自身 Jacobian 的指数增长。多项式 J 增长需相应更高状态矩。
在有效条件 score 均值为零时，轨迹 score 是鞅差之和，跨时交叉项为零。
外加 action-policy、decoder、初始随机 encoder 等 score 要另计，不能重复共享 law。

## 5. 可选路线：三次随机 STOP

对 g>0，令 \(\pi_p(g)=g^p/(\delta_0^p+g^p)\) 是 CONTINUE 概率，固定
\(\delta_0>0\)。继续才执行原 reset；STOP 是吸收标签。它是新的策略族，
\(\delta_0\) 是策略尺度而不是 gap 下界。共同测度是 STOP 原子与带 CONTINUE
标签的 reset 测度之和。条件 reset score 均值为零时，gate/reset 交叉项为零，

\[
I_{\rm joint}=F_p(g)aa^\top+\pi_p(g)I_{\rm reset},\qquad
F_p(g)={p^2\delta_0^p g^{p-2}\over(\delta_0^p+g^p)^2}. \tag{11}
\]

神经参数形式是 \(F_p\|J_g\|^2+\pi_p\operatorname{tr}(J^\top I_{\rm reset}J)\)。
对一般非零 Jg，p>=1 足以抑制 reset 的 `1/g` 项，但 gate 本身需要 p>=2
才有统一有限的内部 Fisher。p=1 的 gate 项仍按 `1/g` 发散。

\[
p=2:\quad \pi_2/g\le1/(2\delta_0),\quad F_2\le4/\delta_0^2;
\]
\[
p=3:\quad \pi_3/g\le8/(15\delta_0),\quad F_3\le15/(4\delta_0^2).
\]

p=3 第一式可由精确恒等式
\(8x^3-15x^2+8=(x-5/4)^2(8x+5)+3/16\)，\(x=g/\delta_0\)，证明。
第二式的最大值为 \(25/(4\,5^{1/3}\delta_0^2)\)，再用 \((3/5)^3\ge1/5\)。
由 \(\|a\|^2=2\)，

\[
\operatorname{tr}I_{\rm joint}\le
\begin{cases}
B_P(|v|)+C/(2\delta_0)+8/\delta_0^2,&p=2,\\
B_P(|v|)+8C/(15\delta_0)+15/(2\delta_0^2),&p=3.
\end{cases} \tag{12}
\]

继承原数值范围 \(M=1,s=.6,S=.8,\ell=.7,T=.9,b_*=.8,b^*=1,A=.8\)，
但取消 v 的下界和最小 gap，得到 \(q_*=63/250,K=77/50,C=3080/63\)。
取 \(\delta_0=.5\)，(12) 的额外常数分别是 \(5096/63\)、\(15526/189\)。
oracle 保存 B 的所有有理系数。它们是保守界，不是实际 Fisher 数值估计。

STOP 后保持状态可沿用有限 H 的负状态矩上界。此处不证明无限期生存尾。
改变 delta0 或 p 会改变策略与效用；delta0 向零时常数也会变差。
若共享 barrier 已使后续 Jg 为零，通常无需为了消除此极点再加入这个 gate。

## 6. 边界、预算和梯度合同

在 g=0 将 joint kernel 明确定义为必然 STOP，不调用非法的 reset。其与纯 STOP
之间未除以二的 Hellinger 距离平方满足

\[
H^2=2(1-\sqrt{1-\pi_p(g)})
={2\pi_p(g)\over1+\sqrt{1-\pi_p(g)}},\quad \pi_p\le H^2\le2\pi_p. \tag{13}
\]

以 g 本身为自由的一阶局部参数，p=2 时 \(H^2/g^2\to\delta_0^{-2}\)，
纯 STOP 支持上的通常均值零 score 只能为零，所以不存在普通 score 形式的
DQM；有界的内部 Fisher 不能冒充边界 DQM。p>2 时 \(H^2=o(g^2)\)，直接得到
此标签/reset kernel 的零 score DQM，不需要假定条件 reset 有边界极限。
对一般 theta 拉回，零 score 的充分条件是
\(\pi_p(g_\theta)=o(\|\Delta\theta\|^2)\)；局部有界 gap Jacobian 使 p>2
足够，而 p=2 在更平坦的 \(g_\theta=o(\|\Delta\theta\|)\) 下也可成立。
如需跨越 g<0 邻域，必须显式定义那里为 STOP，这是额外的模型扩展。
若 STOP 还调用随机 decoder，其 Fisher 和导数须另外加入。

硬预算 mask 必须在共同历史上为参数无关函数，或在一个参数邻域内除同一个公共
零测集外始终相同；否则需额外处理移动可行边界。仅仅对每个样本“几乎处处局部
不变”不够，\(1_{\{X<\theta\}}\) 就有非零边界导数。固定整数步费/剩余步数
提供干净的预算例子，学习到的 cost 或 time 会改变可行边界，需要单独证明。
必须先预留必需的输出/decoder 费用；期望成本约束不等于逐路径预算保证。

Fisher 有界还不足以推出 controlled-CE 梯度方差：需要 payoff/pathwise 导数矩、
指数权重与 partition 的控制。固定有界 reward 范围和有界 risk aversion 是一条
充分路线；critic、model、control 误差仍沿用递归 regret 账本。以上不推出全局训练
最优或质量提升，也不证明随机 STOP 保留原策略 value。

## 7. 数值坐标与独立代数验证

数学上直接存 g 可以避免 `v=b-g` 的消减，但 F64 sampler 仍需单独处理阈值。
固定 \(b=D=\Delta=1,g=10^{-20}\)，精确计数
\(1+\lfloor(D-g)/b\rfloor=1\)，普通 F64 的 `D-g` 却舍入为 1，给出 count=2。
即使 count 已正确，`b+g-Delta` 也会变成零；重排 `(b-Delta)+g` 才保留该例的 gap。
这个反例不表示重排已给出所有输入上的误差保证。极小 gap 的物理 score 还可能
溢出，虽数学拉回有限，也不能先计算无穷大再期待 Jacobian 消去它。

`verify_gap_structure.py` 只导入已冻结的标准库多项式工具，依赖 SHA256 为
`745331146aa40be333d78ece212ffe2dd71e9f79930bc3979984a842d9827286`。
预声明七组：规则包络/数值常数；四个 p 与十个 gap 的 gate 界；三原子 score
代数；固定 barrier 消去；scaled-softplus 有理上界；p2/p3 的边界距离；上述
F64 反例。三原子和符号 score 是代数代理，不是 reset law 的抽样或积分。
所有判定用 Fraction，最后一组明确测试 F64 运算；仅展示小数不参与有理判定。
脚本不调用 reset 密度、score、sampler、模型或训练，亦不运行任何科学 trial。

运行命令是 `python -I -B verify_gap_structure.py --envelope-source
../reset_fisher_moments/derive_reset_fisher_moments.py --output verification.json`。
执行前源码冻结为 `06f2f2f3035b851dd288683ade20a410db4b3789`，SHA256
`4767bea474aafb947fb79a8d1f8d49cdc71aa1777ca2c062782d0f3956196951`，并由
`repo_audit` 独立静态复核。随后实际执行一次：Python 3.12.16，单 CPU，地址空间
上限 256 MiB，CPU 上限 9 秒、wall 上限 10 秒；七组全部通过，退出码 0，stderr
为空。源码含输出写入约 0.0231 秒，外层 subprocess 约 0.1109 秒，child RSS
峰值 14208 KiB。

完整 `verification.json` 为 89624 bytes，SHA256
`79522f066d2b4936f03f696880173d2ee76309d62fa4d70e179df64cd69d667b`，Git blob
`aec23f73eb04f18103157dced5fb69cc94e6c1a3`；原始工程运行回执为
`4259a28d154d1a883c09247724b841d11177d20a`，原始 stdout 为
`7466eeb3db56f43680221bb5b463ec89d1b9db61`。有界执行器为
`7d221abcacf5f8802619ac94c67c9bbd33ab8eb3`，它先后核验输入 SHA，拒绝覆盖已有
运行证据。此次代数工程没有 scientific trial，不能替代真实模态验证或浮点 kernel
的独立验收。
