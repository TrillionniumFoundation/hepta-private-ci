# 实际 HCSN 混合输入轨迹、编辑容量与七类细胞的开发含义

研究日期：2026-12-30（America/New_York）。固定主仓库提交：`8de88fd39f823b7707b6906dbe7892b8855b20dd`。

本目录将此前有限字母表理论中尚未执行的 HCSN 参数实例，落实为真实单层 Torch 模型的混合输入实验。6 项测试全部通过，0 failures / errors / skips。运行通过 HeptaRuntime 的 ROG CPU 执行，使用现有 Python 环境，没有安装或修改依赖、生产模型、HIA provider 或 CellKernel。

## 1. 取得的结果

| 观察 | 本轮实际结果 | 支持的结论 |
| --- | --- | --- |
| 逐符号真实系数与实际前向 | 两种 d=2 模型，逐模型穷举二符号长度 1–7 的 254 个词，并加 16 条 256-token 混合词 | 完整 boundary/readiness 状态差最大 0；hidden 差最大 1.1102230246251565e-16；head 差最大 2.7755575615628914e-17 |
| 恒定输入保护负例 | 两个恒定输入各重复 256 次，编辑方向 `(1,-1)` 的投影影响均为 0；词 `[1,0]` 第二步变为 -0.0642812526330867 | 分别通过恒定输入保护不保证切换输入后保持 |
| 共同保护的容量耗尽 | 将实际算出的 F64 系数当作精确二进制有理数，状态可达秩 5，增广特征秩 3，head 可编辑维数 0 | 该固定矩阵模型中没有满足全部共同保护约束的非零线性 head 编辑 |
| 对称结构的非零保护编辑 | 特征秩 2，可编辑维数 1；实际编辑 `(1/32,-1/32)`，bias 不变 | 声明的有限混合保护词上实际最大漂移 2.7755575615628914e-17；保护字母表外输入 `(1/2,-1/2)` 产生 0.03125 的变化 |
| 完整状态的接续 | 在 128-token 混合词的第 37 步保存 boundary 与 readiness 的十六进制浮点字符串，再恢复 | 同一进程序列化后，后缀 hidden 和最终状态逐位相等；没有把它报告为生产崩溃恢复 |
| 索引和表示负控 | 错用更新前状态的 hidden 差 0.36214866060958784；错用另一符号的输出映射差 0.75 | 必须保留更新后输出索引和符号对应的残差输入，单一共享 shape 不足以识别语义 |

实际运行计数：40 次 Torch forward，23,309 个 Torch token steps，11,268 个独立矩阵参考 token steps，16 次精确可达空间转移像。测试日志记载 6 项测试用时 0.097 秒；含导入与封包恢复的 runner 用时 1.018343 秒，进程 CPU 时间 0.846944 秒，Linux 峰值 RSS 为 235,528 KiB。CPU affinity 为一个核，cgroup `cpu.max=100000 100000`、`memory.max=2147483648`。时间口径不包括 provider 排队、启动、传输和最终收集。

## 2. 冻结的实际模型

源码从固定主线通过 GitHub 插件取得。`upstream/model.py` 的 Git blob 为 `36f6c71d0b01cfab16bb28f2d6e22041587444cd`，SHA-256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`；`upstream/config.py` 的 Git blob 为 `2d8cece354840fc1aa952d3d54ea67e97fe9d892`。全部模型参数、初态和实际算出的矩阵以精确 binary64 hex 保存于 `evidence/local_rog_v1/fixtures.json`。

共同参数是：宽度 2、一个 block、输入投影和 out 均为单位矩阵、drive 两行均为 `(1/2,1/2)`、drive bias 为 0、gate 为 1/2、残差系数为 1、`rms_eps=7/16`、`dt_min=.05`、`dt_max=1`。字母表为 `(0,0)` 与 `(3/4,3/4)`。初态取零输入对应的相同两通道 steady / equilibrium。

负例的 time 两行为 `(-1/2,-1/2)`、`(1/2,1/2)`，bias 为 `(3/4,-3/4)`。零输入在平衡态保持两通道相等；另一个恒定输入使两个 time 前激活同时为零，也保持相等。切换回零输入时，两个 duration 不同，暴露此前恒定输入检查没有覆盖的动态差异。

正例将 time 两行都设为 `(-1/2,-1/2)`、bias 均为 `3/4`，使两个通道在受保护字母表上保有相同递推和相同残差输入。输出差分方向因此留出一个可编辑自由度。保护集外输入的两坐标不同，能够沿该方向产生非零变化。这是显式结构与输入范围形成的容量，不是随机初始化获得通用能力。

## 3. 对应的推导与算术范围

对一个固定 block，令完整增广状态 `s=(b,a,1)`。每个已声明输入符号 u 对应真实 `affine_coefficients` 给出的 `A_u`，以及由当前 gate、out、输入残差组成的 `C_u`。先更新状态，再读出：

\[
s_t=A_{u_t}s_{t-1},\qquad z_t=C_{u_t}A_{u_t}s_{t-1}.
\]

设 `V=span{A_w s_0 : w 是任意有限输入词}`。它是包含初态的最小共同不变空间；不断把已接纳基向量作用于每个 `A_u`，每接纳一个线性独立像，维数至少增加一。这里状态维数为 5，算法至多接纳 5 个基向量。若 `Q` 是该空间的一组基，则共同保护特征由

\[
F=[C_uA_uQ]_{u\in U}
\]

张成。固定 body 的线性 head 编辑 `ΔD` 对所有输入词的读出相同，当且仅当 `ΔD F=0`。充分性来自所有前缀状态都在 `V`；必要性来自保护条件消去所有可达前缀及其线性张成。每个输出行的无约束编辑维数为 `p-rank(F)`，其中 `p=d+1`。如果所要求的新目标特征本身属于受保护特征空间，则要求它非零改变与保持条件矛盾。

本轮严格区分两个计算层次：

- `exact_spaces` 以 `Fraction` 把捕获的 F64 矩阵与初态视作精确有理数，进行精确判零与有限闭包计算；这不把 exp/sigmoid 等超越函数变成精确值。
- 实际 Torch 以逐操作 FP64 舍入执行，在声明的有限词集合上与独立 NumPy 矩阵轨迹比较。数值容差通过不等于无限时浮点严格保护。正例实际 head 的最大漂移非零，报告保留了该值。

参考独立性也有明确边界：`compile_maps` 调用同一个上游 `affine_coefficients` 与 normalization；独立的是 NumPy 矩阵递推和输出重构，通道、系数公式和超越函数没有第二套独立 oracle。因此，本实验可以检查状态组合、混合输入和输出索引，不能发现双方共用的系数函数内部错误，也没有重新证明其连续物理模型。

多层 HCSN 的后一层输入依赖前一层状态，一般不能继续按原始离散符号使用相同的固定 `A_u/C_u`。编辑 body、改变 encoder、策略因新 head 改变而生成不同未来输入、动态路由或未声明符号，也不属于本次固定外生词证明。

## 4. 七类细胞的直接开发含义

1. **Prediction / Memory**：checkpoint 必须保存完整 readiness 与 boundary；延迟序列和输入切换应进入验收，不能只测单帧或恒定输入。
2. **Learning**：编辑门应使用跨输入的共同保护空间，返回剩余可编辑维数、目标可达性和实际存储后漂移。满秩时必须报告容量冲突，而不是悄悄放松旧能力保护。
3. **Control / Perception**：输入表示版本、符号语义、动作条件和输出索引必须绑定。相同向量长度不代表相同状态或语义；router 改变输入分布后，旧保护依据需要重新核对。
4. **Verification**：将恒定输入通过、混合词保持、独立新任务效用分开计量。负例应长期保留为回归，不能用平均成功率掩盖明确破坏的历史能力。
5. **Action**：这里的 head 变化只是一项数值读出变化；真实动作仍由现有执行 owner 授权，并须独立验证环境结果。

容量冲突可以成为新增 cell 或子空间的触发条件，但新增 cell 是否解决冲突仍取决于其表示、路由和聚合是否隔离了冲突约束，以及收益是否覆盖通信、状态存储和恢复成本。这个结果不决定必须七种细胞，也没有证明自发形成新任务能力或 RSI。

## 5. HIA 当前能力与剩余阻塞

本轮 live describe/read 仍返回 catalog `e2f7a237…`、manifest `e9525cc9…`、backend `18cdaa12…`。完整原件为 `LIVE_HIA_MANIFEST.json`。selected compiler 的 owner 为 `hosted-python`，`whole_worker_self_hosted=false`、`whole_native_delivery_qualified=false`。默认独立 native refinement 只接纳 unsigned scalar acyclic entry、最多 64 operations，不接 borrowed 或 foreign entry；额外 scalar-call profile 允许有限无环函数调用，仍不接 resources/foreign。

因此，本次没有将此 5-state 矩阵循环包装成已资格的 HIA CellKernel。完整 borrowed-state、bounded-loop 和状态字节布局的独立 refinement 仍是明确开发项；增加测试时长或直接扩大数字上限不会自动补齐这些义务。

## 6. 计算路径和原始证据

优先使用已安装 HeptaRuntime `hepta-compute`。readiness 观察到 Colab 三个账号 CPU 可用，Kaggle 三个账号返回 HTTP_ERROR。固定 Colab/qiqian 原请求 `cell-rsi-15a3-mixed-hcsn-20261230-v1` 的计划成功，但分配返回 `ALLOCATION_NOT_CONFIRMED`。随后同请求只读 inspect 仍为 `RECONCILIATION_REQUIRED`，runtime allocation 尝试 1 次，kernel submit 尝试 0 次。没有换账户重发、清除未知任务或占用已有 runtime。

独立 ROG CPU fallback 执行了完全相同的冻结 payload，job `1a2c5d1795b-49c7-1e92a`，退出码 0；source before/after 一致。`PROTOCOL.json` 中保留原计划的 Colab resource，实际运行位置以 `execution_environment.json` 为准，不能据此声称云执行成功。

主要文件：

- `experiment.py`：六项实际模型与容量检验；`upstream/` 为固定主线原件。
- `PROTOCOL.json`、`SOURCE_FREEZE.json`：运行前冻结的范围、阈值、源码与 payload 身份。
- `payload.py`：自包含复现入口；在新输出目录执行 `python -B /path/to/payload.py`，需要 CPU Torch 与 NumPy。
- `evidence/local_rog_v1/result.json`：完整结果，SHA-256 `1776194af3c503621ef6e39f1ae5c06b78666f69d169c08f5302c1e816b67a5d`。
- `evidence/local_rog_v1/test_log.txt`：原始逐测试日志。
- `evidence/local_rog_v1/fixtures.json`：所有实际参数、初态、A/C 矩阵的精确浮点字节表示。
- `evidence/local_rog_v1/execution_environment.json`：实际执行位置和资源限制。

所有四个结果文件已通过 HeptaRuntime 完整读取、取得版本和 SHA-256，并在当前工作区逐字节核验。私有的 process/cloud 回执另存 `evidence/transfer_and_process.private.json`；发布审计时应保留其必要的公共状态摘要，避免将内部路径和账号记录当成科学结果。
