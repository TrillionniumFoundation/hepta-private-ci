# 多轮累计学习：保留实际 Q24 发布后的信息残差

## 1. 本轮闭合的精确问题

前一轮 [POSTERIOR_PROOF.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fe857308613be1b29d3c215c8ec4803477a7f65f/qualification/constructive_learning_17dd/POSTERIOR_PROOF.md) 已证明：固定表示、目标、初始 prior 下，长期数据的完整二次状态可以累计；单独保存均值不足以恢复历史信息。本轮不重复该结论，而是实现并检查其一个必要数值环节：**每轮真实保存整数 Q24 参数后，下一轮如何继续求同一个累计目标。**

结果限定为 Python/Fraction 与 NumPy 参考实验。当前环境没有可调用的 Rust 工具链，没有调用实际 `SharedFeatureBatchV1`、执行 owner、授权服务、外部 teacher 或 GPU，也没有改变 V1 的 256 行总上限。

两项短实验的全部输入是脚本内可复现的 synthetic 数据。它们不是 A 用户的真实经验改善 B 用户新任务的实验，也不是神经算子或新 foundation model 的能力实验。

## 2. 审计所依赖的源码身份

本轮 GitHub 读回时，默认分支 main 为 `be506ace0fd86c142c971cd8544798a3730196df`。该 main 的 `codex-rs/hepta-neuron/src` 目录没有下面的 ridge-statistics 模块。研究/集成分支的存在及测试记录不能写成默认分支已具备相关能力。

| 源码 | 精确身份 | 本轮用途 |
| --- | --- | --- |
| PR #7976 fixed-feature statistics | head `823068b0623b7a91e9ae1d804aaab4676911ac3e`；`cell_head_ridge_statistics.rs` blob `a3d645dfff94dfd3acac55b61045c5a71d536cca` | 通过 GitHub 读完整文件；确认 full-parent equality、256-row total、prior once、fit-only timing 和 DENY_ALL |
| 后续 shared-head 研究树 | `e82bf2fd860385d5ec6f52e61a7fc568a2372c8f` | 本地只读检查分拆后的 data moments、action-only profile、solver 与 edge-selection 代码 |
| Native Q24 profile 源码 | `577634d402e8bed8c7e67c8d07b99b80752bb16f`，`codex-rs/hepta-neuron/src/cell_head.rs` | 规则为完整整数点积加 bias，再作一次 signed toward-zero divide Q；本轮只模拟该数值规则 |
| 既有长期二次状态推导 | `fe857308613be1b29d3c215c8ec4803477a7f65f` | 固定初始 prior、完整信息状态与条件撤回的数学起点 |

源码入口：[PR #7976](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7976)、[其 statistics 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/823068b0623b7a91e9ae1d804aaab4676911ac3e/codex-rs/hepta-neuron/src/cell_head_ridge_statistics.rs)、[Q24 evaluator](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/577634d402e8bed8c7e67c8d07b99b80752bb16f/codex-rs/hepta-neuron/src/cell_head.rs)。

此次审查未发现可证实的 prior-once/transactional-merge 缺陷。下面揭示的是未来累计 profile 若只保存舍入均值会出现的错误，不是声称当前 V1 已经实现了该错误流程。

## 3. 保留残差的精确更新式

设 Q=2^24，实际特征与 one-hot 目标的整数矩阵分别为 Xr、Yr。实际权重 Wr 的实数值为 Wr/Q。bias 是特征中显式的 Q 坐标。初始 prior Pr 固定，ridge λ=L/Q 固定。使用 Q48 整数信息状态：

\[
A=\sum X_r^T X_r+LQI,\qquad
B=\sum X_r^T Y_r+LP_r.
\]

对应的未量化最优参数以 raw-Q24 单位表示为：

\[
W_r^*=Q A^{-1}B.
\]

令已发布的真实整数参数为 Ŵr，定义整数残差：

\[
R=QB-A\widehat W_r.
\]

这个定义对任意实际 Ŵr 成立；既可包含舍入误差，也可包含前一次 FP64 求解误差。新数据贡献 ΔA、ΔB 后，保持累计目标的修正必须满足：

\[
(A+\Delta A)\Delta W_r
=R+Q\Delta B-\Delta A\widehat W_r.
\]

因此 Ŵr+ΔWr 恰好等于新累计问题的 Q(A+ΔA)^(-1)(B+ΔB)。量化的是这个**最终绝对权重**，然后重新计算 Rnew=Q Bnew−Anew Ŵr,new。保存 A/B 即足以恢复它；保存 A/Ŵr/R 是等价的信息表达，前提是合法构造与完整性都得到保证。本参考同时保存两种表达，用于每轮独立相等性检查。

若丢掉 R 并把 A Ŵr 当作 QB，就把之前的舍入/求解误差写成了新的目标。完整 precision matrix 也无法单独补回这个缺失的线性项。它与把完整历史 metric 重设为 scalar λI 是两个不同的问题。

还需要避免一个细小但确定的舍入陷阱。Rust `round()` 的 half ties away from zero 不满足跨零点的整数平移不变性：

\[
\operatorname{round}(1-1/2)=1,\qquad
1+\operatorname{round}(-1/2)=0.
\]

所以应先得到最终 raw 权重，再按约定舍入；不能在未说明不同量化目标的情况下把已舍入的增量直接加到旧权重上。

## 4. 64 epoch 的精确结果与 native-rule 边界

`epoch_q24_residual.py` 使用 3 个特征（包含 bias）、2 个 one-hot 输出，每 epoch 8 行，累计 512 行；初始 prior 非零，λ=3/8。64 轮中，每一轮都重新从全部实际 fixture 行建立 A/B，与残差更新逐项比较。

| 检查 | 实际结果 |
| --- | --- |
| 保留 R 的新解与全量重新求解 | 64/64 轮精确 Fraction 相等 |
| 保留 A 和舍入均值、丢掉 R | 61/64 轮与正确 Q24 参数不同 |
| 最大参数差 | 2 raw Q24，即 2/2^24；没有据此声称任务能力下降 |
| 非法语义、重复事件、超过 batch 上限、缺 one-hot 标签 | 4 项拒绝，完整状态 fingerprint 不变 |
| 半格点绝对舍入与增量舍入 | 确认 1 对 0 的反例 |
| 本次记录的控制耗时 | 0.292466 秒 wall / 0.291895 秒 process CPU，含每轮完整回放检查 |

对实际 dot/truncate 规则，每轮还重新遍历保留的 fixture 行，计算 affine loss 与整数输出 loss 的真实差值。没有把统计矩阵假装成可免费恢复所有逐行截断尾项。

对相同固定数据和 one-hot 目标，若一个比较 head 的成功输出落在 [-8Q,8Q]，则 native residual 的绝对实数值最多为 9；affine 与 native 输出之差小于 1/Q。因此每个输出的平方误差差值不超过 18/Q+1/Q²。共有 n 行、k 个输出时，统一尾界为：

\[
E=nk(18/Q+1/Q^2).
\]

令候选 affine gap 为 g，实际候选的两个 loss 差值绝对量为 e，则相对**同一固定特征与目标上成功且满足这些数值界的 head 比较类**，native objective gap 至多 g+e+E。prior penalty 在两个目标之间保持相同，故尾界只来自预测 loss。

参考每轮用完成平方精确计算 g，并检查 e≤E。这个界与既有 Q24 桥的方向一致，但没有把现有 native 实现的 shape、行上限或来源资格扩大到 512 行。Python 的任意精度整数也没有证明任何扩容后的 i128 中间值安全。

## 5. 小规模求解预算比较：先区分统计复用与求解器

`epoch_solver_budget.py` 用 4 个预先固定的种子，每个 16 epoch × 32 行、17 个固定 dyadic 特征、4 个动作输出，以及独立冻结的 512 行 holdout。训练按一个输入坐标排序，形成非 IID 的时间分块；所有方法的 feature/label semantics、零初始 prior、SUM ridge λ=1 相同。

审阅发现，原四方法比较中只有直接求解保留 Gram/RHS，而两种迭代法每步都重新遍历原始数据。这样把**累计统计的复用收益**混入了**直接求解与梯度迭代的差别**。本次实际修改脚本，加入第五个基线：与两个直接法共用同样的累计整数 Gram/RHS，再对相同二次目标做加速梯度。原收据 `EPOCH_SOLVER_BUDGET.json` 与对应源码 `epoch_solver_budget_v1.py` 保留；新结果写入 `EPOCH_SOLVER_BUDGET_WITH_MOMENT_GRADIENT.json`。对照复跑确认，原四种方法的全部 256 个 epoch 发布结果、训练/holdout 指标和预算计数保持相同，时间单独记录。

Adam 的学习率只通过一个独立校准流的最终训练目标从 0.01/0.03/0.1 选择，结果为 0.03；holdout 不参与选择或停止。两个加速梯度方法均获得免费的精确 Hessian 谱界，这一额外信息明确有利于它们。所有迭代法跨 epoch 保留 **FP64 主参数**，Adam 还保留一、二阶状态与步数；Q24 仅用于发布和评价。这不是只靠 Q24 checkpoint 冷恢复优化器的实验。

每 epoch 的优化主乘法代理预算上限为 250,000。累计 moments 每轮统一计入 `32×17² + 32×17×4 = 11,424` 次乘法；moments 加速梯度每步代理为 `17²×4 + 16×17×4 = 2,244`，因此每轮可执行 106 步，共 249,288。原始数据加速梯度在最后一轮每步代理为 70,720，只能执行 3 步。两者都遵守同一个上限，但使用的预算、数据访问次数和 wall time 并不相同。

该口径不计加法、除法、开方、分配或共同评价，因此不叫总运算预算，也不叫等 wall-clock 预算。LAPACK 采用保守的传统 dense-solve 工作估计，不声称测得了供应商指令数。直接 Cholesky/LAPACK 每轮代理分别为 13,328/24,718，没有为用尽上限而重复求解。每个方法的 wall/CPU 记录另外包含输入检查/转换、全部更新、Q24 冻结、累计训练评价及 holdout 评价。

下表全部来自加入强基线后的同一次新运行；耗时是四个预先固定种子各一次测量的中位数。

| 方法 | 16 epoch 总 wall time 中位数 | 最后累计 affine objective gap 范围 | holdout 平均 MSE | holdout 平均准确率 |
| --- | ---: | ---: | ---: | ---: |
| 累计 moments + 显式 Python Cholesky | 10.189 ms | 3.61e-12–5.40e-12 | 0.0885754 | 88.4766% |
| 累计 moments + NumPy/LAPACK 求解 | 3.445 ms | 3.61e-12–5.40e-12 | 0.0885754 | 88.4766% |
| **累计 moments + 加速梯度，免费精确谱界** | 10.477 ms | **3.50e-6–1.29e-5** | 0.0885750 | **88.4766%** |
| 重新访问原数据的加速梯度，免费精确谱界 | 4.488 ms | 0.5540–0.8133 | 0.0884937 | 88.3789% |
| 重新访问原数据的 Adam，独立校准 lr=0.03 | 5.313 ms | 0.9004–1.3766 | 0.0890535 | 88.3789% |

显式 Cholesky 与 LAPACK 在全部 4×16 个发布点的 Q24 参数 digest 相同。共享累计统计后，梯度法的最终训练 gap 也缩小到约 10^-5 及以下，四个种子的最终 holdout 准确率逐一与直接法相同。直接法仍更接近这个小型二次训练目标的精确最优值，并且在本代理下用更少主乘法；原表中全部差距却不能归因于去掉梯度。这个结果也不证明同样的优势会延伸到需要更新表示的深层网络。

原始数据加速梯度的 holdout MSE 在这个有限试验中略低于其他方法。准确率差只有约 0.1 个百分点；以上微小差异没有统计显著性或真实任务收益资格。这个小实验也没有统计功效足够的 timing 重复，毫秒数只是本次观测。显式 Cholesky 与编译的 LAPACK 执行相同数学任务，后端却改变耗时排序，说明不能把算法标签直接当作系统加速证据。

独立审阅还修正了 `freeze()` 的范围检查顺序：先把巨大有限浮点数 cast 到 `int64`，可能得到 `INT64_MIN`，随后 `np.abs(INT64_MIN)` 溢出为负数，导致 ±1e12 这样明显越界的参数被接收。现改为在浮点舍入结果上检查 ±8Q，再转换；`FREEZE_RANGE_REVIEW.json` 记录越界、边界、NaN 与 Inf 的 6 组 before/after 对照。原固定 fixture 未进入这条错误路径，数值结果未改变。这是 Python 参考的输入域检查修复，不是声称 native Rust 存在同一问题。

采集、授权、真实 encoder、网络、存盘与恢复的成本在这份参考中不存在，生产结论必须把它们计入。本次没有测 HIA，也没有证明系统级训练加速。参考总计含校准/正确性 oracle 的新运行约 0.189 秒 wall / 0.189 秒 process CPU；它仅比较固定线性 readout 的求解方式，不能写成完整神经网络 BP 已被替换。

## 6. 接入生产前仍需完成的具体事项

1. 定义与当前 readout generation 分开的固定 feature/target/initial-prior 身份；不能删除 V1 的 full-parent 检查后直接复用旧统计。
2. 由真实授权 owner 产生训练样本和有效事件身份，持久维护成员关系、重放拒绝和撤回；本原型的字符串 ID 与 fingerprint 都没有这种权限。
3. 为累计行数、数值位宽、Gram/RHS/残差中间值和资源设定上限，使用 checked arithmetic 和原子提交；继续保留明确的失败状态。
4. 在真正 native owner 与部署格式中验证每轮发版、冷恢复、统计与参数读回、旧能力保持和 tail；本轮 Python 结果不补记为 native 测试通过。
5. 用真实独立 A→B 新任务收益及完整成本判断采用。训练 gap、数据个数、Cell 个数、参数更新次数都不构成 learning reward。

## 复现与收据

```sh
python3 qualification/decentralized_training_20261202_48de/neuron/epoch_q24_residual.py --output /tmp/epoch-q24-residual-recheck.json
python3 qualification/decentralized_training_20261202_48de/neuron/epoch_solver_budget.py --output /tmp/epoch-solver-budget-recheck.json
python3 qualification/decentralized_training_20261202_48de/neuron/review_solver_controls.py --output /tmp/epoch-solver-controls-recheck.json
```

完整每轮数值、平台、脚本 SHA-256、时间口径与能力边界保存在 `EPOCH_Q24_RESIDUAL.json` 和新比较收据 `EPOCH_SOLVER_BUDGET_WITH_MOMENT_GRADIENT.json`。原四方法收据 `EPOCH_SOLVER_BUDGET.json` 保留，`BEFORE_AFTER_COMPARISON.json` 列出修订前后来源 hash、256 项不变结果及新表汇总。`FREEZE_RANGE_REVIEW.json` 记录首次范围检查修复，`SOLVER_REVIEW_CONTROLS.json` 及可执行的 `review_solver_controls.py` 进一步用 Python 整数舍入作独立参考，重验 6 组范围控制、64 个 dyadic 梯度等式、256 个保留结果与预算公式。收据中的时间会随主机变化，数学相等性、固定种子的预测和参数 digest 可独立复核。
