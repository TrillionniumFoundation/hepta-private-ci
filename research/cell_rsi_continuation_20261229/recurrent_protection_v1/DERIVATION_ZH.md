# 固定输入 HCSN 续行的可观察空间与受保护 head 编辑

本阶段新增一个窄参考检查：从已有单层 HCSN 的完整状态生成 head 特征，区分保留第一步输出与保留所有同输入续行。它使用现有 input_conditioned_frozen_erlang_v1 模型。完整资格要求 8 项 NumPy/SciPy 检查和 4 项实际 Torch 模型检查；本推导文稿不宣告检查已经通过。

主线 7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c 已有 shared_capture_joint_v1 的图像/视频 owner 真实提交后崩溃与 fresh 进程恢复，其中 30 次模型前向、0 次训练更新，不回答参数修改后的未来输出保留。本工作不重复 sequential_preserved_edit_20261227 与 temporal_target_edit_20261227 已有的有限轨迹重放、状态依赖特征和回滚验证。

## 1. 绑定实际过程

SOURCE_FREEZE_V1.json 绑定三份核心原源码及两个包初始化文件：

- tools/hcsn/direct_stem_20261227/upstream/model.py：HCSNBlock、affine_coefficients、HCSNStem。
- tools/hcsn/direct_stem_20261227/upstream/config.py：实际配置。
- tools/hcsn/direct_stem_20261227/qualification_reference.py：已有标量 channel、独立 RK4 和 protected_head_candidate。

限定一个 block、恒定输入、冻结 drive/time/gate/out 参数、完整初始 boundary 与 readiness，且只修改下游线性 head。实际测试实例化原 HCSNStem，令 input projection 为恒等映射；不把缓存特征冒充模型前向。

本层速率依赖输入，不依赖本层上一时刻 boundary。这是固定输入后可以使用仿射递推的前提。它不等同于 raw-theta HX、Brownian reset 计数、移动隐式单细胞或 TemporalV2 Q61。多层、变化输入及 drive/time/gate/out 修改必须拒绝，不能继承本门结论。

## 2. 完整状态与真实 head 特征

固定输入经过原 RMS 归一化与冻结线性层后，各通道的 call、put、hit、duration、gate 固定。令通道数为 d，β=3/4，ρ=1/2，λ_j=ρ+hit_j。一个 token 内的实际连续方程为

\[
\dot b_j=-\beta b_j+\frac{\beta}{16}(3\,call_j+9\,put_j)
+\frac{\beta}{4}\,hit_j\,a_j,\qquad
\dot a_j=\rho-\lambda_j a_j.
\]

各通道 duration τ_j 可不同。参考将该通道的两行方程乘 τ_j，在归一化 token 区间积分；这不把不同 duration 重新解释为一个共同物理时钟。

取增广状态

\[
s_t=(b_t,a_t,1)^\mathsf T\in\mathbb R^N,\quad N=2d+1.
\]

构造生成矩阵 G 与 A=exp(G)，得到 s_t=A^t s_0。reference.py 使用 SciPy 矩阵指数，不调用原三角仿射系数或 scan。实际 block 输出为

\[
h_t=x+\gamma\{W_o[6g\odot(b_t-3/8)]+b_o\},
\qquad z_t=(h_t,1)^\mathsf T=C A^t s_0.
\]

C 完全来自实际 out/gate/输入/残差参数。实现返回 G、A、C、s_0 和前 N 个增广 head 键。初始状态指第一 token 之前，保护从 t=1 开始；readiness 不得删除，也不能从 head 输出重建。

## 3. 实数域有限闭包定理

设新旧 head 差值为 ΔD=[ΔW Δb]，令

\[
K=\begin{bmatrix}
(CAs_0)^\mathsf T\\
(CA^2s_0)^\mathsf T\\
\vdots\\
(CA^Ns_0)^\mathsf T
\end{bmatrix}.
\]

在上述固定过程的**实数算术**下，全部整数 t≥1 的新旧 head 输出相等，当且仅当 KΔDᵀ=0。

必要性由前 N 个时刻得到。充分性用 Cayley–Hamilton 定理：若 A 的特征多项式为 p(u)=u^N+Σ_{j=0}^{N-1}c_j u^j，则

\[
A^t=-\sum_{j=0}^{N-1}c_j A^{t-N+j}\quad(t\ge N+1).
\]

右侧只有已经保护的较早时刻，归纳即得结论。实现不计算病态的特征多项式，只生成有限键并检查存储后的差值。

如果 K 的精确秩为 d+1，唯一允许的 head 编辑是 ΔD=0。若秩为 r<d+1，每个 head 输出留下 d+1-r 维线性自由度；新目标特征若处于已保护行空间，非零输出变化仍不可达。候选继续由原 protected_head_candidate 生成，这不是新的 head 求解算法。这里新增的是由完整递归过程构建保护空间和刻画其容量。

## 4. 冻结的反例与正例

| 检查 | 操作 | 结论范围 |
| --- | --- | --- |
| 单锚点反例 | 保护第一步特征，要求第二步 head 改变 0.03125 | 有限锚点合同可通过而后续输出偏移；不表示原有限合同自身有错 |
| 容量耗尽 | 4 维 block 的前 9 个续行键全保护 | 数值满秩的五维增广 head 空间应拒绝非零目标，不偷删小奇异值 |
| 低秩正例 | out 权重为精确 dyadic 外积，目标来自另一输入 | 可保留非零方向，对旧输入实际检查 256 token，并报告实际目标变化 |
| 完整状态 | 保留 b，把 readiness 换回默认值 | 只存 boundary 或 head 不足以恢复原续行 |

低秩 out 权重由二进制有限分数构造，避免把普通十进制舍入外积误称为精确秩一。实际浮点乘法与 binary32 head 存储仍有误差，照常验收。

head 编辑不回写本模型 b/readiness；反例变化的是未来读出，不能描述成快态动力学不稳定。

## 5. 数值门与身份边界

实数定理没有容差。实现使用 binary64 矩阵指数、乘法和 SVD；原候选存储为 binary32，验收的是存储后实际差值。数值秩、9 个键残差和 256 步重放均不能证明无限时严格相等，报告固定返回 unbounded_float_protection_established=false。

近重根、极慢模态或微小奇异值可能使有限前缀病态。本协议没有区间误差包络；数值满秩不是整个参数域的精确秩证明。保留误差阈值 2e-5、目标误差阈值 2e-4、独立快态/特征核对阈值 2e-12 均在云执行前固定。

输入要求原生 binary64 ndarray、有限值及准确形状；宽度最多 8、续行最多 256，拒绝无界迭代器、变化输入、多层、反馈编辑、错误源码和旧续行身份。身份包含完整参数、固定输入、b/readiness、duration 配置、profile 和依赖源码身份。

assess_delta 是只读研究检查，不是授权或防篡改边界。生产采用仍须现有 owner 绑定真实 head 前版本、候选字节、写入 generation、任务/保留集与回滚。本轮不实现该接线。

## 6. 独立核验与完整费用口径

三条路径分别是矩阵指数、已有标量 RK4、原 Torch HCSNStem。前两条共享已有 channel 标量定义，但积分算法不同；Torch 使用原向量化 channel、三角仿射系数、scan 和真实 head，不能用两次缓存乘法替代。

完整资格必须 12 项、0 skip。中断前只观察到两次开发阶段 8 项通过，原临时文件随后不可读，不能为恢复源或 Torch 路径背书；RECOVERY_HISTORY.json 保留这一事实及失败记录。恢复源重新冻结、重新执行，不混入旧 39、15、5040 等历史计数。

费用包括模型构造、候选求解、被拒候选、参考积分、新旧前向与核验。计数只覆盖声明的显式操作，不冒称精确矩阵指数或 BLAS 总 FLOP；entry/test 时间不含解释器启动、最终报告写盘、云运输和发布，需外层回执补齐。没有私有数据读取、优化器更新、native HIA 或 live 参数安装。

对七族计划的作用：Memory 提供完整快态；Learning 候选声明受保护的输入/过程范围；Verification 检验存储后候选与独立续行；Control 遇到容量耗尽时拒绝或选择另一个经过任务评估的表示，不暗中放宽保护条件。变化输入、多层和学习反馈仍需各自的新推导及实验。
