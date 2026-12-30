# 随机反馈网络的收缩条件与权重编辑约束

固定基线：`036e737ce7c5ba3c811ff5eaef6444c1569acd3a`。本节将单神经元外生输入收缩推广到实际相互作用的 readiness 网络。证明不以平均风险率替代联合随机状态。四状态精确算子负责两细胞联合分布；这里给出任意有限细胞数的充分条件。

## 模型与影响方向

令 $R_i\in\{0,1\}$ 为细胞 $i$ 的 ready 状态。$0\to1$ 恢复率是 $\rho_i>0$；$1\to0$ 发放率为 $h_i(R_{-i})\in[0,1]$，该跃迁增加计数 $N_i$。这些是声明的神经时间率，金融首次穿越概率不等于物理瞬时违约率。总跳率至多 $\sum_i(\rho_i+1)$，所以有限时间内非爆炸。

设 $\ell_i\le h_i\le H_i$，且 $L_{ij}\ge\sup_r|h_i(r)-h_i(r^{\oplus j})|$、$L_{ii}=0$。行 $i$ 是接收影响的风险率，列 $j$ 是被改变的 ready 坐标。逐坐标替换得 $|h_i(r)-h_i(s)|\le\sum_jL_{ij}|r_j-s_j|$。记 $D=\operatorname{diag}(\rho_i+\ell_i)$。

## 同步耦合与收缩定理

两份网络使用同一套各细胞恢复时钟，以及同一套单位率发放提议和均匀标记。恢复事件将对应两个坐标置为 1；发放提议在 $u\le R_i h_i(R_{-i})$ 时将该份状态置为 0 并增加计数。每份边际具有原生成元，不要求细胞独立。

记 $z_i(t)=\mathbb E|R_i(t)-\widetilde R_i(t)|$。若两坐标不同，恢复以率 $\rho_i$ 消除分歧，ready 一侧还以至少 $\ell_i$ 的率发放并消除分歧。若都 ready，新增分歧率恰为两风险率之差；若都 inactive，不新增分歧。因此

$$z'(t)\le(-D+L)z(t),\qquad z(t)\le e^{(-D+L)t}z(0).$$

第二式来自 Metzler 矩阵比较原理。对正权重 $w_i$，若

$$\gamma:=\min_j\left[\rho_j+\ell_j-\frac{\sum_iw_iL_{ij}}{w_j}\right]>0,$$

则 $d_w(r,s)=\sum_iw_i|r_i-s_i|$ 满足

$$\mathbb E d_w(R_t,\widetilde R_t)\le e^{-\gamma t}\mathbb E d_w(R_0,\widetilde R_0).$$

对初始分布取最优耦合，得到整个联合分布半群的 $W_{1,d_w}$ 收缩。有限状态空间存在平稳分布，收缩保证其唯一，并给出从任何初始分布到平稳分布的同一指数率。这里收缩的是联合 law，不是边际均值封闭后的另一套 ODE。

若 $D^{-1}L$ 的谱半径小于 1，$D-L$ 为非奇异 M 矩阵。取 $w=(D-L)^{-T}\mathbf1>0$，则 $w^T(D-L)=\mathbf1^T$，可用 $\gamma=\min_j1/w_j$。这是线性方程构造，实际计算仍须检查正权重和余量。实现使用有理数精确复核提供的 $w,D,L$。非正余量只表示本充分条件不适用，不证明网络不稳定。

## 计数与局部编辑的传播

两份实际发放强度满足

$$|r_i h_i(r)-s_i h_i(s)|\le H_i|r_i-s_i|+\sum_jL_{ij}|r_j-s_j|.$$

令 $K=\max_j(H_j+\sum_iL_{ij})/w_j$。初始计数相同，计数差绝对值不超过未匹配发放总数，故

$$\mathbb E\sum_i|N_i(T)-\widetilde N_i(T)|\le\frac K\gamma(1-e^{-\gamma T})\mathbb E d_w(R_0,\widetilde R_0).$$

这不是逐路径计数上界。非线性风险仍需要联合计数 law 或适当指数矩。

对编辑后 $\widetilde h$，若 $\sup_r|h_i(r)-\widetilde h_i(r)|\le\epsilon_i$ 且恢复率相同，则 $z'\le(-D+L)z+\epsilon$。可以使用原 $h$ 的下界与影响矩阵：两侧不同时，$\widetilde h\ge\ell_i-\epsilon_i$；相同时，风险差也至多原影响加 $\epsilon_i$。因而

$$W_{1,d_w}(\mu P_t,\nu\widetilde P_t)\le e^{-\gamma t}W_{1,d_w}(\mu,\nu)+\frac{w^T\epsilon}{\gamma}(1-e^{-\gamma t}).$$

对任意编辑后平稳分布令 $t\to\infty$，得到相对原唯一平稳分布的偏差界 $w^T\epsilon/\gamma$。若用同一收缩论证给出编辑后的混合速度，须用编辑后实际下界和影响矩阵重验正余量，不能仅从原模型继承。下面的再生事件另给所有有限网络的存在性与唯一性。

## 不要求小反馈的有限网络再生证明

在本节固定正恢复率、有限细胞数、有界 Markov 风险率的模型内，唯一平稳 law 其实不需要上述小反馈条件。令 $\Delta>0$。用独立的率 $\rho_i$ 恢复提议和率 $H_i$ 发放提议构造同一过程；额外提议可作为不改变状态的 ghost event。一个长度 $\Delta$ 的区间内，若没有任何发放提议且每个细胞至少出现一次恢复提议，则所有初态在区间末端都处于全 ready 状态。事件概率为

$$\varepsilon_\Delta=e^{-\Delta\sum_iH_i}\prod_i(1-e^{-\rho_i\Delta})>0.$$

因此 $P_\Delta(r,\cdot)\ge\varepsilon_\Delta\delta_{\mathbf1}$，并有

$$\|\mu P_t-\nu P_t\|_{\rm TV}
\le(1-\varepsilon_\Delta)^{\lfloor t/\Delta\rfloor}\|\mu-\nu\|_{\rm TV}.$$

有限空间存在平稳分布，故此 minorization 给唯一性和显式指数混合。从共同提议耦合看，一旦再生事件发生，两份 Markov 状态重合并永远保持重合。该论证不覆盖保留不同隐含历史的任意非 Markov 风险率。$\varepsilon_\Delta$ 可能随细胞数指数变小，故它解决有限模型的定性闭合，却不提供可扩展的快速混合保证；正加权 Hamming 余量仍提供更有用的定量条件。

共同独立逆稳定时钟下，置 $\gamma_\Delta=-\log(1-\varepsilon_\Delta)/\Delta$，同一条件化给物理日期界 $(1-\varepsilon_\Delta)^{-1}r_{\gamma_\Delta}(t)\|\mu-\nu\|_{\rm TV}$，再取与 1 的较小值。它是重尾时钟下的一日期混合界，不声称恢复普通物理时间 Markov 半群。

## HX、参数场与 HIA 接入

当 $h_i(r)=F(x_i(r))$、$x_i=x_i^0+\sum_jA_{ij}r_j$，整个状态域留在已验证距离区间时，可用 $L_{ij}\le\sup_x|F'(x)|\,|A_{ij}|$。导数界必须针对实际参数和整个输入区间成立；有限采样最大值不能替代它。其他光滑正率映射按同样链式规则处理。

直接权重编辑可把余量用作准入条件：检查编辑后实际 $\ell,L,w$，再测任务收益和保持集合。平稳 law 偏移可控不保证新知识正确，也不保证编辑好于 BP。HIA 可实现固定有理/定点边界检查；本节没有运行 HIA native。连续膜电位、theta 模式进入风险率、共同噪声及未建模历史反馈须扩充状态和重新证明。

## 资格实验

`tools/hcsn/feedback_contraction_20261229_r2/PROTOCOL.json` 在执行前冻结五个有理网络。每个模型穷举成对状态，独立构造共同恢复与标记发放跃迁，核对边际生成元和距离的真实生成元作用。一般定理不需要 $2^n$ 状态表；这里使用指数规模枚举作小系统核验，不能称为大网络算法。

非对称星形检测方向错误：无权 Hamming 的充分门需要列和；把行和当收缩率会在实际成对状态上失败。适当正权重可给正确正余量。实际结果另写 JSON，本推导不预填通过数。
