# 固定网格持续膜状态的标记事件 EM：证明与实现范围

## 1. 本结果解决什么

本模块为持续膜状态的有限网格模型提供一个实际可运行的训练路径：前向传播状态分布和隐事件计数的一阶矩，计算终端符号观测下的后验期望计数，再解一个盒约束、严格凸的条件 M 步。它无需通过时间过滤器运行自动微分反传；条件 M 步仍使用明确的解析梯度和数值优化。

本结论的对象是**固定空间网格、固定重置位置、固定扩散尺度、固定 uniformization 率、固定 Poisson 截断方案的有限模型**。它不是连续 Brownian 膜模型的无截断精确 EM，也不允许直接在同一证明中改变阈值、网格、重置映射或输入特征。

实现为 [em.py](em.py)，独立核查为 [check_em.py](check_em.py)，原状态模型为 [persistent.py](persistent.py)。可复核结果保存在 [CHECKS_EM.json](CHECKS_EM.json)。

## 2. 状态、方向标记和 self event

令网格位置为 \(x_i=(i+1)h,\ i=0,\ldots,M-1\)，扩散系数 \(D=\sigma^2/2>0\)，窗口内漂移 \(\mu=\phi^\top w\)。状态还保留最后写入符号。相对于已观测的终端标签，可把符号压缩成“匹配/不匹配”两类，因此过滤状态有 \(2M\) 个。

三个固定转移映射分别为：

- \(T_u\)：位置上移一格；最上格的上移保留为反射自事件。
- \(T_d\)：位置下移一格；最下格的下移跳到声明的重置格，并把符号写为当前窗口的 candidate。
- \(T_0=I\)：原状态不变的 uniformization stay 标记。

窗口 candidate 已知，映射可随窗口改变，但不得依赖待估权重。某个 up 或 down 恰好保持同一个状态，也仍是其原方向标记。把所有矩阵对角项合并成一个 stay 计数会破坏这里的完整数据模型。

Scharfetter–Gummel 速率为
\[
 B(z)=\frac{z}{e^z-1},\quad B(0)=1,\qquad
 z=\frac{\mu h}{D},\quad c=\frac{D}{h^2},
\]
\[
 u=cB(-z),\qquad d=cB(z).
\]
先在完整参数盒上固定
\[
 \Lambda>\sup_w\{u(w)+d(w)\},\qquad a_0=\Lambda-u-d>0.
\]
代码采用声明的漂移上限处 \(u+d\) 的 1.05 倍；第 6 节说明 \(u+d\) 是漂移的偶凸函数，所以这覆盖整个对称漂移区间。

每次 Poisson 机会的转移矩阵是
\[
 P=\frac{u}{\Lambda}T_u+\frac d\Lambda T_d+
       \frac{a_0}{\Lambda}I.
\]
对应实际状态生成元
\[
 G=\Lambda(P-I)=u(T_u-I)+d(T_d-I).
\]
反射/重置自事件在生成元中可能抵消，但其隐标记不应从 EM 增广模型删除。

## 3. 截断改变了哪个概率模型

每个固定时长小段 \(\delta\) 的实现使用
\[
 K_L(\delta)=e^{-\Lambda\delta}
   \sum_{n=0}^{L}\frac{(\Lambda\delta)^n}{n!}P^n .
\]
其行和
\[
 c_L(\delta)=\Pr\{\operatorname{Pois}(\Lambda\delta)\le L\}
\]
与 \(w\) 无关。段数、\(L\)、\(\Lambda\) 都在拟合前固定；它们不能跟随当前权重调整。

对一条样本，各段行和乘积记为 \(C>0\)。实现的原始终端 evidence 是
\[
 \widetilde p_w(Y)=C\,p_w(Y\mid \text{各段 Poisson 次数均在截断内}) .
\]
因此使用原始 evidence 的负 log likelihood，与条件截断模型的负 log likelihood 只相差参数无关常数 \(-\log C\)。二者的梯度、最优参数和 EM 单调性相同。原始 evidence 的总质量略小于 1，不能无说明地称为完整、未经截断 CTMC 的精确概率。

空间近似误差、上端反射误差、Poisson 截断误差是不同误差来源。本证明只把已声明的有限求和对象当作拟合模型，不把它们混同为零误差。

## 4. 前向一阶矩半环确实给出后验计数

把隐变量设为各段的 Poisson 次数、每个机会的方向标记、由固定映射确定的状态路径。给定机会次数，其 Poisson 权重与 \(w\) 无关。窗口 \(j\) 的三类总计数记为 \(N_{j,u},N_{j,d},N_{j,0}\)。

令行向量 \(f\) 表示加权状态概率，行向量 \(m_c\) 表示“标记 \(c\) 的累计计数 × 该状态概率”的未归一一阶矩。对一个事件机会，
\[
 f'=fP,\qquad m_c'=m_cP+fS_c,\qquad
 S_u=\frac u\Lambda T_u,\ S_d=\frac d\Lambda T_d,\ S_0=\frac{a_0}{\Lambda}I.
\]
第一项传播已有计数；第二项给当前方向标记加 1。对 \(P^n\) 反复应用此递推，再用相同 Poisson 权重求和，便得到 \(K_L\) 下的一阶矩。跨段继续同样操作；当前窗口只增加其自身的三个计数通道，过去窗口的通道只传播。

代码 moment 张量形状为 \(N_{\rm samples}\times2\times M\times3K\)。终点把匹配符号对应的全部位置求和，再除以同一模型的 evidence：
\[
 \bar N_{j,c}=
 \frac{\sum_i m_{j,c}(\text{匹配},i)}
      {\sum_i f(\text{匹配},i)}
 =E_w[N_{j,c}\mid Y].
\]
没有使用真实隐事件、真实参数或内部监督标签。restart 对照在窗口边界把 \(f\) 和全部 \(m_c\) 的位置质量同步映射到重置格；持续模式不做这个重置。

## 5. 完整数据目标与 Fisher 恒等式

固定旧参数的后验计数后，忽略参数无关项，负条件完整数据目标为
\[
 \mathcal Q(w\mid w_{\rm old})=
 -\sum_{n,j,c}\bar N_{njc}
   \log\frac{a_c(\phi_{nj}^{\top}w)}{\Lambda}
 +\frac{\lambda}{2}\|w\|^2.
\]
这与观测目标使用同一个 ridge 及同一个求和尺度，不能把求和和均值混用。

记对漂移的导数为 \(u',d'\)，则
\[
 \partial_\mu\mathcal Q=
 -\bar N_u\frac{u'}u-\bar N_d\frac{d'}d
 +\bar N_0\frac{u'+d'}{\Lambda-u-d}.
\]
乘以 \(\phi\) 并对样本/窗口求和，再加 \(\lambda w\)，就是实现的解析梯度。

因为有限路径的支集固定、各标记概率严格正、路径集合经过截断后有限，可以逐项微分。于是
\[
 \nabla_w\mathcal Q(w\mid w)=
 \nabla_w\left[-\sum_n\log\widetilde p_w(Y_n)
                  +\frac{\lambda}{2}\|w\|^2\right].
\]
这就是核查使用的 Fisher 恒等式。它也说明隐 stay/self-event 计数不可丢弃：丢弃之后，完整数据 score 一般不再等于观测 score。

## 6. 条件 M 步为什么严格凸

对 \(z\ne0\)，
\[
 \log B(z)=\log\frac{z}{2\sinh(z/2)}-\frac z2,
\]
\[
 (\log B)''(z)=-\frac1{z^2}
       +\frac1{4\sinh^2(z/2)}<0.
\]
零点极限为 \(-1/12\)。因此 \(\log u,\log d\) 都是漂移的凹函数。

总方向速率
\[
 q(z)=u+d=c\,z\coth(z/2)
\]
是偶函数，且
\[
 q''(z)=c\,\operatorname{csch}^2(z/2)
 \left[\frac z2\coth(z/2)-1\right]>0.
\]
零点极限为 \(c/3\)。括号为正可由 \(a\coth a>1\)（\(a\ne0\)）得到。因此整个盒上固定的 \(\Lambda\) 使
\[
 [\log(\Lambda-q)]''
 =-\frac{q''}{\Lambda-q}
   -\frac{(q')^2}{(\Lambda-q)^2}<0.
\]
这些凹函数与仿射漂移复合后仍凹。计数非负，所以负条件目标凸；\(\lambda>0\) 进一步给出
\[
 \nabla^2\mathcal Q\succeq\lambda I.
\]
在非空闭参数盒上存在唯一条件最小点。这个结论是**条件 M 目标**的全局结论，不是观测似然本身全局凸的结论。

生产实现使用零点附近的高阶多项式及有限精度算术。上面的符号证明对应精确 SG 函数；代码用独立高精度 rate 核查、冻结后验 Hessian 核查和下降守卫限制数值实现的声明范围。

## 7. 单调性与数值 M 步状态

设观测惩罚目标为 \(F\)。对旧后验 \(q_{\rm old}\)，有精确恒等式
\[
 F(w)-F(w_{\rm old})
 =\mathcal Q(w\mid w_{\rm old})
  -\mathcal Q(w_{\rm old}\mid w_{\rm old})
  -D_{\rm KL}(q_{\rm old}\|p_w(\text{路径}\mid Y)).
\]
因此降低条件目标会降低观测目标；条件 M 步没有完全求解但确实降低 \(\mathcal Q\) 时，只能称 GEM。

实现采用 L-BFGS-B 解条件盒约束问题，并单独记录其 success、message、迭代数和投影梯度。只有 solver success、投影梯度不超过 \(10^{-7}\)、全步被接受时才报告数值上的条件 M 步收敛。该字段仍是数值停止标准，不是无限精度求解证明。

实现对候选步同时检查 \(\mathcal Q\) 和实际 \(F\) 非增；必要时沿旧点到候选点回溯。没有通过双检查就保留原参数，并报告未接受，不能把停住的失败称为收敛。改变整个参数盒也必须重新证明其所有漂移受原固定 \(\Lambda\) 支配，代码会在进入 M 步前检查这个线性盒像。

## 8. 独立实际核查

[CHECKS_EM.json](CHECKS_EM.json) 记录：

- persistent/restart 两种模式 × 三个参数点，6 组独立 dense 矩阵参考；参考按显式状态转移列表构造 \(G\)，并对每个标记使用 \(\mathrm{expm\_frechet}(\delta G,\delta\Lambda S_c)\)，再跨窗做前后过滤。
- 计数最大绝对误差 \(3.1531\times10^{-13}\)。参考是未截断完整 CTMC，因而误差还包括声明的 Poisson 截断差异；这不是声称两对象数学上完全相同。
- Fisher 恒等式最大误差 \(1.1103\times10^{-15}\)，观测与条件目标均通过独立五点差分核查。
- 24 组固定后验 Hessian 核查满足 ridge 的 PSD 下界。
- 两种记忆模式 × 两个起点 × 20 步，共 80 次更新，条件目标和实际观测目标全部非增。
- 限制 M 求解为一次迭代的案例保留未收敛状态；全固定盒、超出固定 \(\Lambda\) 契约、负计数和非有限权重也有实际检查。

这些是具体输入、具体版本和 CPU 环境中的核查。原始数值、源码 SHA256 和运行环境都在证据文件中；没有把有限核查扩大为全部输入的形式化验证。

## 9. 对“取代 BP”和运行时间的实际含义

前向计数半环替换了穿过时间过滤器的自动微分，但它需要 \(3K\) 个矩通道，成本随窗口数增加。条件凸优化也有实际计算成本。大 \(\Lambda\) 会引入更多虚机会和 stay 计数，可能使 EM 更慢；“存在凸条件 M 步”不推出训练更快。

边界或重置位置一旦作为参数改变，固定标记映射/固定支集前提就可能失效，必须重新建模。这里没有把另一个模块的可学习边界梯度冒充成已证明的持续模型联合 EM。HIA 可以承载受约束的数值内核、版本与收据检查；整数 VM 路径的现有结果不能自动证明这个浮点训练算法已在 HIA 上实现。
