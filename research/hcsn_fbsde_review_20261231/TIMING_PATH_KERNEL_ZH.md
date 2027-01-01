# 单事件时序控制的条件路径分解与中间状态核

日期：2027-01-01。状态：理论推导，等待独立静审及数值资格。采用 TIMING_COST_CONTROL_ZH.md 的活动初态 x>0、D>0、有限 beta、T>0、h>=T、lambda>0、eta>=0 和固定费用 kappa；记 r=eta/lambda、gamma=sqrt(beta^2+4Dr)。以下“路径”指 HCSN 的物理状态路径，不包含不应期内未作用于状态的辅助 Brownian 噪声。

## 1. 命中分支的完整路径律

令 P_beta 为漂移 -beta 的被动活动过程，tau 为首次命中时刻，I=1{tau<=T}。在停止滤过 F_(tau∧T) 上，常系数漂移从 -beta 改成 -gamma 的 Girsanov 密度为
\[
Z_{\tau\wedge T}
=\exp\left[
\frac{\beta-\gamma}{\sqrt{2D}}W_{\tau\wedge T}
-\frac{(\beta-\gamma)^2}{4D}(\tau\wedge T)\right].
\]
有界停止时刻与常数系数使其满足通常的指数可积性条件。在命中事件上，\(W_\tau=(-x+\beta\tau)/\sqrt{2D}\)，从而
\[
Z_\tau=\exp\left[\frac{(\gamma-\beta)x}{2D}-r\tau\right].
\]
因此对停止路径的可测事件 A，
\[
E_\beta[e^{-r\tau}1_{A\cap\{I=1\}}]
=e^{(\beta-\gamma)x/(2D)}P_\gamma(A,I=1). \tag{1}
\]
这不只是命中时间边缘密度的恒等式。因为 h>=T，命中后的本窗口状态为确定年龄推进，所以它也决定整个窗口的物理路径律。

费用为 (kappa+eta*tau)I 时，最优匹配控制律 Q 满足
\[
Q(\cdot\mid I=0)=P_\beta(\cdot\mid \tau>T),\qquad
Q(\cdot\mid I=1)=P_\gamma(\cdot\mid \tau\le T). \tag{2}
\]
令 m=Q(I=1)，则
\[
Q=(1-m)P_\beta(\cdot\mid \tau>T)+mP_\gamma(\cdot\mid\tau\le T). \tag{3}
\]
gamma 在这里表示成功条件分支的等价路径表示；原优化问题的被动漂移仍为 beta。整体受控反馈由两个分支随当前状态更新的权重共同决定，并非把原物理模型全程改成漂移 -gamma。

## 2. 中间活动态和年龄密度

令 k_b(t;x,y) 为漂移 -b、扩散 D 在零点吸收的活动转移密度，F_b 与 S_b=1-F_b 为同一被动首达分布和生存函数。对 0<t<T、y>0，由 Markov 性，
\[
q_{\rm act}(t,y)=
(1-m)\frac{k_\beta(t;x,y)S_\beta(y,T-t)}{S_\beta(x,T)}
+m\frac{k_\gamma(t;x,y)F_\gamma(y,T-t)}{F_\gamma(x,T)}. \tag{4}
\]
在不应期年龄 0<z<t 上，
\[
q_{\rm age}(t,z)
=m\,\frac{f_\gamma(x,t-z)}{F_\gamma(x,T)}. \tag{5}
\]
两式共同描述中间完整状态。未触发分支只贡献活动态；已最终触发分支在当前仍活动或已经进入年龄态。T<=h 排除了窗口内再次释放后的活动支路。

由杀死半群及强 Markov 分解，
\[
\int k_\beta(t;x,y)S_\beta(y,T-t)\,dy=S_\beta(x,T),
\]
\[
\int k_\gamma(t;x,y)F_\gamma(y,T-t)\,dy
=F_\gamma(x,T)-F_\gamma(x,t).
\]
式 (4) 的总活动质量为 \(1-mF_\gamma(x,t)/F_\gamma(x,T)\)，式 (5) 的总年龄质量为 \(mF_\gamma(x,t)/F_\gamma(x,T)\)，和为 1。t=T 时，成功分支活动质量为零；未触发分支仍占 1-m。t=0 的初态是单位活动原子，应单独处理，不能把它当普通密度。

## 3. 与 Doob 控制核一致

设
\[
H(t,y)=S_\beta(y,T-t)+e^{-(\kappa+\eta t)/\lambda}
L(r;y,T-t).
\]
使用
\[
k_\gamma(t;x,y)/k_\beta(t;x,y)
=e^{(\gamma-\beta)(x-y)/(2D)-rt}
\]
及 \(L(r;x,T)=e^{(\beta-\gamma)x/(2D)}F_\gamma(x,T)\)，式 (4) 等于
\[
q_{\rm act}(t,y)=k_\beta(t;x,y)H(t,y)/H(0,x).
\]
式 (5) 同样等于 \(e^{-(\kappa+\eta(t-z))/\lambda}f_\beta(x,t-z)/H(0,x)\)。因此条件路径分解与原费用的 Doob 加权逐项一致。

从中间活动状态 y 继续传播时，应使用更新后的未来命中权重
\[
m_t(y)=\frac{e^{-(\kappa+\eta t)/\lambda}L(r;y,T-t)}{H(t,y)}.
\]
不能继续使用初始常数 m，也不能把原费用时钟归零。正确更新后可按同一 Markov/Doob 核复合；恒等式 (3) 本身不授权使用固定混合权重的独立重采样来代替连续路径。

## 4. 多节点和年龄初态的接入

对被动独立、每节点窗口至多一事件的森林控制，给定完整未来事件向量后，节点物理路径相互独立；每个零事件节点使用 P_beta 的生存条件律，每个一事件节点使用 P_gamma 的命中条件律。边费用和历史计数决定事件向量的联合质量。

单节点中间边缘因此直接使用该节点在耦合图中的真实事件边缘 m_i 代入 (4)-(5)。多个节点的矩形状态事件可把各分支的条件事件概率作为局部因子，交给同一森林消元结构求和；完整联合计数及所有归一化因子必须保留。物理相互作用或相关被动噪声不满足这里的独立条件。

若初态为年龄 z0，先等待 d=h-z0。在 t<d 时保留确定年龄原子；t=d 时为 reset 距离 a 的活动原子。T<=d 时整个窗口没有未来命中。T>d 时，从 a 以剩余 T-d 使用上述核，事件费用的常数部分改为 kappa+eta*d。原 elapsed 非零时也须加入 eta*elapsed，保持绝对费用原点。

后续资格应分别检查点值、两相质量积分、t=0/d/T 边界、带中间观察的顺序传播、稀有尾及实际计算预算。本文尚未生成路径样本、调用新数值核或授予采样/owner 资格。
