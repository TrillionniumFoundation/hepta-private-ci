# 在线 ridge 编辑：精确递推、误差传播与当前实现的提速条件

这里回答一个具体问题：Hepta 已经有固定特征的闭式 Cell head 拟合，能否进一步用每条样本的一步更新，省去重复分解？结论是**在固定坐标、固定目标和固定先验下，精确算术允许这样做；当前代码还不能直接把该公式换进去并宣称同一训练语义和时间优势。**父先验变化、量化误差、撤回和现有数值检查都必须保留。

这是数学及源码条件审计。新增 14 项有理数检查实际通过，运算核心 process CPU 为 6,284,609 ns，完整 Python 子进程墙钟约 45.574 ms。计时仅说明本次检查成本，不是算法速度基准。没有执行 Rust learner、真实模型、provider 或新数据训练。原数学审计的 13 项检查没有重跑，也没有混入这 14 项。

## 1. 固定目标下的一步精确更新

令输入列向量 \(z\in\mathbb R^p\) 已包含仿射常数，输出 \(y\in\mathbb R^k\)。固定正则强度 \(\lambda>0\)、先验 \(W_0\)、特征坐标及样本权重解释：

\[
\Phi(W)=\sum_i a_i\|Wz_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,
\quad A=\sum_i a_i z_i z_i^\top+\lambda I,
\quad B=\sum_i a_i y_i z_i^\top+\lambda W_0.
\]

对 \(a_i\ge0\)，有 \(A\succ0\)，唯一解为 \(W=BA^{-1}\)。记 \(P=A^{-1}\)，追加一条权重 \(a\ge0\) 的样本时：

\[
q=1+a z^\top Pz>0,\qquad
k=\frac{aPz}{q},\qquad
P'=P-\frac{aPzz^\top P}{q},\qquad
W'=W+(y-Wz)k^\top.
\]

直接相乘可验证 \(P'(A+azz^\top)=I\)，且 \(k^\top(A+azz^\top)=az^\top\)。将后一等式代入 \(W'(A+azz^\top)\)，恰得到 \(B+ayz^\top\)，因此这一步就是新目标的完整精确解，不需要迭代 BP。

在已保存精确 \(P,W\) 的假设下，一条更新的算术约为 \(O(p^2+kp)\)，状态为 \(O(p^2+kp)\)。这不含编码、数据准入、恢复、误差资格、保持评估与发布成本；也不说明维护浮点逆矩阵优于稳定的平方根分解。当前生产 statistics profile 只接受单位权重、至多 256 行和 64 个非偏置特征；本段加权公式是数学推广，没有新增产品权重接口。

`verify_recurrence.py` 用三维、双输出的精确有理数例子，将递推与独立 Gauss–Jordan 求逆的完整重解比较，并核对逆矩阵两侧乘积。三条追加样本的六种顺序得到同一个固定批目标。这证明这些例子和上面恒等式相符，不是不同数据权限、重复 row ID 或分布式并发协议的验证。

## 2. 一步更新不会自动修复已有参数误差

设实际保存的参数为 \(\widehat W\)，已有正规方程残差为 \(R=\widehat WA-B\)。即使 \(P\) 和增益 \(k\) 精确，按同样公式更新也只得到：

\[
\widehat W'=\widehat W+(y-\widehat Wz)k^\top,
\qquad \widehat W'A'-B'=R.
\]

因此，“每一步都是闭式”不等于从任意已量化的 head 继续更新后仍是新目标的精确最优解。旧非零残差被保留。另一方面，精确增益下的最优性差为 \(\operatorname{tr}(RP'R^\top)\)，因追加正权样本使 \(P'\preceq P\)，它不会超过原 \(\operatorname{tr}(RPR^\top)\)。这个较窄的结论允许非零误差持续存在；它也不保证旧任务分类准确率或保持门。

若实际增益为 \(\widetilde k\)，更新后又叠加冻结误差 \(E\)，令 \(r=y-\widehat Wz\)，则精确恒等式为：

\[
R'=R+r\bigl(\widetilde k^\top A'-az^\top\bigr)+EA'.
\]

由此可按选定相容范数控制三项误差，而不只检查参数写入次数。例如
\(\|R'\|_F\le\|R\|_F+\|r\|_2\|\widetilde k^\top A'-az^\top\|_2+\|E\|_F\|A'\|_2\)，且固定二次目标的差满足
\(\Phi'(\widehat W')-\Phi'(W'^*)\le\|R'\|_F^2/\lambda_{\min}(A')\)。实际实现若只能提供浮点估计，不能把这些式子自动称为带区间包络的证书。

本次例子分别验证旧残差保留、增益扰动及 Q24 冻结误差的完整等式。量化器对**精确有理数**作半单位远离零舍入，验证误差不超过 \(1/(2\cdot2^{24})\)；它没有模拟 FP64 求解误差，也没有执行原 Q24 推理内核。

## 3. 撤回要求真实贡献和正定条件

删除实际已纳入的一条贡献时，用权重 \(-a\) 代入同一代数式。必要且充分的正定条件为：

\[
1-a z^\top Pz>0.
\]

这是将 \(A-azz^\top\) 以 \(A^{-1/2}\) 作合同变换后，检查 \(I-a(A^{-1/2}z)(A^{-1/2}z)^\top\) 的特征值所得。若确实从原非负数据和固定 \(\lambda I\) 中减去其真实子集，剩余矩阵仍至少为 \(\lambda I\)。但只看分母为正，不能验证这条 row 真存在、内容未改、来源许可有效或训练工件已撤销。

合法删除第一条追加样本的例子精确恢复原 \(P,W\)。另一个例子在分母 \(2^{-24}\) 时得到逆矩阵 \(\operatorname{diag}(2^{24},1)\)，说明接近边界可明显放大误差；其精确无穷范数条件数已超过当前求解器的 \(10^6\) 阈值。零和负分母均由该数学检查拒绝。没有实际调用原 Rust condition gate，也没有完成真实 row 撤回生命周期。

## 4. 当前父先验变化不能省略

上述递推固定的是 \(W_0\)。如果新一代目标改用 \(W_0+\Delta W_0\)，即使 \(A'\) 没变，RHS 还必须增加 \(\lambda\Delta W_0\)，所以：

\[
W'_{\rm changed\ prior}=W'_{\rm fixed\ prior}+\lambda\Delta W_0P'.
\]

忽略这一项是在求解另一个目标。一般稠密 \(\Delta W_0\) 的修正需要 \(O(kp^2)\) 算术，不能仍把它计作单条样本的 \(O(p^2+kp)\)。本次精确例子显示未加修正的参数有非零误差，加上后与完整重解逐项一致。

这一差别与实际 Hepta 直接相关：[固定 #7991 的 `MomentView::fit`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2e535d4a4f8f46bafb801bc3afd242787ed711c0/codex-rs/hepta-neuron/src/cell_head_ridge_statistics_core.rs) 先要求整个 parent 等于 statistics 内冻结的 parent，再向 RHS 加一次该 parent 的参数先验。`CellHeadRidgeStatisticsV1` 也明确保留不可变 parent。不能悄悄跨 parent 重用旧统计、仅修改 generation，或把固定先验算法当作原更新语义的无差别替换。

## 5. 数据遗忘与正则衰减也是两个目标

若希望只把旧数据权重乘 \(0<\gamma\le1\)，保留同一个 \(\lambda,W_0\)，追加样本后的正确系统是：

\[
A'=\gamma A+(1-\gamma)\lambda I+azz^\top,
\qquad
B'=\gamma B+(1-\gamma)\lambda W_0+ayz^\top.
\]

直接把 \(A,B\) 同乘 \(\gamma\) 后再作 rank-one 更新，会连先验一起衰减。本次独立重建加权原数据确认两项修正，并给出省略它们时非零的参数误差。固定正则的额外对角项通常不是 rank one，原复杂度结论不能无条件搬用。显式采用衰减先验可以是另一种研究目标，但需要另立目标、误差及保持合同；现有 statistics 接口没有 decay 语义。

## 6. 当前源码中的真正时间阻塞

[`cell_head_ridge_solver.rs`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2e535d4a4f8f46bafb801bc3afd242787ed711c0/codex-rs/hepta-neuron/src/cell_head_ridge_solver.rs) 对完整矩阵作 FP64 Cholesky 分解，逐个单位列求逆，并逐列计算完整矩阵残差，以检查逆残差和条件数；每个输出 RHS 也做求解及残差检查。前两项具有 \(O(p^3)\) 工作。它明确是 native FP64 diagnostic，不是共识算法或区间证书。

因此只用 rank-one 更新替换分解，若仍保留每次完整逆残差检查，总体不能声称已经降到二次复杂度。反过来直接删去这些检查，会丢掉现有资格条件。可继续研究的明确路线有两条：

1. **同一 A 的多个 head 复用分解和检查结果。**样本、权重、特征坐标、\(\lambda\)、矩阵实际字节及数值执行合同完全相同，RHS 和父先验可以不同。必须把已检查的不可变矩阵、分解和诊断绑定到同一个真实 owner；当前 API 尚未提供这条缓存能力。
2. **A 变化时采用有证明的增量数值合同。**需要维护可检查的逆/分解误差界、正定与条件门，并明确何时恢复完整求解。周期性检查、低秩近似或衰减算法可以另行研究，不能冒充原每次完整检查已经执行。

共享 encoder 的成本也只有在真实同一输入/表示身份下才能共享。若不同用户提供不同 X，则不同 Cell 通常有不同 A；共同 shape 不足以允许分解缓存。当前 V1 对 generation 的额外绑定和主干的 request identity 检查仍须遵守。

## 7. 原始证据与可复核范围

`SOURCE_RECORD.json` 固定上述三份实际 Rust 源的 Git blob/SHA-256，以及作为普通矩阵工具导入的先前脚本身份。新脚本、全部有理数输入、每条判断和原运行 stdout/stderr/receipt 在本目录保留。

这轮工作闭合的是增量公式与当前源码语义之间的**解析条件**：固定目标的精确可行性、已有误差传播、合法 downdate 条件，以及移动先验和遗忘的必要修正。它没有实现新 Rust API，不能关闭同质量端到端训练速度、真实教师标签、共同持久 owner、有效 Neural Circuit 或 PoUW 的原阻塞。
