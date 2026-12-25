# 固定均值目标下的参数增量、更正与撤回

本文处理当前 K/L 已实现的 eta=0、固定特征、逐动作 critic 子问题，给出增量求解器应保持的代数对象。没有增加训练、采样或部署执行。

## 1. 与现有实现一致的目标

固定动作有 n>=1 条有效记录，x 含最后的常数 bias，固定 prior 为 p，lambda>0。定义

\[
J_n(\theta)=\frac1{2n}\sum_{i=1}^n(x_i^\top\theta-y_i)^2+\frac\lambda2\|\theta-p\|^2,
\quad G_n=\sum x_ix_i^\top,\quad h_n=\sum x_iy_i,
\]
\[
A_n=G_n+n\lambda I,\qquad b_n=h_n-G_np.
\]

严格凸性给出唯一解 theta_n=p+A_n^{-1}b_n。无样本动作沿用 p；所有动作按各自 n 归一化。该目标对应固定 [L 提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f736b280ced10b7ccdbf2df616cae32ebc12649d) 继承的 `masked_head_ridge.rs`：多样本路径用 n*Q^2 归一化原整数 Gram/rhs，再加 lambda I 与 lambda p；bias 同样正则。本文没有修改该源码。

## 2. 新增样本

新增 m 条记录组成 B，G_B=sum_B xx^T。令 n'=n+m，则

\[
A_{n'}=A_n+G_B+m\lambda I,
\]
\[
\boxed{\theta_{n'}-\theta_n=A_{n'}^{-1}\left[\sum_{i\in B}x_i(y_i-x_i^\top\theta_n)-m\lambda(\theta_n-p)\right].}
\]

证明：原正常方程是 A_n theta_n=h_n+n lambda p。新正常方程的右端减去 A_{n'}theta_n，等于括号内向量；A_{n'} 正定可逆。

新增项包含残差驱动与归一化变化后的 prior 收缩。仅把 G_B 加到 A_n 会丢掉 m lambda I。即使 m=1，也不能把这个均值目标的更新直接当作单纯秩一逆矩阵更新。

精确反例：一个零特征加 bias，x_1=x_2=(0,1)，y_1=0、y_2=2、lambda=1、p=0。第一批解为零；两样本同一均值目标的解为 (0,1/2)。错误地只给 A_1 加 x_2x_2^T，得到 (0,2/3)。差异来自目标改变，而非舍入。

## 3. 撤回与标签修订

撤回 R 中 m<n 条原记录，剩余 S' 必须仍是完整当前来源。此时

\[
A_{S'}=A_n-G_R-m\lambda I=G_{S'}+(n-m)\lambda I\succ0,
\]
\[
\boxed{\theta_{S'}-\theta_n=A_{S'}^{-1}\left[-\sum_{i\in R}x_i(y_i-x_i^\top\theta_n)+m\lambda(\theta_n-p)\right].}
\]

证明同上；正定性由实际剩余集合推出。不能凭一次浮点 downdate 返回数值就推断剩余集合有效。撤回全部样本时按无样本规则回到固定 prior。

若仅更正标签而 x、n、p 不变，A_n 不变，因此

\[
\boxed{\theta'-\theta=A_n^{-1}\sum_{i\in R}x_i(y'_i-y_i).}
\]

可复用同一矩阵分解。更正必须替换原 sample ID 的标签，不能把新旧标签各算一条。feature、encoder、action 或 prior 改变时须重新建立对应矩阵与契约，不能沿用这个标签专属公式。

## 4. 滚动 prior 是另一个训练目标

把上一版 theta_n 自动作为新的 prior，不与同一 p 上的批量求解等价。取 x=(0,1)、lambda=1、p=0，所有标签均为 1。单条及重复后的两条样本在固定 prior 下，解均为 (0,1/2)。若第二轮把 prior 改为 (0,1/2)，两样本解变为 (0,3/4)。

滚动 prior 可定义近端训练方法，但需明确它更新一串不同目标；不能把迭代次数与固定 prior 的一次求解当成等价工作量。当前 fit contract 已绑定 prior digest，这种改变需要明确的新训练对象。

## 5. 可以复用哪些计算

若 A_n 已有特征分解 U diag(d) U^T，新增 m 条样本时可先处理均匀平移 B=A_n+m lambda I，再用

\[
(B+X_B^\top X_B)^{-1}=B^{-1}-B^{-1}X_B^\top(I+X_BB^{-1}X_B^\top)^{-1}X_BB^{-1}.
\]

旧分解、维护成本、特征/统计读取、矩阵乘法、存储和通信都要计费。只保留 A_n^{-1} 不会让全维平移自动变成秩一操作；小 cohort 的全量重解可能更便宜、更稳定。这只是可选求解器设计，没有加入部署源或测量速度。正风险 CE benchmark 已将 Woodbury Newton 纳入比较，不能将线性代数降维本身作为新方法的独占优势。

## 6. 复用原 Q24 部署检查

令 Q=2^24、lambda=P/Q，x_raw、y_raw、p_raw、w 为原输入、标签、prior、候选参数的整数编码。原整数统计及正常方程为

\[
G_{\rm raw}=\sum x_{\rm raw}x_{\rm raw}^\top,\quad h_{\rm raw}=\sum x_{\rm raw}y_{\rm raw},
\]
\[
M=G_{\rm raw}+nPQI,\qquad B=Qh_{\rm raw}+nPQp_{\rm raw},\qquad Mw_*=B.
\]

M 的最小特征值至少为 nPQ，故任意部署整数 w 的实际残差 r=Mw-B 满足

\[
\|w-w_*\|_2\le\frac{\|r\|_2}{nPQ}\le\frac{\|r\|_1}{nPQ}.
\]

w_* 是连续最优参数在 raw Q24 坐标中的实数向量，不要求整数；上述界以 raw units 计，真实参数二范数界再除 Q。

这是现有多样本路径的部署后检查。增量、downdate 或分布式编辑只提供候选，最终仍以完整当前原统计、原 prior 和实际部署字节检查，不能以内部分解的浮点残差替代。checked integer overflow、范围或质量失败必须保留；裁剪参数后不能再声称原更新公式精确。单行 G 的更紧直接舍入界保持原定义。

来源撤回后的数值重解不会自动重开失效 artifact handle，也不会撤销原 durable ACK。本文闭合的是同一数学目标下的更新规则，未建立新增来源资格、持久化完成、行为采用或全局 NDU 改善。若实现增量 solver，应先冻结与现有批量目标的比较契约，再以同一精度、同一输入和完整准备成本做配对实验。
