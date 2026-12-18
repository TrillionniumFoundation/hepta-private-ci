# CE 两种数值分支的条件误差界

本附注不改872协议、源、分支或tol，也不替代对libm的假设。以下p_i准确非负且和为1，X_i是已经给定的实际binary64 payoff；此前的模型、law估计、eta D与payoff生成误差须另外控制。未运行新的数值实验。

## 1. 居中分支

任取中心a，定义t_i=expm1[-eta(X_i-a)]、s=sum p_i t_i。令实现最终得到的offset为s_hat，已经把指数函数、输入减乘及求和误差合并成|s_hat-s|<=Delta，且Delta<m0<=1+s。

对两个正数用log的精确差值界，得到
\[
\left|\left(a-\frac{\log(1+\widehat s)}{\eta}\right)
-\mathrm{CE}_\eta(X)\right|
\le \frac{\log(1+\Delta/(m_0-\Delta))}{\eta}.
\tag{A}
\]
再加实际log1p、除法和最终减法的舍入绝对误差即可。这是不依赖误差方向的界；不能只写Delta/m0而忽略分母变小。

当前中心a是准确均值的一次最近舍入。因为上下端点本身可表示，舍入单调性保证a仍在[min X,max X]内。登记小分支eta w<=1/2，w=max X-min X，于是可取m0=exp(-eta w)>=exp(-1/2)。如果原语在当前输入上有可验证局部界，使Delta<=C u eta w+Delta_underflow，则(A)主项为O(u w)，不是O(u/eta)。这里并未声称某个平台libm自动满足一个未证明的C。

中心的计算误差不需另乘巨大系数传播：准确CE恒等式对任意中心a成立。真正要计入的是实际X_i-a、eta乘法、expm1的误差，以及最终实际算式。准确概率加权仅使已经舍入的expm1值只在最终求和round一次；它不能消除之前原语的误差。

若先用普通float把概率相加得到1+epsilon_p，再把它当成数学上的1，则offset误差可多出与eta无关的epsilon_p项；式(A)会将其放大到约epsilon_p/eta。这说明准确Fraction p、准确质量1、基数1不由近似概率求和得到的重要性。

## 2. 大跨度的指数枢轴

取m=min X，S=sum p_i exp[-eta(X_i-m)]。若实现的正数S_hat满足|S_hat-S|<=Delta_S<S0<=S，其中S0可取达到最小支持点的正概率质量，则
\[
\left|\left(m-\frac{\log\widehat S}{\eta}\right)
-\mathrm{CE}_\eta(X)\right|
\le\frac{\log(1+\Delta_S/(S_0-\Delta_S))}{\eta}.
\tag{B}
\]
实际log、除法和最终减法仍另计。实现不先形成原始exp(-eta X)，所以大确定性平移不会通过原始矩上溢/下溢直接摧毁logmoment。

当前概率分母最多128 bit，最小正原子p>=2^-128，枢轴的指数为1，因此S>=2^-128。这是有限准入域的确定下界，不是未知连续law的罕见事件概率下界。指数尾项向零舍入可作为Delta_S中的绝对项处理，不能假定它们均有相对误差保证。

分支条件eta w>1/2给1/eta<2w，因而大分支不会在固定有界跨度下把log或概率归一的绝对误差除以任意小eta。若只有Delta_S的绝对界，S0仍进入条件数；若能证明Delta_S<=epsilon S，可改用- log(1-epsilon)/eta。该相对结论需要指数及准确p的实际误差控制，训练loss不能替代它。

## 3. 与递推误差的区别

(A)、(B)属于给定joint law的单次数值求值误差。CE Bellman对同一law的child值误差有beta supnorm界，因此可将已证明的逐动作数值误差作为有限层delta的一部分传播。law估计仍需相应TV或任务函数类误差界；预算、合法动作和FINISH完成条件不能当成数值小误差。

872协议使用独立70位有限点对照和2e-12接受阈值，没有给每个libm原语构造严格Delta或Delta_S包围。因此全部通过也只报告有限profile实测差值；本附注不会将其追认成统一浮点误差保证。
