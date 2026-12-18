# Proper CE critic 与预算势训练共轭：独立数学审阅

审阅者 event_control。已全文审阅最终数学稿 CONVEX_CRITIC_TRAINING_ZH.md，Git blob `68979a45d8064e1b66eebf59893c214c3bf0bcd4`，7,775 B，SHA256 `8973819b9dc1854da5d3bdb618a62eb34657c6c55731ff03ea57047a62cf89b4`。仅推导审阅与实际字节身份核对；没有新实现导入、拟合、模型、内容或数值实验。

## 结论

最终稿的标量 proper loss、固定特征 ridge 强凸性、经验优化残差界，以及新增的逐样本预算势共轭均成立。此次发现并已经修正了一个信息条件遗漏；旧稿保留，最终稿没有把经验优化证明扩写成真实 law 或全可达域学习保证。

对 eta>0，loss=(exp[eta(v-X)]-1-eta(v-X))/eta²；其条件导数为(exp(eta v)M-1)/eta，M=E exp(-eta X)>0，二阶导数为exp(eta v)M。唯一标量最优 c=-log(M)/eta。以v=c+d代入条件期望差，得到(exp(eta d)-1-eta d)/eta²，故在c处曲率准确为1；由二阶导数在|d|≤E上的界得到稿中两侧二次界。eta=0的1/2平方损失及均值最优延拓一致。

固定有限特征、固定child目标、固定非负有限权重、lambda>0时，经验Hessian为加权正半定项加lambda I。loss非负而ridge强制增长，故无约束唯一极小值存在；强单调梯度给||theta_hat-theta_emp*||≤||gradient||/lambda，登记特征范数上界F再给F倍的分数差。这只是同一经验目标的优化残差。eta>0一般需要迭代Newton/其他凸求解，不能称一次全模型线性求解。若实际使用数值梯度，需把其误差纳入真实gradient界；实际solver的范围/停止/失败合同仍待另行实现冻结。

## 已闭合的权重信息条件

初稿仅写“权重预先给定，不依据未来质量”。这不充分：同一joint atom的已观测C或D也能与X相关；w依赖它们时，加权最优变为
`-log(E[w exp(-eta X)] / E[w])/eta`，而非无权重条件CE。

例如两个等概率payoff 0和1，若对应权重为1和2，则新矩为(1+2 exp(-eta))/3，原矩为(1+exp(-eta))/2。权重可以预先规定为相关成本的函数，仍改变目标。因此最终稿明确限制：w只依当前条件(z,a)且在声称覆盖域内为正，或有真实正确、预登记的importance weighting合同；一般加权公式及eta0加权均值也保留。该修正充分区分“经验强凸”与“目标law正确”。

## 新增预算势共轭

固定P并保持相配的child与终端修正，r_tilde=r+P(z)-D P(z')，V_child_tilde=P(z')+V_child，因此逐原子X_tilde=P(z)+X。采用固定offset头v_tilde=P(z)+phi^T theta，残差v_tilde-X_tilde准确等于phi^T theta-X。此loss仅依残差和相同eta，所以逐样本loss、相同theta/ridge下的整体经验目标、gradient、Hessian、最优theta完全相同。没有U坐标平方损失的exp(-2eta P)权重，也没有据此提高未知law信息量。

关键前提已写明：P不训练，函数类通过固定offset匹配，child和终端势不遗漏，权重、eta、参数与ridge相同。数值计算应直接用未平移残差；先形成两个巨大P+值再相减可能损失差异，数学共轭不推出浮点逐字节相同。

## 继续保留的范围

逐层child必须冻结，joint r/D/C/后继/eta D不能拆开；D0不退款或免交付。population excess的积分误差、ridge残差或有限测试数都不自动给全可达域sup误差。高维神经特征与child同步学习时，本文小head凸性不能直接套用。HIA可实现评分/线性算子/预算接口，其语言性质不提供这些统计信息或整体神经网络凸性。

另已静态核对条件舍入附注 `51f58609aac84a85f81abfcaee345bf6820e181d` 的(A)/(B)：eta>0且给定正下界与Delta条件下，log差上界正确；未证明的libm原语Delta仍是前提，不是872有限验证的推论。本文不改872冻结源或其阈值。
