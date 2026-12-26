# 有限窗口四通道的直接辨识

本节是当前解析神经元的一个明确可逆子域，与负漂移、长期发放率/ISI 方差的
[已有逆解](../../hcsn_moving_boundary_20261218/RENEWAL_RATE_VARIABILITY_INVERSE_ZH.md)
使用不同的观测和时间范围。它没有提出标准首达分布的原创优先权声明。

## 1. 已知条件和观测

固定零相对漂移、已知窗口 T>0、已知重置距离 x_r>0，已知初始态为点质量，
其位置 x 待辨识。
未知参数为 x>0、sigma>0、kappa>0 和 T/2 <= r < T。观察的是归一化之前的
原始四通道 (C,P,M,J)：call-form lift、C1 risk lift、有限窗口计数期望、窗口终端
强度。J 不是长期平均发放率。若接口输出 T*J，先除以已知 T。

记 u=x/sigma、d=x_r/sigma、s=T-r、w=u/sqrt(T)。零漂移首达分布为
F(u,t)=erfc(u/sqrt(2t))，密度为 f(u,t)=u*phi(u/sqrt(t))/t^(3/2)。由
[已证明的完整再生有限和](../affine_renewal/THEORY_ZH.md)，当前不应期使第三次
事件在窗口内不可能发生，所以

\[
C=\kappa x^2,\quad P=g(w),\qquad
M=F(u,T)+F(u+d,s),\quad J=f(u,T)+f(u+d,s),
\]
\[
g(w)=(1-w^2)\operatorname{erfc}(w/\sqrt2)+2w\phi(w).
\]

## 2. 全局唯一反演

对 w>0，g'(w)=-2w*erfc(w/sqrt(2))<0，g(0)=1，g(infinity)=0。因此 P 唯一
确定 w，再得到 u。令

\[
q=M-F(u,T),\quad j=J-f(u,T),\quad
v=\sqrt2\operatorname{erfc}^{-1}(q).
\]

在观测可行时，q 属于 (0,1)、j>0，并且

\[
\boxed{s=\frac{v\phi(v)}j},\qquad
\boxed{d=v\sqrt{s}-u},\qquad
\boxed{\sigma=x_r/d,\quad x=u\sigma,\quad r=T-s,\quad
\kappa=C/x^2}.
\]

这给出一个单调一维反函数和其余显式代数式，无需对四个物理参数反复优化。
完整逆像判据是 C>0、P 属于 (0,1)、q 属于 (0,1)、j>0、0<s<=T/2、d>0；
若另有训练盒，还需检查所恢复的参数在盒内。这些条件既必要也充分：代回即恢复
四个观测，且每一步唯一。

固定 u，q=erfc(v/sqrt(2))、j=v*phi(v)/s、v=(u+d)/sqrt(s)。直接求导得

\[
\det\frac{\partial(q,j)}{\partial(d,s)}
=\frac{2v\phi(v)^2}{s^{5/2}}>0.
\]

再用坐标变换，完整 Jacobian 为

\[
\boxed{\det\frac{\partial(C,P,M,J)}{\partial(x,\sigma,r,\kappa)}
=-x^2 P_u\frac{2v\phi(v)^2}{s^{5/2}}\frac{x_r}{\sigma^3}>0},
\qquad
P_u=-\frac{2u}{T}\operatorname{erfc}(u/\sqrt{2T}).
\]

在严格内部存在光滑局部逆。r=T/2 处新出现的第三项在零剩余时间处全阶为零，
当前一阶公式也成立；本文全局唯一性只声称 r>=T/2 的子域。r<T/2 时增加了其他
事件项，不能把上述两项逆公式继续当作该完整模型的逆。

## 3. 可识别性与数值条件分别处理

行列式非零不提供全域统一条件数。尾部 phi(v)^2 可极小，而且浮点程序首先要
计算 M-F(u,T) 与 J-f(u,T)。第二次事件太稀少时，两个总量的有效位数不足以保留
它，即使无噪声的实数观测具有唯一解，也无法从已舍入的 FP64 总量恢复信息。

实现明确拒绝不可行或低于 64 eps 相对父量的残差，不把零替换成小正数。数值
根的接受域另限制 w<=12；它与数学全局定义分开说明。r=T/2 的舍入域检查容许
256 eps*T 的正残差，记录该残差且不裁剪恢复参数。稳定恢复只在远离接触、
稀有事件与逆像边缘的紧子域讨论，并保存每点 Jacobian 条件数和全部噪声结果。

仅用 C、P 时，对任意正 alpha，变换 x->alpha*x、sigma->alpha*sigma、
kappa->kappa/alpha^2 保持两通道不变；r 也未进入它们。固定 x_r 后，M、J 的
再生信息打破这一尺度不定性。这解释了新增通道提供的观测信息。

## 4. LayerNorm 和最终标签不会自动提供这四个目标

当前 HAR 模型在 22 个群体的原始特征之后使用 LayerNorm。对任意公共平移 c，
LN(z+c*1)=LN(z)，即使 eps>0 也完全成立。在上述严格可逆子域内，特征像是开集；
足够小的公共平移仍能由各群体另一组物理参数产生。因此只观察 LayerNorm 后的
特征，至少不能消除这一共同平移歧义。eps>0 时一般尺度变换并非精确不变，本文
不把它误称为额外精确不定性。

直接校准应保留归一化前的原始四通道、已知 T/x_r 和状态身份。语义标签没有指定
这些隐藏目标；它们仍需教师、物理观测、外层目标或训练来确定。已知目标后可以
局部逆解并接线性保护编辑，未知目标的网络信用分配仍是独立问题。本轮 HAR V1
保持原有冻结实验，不因这个推导改结构、参数范围或评价规则。
