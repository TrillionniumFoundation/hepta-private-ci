# TV 常数的尖锐性补充

状态：独立 SOURCE_ONLY 纸面补充；没有改变已封七件包 f7d47045d0fe9ac765883fb59118218b6fe2d0dd 或执行新数学/模型。该包正文只给安全常数，没有声称最优；本补充说明其统一线性常数事实上不能减小。

固定 M>0、d>0、beta>=0，使用同一个两点事件空间和同一个 payoff 函数 y(0)=0、y(1)=-M。令 P 为点质量0，Q_epsilon(1)=epsilon、Q_epsilon(0)=1-epsilon，其中0<epsilon<1。半 L1 TV(P,Q_epsilon)=epsilon。

P 下均值/方差均0，Phi_P=0。Q_epsilon 下

\[
\mu=-M\epsilon,\qquad
v=M^2\epsilon(1-\epsilon),
\]

所以精确比值为

\[
\begin{aligned}
\frac{|\Phi_P-\Phi_{Q_\epsilon}|}
     {\operatorname{TV}(P,Q_\epsilon)}
&=M+\frac{\beta\{\sqrt{d+M^2\epsilon(1-\epsilon)}-\sqrt d\}}{\epsilon}\\
&=M+\frac{\beta M^2(1-\epsilon)}
 {\sqrt{d+M^2\epsilon(1-\epsilon)}+\sqrt d}.
\end{aligned}
\]

令 epsilon 向0递减，右侧趋于

\[
K_d=M+\frac{\beta M^2}{2\sqrt d}.
\]

因此对这个固定 M,d,beta，任何声称覆盖全部 [-M,0] payoff 与 law 的统一线性界 |Phi_P-Phi_Q|<=K'*TV，均须 K'>=K_d。与主文上界合并，K_d 是这一统一 Lipschitz 常数的最佳值。结论也适用于满足 beta*M<=sqrt(d) 的子类；例子中两个 law、同一 payoff 和全部连接均满足原域约束。

这不声称每一对已知 law 都达到该常数，也不否定使用更强支持、方差下界、占用或耦合信息收紧具体实例。beta=0 时退化为均值的尖锐常数 M。该论证只用闭式均值/方差和平方根有理化，没有数值求根、候选调用或模型运行。
