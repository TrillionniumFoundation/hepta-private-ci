# HCSN 头部直接赋权、编辑约束与 HIA 原生读出

本实验把一次编辑拆为可达性、受限步长和读出复核三个步骤。改动位于固定 HCSN 表征之后。保护集只能约束指定的键，增加两个保护键后，另两个观察点中的最大偏移反而从 0.002972 增至 0.003283。

## 跨仓审阅与复用边界

| 固定源 | 代码与结论 |
|---|---|
| [Hepta 的 HIA 原生接口](https://github.com/TrillionniumFoundation/Hepta/blob/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc/hepta/hia_core_api.py) | 同一提交的 hia_agent_assembly、hia_program_runtime、hia_program_native、hia_native_byte_abi 负责 Core 汇编、标量解释、直接发射 x86-64 和借用缓冲区 ABI。本次从该版所需源文件实际编译、链接和调用两个新核。 |
| [hepta-runtime 的 HIA 前端](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/hia/authoring/public_hia_service_current/hepta/hia_agent_assembly.py) | 另用该版前端复核 v8 准入核与 v9 点积核的 canonical Core，所得 SHA-256 与上述 Hepta 前端相同。两者共享实现血缘。 |
| [现有 HIA Q24 插值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/tools/hcsn/foundation_20261227/hia/q24_lerp.hepta) | 沿用仓库固定 ELF 做有符号差分的幅值插值。另有 [两状态仿射递推](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/hia_renewal/README.md) 的历史 6,144 步记录。它单独验证已给定系数序列下的状态递推。 |
| [PFT 边界控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/CONTROL_REACHABILITY.zh-CN.md) | 线性增广状态需先验证目标修正在控制算子值域内，再选择最小能量路径。这里固定隐藏表示和旧权重，只保留可写头部空间。 |
| [共享参数场后续研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/35d3c729b985037bdf7ddd71f49537a34dac9758/research/pft_boundary_solver_20261214/continuation_20261227_c1ae/RESEARCH_REPORT_ZH.md) | 跨参与者合并须有共同坐标、先验与观测来源。公开研究也包含带标签、迭代和多机拟合，不能计为本次直接赋权结果。 |
| [Agentd 接口审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26fb5e56808b5b09b979ea07ccf151048644f47a/research/pft_boundary_solver_20261214/continuation_20261227_ed55cd/agentd_integration_v1/INTEGRATION_ROUTE_ZH.md) | 该版本的共享终端运行时有生命周期和预算检查，传统 Q24 端口有维数限制。更宽的隐藏表示及本次直接读出还需匹配 owner、模型代次、授权及取消语义。 |

## 直接编程与可达性

对每个头使用行权重矩阵 $W$，将偏置并入最后一列，在键向量尾部附 1。$X$ 是要编辑的键，$Y$ 是指定的数值答案，$P$ 是需保护的键。目标为

$$
X\Delta^\top=Y-XW^\top,\qquad P\Delta^\top=0.
$$

取 $V$ 的行为空间 $\operatorname{row}(P)$ 的标准正交基，令 $A=X-(XV^\top)V$，通过薄 SVD 构造 $\Delta^\top=A^\dagger(Y-XW^\top)$。在精确算术中，若目标可达，该解在保护空间的正交补内且具有最小 Frobenius 范数。若 $P$ 满列秩，非零改动不可达。实现按 $X$ 的尺度剔除投影后的微小奇异值，对实际 Float32 结果复核编辑和保护残差。阈值导致的近似失败也会拒绝。原始目标由调用者提供，算法不从一个答案识别未知历史权重。

把编辑时间和 HCSN 事件时间分开。给出候选方向 $D$，定义残差 $R=Y-XW^\top$ 和响应 $S=XD^\top$。使用参数场边界控制的确定性单步特例，在固定方向优化终端误差及编辑成本

$$
J(t)=\|R-tS\|_F^2+\lambda t^2\|D\|_F^2.
$$

分母为正时，先取 $t_0=\langle S,R\rangle/(\|S\|_F^2+\lambda\|D\|_F^2)$。将其限制在从零到下式的区间，并向下取到 Q24 网格。

$$
\min\left\{c(1-r),\ B/\|D\|_F,\ \epsilon/\max|PD^\top|\right\}.
$$

零分母的约束不限制步长，目标曲率为零时拒绝。$B$ 为权重改变量上限，$\epsilon$ 为保护读出偏移上限，$c,r$ 是调用方指定的可信度与风险控制数值。这两个数在本实验里是固定的试验输入，没有校准为真实概率。实际舍入后的候选须同时通过步长预算、保护集和 $J$ 严格下降，失败则折半至通过或返回旧权重副本。这个局部准入只解决线性头一次改动，没有解完整的随机递归价值问题，也没有在 Agentd 发布模型。

## HIA 数值语义

- 新增 v8 标量核 q24_admission，计算 $\lfloor c_q(Q-r_q)/Q\rfloor$，$Q=2^{24}$。输入在 $[0,Q]$，乘积不超过 $2^{48}$。常规 NativeGate 通过已有 q24_lerp 核完成相同运算，CompiledGate 实际执行新增核。
- 权重更新先按坐标把 $|D|$ 分为尾数和二次幂，尾数向下取成 Q24。已有 HIA 插值核计算从 0 到该幅值的增量，再恢复符号和指数。两次向下取整给尾数造成的误差小于 $2/Q$，另计宿主浮点变换与 Float32 写回误差。步长 0、1 直接复制对应端点。
- 新增 v9 q24_dot 接收交错排列的有符号 Q24 输入和权重。原生代码以小端双补码解释每个 64 位字，做 checked 乘法和累加，返回有符号 Q48 整数。宿主逐点检验输入形状、范围及 $\sum_i|x_iw_i|<2^{63}$，核验原生状态码和 Python 任意精度整数和。缓冲区上限为 1 MiB，即最多 65,536 对数据。单独将原始任意字节送入原生函数可能触发 trap，均应经过受检宿主接口。
- 矩阵分解、量化、打包、资格验证仍在 CPU Python/NumPy 侧。使用两个 HIA 原生算子与原有插值核并不能说明完整的稠密层、跨层控制和超越函数都已迁移。这里未测试加速比。

## 实测

详见 [数值记录](HIA_RESULTS.json)。6 项单元测试通过，标量解释器 15 个输入通过，1,027 次独立原生准入数值比较和 180 次原生有符号点积与整数公式一致，另有 3 个异常点积输入在调用原生代码前被拒绝。

**三档历史权重算术检查。** 固定文件来自 [历史三档 head_edit.npz](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification)。每档在旧、新头之间应用 9/16 插值，另产生 8 个独立数值向量测试读出。仅加载头权重，没有执行这些历史模型的主干。

| 历史模型 | 头尺寸含偏置 | 改动系数 | 插值最大误差 | 原生 Q24 读出相对浮点最大绝对误差 |
|---|---|---:|---:|---:|
| 0.1B | 4 × 1025 | 1,025 | 4.657e−10 | 6.145e−7 |
| 0.5B | 4 × 2049 | 2,049 | 2.328e−10 | 8.996e−7 |
| 1B | 4 × 2561 | 2,561 | 2.328e−10 | 9.965e−7 |

**0.1B 已存轨迹。** 使用[旧版会话的七个 hidden 及 ACT 头](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6f9c1d5adba582098378573a56cee66a112c15ec/research/hcsn_continuation_20261228/editing/results/pocket4_v1/results_0p1b)，目标为索引 3 的 ACT 第 0 坐标增加 1/32。两组步长上限均为 3/4。分别采用已有的两保护点方向和重新求解的四保护点方向。两者拟合单点的平方误差约下降 93.75%，这是人为限制比例后的预期现象。

| 保护索引 | HIA 实际增量 | HIA 保护点最大偏移 | 索引 5、6 浮点累计读出最大偏移 |
|---|---:|---:|---:|
| 0、1 | 0.02343789 | 3.59e−7 | 0.00297217 |
| 0、1、2、4 | 0.02343786 | 4.55e−7 | 0.00328294 |

后两点来自同一条轨迹，未参与这次求解或准入。增加保护点可以改善指定点保留，但未约束点的最大偏移在这次观察中上升约 10.5%。另按索引 3、2、4 依次编辑，每次保护先前编辑过的键，三个步骤上已保护键的最大单步原生偏移为 4.85e−7。该结果只说明内存中的局部连续编辑可运行，不能据此确认连续持久化、跨进程分布式采用或长期任务收益。

## 重跑

从 hepta-private-ci 根目录运行。基础测试需要 Linux x86-64、NumPy 与仓库内已有 HIA ELF。新增原生编译测试还需 GNU ld 和上表固定版本的 Hepta 检出目录，下面以相邻目录为例。第二条命令临时编译共享库并在退出后清理。

```bash
python -m tools.hcsn.renewal_evidence_20261228.test_plasticity
OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/../Hepta" python -m tools.hcsn.renewal_evidence_20261228.qualify_hia
```
