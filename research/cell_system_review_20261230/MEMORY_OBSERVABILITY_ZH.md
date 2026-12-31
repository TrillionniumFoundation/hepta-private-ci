# 多时间尺度记忆为何需要可学习的完整状态读出

本节将标准线性状态空间论证具体化到 leased Stem 的 normalized lowpass bank。它说明一个可检验的表示问题，并给下一轮实验提供数学依据；不从数学可观测性推出任务收益。所有结论先在实数域、固定正 rates 下成立。

## 1. 一个 memory stream 的明确对象

设相异的 rates 为 \(0<\rho_1<\cdots<\rho_m\)，权重 \(w_i>0\)，\(\sum_iw_i=1\)。一个 stream 保存

\[
\dot q_i=\rho_i(u-q_i),\qquad 0\leq u\leq1,
\quad q_i(0)\in[0,1],
\]

当前聚合输出为 \(y=w^Tq\)。这正是固定驱动区间上
\(q_i(t+h)=e^{-\rho_i h}q_i(t)+(1-e^{-\rho_i h})u\)
的连续时间形式。leased profile 为每个 stream 保存 15 个 modes；原 head 只接收四个 streams 各自的一个正加权聚合，同时还接收 64 个 hidden features 和三个其他槽位。

这里讨论的是 memory 子系统本身。实际 Stem 的驱动是上层神经状态，不是任意独立控制信号；下面的可达性不能不加条件地推广成完整 HCSN 的可达性定理。

## 2. 有界共同驱动仍可产生满维局部状态

令 \(A=-\operatorname{diag}(\rho_i)\)、\(B=(\rho_1,\ldots,\rho_m)^T\)。任意 \(T>0\) 的 controllability Gramian 为

\[
G_T=\int_0^T e^{As}BB^Te^{A^Ts}\,ds,
\qquad
(G_T)_{ij}=\frac{\rho_i\rho_j}{\rho_i+\rho_j}
\left(1-e^{-(\rho_i+\rho_j)T}\right).
\]

对非零 \(v\)，

\[
v^TG_Tv=\int_0^T\left(\sum_i v_i\rho_i e^{-\rho_i s}\right)^2ds>0.
\]

严格不等式的理由是：若积分为零，连续被积函数在整个区间为零；相异指数函数线性独立，所以所有 \(v_i\rho_i=0\)，与 \(v\ne0\) 矛盾。因此 \(G_T\) 正定。

有界输入条件没有消除这个局部结论。先取内部输入 \(u_0=1/2\)。对小的目标偏移 \(\delta q\)，使用

\[
\delta u(s)=B^Te^{A^T(T-s)}G_T^{-1}\delta q,
\qquad 0\leq s\leq T.
\]

它恰好产生终态偏移 \(\delta q\)。固定 \(T\) 后，该函数对 \(\delta q\) 的 sup-norm 算子范数有限；故充分小的 \(\delta q\) 保证 \(|\delta u|<1/2\)，输入仍在 \([0,1]\)。可达终态因此含有一个开邻域。

这只是局部存在性。相邻 rates、短时间窗或很多 modes 可以使 \(G_T\) 非常病态；正定不等于有限精度下容易反演，也没有给出有实用幅度的任务信号。

## 3. 当前一个聚合值不能替代全部 memory state

当 \(m\geq2\) 时，在上述开邻域内取非零 \(\delta q\in\ker w^T\)。两个可达状态 \(q\) 与 \(q+\delta q\) 具有完全相同的当前 \(y\)。若未来输入相同，未来聚合的差是

\[
\delta y(s)=\sum_i w_i\delta q_i e^{-\rho_i s}.
\]

相异指数的线性独立性及 \(w_i>0\) 保证这个函数不可能对所有 \(s>0\) 都为零。因此，当前 \(y\) 本身不是预测该 memory stream 全部未来输出的充分 Markov state。

最小的两模式例子取
\(\delta q=\varepsilon(w_2,-w_1)\)。当前差为零，未来差为

\[
\delta y(s)=\varepsilon w_1w_2
\left(e^{-\rho_1s}-e^{-\rho_2s}\right)\ne0
\quad(s>0).
\]

充分小的 \(\varepsilon\) 可由上一节的有界输入构造实现。类似地，对任意 \(v\notin\operatorname{span}(w)\)，存在这样的可达状态对，使当前 \(w^Tq\) 相同而 \(v^Tq\) 不同。固定的正混合读出因此不能代替所有可能的带符号时间尺度读出。

零初态传递函数为

\[
H(p)=\sum_i\frac{w_i\rho_i}{p+\rho_i}.
\]

每个相异极点的留数都非零，所以没有极点消去。这个子系统的精确线性时不变实现至少需要 \(m\) 个状态。该陈述限定为同一输入输出映射的线性时不变实现；它不是任意任务所需神经元数量的下界。

**对项目的准确含义：**可以检验将已保存的 60 个 mode 状态直接提供给任务 head 是否有益。不能据此宣称原 Stem 的 71 个 features 必然缺乏所有相关历史，因为它们还包含其他 hidden state；也不能把四个相关驱动直接当成 60 个独立可控方向。

## 4. 相邻差分保留实数信息，但改变 ridge 几何

设中心化状态 \(r_i=2(q_i-1/2)\in[-1,1]\)。定义一个有界差分基：

\[
z_1=r_1,\qquad z_i=(r_i-r_{i-1})/2=q_i-q_{i-1}\quad(i\geq2).
\]

全部 \(z_i\in[-1,1]\)，且

\[
r_i=z_1+2\sum_{j=2}^{i}z_j.
\]

所以它是显式可逆坐标变换 \(z=Dr\)，不是新增信息或新动力学。对 \(\beta^Tr\) 的等价系数为

\[
\gamma_1=\sum_i\beta_i,\qquad
\gamma_j=2\sum_{i=j}^{m}\beta_i\quad(j\geq2),
\qquad \beta=D^T\gamma.
\]

因此，完整 raw modes 与完整 difference modes 的线性函数类相同。但分别使用普通 isotropic ridge 时，正则化不同：\(\|\gamma\|^2=\beta^TD^{-1}D^{-T}\beta\)，通常不等于 \(\|\beta\|^2\)。若希望严格保持原 raw ridge 目标，在 difference 坐标中必须使用 \(\gamma^TDD^T\gamma\) 的相应惩罚。训练集标准化会进一步改变这个几何，必须明确记录。

差分降低强共同分量、便于读出时间尺度对比，是可测试的数值动机。它不保证条件数改善，也不保证泛化更好。对于 \(m=15\)，此处 \(\|D\|_\infty=1\)、\(\|D^{-1}\|_\infty=29\)；实数逆的误差放大已有明确上界。有限浮点减法和逆向累加仍可能损失信息，不能由实数可逆性声称逐位可逆。

## 5. 与下一轮实验、生产合同的关系

保持 71 个 head 系数槽位时，可以用 60 个 mode features、8 个仅由训练输入选择的 hidden features 和最后三个 receipt/missing/bias features 组成候选表示。它替换了大部分 hidden 坐标，而不是严格包含原 feature space；实际结果必须与原 head、重新训练的 stateless head、EMA、lag 和当前观测基线同时比较。

原来的七个尾部 features 中有四个旧 memory 聚合。因此若采用“60 modes + 4 hidden + 原七尾”的另一种布局，会引入四个明确的线性依赖，并改变普通 ridge 对同一函数的有效惩罚。71 个槽位不能当成 71 个独立方向；关闭 receipt 的任务还可能产生零列或重复常数列。必须记录实际数值秩、固定列语义和惩罚定义，而不能只比较参数计数。

新的 head 特征顺序、变换、训练集尺度、选择规则和动作 mask 都必须进入独立 profile identity。原 Rust `HcsnLeasedConfigV1` 的 readout 仍为原始 `width+7` 特征语义，不能仅因列数仍为 71 就把新系数直接装入旧 profile。

完整 modes 已在 Stem 中计算并持久保存，但额外读出仍有成本；相同系数个数不等于相同端到端计算时间。谱漂移、core 漂移、特征变换和训练数据变化也需要分开计量。

本推导为实验前的方法选择提供理由。最终是否改善独立任务、保留旧能力、在漂移后减少动作成本，只能由重新冻结的训练规则与新的留出数据回答。它不修订上一轮 Colab 试验的失败门槛，不将 memory 可观测性计作递归自我改进。
