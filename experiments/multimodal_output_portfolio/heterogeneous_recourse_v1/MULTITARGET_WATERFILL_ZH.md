# 同时改善多个输出：异质目标向量的晚期水位分配

## 1. 要解决的限制

同目录的异质控制定理允许不同速率、价格和事件概率，但其 one-hot terminal 使晚期只服务一个已公开的 target。这里把每个已公开晚期状态 j 的目标改成四维向量 τ_j∈[0,1]^4，允许四个输出都具有非零目标。结论仍在固定的可分质量曲线和路径预算模型内；τ_j 必须在该晚期决策前真实公开，不能由私有评估标签提供。

沿用完整20维可行集
\[
\mathcal P=\{(x,y_1,\ldots,y_4)\ge0:
\mathbf1^\top x+\mathbf1^\top y_j\le1,\ j=1,\ldots,4\}.
\]
每个实际状态只执行自己的晚期行；该行的四个过程共享剩余预算。目标、价格、事件law和时钟是任务定义，不能通过改写它们制造收益。

令 \(0<\alpha_i<\log2,\ A_i=1-e^{-\alpha_i}\)，并定义
\[
g_i(s)=\frac{1-e^{-\alpha_i s}}{A_i},\qquad
G_j(w)=-\sum_{i=1}^4(g_i(w_i)-\tau_{ji})^2,\quad d_i\ge0.
\]
两层 \(H(v)=av+b\log\cosh v\)、完整八事件NDU、正事件概率和严格风险单调门，与 [异质定理](THEORY_ZH.md) 相同。特别地 \(a=1+t\rho,\ b=t\eta,\ \ell=a-b>0\)。费用仍为晚期 \(d^\top y_j\) 和早期 \(d^\top x\)，各按原位置扣除一次。这里明确继承 t>0、b≥0、γ≥0、a>b，law、driver和价格均与控制无关；记 Δ={x≥0:1ᵀx≤1}。

## 2. 曲率仍然成立

对任意非负目标 τ，写 \(r=e^{-\alpha s}\)：
\[
-\frac{d^2}{ds^2}[-(g(s)-\tau)^2]
=2(\alpha/A)^2r(2r-1+\tau A).
\]
在 \(s\in[0,1]\) 上，其共同下界仍是
\[
k_i=2(\alpha_i/A_i)^2e^{-\alpha_i}
          (2e^{-\alpha_i}-1)>0.
\]
因此所有晚期净质量目标严格凹。终端仍非正，两层值也非正；原 \(1/a\le(H^{-1})'\le1/\ell\) 与非正逆函数曲率保持。

完整八事件风险单调门
\[
m_e=1-\gamma\sqrt{t(1-p_e)/p_e}>0
\]
保证最大化根值等价于逐个晚期状态最大化其净质量值。这一步使用了原路径预算的可行行乘积结构，不能换成跨互斥状态共同花费的另一种约束。

## 3. 四模态晚期问题的精确水位形式

固定 early \(x\)，记 \(R=1-\mathbf1^\top x\ge0\)。每个晚期状态求
\[
T_j(x)=\max_{y\ge0,\ \mathbf1^\top y\le R}
   \left[G_j(x+y)-d^\top y\right].
\]
现在不删除非 j 模态。定义
\[
M_{ji}(s)=2(\tau_{ji}-g_i(s))g_i'(s).
\]
由上一节 \(M'_{ji}(s)\le-k_i<0\)。价格 \(p\ge0\) 的唯一单坐标最优最终份额为
\[
s_{ji}(p)=
\begin{cases}
0,&\tau_{ji}=0\ \text{或}\ p\ge 2\alpha_i\tau_{ji}/A_i,\\
-\alpha_i^{-1}\log\!\left[
\frac{c_{ji}+\sqrt{c_{ji}^2+2pA_i^2/\alpha_i}}2
\right],&\text{其余情形},
\end{cases}
\quad c_{ji}=1-\tau_{ji}A_i.
\]
因为 \(0\le\tau_{ji}\le1\)，有 \(e^{-\alpha_i}\le c_{ji}\le1\)，故这些份额属于 [0,1]。τ=1、p=0 的份额是1；τ=0 的份额是0。

**定理。** 存在非负水位 \(\lambda_j\)，使唯一晚期最优解为
\[
\boxed{y_{ji}^*(x)=[s_{ji}(d_i+\lambda_j)-x_i]_+.}
\]
令 \(D_j(\lambda)=\sum_i[s_{ji}(d_i+\lambda)-x_i]_+\)。

- 若 \(D_j(0)\le R\)，取 \(\lambda_j=0\)。
- 若 \(R>0\) 且 \(D_j(0)>R\)，\(\lambda_j\) 是 \(D_j(\lambda)=R\) 的唯一正根。
- 若 \(R=0\)，取 \(y_j^*=0\) 及最小乘子
  \(\lambda_j=\max(0,\max_i(M_{ji}(x_i)-d_i))\)。

证明：严格凹目标及凸紧可行域保证唯一 primal 解。KKT 条件为
\[
M_{ji}(x_i+y_{ji})-d_i\le\lambda_j,\qquad
y_{ji}[M_{ji}(x_i+y_{ji})-d_i-\lambda_j]=0,
\]
以及预算互补性。单调边际反解恰给上式。对 R>0 的绑定情形，D 连续，在其正值区间严格下降；取
\[
U_j=\max(0,\max_i(M_{ji}(x_i)-d_i))
\]
即有 \(D_j(U_j)=0<R<D_j(0)\)，故正根唯一且位于 (0,U_j)。R=0 直接核原 KKT，取最小乘子给从内部来的连续极限。证毕。

式中共有四个晚期标量水位问题，每次水位求值仅涉及四个闭式阈值；没有枚举原20维动作组合。

## 4. 稳定阈值的实数改写

直接实现上式的 \(A_i^2\) 在极小 α 下会下溢。对 τ>0 且
\(0\le p<M_{ji}(0)\)，令
\[
a_\tau=\tau A,\quad q=p/M_{ji}(0),\quad
r=\frac{2(1-q)}{1+a_\tau+\sqrt{(1-a_\tau)^2+4a_\tau q}},
\quad u=a_\tau r.
\]
则
\[
\boxed{s(p)=\frac{a_\tau}{\alpha}\,r\,\psi(u),\quad
\psi(u)=\frac{-\log(1-u)}u,\quad \psi(0)=1.}
\]
这是二次方程 \(u^2-(1+a_\tau)u+a_\tau(1-q)=0\) 的有理化小根。τ=1 时还原已修订 scalar helper 的公式；τ=0 必须先走零目标分支。此处是实数等价式，未声称已验证极小 τ 与 α 同时变化的所有浮点边界。

## 5. Carry 价格与四维梯度

定义 \(U(x)=V(x,Y^*(x))\)。在 Δ 的内部，固定任务参数时参数化凸优化的 envelope 给
\[
\boxed{\partial_i T_j(x)
=M_{ji}(x_i+y_{ji}^*)-\lambda_j.}
\]
这是因为增加任意 early 坐标同时使晚期预算减少同样数量。对晚期实际服务的坐标，边际等于 \(d_i+\lambda_j\)，故该导数等于 \(d_i\)；没有晚期服务的坐标则保留 \(M_{ji}(x_i)-\lambda_j\le d_i\)。

活动集变化时这些价值梯度相接；服务策略的导数可以改变。R=0 取上述最小水位的闭域极限，并只对可行方向陈述。这里没有声称跨接缝有连续 Hessian，也没有选择任意不可行外延。

令 \(g=(g_x,g_y)\) 是原完整20维目标在 canonical 晚期策略处的梯度，令
\[
c_j=\frac{F_{Lj}(z)}{H'(U)H'(L_j)}>0,\quad
r_j=\max(0,\max_i g_{y_{ji}}),\quad \Lambda=\sum_j r_j.
\]
KKT 给 \(r_j=c_j\lambda_j\)，预算互补性给
\[
\sum_i g_{y_{ji}}y_{ji}^*=Rr_j.
\]
因此
\[
\nabla U=g_x-\Lambda\mathbf1,
\]
并且完整多面体 support 仍给
\[
\boxed{\Gamma_{\rm full}(x,Y^*(x))
=\max(0,\max_i\nabla_iU)-\nabla U^\top x
=\Gamma_\Delta(x).}
\]
这里的最大值扫描每行全部四个 late 梯度，不能沿用只看 \(g_{y_{jj}}\) 的 one-hot 简写。root、late H 和真实事件law的权重全部包含在 \(c_j\) 中。

## 6. 全局强凹与误差界的延续

令 \(k_{\min}=\min_i k_i,\ A=\sum_j p_{Dj}m_{Dj}\)，
\(B_j=p_{Lj}m_{Lj}/a\)。原证明的终端曲率、风险权重和 early/late 耦合均未改变，故
\[
\mu_E=k_{\min}A/a>0,\qquad
\mu_F=\frac{k_{\min}}
 {a\left(5/A+\sum_j1/B_j\right)}>0.
\]
分别控制四维 early 目标与完整20维策略目标。晚期 partial maximum 的凹性及保留的 deadline 强凹项给全 Δ 的 \(\mu_E\)，不需要接缝有 Hessian。其凹性使用联合可行关系：两组可行 (x,y) 的凸组合仍可行，再用联合凹目标取各自最优，不能用一般逐点最大值的凹性作理由。

完整策略曲率的每个模态块为 S=[[A+ΣB_j,Bᵀ],[B,diag(B_j)]]。Schur 补为 A，所以 S⁻¹ 的右下块为 diag(1/B_j)+11ᵀ/A，左上为1/A，交叉为−1/A；因此 tr(S⁻¹)=5/A+Σ_j1/B_j，λ_min(S)≥1/tr(S⁻¹)。四个同构块不再增加一个因子4。

对真实可行策略和完整精确残差，
\[
\|q-q^*\|\le\sqrt{\Gamma_{\rm full}(q)/\mu_F},\quad
0\le V(q^*)-V(q)\le\Gamma_{\rm full}(q).
\]
canonical 晚期策略还满足
\(\|x-x^*\|\le\sqrt{\Gamma_\Delta(x)/\mu_E}\)。
这些仍是逐 profile 的实数结论；有限精度根、曲线、支撑值和可行性需要各自误差预算。

## 7. 内层水位尚未精确解出时的可计算界

取任意 \(\lambda\ge0\)，按精确阈值计算
\(y_i(\lambda)=[s_{ji}(d_i+\lambda)-x_i]_+\)。
若其预算和不超过 R，则这是可行晚期策略。只对总预算对偶化，并保留原问题隐含的冗余盒约束 0≤y_i≤1−x_i。其 dual 为 Q_j(λ)=λR+max_box[G_j(x+y)−(d+λ1)ᵀy]；阈值正部就在该盒内取得可分最大值，故整个推导只使用 [0,1] 上的已证曲率。因此
\[
0\le T_j^*(x)-[G_j(x+y(\lambda))-d^\top y(\lambda)]
\le\boxed{\epsilon_j=\lambda(R-\mathbf1^\top y(\lambda))}.
\]
绑定水位二分可以保留满足 \(D_j(\lambda)\le R\) 的上端，从而有可行 primal 和该 dual gap。λ=0 的可行情形及 R=0 的最小乘子均给零 gap。此处的“可行上端”与“精确阈值”是数学条件，普通 F64 比较不自动构成机器上的区间保证。

对四行都如此构造的近似晚期策略，令
\(m_e^+=1+\gamma\sqrt{t(1-p_e)/p_e}\)。
late 与 root 的 H 逆各为 \(1/\ell\)-Lipschitz，风险每个偏导不超过 \(p_e m_e^+\)，所以固定 x 的完整 NDU 值差满足
\[
\boxed{
0\le U(x)-V(x,\widetilde Y)
\le \ell^{-2}\sum_jp_{Lj}m_{Lj}^+\,\epsilon_j.}
\]
这给内层停止误差在根值中的明确传播。若晚期尚不精确，不能把 exact-envelope 的四维梯度和 \(\Gamma_\Delta=\Gamma_{\rm full}\) 当作数值恒等式；仍需计算实际完整20维梯度和支撑残差，或另给 inexact-oracle 误差分析。

## 8. 对全模态目标的含义及当前状态

本结果允许同一已公开任务同时要求文字、声音、图像和视频四个非零质量目标。它消除了 one-hot 剪枝对多输出同时改善的限制，并保留了低维求解结构：四个晚期水位加一个四维 early 问题。

该结构依赖可分的单调服务曲线、平方质量目标、原信息时序和路径预算。共享生成器造成的跨模态状态耦合、跨输出语义一致性损失、真实媒体解码器、未知条件law、物理成本与长时域训练尚需分别接合。这里没有执行新 solver、训练、H 或数值参考，也没有用这些解析结论改写已封的80-case或异质 one-hot 协议。

来源为本轮已推导的 [异质20D归约](THEORY_ZH.md) 与 [完整策略曲率](../scalar_recourse_v1/FULL_POLICY_CURVATURE_ZH.md)。独立审阅原稿见 [MULTITARGET_PEER_ZH.md](MULTITARGET_PEER_ZH.md)。原公式全部获核验；本版按该审阅补明了 Δ、继承假设、dual 的冗余盒和块逆迹来源。未增加任何数值执行声明。
