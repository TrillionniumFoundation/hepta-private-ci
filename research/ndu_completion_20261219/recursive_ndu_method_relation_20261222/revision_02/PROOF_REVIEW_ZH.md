# 递归 NDU 相关证明的限定复核

状态：数学与源码审阅；没有新增 H、宿主执行、模型、AD、SMT、LP 或训练。本文件不修改任何论文或已发表源码。引用键与完整身份见 SOURCE_BINDINGS.json；预印本元数据和内部版本关系见 PAPER_SOURCE_AUDIT_ZH.md。

## 1. 复核范围

本轮读取了固定内部 NF 稿的 NDU 定义、存在唯一性证明草图、动态一致性证明及 fully-coupled 附录；UPA 稿的固定 driver、适定性、条件非扩张、正则性、紧集和逼近证明；OR 稿的联合状态/控制定义、HJB 残差证书、局部与全局 Picard 证明。完整文件的字节读取不等于逐行审过整篇论文的每个主张，具体语义区间在来源清单中单列。

以下区分三类结论：已经给出完整反例的逻辑步骤；在补充条件下可成立的命题；本次尚未认证的实际接口。没有读取到独立 Existence and Uniqueness 预印本全文，故不评价其可能补足的条件。

## 2. 指定价值鞅的表示条件不能省略

NF 的固定控制定义允许偏好状态噪声与价值噪声是联合过滤下的平方可积鞅；证明草图随后调用 BSDE 适定性。仅有 driver Lipschitz 还不能保证对指定的单个价值鞅存在表示。

**反例。** 在独立 Brownian 对 \((W,B)\) 的联合自然过滤下，令
\[
du_t=dW_t,\quad u_0=0,\qquad
dV_t=-u_t\,dt+Z_t\,dB_t,\quad V_T=0.
\]
取标准解类 \(V\in\mathcal S^2\)，\(Z\) 联合过滤可预测且 \(E\int_0^T|Z_t|^2dt<\infty\)。固定控制、零调整费用、driver \(f(u,v)=u\) 均满足通常的线性增长与 Lipschitz 条件。若该解存在，真鞅性质与终端条件强制
\[
V_t=E\!\left[\int_t^T W_s\,ds\mid\mathcal F_t\right]=(T-t)W_t.
\]
Itô 公式给
\[
dV_t=-W_tdt+(T-t)dW_t,\qquad
[V,W]_t=\int_0^t(T-s)\,ds.
\]
而任何 \(\int Z\,dB\) 与 \(W\) 的协变差为零，矛盾。

**最小修正。** 明确联合噪声具有相应 PRP，使用联合 \((W,B)\) 的积分；或者保留与指定噪声正交的真鞅项 \(N\)。一般鞅驱动还须说明其 bracket 和积分范数。删除未表示的噪声分量会改变问题，不能作为证明。UPA 的固定版本已经显式保留该正交项；仓库 SPEC 也把 PRP 或正交补列为合同条件。

这只是对“任意给定价值噪声即可套通常 BSDE 定理”的反例；不声称所有 NDU 系统无解。

## 3. 递归 driver 的前缀必须重新求解

NF 的动态一致性证明在替换后续策略时保留旧前缀中 \(f(\ldots,V_\tau^*)\) 的数值。若 driver 依赖 continuation，这个等式一般不成立。

**确定性反例。** 令 \(T=2,s=1,V_2=0\)。在 \([0,1)\) 上取 driver \(f(t,V,a)=V\)，在 \([1,2]\) 上取 \(f(t,V,a)=a\)，其中后半段固定选择 \(a\in[0,1]\)。旧控制 \(a=0\) 时 \(V_1=V_0=0\)。换为 \(a=1\) 后，
\[
V_1=1,\qquad dV_t=-V_tdt\ (t<1),\qquad V_0=e.
\]
若照旧前缀积分 \(0\) 加新 \(V_1=1\)，只得 \(1\)，不是实际新值 \(e\)。

**正确的 flow。** 记 \(\mathcal E^a_{t,s}(\xi)\) 为在 \([t,s]\) 上以终端 \(\xi\) 重新解 BSDE 的初值。适定性与唯一性给
\[
\mathcal E^a_{t,T}(G)=
\mathcal E^{a|_{[t,s]}}_{t,s}\!\left(\mathcal E^{a|_{[s,T]}}_{s,T}(G)\right).
\]
优化的 Bellman 原理另需比较性、合法策略对观察后拼接封闭、可测选择及充分状态。由这个例子不能推出递归效用必然不时间一致；缺的是原证明中前缀替换的正确非线性算子。

若 exogenous 消费或隐藏状态不由当前 \(u_t\) 决定，只保留 \(u_t\) 也未必是 Markov 状态。SPEC、既有 \((\pi,\sigma)\) 推导与 encoder 商状态证书提供的是需要逐项验证的补充条件。

## 4. 最优控制证明草图中的凸性步骤

NF 的草图从 Hamiltonian 对控制的凹性推到包含控制本身的系数图为凸集。这个推理需要更强条件。

固定其它变量，令 \(a\in[-1,1]\)，\(h(a)=0\)，净流效用 \(f(a)=-a^2\)。Hamiltonian 对 \(a\) 为凹函数，但
\[
\{(a,f(a),h(a)):a\in[-1,1]\}
\]
并非凸集：两个端点 \((-1,-1,0),(1,-1,0)\) 的中点 \((0,-1,0)\) 不在图中。

因此草图该行不能独自承担弱闭性和弱上半连续性的证明。可选择证明适当的 hypograph/relaxed-control 集合闭性、增加 affine/凸可实现条件，或另给与实际控制类匹配的存在性论证。本反例不宣称不存在最优控制；它只排除这条未经补足的证明路径。

NF 的离散到连续段还明确假设最优控制序列收敛和价值函数局部一致收敛。这是条件化极限说明，不能倒过来作为当前 Adam 训练或任意神经离散化的收敛证书。

## 5. UPA 版本的正面条件与不能外推的部分

UPA 固定版本把状态和价值噪声的联合结构、鞅积分半范数与正交项分开。其条件期望算子的非扩张、Lipschitz 传播和有限层逼近证明，可在文中相应可积性、统一常数及紧集前提下逐段使用。零 Lipschitz 常数处应使用极限形式，而不是除以零。

这些证明不提供以下免费事实：

- 二阶矩界或尾概率界不等于整个受控过程几乎必然留在指定紧集；
- 对单个已观察网络输入的逼近不等于对所有合法动作/后续状态的统一误差；
- universal approximation 的存在性不等于既定 600 次 Adam 更新找到该近似器；
- 固定 driver 的正则性不自动认证 fully coupled feedback 的全局适定性；
- 同一 \(\phi\) 下的条件变换 tower，不等于每层任意更换风险变换仍有相同 root 目标。

本文采用其条件化工具，不把这些未闭合应用前提填成 true。

## 6. OR 的残差证书需要完整定义域和边界

OR 的残差证明以全域有效的 Hamiltonian 残差 \(\delta_H\)、终端/规定边界误差 \(\delta_T\)、相容边界条件和比较原理为前提。对 \(\rho\ge0\)，屏障
\[
B(t)=\delta_T+(T-t)\delta_H
\]
满足所需单侧不等式，因而可得到 \(|V-\widehat V|\le B\)。若实施策略还存在统一 greedy gap \(\delta_A\)，相应价值损失上界是
\[
2\delta_T+2(T-t)\delta_H+(T-t)\delta_A.
\]
这个推导不能由有限训练点残差替代；未覆盖的可达状态、侧边界、停止/reset 边界、策略可实现性均须保留。Root 已执行的有限策略穷举和 conditional12 表优化不构成上述连续域证书。

## 7. OR 的 projected Picard map 还需过滤闭合

该版本明确规定：Picard **输入** \(z\) 进入 forward 的反馈；随后 backward driver 在解出的 **输出** \(Z\) 处评价反馈。这一点决定下面的反例，不能改成冻结同一控制的普通策略评价。

取独立 Brownian \((W,B)\)，一个物理状态，\(\Sigma=(1,0)\)，控制 \(a\in[-1,1]\)，漂移 \(b(a)=a\)，净流效用 \(-a^2/2\)，终端效用 \(\Psi(x)=x\)，\(\rho=0\)。Hamiltonian 为 \(pa-a^2/2\)，唯一 Lipschitz selector 为 \(\operatorname{clip}_{[-1,1]}(p)\)。输入
\[
z_t=(B_t,0)
\]
属于 \(\operatorname{Im}\Sigma^\top\)，且平方可积。forward 是
\[
dX_t=\operatorname{clip}(B_t)dt+dW_t.
\]
原 map 的 backward 方程则是
\[
dY_t=\tfrac12\operatorname{clip}(Z_{1,t})^2dt
      +Z_{1,t}dW_t+Z_{2,t}dB_t,\qquad Y_T=X_T.
\]
设
\[
U(t,b)=\int_t^T E[\operatorname{clip}(b+B_{s-t})]\,ds,
\qquad Y_t=X_t+U(t,B_t)-(T-t)/2.
\]
由 \(U_t+\frac12U_{bb}=-\operatorname{clip}(b)\)，
\[
dY_t=\tfrac12dt+dW_t+U_b(t,B_t)dB_t,\qquad
Z_t=(1,U_b(t,B_t)).
\]
因此 backward 中 \(\operatorname{clip}(Z_1)^2/2=1/2\)，两方程完全匹配。又
\[
U_b(t,b)=\int_t^T P(|b+B_{s-t}|<1)\,ds>0\quad(t<T),
\]
故输出 \(Z\notin\operatorname{Im}\Sigma^\top\)。

若要求正维偏好块，可附加独立状态 \(U^0_t=\sqrt{2\varepsilon}\,C_t\)，矩阵两行取 \((1,0,0)\) 与 \((0,0,\sqrt{2\varepsilon})\)，终端/控制不依赖该块；同一反例仍成立，输出的第二噪声分量仍在矩阵零空间方向。

这说明“输入向量落在投影子空间”不足以保证 map 是该空间的自映射：输入的数值仍可携带未保留 Brownian 的信息。原局部/全局稳定性估计即使数值形式成立，也不能在未证明自映射时直接使用 Banach 定理。

**可接受的修补方向。** 同时把过滤与输入可预测性限制到 reduced Brownian 的自然过滤，并核系数、终端条件和控制类对该过滤封闭；或者保留完整联合过滤和完整输出 \(Z\)，重新给出相应自映射与 contraction 证明。前者会缩小允许的信息/策略，不能宣称与任意联合过滤问题等价。这个反例不排除某个最终 Markov 解恰好具有投影形式，也不否定其它已正确定义的 FBSDE 适定性结果。

## 8. 指数特例的连续时间符号核

给固定策略、\(A_t=\int_0^t r_sds\)，令
\[
N_t=E[e^{-\eta(A_T+G)}\mid\mathcal F_t]>0,\qquad
Y_t=-\eta^{-1}\log N_t-A_t .
\]
若 joint Brownian 表示存在且所有积分满足真实鞅/可积条件，写 \(dN_t=H_t^\top dB_t\)、\(Z=-H/(\eta N)\)，则
\[
dY_t=-\left(r_t-\tfrac{\eta}{2}\|Z_t\|^2\right)dt+Z_t^\top dB_t,\qquad Y_T=G.
\]
因此 η=5 的 terminal entropic law 是这个明确二次 driver 的特例。NF 原定义若只允许 \(f(c,u,V)\)、指定 \(V_T=0\)，不能把二次 \(Z\) 项与非零终端条件静默删除。采用 moment 坐标或把 terminal payment 放到显式终止事件是另一份须声明的合同。

若用 compensated jump measure \(\widetilde N\) 且 \(Y\) 的跳幅为 \(K(e)\)，相同指数鞅计算给
\[
f=r-\frac{\eta}{2}\|Z\|^2
-\frac1\eta\int\!\left(e^{-\eta K(e)}-1+\eta K(e)\right)\nu(de).
\]
若改用未补偿跳 measure，线性补偿项必须相应转移；两种约定不能混用。隐藏累计收益须保留 \(\sigma\) 或相应信息状态，不能只把条件均值 \(E[D\mid\mathcal G]\) 当成已观察 \(D\)。

## 9. 审阅结论的实施边界

这些结果支持一份显式 continuation 合同：联合过滤/可观察事件、充分状态、合法菜单、策略承诺、物理费用、风险变换、终端/停止规则、数值 epoch 均需固定。它们没有证明真实 encoder 已充分、全模态 kernel 已认证、神经参数全局最优、或真实单路径与 full-tree 的浮点输出相同。

同行交流只对 §2 与 §7 的给定符号反例作过独立手核；不冒称同行全文审过本文件或运行过任何案例。Root 已报告真实 30 路径严格字级只通过 8 条；该实际失败保持，不从本文理论改写成数值通过。
