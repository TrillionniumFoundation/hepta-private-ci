# 从稳定 CE 递推到可学习 critic：固定特征的凸训练合同

本页是872有限已知law验证之外的下一步数学设计，没有新拟合、模型调用或内容评分，也不改变任何冻结POLICY。它补充一个区分：直接CE可稳定求值，不代表把每条样本回报当成平方损失标签就能学到条件CE。以下仍限全路径指数NDU。

## 1. 逐样本 CE 标签的问题

给定当前可观察状态z=(s,B,eta)及合法动作a，冻结下一层候选V。每个训练transition保持完整同一联合law，构造
\[
 X=r+D V(s',B',\eta D).
\]
eta>0时目标是Q(z,a)=-(1/eta)log E[exp(-eta X)|z,a]。对单个确定样本X，CE(X)=X；直接用X做普通平方损失会逼近E[X|z,a]，一般不等于Q。先平均质量、拆开D与质量边际或在child重置根eta也不能修复这一点。

真实FINISH的X必须包含真实交付支付时点和费用。D0不提供预算退款；含D0的transition可以不查询数值child，但物理完成仍来自执行合同。

## 2. 无需条件law解析式的 proper loss

对eta>0定义
\[
 \ell_\eta(v,x)=
 \frac{\exp[\eta(v-x)]-1-\eta(v-x)}{\eta^2},
 \qquad \ell_0(v,x)=\tfrac12(v-x)^2.
\]
浮点实现须将expm1(z)-z作为一个整体，为近零z另给稳定算法，不能直接相减并宣称稳定。也可写成(v-x)^2 h[eta(v-x)]，h(z)=(exp(z)-1-z)/z^2、h(0)=1/2；需要为h的具体求值另行冻结方法和误差范围。

固定z,a，设X有界，M=E[e^{-eta X}]、c=-(log M)/eta。可交换导数和期望，得到
\[
 \partial_v E\ell_\eta(v,X)
 =\frac{e^{\eta v}M-1}{\eta},\qquad
 \partial_{vv}E\ell_\eta(v,X)=e^{\eta v}M>0.
\]
因此无约束标量最小值唯一在v=c。eta0分支唯一最小值为EX，与CE连续延拓一致。

更强的精确身份是
\[
 E\ell_\eta(c+d,X)-E\ell_\eta(c,X)
 =\frac{e^{\eta d}-1-\eta d}{\eta^2}.
 \tag{1}
\]
条件law从超额损失表达式中消失，在正确条件CE处曲率为1。若|d|<=E，则
\[
 \tfrac12e^{-\eta E}d^2
 \le {\rm excess\ loss}
 \le \tfrac12e^{\eta E}d^2 .
\]
这是给定真实条件law的风险，不是单个样本loss或训练误差的泛化结论。负尾样本的exp权重仍可能很大，law估计和稀有低回报覆盖问题保留。

## 3. 固定特征线性头的求解方式

令v_theta(z,a)=phi(z,a)^T theta，phi及所有child目标在本次求解中固定。若权重用于学习原条件CE，w只能依当前可观察(z,a)，且在声称覆盖的条件域内为正；也可使用明确登记、确实把采样law校正到目标law的importance weighting合同。仅“预先给定”或“不读未来质量”不够：w若依赖同一joint atom中与X相关的成本C或D，也可能改变目标。

一般当0<E[w|z,a]<infinity时，加权标量最优实际是
\[
 -\frac1\eta\log
 \frac{E[w e^{-\eta X}\mid z,a]}{E[w\mid z,a]},
\]
eta0则为E[wX|z,a]/E[w|z,a]。除非上述条件保证它就是原目标law，不得称其等于原条件CE。下面固定非负经验权重的强凸性依然成立，但没有把这一代数性质当作law正确性的证明。

在上述信息合同下，经验目标为
\[
 L_N(\theta)=\frac1N\sum_i w_i\ell_{\eta_i}
       (\phi_i^T\theta,X_i)+\frac\lambda2\|\theta\|^2,\quad \lambda>0.
\]
对eta_i>0，令d_i=phi_i^Ttheta-X_i，则
\[
 \nabla L_N=\frac1N\sum_iw_i\phi_i
 \frac{\operatorname{expm1}(\eta_i d_i)}{\eta_i}+\lambda\theta ,
\]
\[
 \nabla^2L_N=\frac1N\sum_iw_i e^{\eta_i d_i}
      \phi_i\phi_i^T+\lambda I .
\]
eta_i=0时分别用phi_i d_i和phi_i phi_i^T。Hessian>=lambda I；经验目标强凸且唯一极小值存在，非负loss加ridge保证无穷远强制增长。可使用解析gradient/Hessian、阻尼Newton与线性求解，全部只在小线性head上操作。

eta全为0时退化成一次ridge least-squares。eta>0时一般需要迭代；不能因每步解线性系统便称“全部参数一次线性求解”。固定特征head没有对encoder/decoder做反向传播，但也没有求解其全部权重。ridge使经验投影偏离无约束proper标量目标，该正则化偏差须报告。

若求解产生梯度残差g，强凸性给
\[
 \|\widehat\theta-\theta_N^*\|\le\|g\|/\lambda.
\]
在登记特征域||phi||<=F上，相对该经验目标最优头的分数差最多F||g||/lambda。这是优化残差界，不包含law估计、函数类逼近、正则化或bootstrapped target误差。

有限精度实现仍须固定参数域、指数范围、步长规则、停止阈值和失败合同。不能通过剪裁负尾权重而继续声称原始entropic目标。若改成有界可行theta域，只有无约束最优点在域内，上面的无约束gradient残差界才可直接套用；否则须用约束最优性残差。任何数值试验都须另立前置协议。

## 4. 准确预算势不会重新加权这个损失

这是与U坐标平方损失不同的一条严格身份。令预算势P固定且不参与训练，使用相配函数类与child：
\[
 \widetilde v_\theta(z,a)=P(z)+\phi(z,a)^T\theta,\qquad
 \widetilde V_{\rm child}=P(z')+V_{\rm child},
\]
并按正确完整势变换构造阶段目标。逐个joint atom满足
\[
 \widetilde X=\widetilde r+D\widetilde V_{\rm child}
 =P(z)+r+DV_{\rm child}=P(z)+X.
\]
于是
\[
 \ell_\eta(\widetilde v_\theta,\widetilde X)
 =\ell_\eta(v_\theta,X)
\]
对每条样本精确成立。若同一theta使用同一ridge，整个经验目标、gradient、Hessian和经验最优theta都相同，不出现U平方损失中的exp(-2eta P)状态权重。

这个结论要求P是明确固定offset，child与终端修正均相配。把P交给另一个不含相应函数的线性头重新逼近、漏终端势或改变正则参数都会破坏等价。它也不消除稀有负尾条件law的统计难度。

等式属于实数数学。数值实现宜先构造未平移残差v_theta-X，再求loss，避免先形成巨大P+v和P+X再相减而损失小差值；不能把数学等价自动称为任意浮点输入的逐字节相等。

## 5. 回到有限层 Bellman 和策略

采用有限H，真实终端合同固定。每一层先冻结下一层V_hat，再对本层所有合法动作的完整transition构造X样本，求解固定特征头。不能把与theta同步变化的child混入上述单次凸性证明。反向逐层拟合后，推理仅在真实budget与FINISH reserve的合法动作间严格argmax，child风险仍为eta D。

CE理论的逐动作统一误差delta须拆成优化、条件law估计、函数类/正则化、child目标和数值求值等项。上述gradient残差只覆盖第一项。population excess loss通常给积分误差，不给全可达域sup误差；若要使用beta有限层策略regret界，还须有实际状态覆盖、样本独立性/集中界及相应函数类控制。

交叉拟合、独立验证内容与明确trajectory单位可减少适应性偏差，但不凭名字自动给统一误差界。旧8与新8的复用风险点、3seed及posterior/context变体不构成大量独立内容样本，不能把经验0 regret称为全模态部署泛化最优。

## 6. 对当前系统的可实施边界

下一步可以实现这个固定特征凸head的接口、稳定损失与解析导数，先在完整已知law下给独立目标、解的参考和优化残差界，再由root冻结一次实际运行。若转入真实内容，须重新登记完整transition采集、训练/验证内容边界、可观察phi、真实batch费用、预算和停止合同。不得读取已封存新8质量后回改原head、偏好或宣称它曾动态选择。

HIA可执行小head评分、固定参数的Newton线性算子、原生budget/风险推进与合法动作接口。语言本身不提供条件law信息，也不使含可训练encoder的整体问题凸。本页未发起新实验，未将这份设计计入已经闭合的实际训练结果。
