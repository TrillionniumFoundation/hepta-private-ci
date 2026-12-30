# 从 HCSN 表征到 Cell 动作的接口审计与实测

2026-12-30。核对了 [hepta-private-ci 的 32 份源文件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad)，文件清单在文末。这些路径在 `cd79f5edd17f6e50c24c00702c6d1b12644d28ad` 与 `d055b89b582a6d303f315ab3dfe557a8c530f313` 的读取内容一致。语言实现固定为 [Hepta 的 HIA Core v9](https://github.com/TrillionniumFoundation/Hepta/blob/809f3523b585a33f2229db941de052cce9b35be8/hepta/hia_program.py)。本文用公开代码与文档。Rust 接口结论来自源码，未运行 Rust 生产环境。本文独立运行的是 θ 记忆、参数场读出与 HIA 动作头实验。

**主要发现**　11 条单时刻探针不足以区分即时信号和时间记忆。构造误差仅约 5.55×10⁻¹⁷，换成两步轨迹后，81 个网格点仍有 32 个判错。增加两条改变历史而保持末次输入为零的探针，特征秩从 2 增至 3，网格变为 81/81 正确。接近决策边界时，Q16 又引入 8 次错误。按舍入误差界将其中 22 个低间隔案例送入独立 Q28 复核，44 个压力点全部答对。实验对象是手工指定的三维二元读出，未提供自然任务或设备上的泛化证明。

## 一、生产接口要求

### 1. 模型、神经元和细胞的边界

| 位置 | 已有语义 | 接入 HCSN 的检查 |
|---|---|---|
| `hepta-neuron/src/shared_encoder.rs` | 一次 driver 编码，多个 Cell 借用同一不可变向量，最多 4,096 个 Cell、4,096 个输入或输出特征 | 验证请求、编码器、generation、输入与输出摘要。禁止不同问题共用过期向量 |
| `hepta-infer-core/src/stem_feature_binding.rs` | 借用的共享 Stem 向量宽度 1–512，Q24 范围 ±8。引用包含 principal、scope、时效、撤销、权重、预处理与投影 | 宽表征先经明确版本的投影。测试跨主体、撤销、过期租约、错误投影和过期 generation 被拒 |
| `hepta-neuron/src/runtime_types.rs` | Neuron 输入宽度 1–512。配置绑定模型、权重、分词器、运行时、设备、归一化、校准与分布外检测 | 记录实际设备与资源。实验脚本生成的特征摘要只覆盖数值输入 |
| `hepta-neuron/src/cell_types.rs` | `drive_q24` 与 `prediction_q24` 等宽 1–256，整数绝对值不超过 8×2²⁴。候选有 Action、Abstain、SlowPath | 明确提案、预测和选择策略。保留完整合法集合，单独记录不确定性、分布外程度、截止时间、成本与结果 |
| `hepta-neuron/src/cell_kernel.rs` | `CellDefinitionV1<K>` 默认 Sparse，`CellKernelV1` 是封闭的 Rust trait | 外部数值模型先走编码器和读出边界。若引入新状态核，要在所属 crate 实现检查点、前沿校验、单步、重放与恢复 |
| `hepta-neuron/src/temporal_trace.rs` | V1 首步取 drive，此后以隐式欧拉更新并向零截断，序号连续、时间严格递增 | θ 指数模式和该检查点有不同语义。必须保留完整模式状态、时钟、重置约定与版本，禁止静默复用同形检查点 |

这些 crate 均位于 `codex-rs/`。共享编码器上限和 Neuron 可消费上限相差八倍。最容易误接的另一处是特征摘要。四种摘要均对 ASCII 域、长度和大端有符号 i64 数组的串接取 SHA-256。

| 用途 | 域 | 长度 |
|---|---|---|
| shared 输入 | `hepta.neuron.shared-encoder.input.q24.v1` | 大端 u64 |
| shared 输出 | `hepta.neuron.shared-encoder.feature.q24.v1` | 大端 u64 |
| Neuron 输入 | `hepta.neuron.input-features.q24.v1` | 大端 u64 |
| infer-core Stem 向量 | `hepta.inference.stem-feature-vector.v1` | 大端 u32 |

### 2. 分裂和分化的可检验要求

`hepta-neuron/src/cell_role.rs` 的 `bind_role` 已能把 V2 定义与执行核、范围、参数包、状态模式和评测画像绑定。它检查代际、Cell 身份、目标与评测所有者分离。按 `hepta-types/src/cell_role_gates/metric_kind.rs` 的标准画像，共有七族、十一角色、56 个指标。下表列出每个角色的全部指标含义，实际单位及取值域由类型定义决定。

| 族 | 角色 | 所需观测 |
|---|---|---|
| 感知 | Representation | 分布外、校准、缺失、漂移、延迟、内存 |
| 记忆 | MemoryRead | 召回覆盖、矛盾识别、新鲜度、拒答、来源 |
| 预测 | Predictor | NLL、Brier、多步误差、校准、分布外、世界版本兼容 |
| 控制 | Value | Bellman 残差、偏差、风险校准、成本预测、负迁移 |
| 控制 | Decision | 遗憾、选择倾向、覆盖率、拒答、任务成功 |
| 控制 | Planner | 计划有效性、违反约束、成本、时域、恢复 |
| 控制 | Router | 路由覆盖、负载均衡、延迟、资源成本、回退 |
| 行动 | ActionProposal | 模式有效性、前置条件有效性、效果分类、过期处理 |
| 核验 | Evaluator | 误接收、误拒绝、分布外检测、保留精度、回滚精度 |
| 学习 | Plasticity | 更新收益、保留、遗忘、回滚、资源成本 |
| 跨族 | Communication | 送达、排序、去重、过期、背压 |

新分裂用 `RoleSplitMetricAdmissionV1` 逐项绑定观测，旧 `RoleSplitAdmissionV1` 的字段面向 Plasticity。跨角色走 `CrossRoleExplicit`，显式选择 Copy、Partition、Revalidate、Reset 或 Custom 状态迁移，声明前置条件、损失预算、端口和兼容性。训练前冻结无变化基线、未来窗口、最少样本量与阈值。策略给出通过、未通过或证据不足。分裂收据本身不切流量。

依据 `docs/learning/CELL_EXECUTION_IMPLEMENTATION.md`，分裂、合并、重连、退役都需分别验证独立评估、后继快照、迁移、旧写者隔离、切流、灰度与故障回滚。应保留零增量逐字节对照、共享与复制编码器等价、崩溃重开、过期代际拒绝和公平排队测试。来自模型的设备指令只可形成权限外置的候选。外部执行端还要绑定最终载荷、终态观察与恢复处置。效果未知时需要核对，不能凭重新启动判成功。

### 3. 自编辑、资源与准入

- `cell_update.rs` 检查可写快照、源前沿、基包、数据集、信用配置、参数掩码与紧邻的下一代。可编辑列表包含 1–1,024 个唯一的参数标识，标识数和浮点数个数不同。检查实际步数、耗时、工作内存和变更子集。只推理角色不能提出该更新。
- `pft_parameter_shards.rs` 的 V1 规定 2–16 个逻辑所有者，每个分片最多 64 MiB，每人一片，编码为小端 F32/F64。总上界是 1 GiB，即至多 268,435,456 个 F32。0.1B 在总量上可容纳，0.5B 和 1B 的完整 F32 单版本超限。需要独立版本的多片清单或共享基包加显式增量协议，同时验证重建与恢复。不能用逻辑权重数代替已接收的字节数。
- `hepta-agentd/src/main.rs` 装配产品 runner 和可选的可塑性启动描述。所读入口中未看到普通启动设置完整 invocation provider。`state.rs` 的标准路径同时要求 runner 和 provider。`docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md` 仍把常态自迭代触发、目标设备实测和故障回滚列为缺口。
- `NDU_FBSDE_SPEC.md` §11 在其适用范围要求未来收益候选下界高于基线上界、旧任务子组退化不超过 2%、受支持类别确定性回退覆盖 100%、当前运行替换参数为零。相应阈值取交集，选择与重复评估需预先分配统计预算。不能用同一批反复查阅的案例宣告持续增益。
- 从数值候选到 RSI 尚缺同一真实任务的可追溯链。应记录实际前向、允许的动作集合、执行结果、外部观测、信用分配、冻结的候选、独立比较、批准或拒绝、重开后的下一次实际使用和回滚。分数阈值通过不产生设备权限或发布权。

## 二、从 θ 和参数场推出可检验条件

### 时间信息是否足以辨识读出

采用 `tools/hcsn/theta_memory_20261229/memory.py` 的单位直流增益低通，令 λⱼ>0、wⱼ>0、Σwⱼ=1，步长 Δ≥0。常值输入 s 的一步更新为

```text
a_j = exp(-lambda_j * Delta)
q'_j = a_j q_j + (1-a_j) s
m = sum_j w_j q'_j
```

由于各步和最终读出均为凸组合，初态与输入在 [−1,1] 时，所有模式及输出保持在该区间。这个结论依赖低通的 λⱼ 输入系数。原积分记忆的直流增益为 Σwⱼ/λⱼ，仅归一化权重不能保证单位增益。保存一个混合值 m 也不能完整重启不同速率的模式。

取特征 h=(s,m,1)，从零状态用同一 Δ 只推进一步，有 m=cs，其中 c=Σwⱼ(1−aⱼ)。只要 s 有两个不同值，设计矩阵秩恰为 2。方向 (−c,1,0) 不可观测，因此增加同类单步样本无助于区分即时和记忆系数。先给非零输入、再给零输入，可得到 s=0、m≠0 的行，打破线性相关，秩达到 3。这个条件给出了主动选择探针的方法。为维持正负对称，实验各增加一条历史。

`tools/parameter_field/observable_readout.py` 只接收已知特征和完整有限的归一化对数概率。设 H 为特征矩阵，V 为输出数，C 为去除公共行偏置的投影。求解 H(CW)ᵀ=log(P)C 的最近先验最小二乘解时，可观测维数为 (V−1)rank(H)。在二元情形，即便特征满秩，也只能辨识两行之差，仍有三个公共偏置方向。这里只构造目标行为，未尝试恢复任意未知基座。

多代编辑要另加保持约束。对历史特征 K，令 Q 张成 ker(K)，更新写成 ΔW=QZ。对新样本 X 和期望残差 R，精确可达要求 R 的每列属于 XQ 的列空间。K 满列秩时只能零更新。数值实现仍需验证实际加法后的保持泄漏、更新范数及变更轨迹上的表现。改变编码器会改变 K，旧锚点证明不能直接继承。相关接口见 `tools/hcsn/sequential_preserved_edit_20261227/preserved.py`。

已有失败仍成立。`tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md` 报告构造目标 8/8，独立文章集平均 ΔNLL 为 +0.01101750、尾部 CVaR ΔNLL 为 +0.07173769，均未通过 ≤0。原 θ 数值报告中，一组未正则化读出将测试 SSE 从约 5.60×10⁻⁴ 增至 0.946。两者均为已发表的仓库观测，本轮没有复跑这些历史任务。

## 三、HIA 实现、误差界与实测

`hia_action.py` 将每个形状编成 HIA v9 Core。宿主检查合法输入，HIA 内部执行 checked i64 点积、前两名比较、唯一性和阈值判断。对最多 64 行、每行最多 32 项，输入与权重绝对值至多 2¹⁶，任意部分和绝对值 ≤2³⁷，两行之差绝对值 ≤2³⁸。次大值按重数计算，故最高分并列时即使 margin 为零也拒答。单个候选只查 minimum。最多缓存 32 个形状的 Core。输入、分数、权限和决定都不缓存，真实 VM 每次重新校验。

`test_hia_action.py` 以独立 Python 大整数排序核对 169 个 VM 案例、1,528 个整数分数，57 次选中，112 次拒答，全部相符。另有 20 个非法输入由宿主拒绝、4 次改变权重或输入的缓存检查。64×32 极值案例执行 4,805 个 VM 步。详见 `hia_action_results.json`，其中 program_sha256 绑定每种形状的 Core。观测属于参考 VM，未证明机器码等价性、加速或完整设备行为。

`pft_theta_action.py` 的实验按上述条件调用两个原有模块。27 个正谱模式，容差 0.01。手写目标为 g=−0.3333s+0.87m−0.11，输出为 (g,0) 的二类 softmax。拟合使用 11 条单步或再加入两条记忆探针。测试包括 9×9 的两步网格，以及有意使目标间隔约为 ±2⁻ᵏ 的 44 条压力轨迹，k=4,…,25。金标准用有理数精确评价已存储的二进制浮点特征和系数。

对 |x|、|w|≤1，比例 S=2ᵇ，分别就近舍入为 X、W。展开 XW−S²xw 得绝对值 ≤S+1/4。维数 3 且第二行完全为零时，整数间隔绝对值 ≥3S+1 就能保证与所拟合连续读出的符号一致。任意两条非零候选之间比较需要同时计算两边的误差。若 Q16 无法分辨，从原始特征和权重重新量化，交给独立 HIA Q28 函数。其点积界 3×2⁵⁶ 小于 i64 上界。若仍无法分辨则拒答。

| 训练探针 | 测试 | 读出 | 正确 | 错误 | 拒答 | Q28 复核次数 |
|---|---|---|---:|---:|---:|---:|
| 11 条单步 | 网格 | Q16 加误差门和复核 | 49 | 32 | 0 | 0 |
| 11 条单步 | 边界 | Q16 加误差门和复核 | 22 | 22 | 0 | 0 |
| 增两条历史 | 网格 | Q16 加误差门和复核 | 81 | 0 | 0 | 0 |
| 增两条历史 | 边界 | 直接 Q8 | 28 | 16 | 0 | 0 |
| 增两条历史 | 边界 | 直接 Q16 | 36 | 8 | 0 | 0 |
| 增两条历史 | 边界 | Q16 加误差门 | 22 | 0 | 22 | 0 |
| 增两条历史 | 边界 | Q16 加误差门和复核 | 44 | 0 | 0 | 22 |

`pft_theta_action_results.json` 共 1,275 次 VM 调用，包括 Q28 极值和精确相抵控制。上表第一行展示了误差保证的边界。即使整数执行忠实于已拟合的函数，探针不足时仍会给出高间隔错误。真实任务必须另行验证语义、可观察性、覆盖与留存。两份测试均无 GPU 训练、自动微分或设备动作。

## 四、复现

在包含本研究代码的 hepta-private-ci 工作树根目录执行。脚本使用 Python 3.12.16。跨层实验使用 NumPy 2.3.5 和 SciPy 1.17.0。HIA 验证只需固定 Hepta 提交的 26 个 Python 文件，清单包含本轮逐一核过 Git blob 身份的原文件 SHA-256。若已有同版本检出，可直接令 `vm` 指向其根目录并跳过下载。

```bash
set -eu
root="$PWD"
source_dir="$(dirname "$(find "$root" -name pft_theta_action.py -print -quit)")"
manifest="$(find "$root" -name hia-vm-sources.sha256 -print -quit)"
vm="$(mktemp -d)"
git -C "$vm" init -q
git -C "$vm" remote add origin https://github.com/TrillionniumFoundation/Hepta.git
git -C "$vm" fetch --depth=1 --filter=blob:none origin 809f3523b585a33f2229db941de052cce9b35be8
cut -c67- "$manifest" | git -C "$vm" restore --source=FETCH_HEAD --worktree --pathspec-from-file=-
(cd "$vm" && sha256sum -c "$manifest")
export PYTHONPATH="$vm:$root"
export OPENBLAS_NUM_THREADS=1
python "$source_dir/test_hia_action.py"
python "$source_dir/pft_theta_action.py"
```

比较离散计数与 Core 摘要。不同线性代数库可能在拟合误差的末位不同。实验版本使用原版 `hepta.hia_program.verify_program` 和 `execute_program`，并保留宿主数值预处理、特征生成与合法性检查。

<details>
<summary>核对的 32 份公开源文件与 Git blob</summary>

| 路径 | Git blob |
|---|---|
| [codex-rs/hepta-agentd/src/config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-agentd/src/config.rs) | `0d1a54ed4e91bc44516d88575d116c12a193cfcf` |
| [codex-rs/hepta-agentd/src/intelligence_ingress.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-agentd/src/intelligence_ingress.rs) | `ffbe3b17e4dd1926ba87dfeea7764c9b30ff08e4` |
| [codex-rs/hepta-agentd/src/main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-agentd/src/main.rs) | `60595420f4bf42089b5745830ac611df1c7ec2c2` |
| [codex-rs/hepta-agentd/src/plasticity_learning_producer.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs) | `507dc9a4e89399a3a67dc48c8f8b12f2a1a46a67` |
| [codex-rs/hepta-agentd/src/state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-agentd/src/state.rs) | `8b9bf1619965a6df0615e0124f575bf2832e21b7` |
| [codex-rs/hepta-infer-core/src/stem_feature_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-infer-core/src/stem_feature_binding.rs) | `1830ff2ead109637e9995b0f81b0b32e29cdc860` |
| [codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) | `0d85e9f710ca1d6f7f1244eb573aebee4f4b9c1c` |
| [codex-rs/hepta-neuron/src/cell_kernel.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/cell_kernel.rs) | `5d239066eeda1727b42aad6e16896346dd39e1e0` |
| [codex-rs/hepta-neuron/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/cell_role.rs) | `fd0229f19f01c224867160fd4e90edfcca3c3108` |
| [codex-rs/hepta-neuron/src/cell_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/cell_types.rs) | `2ebf991c0b1360e8878e03fa3fe541f4b8afa471` |
| [codex-rs/hepta-neuron/src/cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/cell_update.rs) | `040d7bed558ec13b65da020080e99a92a11ab79b` |
| [codex-rs/hepta-neuron/src/runtime_types.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/runtime_types.rs) | `9cc2f10905d4c702f460f5879b6eead69298fd4e` |
| [codex-rs/hepta-neuron/src/shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/shared_encoder.rs) | `de693d7e60bbee25ce132f63c6c93d643e65f5a7` |
| [codex-rs/hepta-neuron/src/temporal_trace.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/temporal_trace.rs) | `36041f73c19df78922bb83c31390e1e862c898c6` |
| [codex-rs/hepta-types/src/cell_role.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role.rs) | `b199071fc551314263d1904c537c83bae3e5084b` |
| [codex-rs/hepta-types/src/cell_role_gates.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_gates.rs) | `0975d6140e558e8a8ba49f7c93726876831b724a` |
| [codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs) | `d149c7690b505884f50baa2c1823c328c65c684d` |
| [codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_gates/metric_receipts.rs) | `0f6701c1ff594f4462c3134f2510888ac0e7f308` |
| [codex-rs/hepta-types/src/cell_role_metric_policy.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_metric_policy.rs) | `788a27848663f2f6b56031ae073a66a972c8f783` |
| [codex-rs/hepta-types/src/cell_role_split_admission.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_split_admission.rs) | `34bdf5d8ab6c3527d1c0af671289fc9696acd24c` |
| [codex-rs/hepta-types/src/cell_role_split_metrics.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/cell_role_split_metrics.rs) | `14b1804fa3282bd2bcdb5c907e0727811e503146` |
| [codex-rs/hepta-types/src/digest.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-types/src/digest.rs) | `c85e530f710878c4e0bcaaf58b3e0908a19e5b06` |
| [docs/learning/CELL_EXECUTION_IMPLEMENTATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md) | `a3b96a3f5dd619ad89520f4849b58f7e37fe5211` |
| [docs/learning/NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/docs/learning/NDU_FBSDE_SPEC.md) | `be04f02fbc5e509ef0076bce890f1584e7bd6d5d` |
| [docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/docs/modules/learning.plasticity/CURRENT_IMPLEMENTATION.md) | `a66189d218261293ba565929d7841fc767f142f7` |
| [tools/hcsn/sequential_preserved_edit_20261227/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/hcsn/sequential_preserved_edit_20261227/README.md) | `0397478e904a2e29332a47fb5fd292ca303c163f` |
| [tools/hcsn/sequential_preserved_edit_20261227/preserved.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/hcsn/sequential_preserved_edit_20261227/preserved.py) | `1ca9b4bae7d92c8dfdcced63625035788cc38087` |
| [tools/hcsn/theta_memory_20261229/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/hcsn/theta_memory_20261229/README.md) | `0c9591d7b67c5d3c4faabab57cf91845477ac8ed` |
| [tools/hcsn/theta_memory_20261229/memory.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/hcsn/theta_memory_20261229/memory.py) | `b65e4ad9439284301ed2e1b6d898b758874d5517` |
| [tools/parameter_field/README.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/parameter_field/README.md) | `b91adba367b8c096b77f58edf31249d4497fc96a` |
| [tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/parameter_field/RESEARCH_PROGRESS_R17_ZH.md) | `72d6ea765873ca9db6d56b19945a1ecf36289211` |
| [tools/parameter_field/observable_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/parameter_field/observable_readout.py) | `da657b41854b7a69cb48e432234a4a27bd949eca` |

</details>
