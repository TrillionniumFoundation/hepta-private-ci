# 真正硬输出边界上的 NDU 路由梯度

## 目的与当前状态

G已经产生实际Hepta状态、四模态硬输出和原目标评分。原G进程随后在读回器的字段访问中退出1，原状态保持失败。本目录是接续方法的**源码方案**；实际执行前必须完成独立原件验收、明确的失败来源组合准入、依赖锁定和正常执行器。不能把失败G伪装成成功输入。

现有actor72消费者计算的是固定硬收益的外部entropic CE。用户要求的全局递归NDU还需要每一条continuation经过状态相关C0，并将全局NDU的信用反传到路由。`hard_ndu_actor.py`给出这条有限树实现：固定硬输出边界，重新计算native C0和其反向，最后得到W/b/R共72个参数的梯度。它不以外部CE替代递归NDU。

## 一、为什么固定硬输出后仍能训练路由

令x是两行原始输入之一，p是深度不超过2的物理历史，s_p(x)是原生成阶段保存的400维状态。encoder、input、initial、readout、head、body、driver与innovation kernel固定时，这些**条件于完整历史**的状态与输出不依赖路由参数theta。theta只改变某历史的可达概率及Emit/A/B选择。

因此在一个完整21节点树中保存每个历史的真实硬输出和目标评分后，可以改变theta并重新组合这些条件结果，无须再次调用codec或目标。该结论要求所有20个非actor参数块、初值模式、输入、目标分布、费用与innovation原字保持不变。只要其中任一改变，就必须拒绝复用。记录身份只能标识来源，不能自行认证来源。

这解决的是actor训练，不是生成器全部训练。硬decoder在切换点没有这里所声称的普通路径导数，生成头和encoder的梯度不会被这个缓存过程凭空提供。

## 二、递归目标及费用

用原硬评分得到的精确有理数gross quality作为边界q_p(x)。采用原部署的F64转换与原参考费用，定义Emit值

\[
Q_p^0=q_p-9c,\qquad c=\operatorname{float}(1/2000).
\]

两条continuation在各自两点innovation分布上调用新发起的native C0：

\[
Q_p^a=\mathcal C_{s_p,a}(V_{p,a,-},V_{p,a,+})-18c,
\qquad a\in\{1,2\}.
\]

这里C0保留既有状态相关偏好映射、native regression law、单模型参考时钟和continuation box。它不是物理QVI tick时长或测得墙钟；两种时间不得混用。

对非终端节点，定义

\[
V_p=-\frac1\eta\log\sum_{a=0}^2\pi_{p,a}\exp(-\eta Q_p^a),
\qquad\eta=4.
\]

深度2强制Emit，故V_p=Q_p^0；新方案直接计算这个一项表达式，不为强制动作虚构actor或三项CE。根处一次扣除7单位base、setup、copy和原保存的extra fee，再用均匀两context的CE计算全局U。递归边界使用gross，不能把已经扣完所有路径费的external net再次作为gross，否则会重复收费。

## 三、全局NDU的72参数伴随

设r_p为U对节点值V_p的导数，根r由context CE后验给出。定义动作效用后验

\[
\alpha_{p,a}=\frac{\pi_{p,a}e^{-\eta Q_p^a}}{\sum_b\pi_{p,b}e^{-\eta Q_p^b}}.
\]

于是U对动作值的credit为d_{p,a}=r_p alpha_{p,a}，对log pi的形式导数为beta_{p,a}=-d_{p,a}/eta。对continuation，把d作为**新发起的**C0 pullback种子，分别累加到两个孩子的r。C0隐式解及native regression的完整局部导数由已明确的native接口提供；本方案不会复用其他目标、其他孩子值或其他owner的native句柄。

路由采用pi=l+(1-3l)s，l=1/16，s=softmax(z)。链式法则给出

\[
\bar z_a=(1-3l)s_a\left(\frac{\beta_a}{\pi_a}-\sum_b s_b\frac{\beta_b}{\pi_b}\right).
\]

若z=fW+b+uR，其中f与u来自固定条件状态，则

\[
\nabla_W U=\sum_{x,p}f_{x,p}^{T}\bar z_{x,p},\quad
\nabla_b U=\sum_{x,p}\bar z_{x,p},\quad
\nabla_R U=\sum_{x,p}u_{x,p}^{T}\bar z_{x,p}.
\]

上述求和包含两个context和5个活动节点，没有用physical reach替换递归NDU credit。因C0依赖后续V，在theta变化时必须重新计算C0；只缓存上一轮C0的数值、再只改路径概率，不是这个NDU目标的正确优化。

证明是有限有向无环图上的反向链式法则：先对根context CE求导，再按由浅到深的顺序分配动作credit，经每个C0的完整子值导数传到下一层，最后经过有下限softmax与线性共享参数。所有数值在声明的有限支持、正policy和C0单调性域内。这里的解析导数针对返回的实数表达式；它不宣称对IEEE舍入函数存在通常意义的导数。

## 四、递归NDU也有更强策略上界

若每个C0在声明box内对两个子值单调，则可把共享theta约束放宽为每个context、每个节点独立的有下限动作概率。对给定三个Q，最大化V等价于最小化线性风险矩sum(pi_a exp(-eta Q_a))。令a*属于argmax Q，则最优pi在a*取1-2l，其余两项取l。

从叶到根递推：先求每个孩子的最优V，再经单调C0得到Q，最后选择上述概率顶点，给出放宽策略族的最优递归NDU。共享72参数actor是该族的子集，因此其最优NDU不超过这个值。该上界使用原目标表，可作为离线可达性分析；它不是能够预知未来innovation的在线策略，也不保证共享有界theta能表示该节点策略。

要把这条实数命题变成可用于排除所有机器实现的严格数值界，还必须给C0、action CE、费用、概率归一化与浮点运算建立统一向外包围。已有external-CE oracle只解决固定硬净收益的外部效用，不能直接拿它的负上界排除另一个递归NDU目标。

## 五、实现与验收出口

本源码一次base评价需要5个actor batch、10个C0 forward batch和10个C0 reverse batch，即20个native linearize与20个native VJP；这些数量是待执行profile的预计数，不能写成实际已运行。每个操作必须保留请求、实际返回、全量typed结果和独立正常作业计数。

下一出口依次是：原G完整失败来源只读准入；固定native可执行文件与环境；源码和执行器发布；实际base递归值与72参数梯度；至少两个非退化隔离方向的有限差分并检查所有非actor词固定；同owner static的原硬输出NDU对照；在固定目标/费用上优化并在预先冻结的未见输入重新生成评分。

第一次验证不会宣称全模态基础模型训练收益。其意义是把“实际硬输出边界”和“全局递归NDU信用”接到同一条可审计的训练链上，继续推进原问题而不局限于外部CE代理。
