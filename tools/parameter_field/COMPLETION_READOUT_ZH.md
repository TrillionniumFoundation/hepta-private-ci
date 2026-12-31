# 从单 token 目标到完整 completion：固定 backbone 下的可解部分

本文依赖已有模型的实际 hidden，讨论如何选择一个有效的新读出。下列结果是经典最小范数插值及其在端点编辑中的应用。

## 1. 完整文字边界可以转为有限线性约束

设 decoder 的 backbone、tokenizer、位置和缓存语义固定，输出为 untied 线性读出 W∈R^(q×d)。固定 prompt x 和目标 token 序列 y1,…,yL。使用目标前缀计算真实 head 输入 h_t=h(x,y1,…,y_(t−1))。若候选 W+ 对全部 t 和竞争 token 满足

\[
(W^+_{y_t}-W^+_j)h_t\ge m_t>0,\qquad j\ne y_t,
\]

则相同消费者的 deterministic greedy 生成必然依次输出完整指定序列。证明按 t 归纳：第一个严格间隔选中 y1；前 t−1 个 token 正确时，实际前缀等于计算 h_t 的目标前缀，所以第 t 个也正确。要保证终止，还须将 EOS/终止规则纳入目标和消费者。随机采样、额外 logit processor 或改变 backbone 不在此结论内。

当 embedding 与 W 共享存储时，编辑 W 会改变 h_t，必须处理联合模型。实际有限精度保存和 matmul 后，也须重跑完整生成。这里的 h_t 不是任意旧模型自行生成轨迹中的 hidden。

## 2. 选定 logit 位移的最小费用权重

将 hidden 堆成 H∈R^(L×d)。选定 ΔS∈R^(L×q)，使 S+ΔS 各行满足目标间隔；例如先使用单 query 最小 logit 投影产生这些行。给定 A≻0，考虑

\[
\min_X\tfrac12\operatorname{tr}(X^TAX),\quad HX=\Delta S,\qquad X=\Delta W^T.
\]

令 K=HA^(−1)Hᵀ。可行当且仅当 ΔS 每列属于 range(H)=range(K)。可行时唯一最小费用解为

\[
X_*=A^{-1}H^TK^+\Delta S,\qquad E_*=\tfrac12\operatorname{tr}(\Delta S^TK^+\Delta S).
\]

H 满行秩时，任意有限 ΔS 均可实现，K^+ 可换为 K^(−1)。计算应使用稳定分解和线性求解，避免直接求逆或默认形成病态 normal equations。

证明：令 Z=A^(1/2)X、F=HA^(−1/2)。问题为 FZ=ΔS 的最小 Frobenius 范数解 Z*=F^+ΔS。代回即得公式；任何其他可行解添加 ker(F) 中与 Z* 正交的分量，严格增加范数。可行性来自线性方程的范围条件。

该结果只对**选定的全部 logit 位移**给出最小费用；一般 K 的非对角项耦合不同 query，逐 query 的最小 logit 投影再插值不一定是全部 margin 约束下的全局最小费用候选。后者应联合求解凸二次规划。只有交叉项消失等额外条件下才可解耦。

## 3. 保护、冲突和合并

保护 hidden H0 要求 H0X=0，可将方程堆为 F=[H;H0]、Z=[ΔS;0]，应用同一可行性和加权最小范数论证。保护要求可能使目标不可行；不能通过任意改变数值 rank 阈值制造可行性。

同一个 hidden 若分别被要求以正 margin 预测 a、b，两组约束含 (Wa−Wb)h≥ma 和 (Wb−Wa)h≥mb，相加得到 0≥ma+mb，矛盾。对同一确定性输入的冲突目标，需增加条件、概率目标或明确的冲突选择，更多节点不能消除该代数矛盾。

各节点可提取目标前缀的实际 hidden，再汇合联合问题。local patch 直接相加一般产生交叉干扰。节点须共享 parent、坐标、prefix、tokenizer、观察身份和费用度量，处理跨样本耦合并执行完整消费者。固定目标成功可能是局部记忆，不自动证明新任务或新来源的泛化。

## 4. 参数路径的控制解释

固定时间区间 T>0、常数 A≻0 与 ν>0。路径能量满足
\[
\int_0^T\frac{\operatorname{tr}(\dot W A\dot W^T)}{2\nu}\,dt
\ge \frac{\operatorname{tr}(\Delta W A\Delta W^T)}{2\nu T},
\]
等号为匀速线段。将完整 completion 的线性约束作为终端可行集合，终端选择即加权投影或凸二次规划。固定T是必要条件；允许无限延长时间会使此能量趋零。此确定性控制特例不需模拟一般随机FBSDE；未知backbone、非线性路径约束、状态依赖噪声或未来任务风险需要另行求解。

本轮尚未执行真实 LLM 的多 token 协议。此推导明确一个可直接检验的目标：从已有模型构造有效 completion 编辑，以及它所需的真实特征、相容条件和消费检查。


## 5. 本轮参考实现和独立检查

completion_margin_patch 对给定W、各query隐藏向量、目标类别、共同margin、原始query_ids和coordinate_id，先逐行选择最小logit位移，再在保护空间正交补上以SVD插值。只接受可分辨的满行秩面板；rank条件不满足表示本构造不适用，不能扩大为所有margin候选都不可行。

默认检查不仅看reduced矩阵自身相对rank，还加入原H尺度的投影可分辨性门。否则H完全位于Q保护空间时，QR的舍入残差也可能伪造“可编辑方向”。requested与实存F64参数差在原Q上的保护残差始终检查，另可给更严格的保护预算。范数预算同时约束请求和实际F64修改。其他存储格式须另外验证。

7个测试方法包含40个原空间完整等式oracle、3-token toy实际greedy循环、local patch交叉干扰、退化/全保护拒绝、上舍入预算及parent身份检查。另一个独立审阅用独立active-set产生logit位移，并对完整[H;Qᵀ]求最小二乘，84个正常对照的最大相对field差约3.58e-15。它发现的V1假可行反例已经作为回归保留，V2正确拒绝。

数学最优性针对实数、指定logit位移和保护约束。当前返回的requested插值残差不是F32实存误差，也不声称离散F32最优或自然语言泛化。完整LLM消费仍需要实际model/tokenizer/位置/cache与alias核验；toy循环仅验证控制流程。
