# 全局 NDU 的单调权重编辑、近似接受阈值与输入作用域

本稿延续 TWO_PARAMETER_CONTROL_ZH.md 中同一个全局终值 NDU，给出权重编辑的可执行接受条件。下面的证明是当前研究推导；尚未把真实模型、真实生成费用或物理观测分布认定为已验证。

## 1. 固定评价对象

在同一个初始输入分布、终值净收益定义、评价器版本和资源计费规则上，令策略或权重版本 \(\pi\) 产生有界终值 \(Y^\pi\in[L,U]\)。已经支付、正在承担和由后续动作产生的费用都必须进入这个终值。新旧策略可以具有不同的终值分布和协方差；本节不要求二者共享同一个固定转移律。

记
\[
J(\pi)=\mu_\pi-\beta\delta\left(\sqrt{1+\operatorname{Var}(Y^\pi)/\delta}-1\right),
\qquad \lambda_\pi^*=\sqrt{1+\operatorname{Var}(Y^\pi)/\delta}.
\]
对任意 \(\eta\in[L,U]\)、\(\lambda\ge1\)，定义
\[
G(\pi;\eta,\lambda)
=\mathbb E\!\left[Y^\pi-\frac{\beta}{2\lambda}(Y^\pi-\eta)^2\right]
+\beta\delta-\frac{\beta\delta}{2}\left(\lambda+\lambda^{-1}\right).
\]
已有恒等式逐策略成立：
\[
A_\pi(\eta,\lambda):=J(\pi)-G(\pi;\eta,\lambda)
=\frac{\beta}{2\lambda}
 \left[(\eta-\mu_\pi)^2+\delta(\lambda-\lambda_\pi^*)^2\right]\ge0.
\]
同一组 \((\eta,\lambda)\) 比较新旧策略时，外部常数精确消去；只需比较变换后的期望终值。

## 2. 精确旧参数给出单调改进

设 \(\eta=\mu_{\rm old}\)、\(\lambda=\lambda_{\rm old}^*\)。对任意候选策略，
\[
J({\rm new})-J({\rm old})
\ge G({\rm new};\eta,\lambda)-G({\rm old};\eta,\lambda).
\]

证明：新策略满足 \(J_{\rm new}\ge G_{\rm new}\)，旧策略满足 \(J_{\rm old}=G_{\rm old}\)，相减即得。这个论证不需要可微性、反向传播、凸策略类或对新策略的全局优化；只要求比较的是同一真实评价问题下的两个策略分布。

因此，权重编辑、离散路由变更、计算预算调度和通常的策略梯度都可以作为候选生成器。候选生成方法不影响上述接受条件的正确性。新的费用与动作必须重新进入 \(Y^{\rm new}\)，不能把旧策略的矩直接当成新策略的矩。

## 3. 近似参数必须支付旧策略间隙

若只掌握共同有效事件上的旧均值区间 \([\underline\mu,\overline\mu]\) 和旧最优尺度区间 \([\underline\lambda,\overline\lambda]\)，定义
\[
d_\eta=\max(|\eta-\underline\mu|,|\eta-\overline\mu|),\qquad
d_\lambda=\max(|\lambda-\underline\lambda|,|\lambda-\overline\lambda|).
\]
则
\[
0\le A_{\rm old}(\eta,\lambda)
\le \overline A_{\rm old}
=\frac{\beta}{2\lambda}(d_\eta^2+\delta d_\lambda^2).
\]
尺度区间可由有效方差区间 \([\underline v,\overline v]\subset[0,\infty)\) 的两个平方根端点包围得到；采用有理数外包区间时仍保留同方向保证。

如果同一个有效事件上有
\[
|\widehat G_{\rm old}-G_{\rm old}|\le E_{\rm old},\qquad
|\widehat G_{\rm new}-G_{\rm new}|\le E_{\rm new},
\]
则
\[
\boxed{\quad
J({\rm new})-J({\rm old})\ge
\widehat G_{\rm new}-\widehat G_{\rm old}
-E_{\rm new}-E_{\rm old}-\overline A_{\rm old}.
\quad}
\]
证明：将 \(J_{\rm new}\ge G_{\rm new}\) 与
\(J_{\rm old}=G_{\rm old}+A_{\rm old}\) 相减，再分别代入三个有向误差界。

只接受右端严格大于预先设定的净改进阈值的候选。右端不为正表示这份证据不足以接受，并不证明候选实际较差。自适应尝试多个编辑时，均值、方差、尺度和两个 \(G\) 的界必须在同一同时有效事件上成立，或使用事先分配的逐次错误预算；不能对被挑选候选沿用未校正的单次置信水平。

对于原始矩界 \(|\Delta\mu|\le e_\mu\)、\(|\Delta q|\le e_q\)，固定两参数的评价误差可用
\[
E_G=\left|1+\frac{\beta\eta}{\lambda}\right|e_\mu
+\frac{\beta}{2\lambda}e_q
\]
控制。若存在直接对新旧变换收益之差的共同有效误差界，可以用该差值界替换 \(E_{\rm new}+E_{\rm old}\)；这是更紧的可选证据，不能从共用随机种子本身推断出来。

## 4. 两个精确反例说明边界

第一，近似中心不能免付间隙。取 \(\beta=\delta=1\)，旧终值恒为 1，新终值恒为 0，选择 \(\eta=-1,\lambda=1\)。则
\[
J_{\rm old}=1,\quad J_{\rm new}=0,\quad
G_{\rm old}=-1,\quad G_{\rm new}=-1/2.
\]
辅助目标增加 \(1/2\)，原目标却减少 1；旧策略间隙为 2。该例满足有界终值和本节的参数条件，未额外假设单调性条件 \(\beta(U-L)\le1\)。

第二，单调改进不等于全局最优。取 \(\beta=4,\delta=1\)，可选策略只有确定终值 0 和 1。从终值 0 出发，其精确旧参数是 \(\eta=0,\lambda=1\)。此时
\[
G(0;0,1)=0,\qquad G(1;0,1)=-1,
\]
所以这一轮精确内层优化仍选择 0，但全局 NDU 最优策略是终值 1，值为 1。单调交替优化可以停在次优点；全局外参数搜索及其离散化误差界仍有必要。

## 5. 单调迭代实际能够证明什么

每一轮先依据旧策略求最优两参数，再用第 2 节接受一个提升辅助目标的候选，得到非递减的 \(J(\pi_k)\)。由于 \(J(\pi_k)\le\mathbb E[Y^{\pi_k}]\le U\)，其目标值序列收敛。这个结论不声称权重序列收敛、唯一极限、有限终止或全局最优。

若每次被接受的真实净提升至少为固定 \(\rho>0\)，接受次数至多
\(\lfloor(U-J(\pi_0))/\rho\rfloor\)。有不确定性时，在前述共同有效事件上应用同一结论。阈值递减、环境变化或评价窗口变化时，需要重新说明对应目标和事件，不能直接移用这个计数界。

候选回滚需要恢复模型权重和策略状态；实际已消耗的计算费用不会因回滚而消失。用于研究验收的试验费用和部署收益中的行动费用应具有明确定义，避免把候选搜索成本隐去后声称端到端收益。

## 6. “全局”必须固定在哪一层

给定输入 \(x\) 后，令 \(J_x(\pi)\) 对整个生成轨迹的终值分布计算 NDU。两种训练目标通常不同：
\[
\mathcal J_{\rm episode}(\pi)=\mathbb E_x[J_x(\pi)],\qquad
\mathcal J_{\rm population}(\pi)=J(Y^\pi)\ \text{在输入与轨迹的联合分布上计算}.
\]
后者的方差包含输入之间的均值差异，前者不把这部分当作同一轨迹风险。encoder 产生初态不能消除这一区别。

对有限输入集合，逐输入采用 \(\eta(x),\lambda(x)\) 有
\[
\mathcal J_{\rm episode}(\pi)
=\max_{\eta(\cdot),\lambda(\cdot)}
 \mathbb E_x[G_x(\pi;\eta(x),\lambda(x))].
\]
其误差是逐输入非负间隙的期望。若两个参数由共享小网络输出，参数网络可能不能同时表示所有输入的最优参数；此时仍有下界，但必须显式保留参数表示误差。一般输入空间还要求可测性及相应可积性；有限输入证明不自动建立这些条件。

对于 \(\mathcal J_{\rm population}\)，最优 \(\eta,\lambda\) 是整个联合分布的均值与尺度；擅自令它们依输入重优化会改成另一个问题。

无论选哪一种，两参数均在每条生成轨迹开始时承诺。它们可以依当时已知的输入而定，不能为保持原全局目标而在中途看到新信息后任意重选。内层控制仍可利用后续状态更新动作；这与重新定义外部风险准则是两件事。

## 7. 面向 Hepta 的直接接口

编辑提案层输出候选权重或候选控制器；评价层为旧版本和候选版本保存同尺度的净终值矩及同时有效误差；控制层计算固定两参数的收益差下界；版本管理层只在接受阈值成立时激活候选，并保留对应权重、评价器、初态分布、费用规则与统计事件的关联。

HIA 可承载有界有理数或区间核、候选版本切换和费用记账。它不能替代真实终值分布的观测，也不能把单调接受自动升级成全局最优权重训练。原生实现应对照独立有理数参考核核对上述等式、误差方向和两个反例，再接入实际 encoder 与生成过程。
