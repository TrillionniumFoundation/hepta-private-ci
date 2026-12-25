# 同目标 Newton-PCG 补充的独立数学与记账审阅 v1

本稿只审训练侧补充。没有运行自然数据拟合、没有读取 calibration/test 特征、没有改核心或旧 v5 worker，也没有把 sibling 的 12/12 合成回执当作本代理独立重跑。独立执行仅为第 5 节两个 failure-path 注入观察。

审阅的本地核心与冻结对象逐字相符：

- ce_newton_reference.py：Git blob e0ae80d4e04b329fd256f5d7c8934f01153f0466，SHA256 728900f97c0b57fbacd9c3d0f4d135cd00a86a3c6c122ba813412809dfe5592b。
- test_ce_newton_reference.py：Git blob fc24264814f2a8494d8dcd61a13dee1061cf07a5，SHA256 5ffc01b09031953ebb63878c5423ea03b012e46700a96f27c25bc3c17b566f60。
- natural_newton_training.py：本地 Git object ID 7bee0eb3dd160b347448917fb7c4562cc14d4dcd，SHA256 38c877e3f2606fdcb8260bb21a06869c2a22e7b1fb1b4b48d9282e022e60e70c。后者是本地计算标识，此处不声称已远端创建。

**审阅结论：正常数学路径通过；初始异常的 oracle 记账尚需补齐。** 下文区分算法等价性、数值诊断和实际失败观察。

## 1. 保持原目标，保留不可写词表质量

设 \(H\in\mathbb R^{n\times d}\)，可写类集合大小为 \(k\)，更新 \(\Delta\in\mathbb R^{d\times k}\)。所有训练标签属于可写集合。其余词表 logits 固定，其 log-sum-exp 为已缓存的 \(r_i\)。可写 logits 为 \(z_i+(H\Delta)_i\)，完整词表 normalizer 是

\[
Z_i(\Delta)=e^{r_i}+\sum_{j=1}^k e^{z_{ij}+(H\Delta)_{ij}}.
\]

定义 \(p_{ij}=e^{z_{ij}+(H\Delta)_{ij}}/Z_i\)；一般 \(\sum_{j=1}^kp_{ij}<1\)，不能把它重归一化成只含可写类的 softmax。保护矩为真实同坐标行产生的 \(G_P\succeq0\)，\(\lambda>0,\beta\ge0\)。目标为

\[
J(\Delta)=\frac1n\sum_i[\log Z_i-z_{i,y_i}-(H\Delta)_{i,y_i}]
+\frac12\operatorname{tr}(\Delta^\top Q\Delta),\qquad
Q=\beta\,\operatorname{sym}(G_P)+\lambda I.
\]

sym 仅去掉浮点存储的反对称部分；二次型本来就只依赖对称部分。在真实 Gram 的实数语义下 \(Q\succeq\lambda I\)。代码的梯度

\[
g=\frac1nH^\top(p-E_y)+Q\Delta
\]

与原完整 CE 加保护／ridge 完全一致。

对任意方向 \(V\)，令 \(W=HV\)，则

\[
\mathcal H_\Delta[V]
=QV+\frac1nH^\top\left[
p\odot\bigl(W-\operatorname{rowsum}(p\odot W)\bigr)\right]. \tag{1}
\]

不可写类的方向为零，但其概率通过 \(Z_i\) 保留。式 (1) 包含所有可写类之间的交叉项；把每列单独当 ridge 回归会改变 Hessian。代码以整个 \(d\times k\) 数组和一个 Frobenius 内积运行 PCG，符合 (1)。

## 2. 协方差上界与白化的精确含义

每行 covariance 主子块为 \(C=\operatorname{diag}(p)-pp^\top\)。把其余概率作为取值为零的类别，\(v^\top Cv\) 是一个方差，故 \(C\succeq0\)。记 \(s=\sum_jp_j\le1\)。第 j 行的对角加非对角绝对值和是

\[
p_j(1-p_j)+p_j(s-p_j)
=p_j(1+s-2p_j)\le2p_j(1-p_j)\le\tfrac12.
\]

Gershgorin 或对称矩阵行和范数界给出

\[
0\preceq C\preceq\tfrac12 I. \tag{2}
\]

令 \(Q=LL^\top\)、\(U=L^\top\Delta\)、\(\bar H=HL^{-\top}\)，则惩罚变为 \(\|U\|_F^2/2\)，因此

\[
I\preceq\nabla_U^2J
\preceq I+\frac12(\bar G_H\otimes I_k),\qquad
\bar G_H=L^{-1}(H^\top H/n)L^{-\top}. \tag{3}
\]

(3) 使用 row-major 向量化；column-major 时 Kronecker 因子次序交换。相应特征值界是 \(1\) 至 \(1+\lambda_{\max}(\bar G_H)/2\)。代码没有显式改变原参数坐标，而是通过 \(Q^{-1}\) 预条件实施同一线性代数。

这不是固定预算内必然收敛的保证。真实浮点 PCG 必须检查曲率、重新计算的线性残差和实际下降方向。代码的每次 PCG forcing 在预条件范数中核验，最终目标验收继续使用原 \(\Delta\) 坐标的

\[
\|g(\Delta)\|_F/\max(1,\|g(0)\|_F)\le10^{-7}. \tag{4}
\]

不得把 (4) 换成数值相同的白化梯度门：\(\nabla_UJ=L^{-1}g\)，一般不同。代码及外部旧 Torch oracle 都保留原门。

## 3. PCG、稳定局部差值与接受点

PCG 的残差为 \(-g-\mathcal H[V]\)，预条件范数为
\(\sqrt{\langle r,Q^{-1}r\rangle_F}\)。递推残差达到 forcing 后，代码另调用真实 HVP 重算该残差；若未达门，使用重算残差重启。计数包括这次重新核验。曲率 \(\langle D,\mathcal H[D]\rangle_F\) 和实际斜率 \(\langle g,V\rangle_F<0\) 均有显式门。这里的“真实残差”是 fresh floating evaluation，不是区间／符号证书。

对步长 \(\alpha\)，令 \(u=\alpha HV\)。从当前完整词表概率直接得到

\[
\operatorname{CE}(\Delta+\alpha V)-\operatorname{CE}(\Delta)
=\frac1n\sum_i\left[
\log\left(1+\sum_jp_{ij}\operatorname{expm1}(u_{ij})\right)-u_{i,y_i}
\right]. \tag{5}
\]

惩罚差严格为

\[
\alpha\langle V,Q\Delta\rangle_F
+\frac{\alpha^2}{2}\langle V,QV\rangle_F. \tag{6}
\]

因此 (5)+(6) 与原目标差等价，只消掉当前常数。代码仅在每行全部 \(|u|<40\) 且 relative_change 大于 \(-1/2\) 时使用稳定 log1p 形式；其他行回原 log-sum-exp 差。临时 clamp 只防 inactive branch 溢出，不替换真正更新。严格小于号与旧 v5 的边界修订一致。

Armijo 使用上述局部差值和原坐标斜率。只有候选目标与梯度计算均成功，才替换 accepted state；trial 失败不会提交。浮点舍入仍可能使实际数组的目标差和理想实数步长存在误差，因此不把该记录称为精确单调性证书。最终旧 Torch 目标／梯度复算提供原任务的数值验收。

若真实 \(G_P\succeq0\)，强凸性给出

\[
0\le J(\Delta)-J^*\le\frac{\|g(\Delta)\|_F^2}{2\lambda}. \tag{7}
\]

代码计算的是 (7) 的浮点诊断。一个有限矩阵通过 Cholesky(Q) 不单独证明 \(G_P\succeq0\) 或 \(Q\succeq\lambda I\)；本 runner 的前提是由原 protection rows 重建 Gram。不可把此公共构造函数当任意伪造 Gram 的 PSD 认证器。


## 4. 训练入口、信息条件与成本

已核对 natural_newton_training.py：

1. 只在原 selection seal 与独立 selection audit 通过后读取原 TRAINING_OBSERVATIONS.npz；绑定旧 runnable freeze、输入 manifest、缓存 hash、类别表与旧环境。没有额外语言模型 forward。
2. 九组 \((\rho,\beta)\) 与原网格相同，每组从零开始，以固定 seed 打乱顺序；没有 warm start，没有根据 calibration/test 增减网格。
3. 原 v5 CrossEntropy.evaluate 对 ideal \(\Delta\) 重新计算完整 CE／梯度，核对 \(\lambda\)、值与梯度范数及 (4)；core 的 converged、外部 gate、agreement 必须同时成立。
4. 本阶段没有权重安装、calibration 搜索或新 chosen 选择。原选择与原失败成本作为旧记录保存，不能被新求解结果改写。
5. 读取原 selection JSON 会接触其中的旧选择元数据，runner 也显式保存 original_chosen。严谨描述应是“不读 calibration/test 特征或执行新评估，旧选择元数据只作审计保留”，不能把它说成进程完全没有读过任何旧 calibration 信息。源码中没有根据这些旧指标调整新参数的分支。

共同 10,000 混合 oracle cap 的正常路径一致：普通工作最多用到 maximum−reserve−1，末次原目标重算有一个独立保留位置，另留两个 postfit 槽。本训练入口使用一个 ideal 检查槽，未来 installed 检查保留另一个。对照旧 v5 natural_fit.py，那里每次 diagnostics 同时算 JD/JB，ideal 与 installed 各计一次，因此本补充使用同样的“检查组”语义，没有把两目标误拆成不同预算。

这里 HVP、方向投影和 line difference 不是等成本目标梯度调用，不能仅按 10,000 次比较速度。构造 Q、Cholesky、反复因子求解、失败项、外部复算与工件写出均进入对应 wall time；核心的 preconditioner_seconds 只量 Cholesky，整体 candidate time 才包含其余构造工作。原 forward、原九项 LBFGS 搜索、环境和后续真实安装评测费用仍须保留。

以上是源码范围审阅，不是自然九项实际执行结果，也没有由合成 12/12 推断自然收敛、质量或同质总成本优势。

## 5. 需修复的具体异常记账缺口

原核心 e0ae80d 中，fit 的两个初始化步骤发生在主 try 块之前：

- initial = self.state(delta, ledger)
- initial_preconditioned_norm = sqrt(<initial_gradient, precondition(initial_gradient)>)

所以初始 state 已调用 ledger.take 后发生异常，或第一次 precondition 因子求解异常，会从 fit 直接抛出，不能返回带 ledger 的结构化报告。training runner 的外围 except 会记录失败与 wall time，但因为 record 中没有 fit，all_actual_oracle_calls_so_far 无法保留这一次已消耗的目标梯度调用。

这不是推测：独立原件位于

- /tmp/pft_newton_independent_review_20261217/observe_initial_failure.py
- /tmp/pft_newton_independent_review_20261217/INITIAL_FAILURE_ACCOUNTING_OBSERVATION.v1.json

在未修改 e0ae80d 源码的条件下，实际注入两种失败：

| 注入位置 | 实际已消费 | fit 是否返回结构化报告 |
|---|---|---|
| initial state 在 take 后抛 ValueError | objective_gradient=1，其余=0 | 否，直接抛出 |
| initial state 成功后首次 precondition 抛 LinAlgError | objective_gradient=1，其余=0 | 否，直接抛出 |

执行环境 Python 3.12.16／NumPy 2.3.5，源码前后字节相同。这里没有运行求解器自然拟合，观察只验证失败阶段的计数传递。

**可执行修订：** 把整个已计费初始化纳入统一失败报告；保留 ledger、failure_stage、initial/terminal 是否尝试、最后接受状态；初始评价未成功时不要伪造其目标／梯度，也不要声称 accepted state 已被成功复算。对构造期 Cholesky 失败，runner 可以显式记录零 core oracle，而不是缺失字段。补两项对应资格：在 initial ledger.take 之后异常、初始 preconditioner solve 异常。原正常算法、目标、数据、阈值和预算都无需改变。

该缺口不说明已冻结的 12 项合成成功记录错误，也不否认正常路径计数上限；它意味着“所有失败路径均完整记账”的范围尚未成立。修订后应产生新的源码标识和资格回执，保留 e0ae80d 的本次观察。

## 6. 当前审阅状态

数学公式、原目标等价性、完整词表补集、共享 PCG、真实残差重算、原梯度门及训练侧隔离均已核对。v1 的唯一执行阻断是第 5 节的异常计数传递；第 4 节关于旧选择元数据的措辞建议可直接在报告字段说明里修正。

由于 GitHub API 已返回 403 rate limit，本稿与观察只写共享本地目录并计算内容 hash，没有再次调用 API，也没有更新任何 Git ref。它没有改写现有求解源码或原实验结果。
