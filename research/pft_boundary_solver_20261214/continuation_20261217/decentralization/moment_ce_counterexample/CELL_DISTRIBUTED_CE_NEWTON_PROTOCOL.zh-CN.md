# 固定表示上的 Cell 分布式 CE/Newton：精确目标与条件界

这是将已完成的冻结骨干 Newton 子问题映射到 Hepta Cell 的数学协议。它不是已经实现的开放网络服务，也不是新的模型测试结果。不改变已冻结的训练与最终确认协议。

## 固定同一全局目标

所有 Cell 使用同一骨干、tokenizer、原输出头、隐藏坐标基和可写类别集合 C。Cell i 保有 n_i 条训练隐藏状态 H_i，以及 m_i 条保护隐藏状态 P_i；N=sum n_i>0，M=sum m_i>0。空保护集须另行定义为无保护项，不能代入此处的除法。训练与保护分别归一化，ridge 只在全局加一次：

`J(Delta) = (1/N) sum_i sum_a CE(z_ia + h_ia Delta, y_ia) + (beta/(2M)) sum_i ||P_i Delta||_F^2 + (lambda/2)||Delta||_F^2`。

Delta 为 d×c，beta>=0、lambda>0，骨干及 C 外的 head 行冻结。每条样本保留 C 内原 logits 与 C 外原 logits 的 log-sum-exp。q_ia 是完整词表 softmax 在 C 上的概率向量，通常 sum q_ia < 1，不可重新归一化成 c 类 softmax。

梯度与 Hessian-vector product 可按数据分摊：

`g = (1/N) sum_i H_i^T(q_i-Y_i) + (beta/M) sum_i P_i^T P_i Delta + lambda Delta`，

`A_Delta[V] = (1/N) sum_i H_i^T C_i[H_i V] + (beta/M) sum_i P_i^T P_i V + lambda V`。

这里逐行 `C_ia = diag(q_ia)-q_ia q_ia^T`，是完整词表协方差的主子矩阵，所以 `0 <= C_ia <= I/2`。各 Cell 返回未归一化的数据和，由协调层按 N、M 归一化并加一次 ridge，结果等于拼接数据上的导数。无需传送原始文本，但不因此自动获得隐私保证。

## 唯一性和残差界

有限数据的 CE 为凸函数，ridge 使 J 连续、强制增长并且 lambda 强凸。因此该固定表示子问题存在唯一最优 Delta*，且

`J(Delta)-J(Delta*) <= ||g(Delta)||_F^2/(2 lambda)`。

若仅已知浮点梯度满足 `||g_hat-g||_F <= epsilon_g`，应使用 `(||g_hat||_F+epsilon_g)^2/(2 lambda)`。小浮点残差本身不提供这个误差保证。唯一性来自明确目标和正则化，不等同于恢复未知历史权重或解决未知骨干的非凸逆问题。

## 可由 Gram 预先控制的内层条件数

令 `G_H=(1/N)sum_i H_i^T H_i`、`G_P=(1/M)sum_i P_i^T P_i`，取 `Q=beta G_P+lambda I`。Q 正定，每个输出列使用同一个 d×d Cholesky 分解。

令 `gamma=||Q^(-1/2) G_H Q^(-1/2)||_2`。对任意方向 V，CE Hessian 二次型至多 `tr(V^T G_H V)/2`。在特征轴用 Q 白化后，完整 dc 维 Hessian 满足

`I <= Q^(-1/2) A_Delta Q^(-1/2) <= (1+gamma/2) I`。

其中 Q^(-1/2) 在向量化后代表各列上相同的特征轴作用。因此每个 Newton 点的精确预条件系统条件数至多 `kappa=1+gamma/2`，与该点具体概率无关。精确算术下 CG 能量范数误差满足

`||e_k||_A <= 2[(sqrt(kappa)-1)/(sqrt(kappa)+1)]^k ||e_0||_A`。

当 kappa=1 时精确 CG 至多一步；其余情况得到通常的迭代界。这只控制数学迭代数。HVP 随输出维度 c 的计算量、浮点误差、通信和审核仍须计量，gamma 也不保证随模型规模有界。

相邻反例说明相同 Gram/RHS 可对应不同 CE 最优点；这里的结论并不冲突：二阶矩可以约束所有 Hessian 的上界，却不能提供所有具体梯度、Hessian 或 CE 最优点。

## 固定的通信语义和成本

每轮先绑定同一个 Delta、CG 方向 V、模型版本与数据集合摘要，再执行分片导数或损失的归约。Newton 外循环、CG 内循环和 Armijo 线搜索的依赖不能靠简单增加 Cell 数量消除。若使用无压缩 FP64 稠密向量、r 个 Cell 的树形归约加广播，一次 dc 维向量 collective 的链路总负载是 `2(r-1)dc*8` 字节；不含协议、ID、重传和审核。

当前 d=128、c=846 时，一个向量为 108288 个数，即 866304 字节。16 个 Cell 的一次这样的 collective 总链路负载为 25989120 字节。这是所指定通信算法的算术，不是所有协议的下界，也不是实测网络性能。若该 collective 之外还要另外分发 Delta 或 V，须增加相应字节，不能把额外输入广播漏掉。每次梯度、每个 HVP 与线搜索标量归约必须分别计数；mixed oracle 次数不能全部当作等价工作。

一轮初始化可以汇总 G_H、G_P 以形成 Q 和条件数上界。后续 CE 导数仍需依赖当前 Delta 的各 Cell 运算；不能用一次 Gram/RHS 包替代。缓存表示避免了这类迭代中的骨干反传，同时也把学习范围限定在冻结表示上的条件子问题。

## Hepta 与 HIA 中具体需要的契约

输入契约至少绑定骨干与 parent-head SHA、tokenizer、隐藏坐标基、类别顺序、分片 row IDs、n_i/m_i、beta/lambda、数值类型以及本轮 Delta/V 摘要。同形状但不同骨干的特征不能直接相加，重复行也不能重复记为独立训练贡献。

HIA 可实现确定的归约顺序、形状/范围检查、预条件三角求解、HVP 和安装/恢复接口。它不会自动证明贡献者的标签、隐藏状态或 CE 导数真实；签名、hash 和 PSD 检查也各有不同的证明范围。开放网络仍需要实际贡献验证、版本一致性、拒绝/恢复路径，以及完整通信和同质量完工成本。

已有单机 Newton 的 9/9 理想收敛支持这个固定目标的求解实现；尚未执行的多节点 CE collective 不能由该结果代替。当前两主机的其他条件子问题记录也不能改写为本协议已在开放网络完成。本文件给出可实现的数学分解和性能条件，实际分布式收益须另行测量。
