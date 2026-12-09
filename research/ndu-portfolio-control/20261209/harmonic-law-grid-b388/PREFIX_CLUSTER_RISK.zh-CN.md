# 在同一 prefix tree 上估计完整单路径 joint-law 风险

这是一项独立的只读估计接口，可复用未来实际 prefix driver 保留的媒体。没有修改已经冻结的主 reader 或当前 neural study，也没有执行新神经样本。它不能把 128 个共享前缀的叶子称为 128 个 IID 学生。

给定固定输入、确定的初始 encoder state、固定生成器和政策，将 n 个首层后继及其全部子树记为 n 个 cluster。首层创新和各后续子树的基础创新相互独立；每棵子树只读取自己的可见历史。第 i 个 cluster 的 m_i 个完整叶子 Y_ia 可以相关，但每个叶子边缘都应是相应独立分支的正确续生成 law。m_i 在抽样前固定，不能根据好坏结果决定保留多少叶。

定义经验 RKHS 均值

\[
\widehat\mu_i=\frac1{m_i}\sum_a\phi(Y_{ia}).
\]

在固定共同根状态条件下，cluster 相互独立，而且 E muhat_i=mu_P，其中 P 是从根起始的单次完整请求 law。这里不要求 cluster 内独立。

因此可计算

\[
\widehat R_{cluster}=
\frac1{n(n-1)}\sum_{i\ne j}\langle\widehat\mu_i,\widehat\mu_j\rangle
-\frac2n\sum_i\langle\widehat\mu_i,\mu_Q\rangle+\|\mu_Q\|^2. \tag{1}
\]

跨 cluster 独立性使每个 PP 内积的期望为 ||mu_P||²，PQ 项的期望为 mu_P dot mu_Q，故 E Rhat_cluster=MMD²(P,Q)。`cluster_risk.py` 只计算 i<j 的全部叶对，并用 2/[n(n-1)m_i m_j] 加权；PQ 按 1/(n m_i) 加权，目标 Q 可以精确积分。没有同一首层 cluster 内的 PP 项。

对 (8,4,4) 树，独立统计单位是 8 个 cluster、总完整输出 128 个，每个 cluster 有 16 个相关叶；可用的跨 cluster unordered 叶对为 C(8,2)*16²=7,168。为了节省核计算，也可预先固定每个首层 cluster 只选一个合法叶，所得 8 个输出相互独立，但不能依据叶的质量选择。

一个精确反例核对该区别：两个独立 Bernoulli(3/4) 首层，每个首层复制成两个完全相同叶，目标也是 Bernoulli(3/4)，使用相等指示核。真实风险为 0；式(1)期望为 0；把四个叶直接当独立学生做普通非对角 U-statistic，其期望却是 1/8。组件枚举 15 组 (p,q) 的全部 4 个世界，共 60 项，验证正确公式和错误叶级公式的偏差。

当 0<=k<=1 时，式(1)的学生部分 PP-2PQ 仍在 [-2,1]；两模型在同一外部 Q 的配对差仍在 [-3,3]。因而可以另行把一个完整 input/tree 配对块接到已有候选准入预算，但独立单位和成本必须重新登记；它不会把 8 个 cluster 变成 128 个独立资格块。

若只需一个保守 fixed-input 风险置信界，改变一个完整 cluster 对式(1)的影响最多 4/n，所以 bounded-differences 半径可取 sqrt(8 log(2/alpha)/n)。n=8 时这个界很宽；点估计无偏不代表有足够分辨率。所有区间数值仍应向外计算。

共同 stochastic encoder realization 会引入额外共享条件：此时式(1)针对条件于该 realization 的 law，不能直接当作对整个 stochastic encoder 混合 law 的风险估计。固定 deterministic encoder(X) 可以共享。数值失败处理、未交付叶和实际条件核的 totality 同样必须预注册，不能删除失败后重新归一化。

本接口只计算值，不实现这棵共享-prefix 树的梯度。复用旧四独立路径的 CV/score 系数会错误计算共同 ancestor 的贡献；训练该估计器需另行推导每个树节点对全部相关叶对的完整 likelihood 系数和 transport 路径。
