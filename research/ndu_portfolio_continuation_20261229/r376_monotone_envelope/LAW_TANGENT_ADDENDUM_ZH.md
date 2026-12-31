# 正名义支撑上的 law tangent 接口补充

状态：SOURCE_ONLY；此补充没有执行训练或新增求解。主证明原blob83c605b9b55512f435c19e4aca1ff9b9b52027c1保持不改。simplex_reference.py本版仅评价给定有限名义law，不实现encoder、actor或参数化law反传。

## L1. 完整一阶项

固定β>0、δ>0，p在同一正支撑的概率simplex相对内部，Y有限。主文最优q唯一且χ²球严格内部。写
D(q,p)=Σq_i²/p_i−1，s=sqrt(β²−D/δ)>0，
Φ(D)=δ(β−sqrt(β²−D/δ))，所以Φ'(D)=1/(2s)。
在固定q的普通坐标下，
∂_{p_i}[q·Y+Φ(D)]=−q_i²/(2s p_i²)。

因此对Σdp_i=0的合法名义概率扰动，可以取
\[
 t_i=-\frac{w_i^2}{2s},\quad w_i=q_i/p_i,\qquad
 d\bar F=\sum_i q_i\,dY_i+\sum_i t_i\,dp_i.                 \tag{L1}
\]
加任意共同常数到t不影响概率切向导数。写成密度w变量并保留归一化乘子，会得到(1−w_i²)/(2s)，恰与L1差一个共同常数；不能把这个差误当成不一致，也不能忘Σdp=0。

这里可以用envelope定理而不对q作错误反传：在旧p附近，旧最优q因严格球内仍可行；紧simplex上的极小解序列经紧性和唯一性收敛到旧q。故新旧最优点都留在共同的球内邻域，目标对p、Y光滑；上下互测给L1。概率面q_i=0可以活跃，不要求所有最优q_i正。名义p_i=0或支持改变不在这个局部可微合同内，必须另作模型和极限分析。

β=0时直接barF=ΣpY，故dbarF=Σp_i dY_i+ΣY_i dp_i；不能使用包含1/s的式子。δ、β若也训练，必须保留它们的独立偏导；不能在该固定偏好接口中任其变化。

## L2. 真实参数/encoder接合

对同一参数θ的真实共同law与完整payoff，
\[
 \nabla_\theta\bar F
 =\sum_i q_i\nabla_\theta Y_i+
   \sum_i t_i\nabla_\theta p_i.
\]
若p由softmax产生，可利用Σ∇p=0中心化t；但p必须是同一context下完整output、费用、STOP及continuation情景的名义联合law。八个边际、跨任务混合法或只保存已选动作不自动给出该接口。

Y的导数必须含encoder完整初值、decoder/策略、状态转移、continuation值与随机费用的全部依赖。L1只免除了对内层风险最优q的显式微分，不免除这些真实依赖；把critic AD当真实continuation梯度仍不成立。

若外层固定H和确定stage费用满足
H(U)=barF−c+δr，
则dU=(dbarF−dc+δdr)/H'(U)。若H或δ本身依θ，再按隐函数法则补参数项。有限portfolio主文的全局凹性只覆盖固定p、仿射Y和凸费用；增加L1使参数化law的真实一阶接口完整，并不使NN参数目标变凹。
