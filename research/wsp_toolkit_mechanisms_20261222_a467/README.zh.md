# WSP Toolkit：固定源码复现、保护编辑边界与 Hepta 接入

## 结论与实际完成范围

本轮完成两项未修改的官方小夹具、9 个 CLI 入口、9 个 MCP 工具调用，以及 4 个固定种子的 120 行机制消融。这套标准库提供候选构造、几何定位和参数检查原语；它没有证明 GPT 能仅凭权重找到任意网络的语义缺陷，也没有把局部低秩拟合转化为 Hepta 的端到端 NDU 收益保证。

直接编辑能省去为已知线性中间目标反复训练，但不能消除目标错误、表示不可分、保护空间冲突、非线性近似和选模偏差。本实验硬零空间解在刻意构造的可行任务上恢复了已植入教师；相同保护门也允许方向相反且目标明显变差的补丁通过。因此，保护可行性与任务改善必须分别验证。

本目录没有复现完整论文 222 次研究，没有使用 Pocket 私有 checkpoint 或 Hepta147 的实际权重，也没有运行外部 `agent_guard` 合规套件。公开小模型为独立生成夹具，没有下载大模型。论文台账独立审核由另一工作线负责，发布在 `research/wsp_toolkit_ledger_review_20261222_a467`。

## 固定来源、版本与许可

- 论文：Aroori 与 Sapong，[arXiv:2612.22773v1](https://arxiv.org/abs/2612.22773v1)，2026-12-14 提交，24 页。
- 官方源码：[Exorust/wsp-toolkit](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f)，固定提交 `ca2afba7a241038b22952af3921e6131fb4e285f`，2026-12-17，MIT 许可。选取的 51 个上游文件共 810,623 字节，完整长度与 Git blob SHA 已核对。
- 发布的 `upstream/src/wsp_toolkit/`、官方测试和 `upstream/LICENSE` 保持原字节；新增驱动位于目录根。`SOURCE_MANIFEST.json` 固定实际执行文件的长度、SHA-256 和 Git blob SHA。
- 独立台账审核发现 master 的 194 条完成记录与 TeX 共有记录全部一致；TeX 多出 28 条 Astra 完成记录及 12 条超时。不能把不同时间截面的条目数差叫作数据冲突。50/54，即 92.6%，是工具采用率，不是任务成功率；AGENTS 的简写不能替代论文定义。

## 九个工具的作用与限制

下表依据固定源码 `tool_ops.py`、`linear_patch.py`、`rank1_steer.py`、`saliency.py`、`forensics.py`、`hardware_ops.py`、`verify_ops.py`。

| 工具 / CLI | 实际功能 | 对 Hepta 的适用边界 |
|---|---|---|
| `wsp_inspect_weights` / `inspect` | 权重键、形状、dtype 与统计 | 提供张量目录，不能自行确定语义电路 |
| `wsp_static_forensics` / `forensics` | RoPE、QK/OV、Gram、SVD 静态分析 | 提供结构假说，不等价于因果干预 |
| `wsp_rank_layers` / `rank-layers` | 正负残差分离度、安全对比分数 | 可筛选候选，排序不是 NDU 收益 |
| `wsp_rank1_residual_steer` / `rank1-steer` | 加权 ridge 判别与保护方向合成 SwiGLU up-proj 补丁 | 可复用约束思想，SwiGLU 门不适用于 Pocket GELU |
| `wsp_attention_head_patch` / `head-patch` | 注意力投影按 head 切行/列 | 限制支持集；Hepta 3×49 读出不是 attention head |
| `wsp_crown_dead_prune` / `crown-prune` | 输入盒内 IBP/CROWN/线性规划死 ReLU 检查 | 不能直接证明 GELU 神经元恒零 |
| `wsp_migrate_outliers` / `migrate-outliers` | 特定归一化与 SwiGLU 结构重标定 | 适合量化重参数化，不是价值缺陷修复 |
| `wsp_obs_prune` / `obs-prune` | 协方差近似下的 2:4 掩码与重构 | 存在精度负结果，不能预设剪枝提升能力 |
| `wsp_check_patch` / `check-patch` | 键、形状、有限性、L0、秩、范数 | 不负责所有权、版本 CAS、原子提交或策略质量 |

9 个 CLI 和全部 9 个 MCP 工具都在 `surface_fixture_v1` 实际成功返回。MCP 记录包含 initialize、tools/list 和九次调用。未知权重键、错误形状和 NaN 三个负例全部被拒绝。NaN 检查的原始 Python JSON 输出保留非标准 `NaN` 数值，不能直接当作严格 JSON wire 合同。

## 官方小夹具与成本

`run_official_small.py` 加载未修改的官方 `tests/test_wsp_toolkit_guard.py`，执行 `test_prompt_guides_clean_and_matched` 与 `test_math_correctness`。前者检查提示模板，后者的七类原语数学断言全部通过。依赖外部 `agent_guard` 的其余测试未运行，没有伪造 guard 或删除断言。

官方小夹具 CPU 1.438164 秒、wall 1.402895 秒、RSS 62,908 KiB，计时包含加载测试及函数运行。九工具界面实验另计父 CPU 0.138789 秒、等待子进程 CPU 5.866764 秒、wall 5.958745 秒、子进程 RSS 62,368 KiB，夹具及结果共 279,785 字节。各区间不包含文献下载或云控制成本。

驱动以独占创建方式保存协议和结果；重跑应复制到新目录，保留历史输出。依次运行 `run_official_small.py`、`run_mechanism_ablations.py`、`run_tool_surfaces.py`。需要 NumPy、SciPy；机制实验 NumPy 2.3.5，官方夹具 Python 3.12.16。本轮未构建完整依赖环境镜像。

## 直接编辑与梯度的固定消融

协议事前固定种子 11、29、47、83，保护门 32×F32 epsilon。两个 head 族输入维 24、隐层 16、输出维 3，仅修改四行，秩为 2；保护输入秩 8、真零空间维 16。每种子 4 个编辑输入、32 个保护输入，目标、保护和分布外各 64 个独立保留输入，不按保留集挑超参数。

所有方法拿到相同的教师预激活差值。教师是实验构造者已知、位于保护零空间中的 rank-2 修改，因此这不是 GPT 自主定位试验。应用权重为 F32，评价为 F64。下表 gain 是相对 NOOP 到教师的 MSE 缺口恢复比例；1 为完全恢复合成目标，负值为比 NOOP 更差。

| 方法 | GELU gain | GELU 保护通过 /4 | 线性读出 gain | 线性保护通过 /4 |
|---|---:|---:|---:|---:|
| noop | 0.000000 | 4 | 0.000000 | 4 |
| oracle | 1.000000 | 4 | 1.000000 | 4 |
| official_default | 0.975959 | 4 | 0.976804 | 4 |
| official_geometry_fraction | 0.999210 | 4 | 0.999238 | 4 |
| official_covariance | 0.986310 | 0 | 0.986880 | 0 |
| hard_nullspace | 1.000000 | 4 | 1.000000 | 4 |
| unprotected | 0.551549 | 0 | 0.506584 | 0 |
| reverse_official | -3.067981 | 4 | -2.929325 | 4 |
| random_rank2_same_norm | -2.475828 | 0 | -2.219307 | 0 |
| gradient_500_bg1 | 0.936921 | 1 | 0.940635 | 1 |
| gradient_500_bg10 | 0.917283 | 2 | 0.922148 | 2 |
| projected_gradient_200 | 0.999925 | 4 | 0.999928 | 4 |

普通梯度针对同一中间目标加背景罚项，固定 500 步、两档罚系数，并非真实模型全量训练对照。投影梯度使用相同硬保护空间，200 步接近闭式解，说明主要优势来自可行域和目标结构，不能都归功于无梯度。反向补丁仍通过保护门但明显损害目标；无保护和随机控制未被剔除。逐种子数据、实际修改行数、数值秩和分布外误差全部保留。

机制体 CPU 0.142391 秒、wall 0.143618 秒，RSS 49,240 KiB；计时在 NumPy/SciPy 导入后开始，不是全进程成本。首次计算完成后因 NumPy 标量 JSON 序列化失败，原驱动、半写结果、协议和错误保留在 `mechanism_failed_v1`。后续只修复 bool/float 序列化，没有根据保留结果调方法。

## 真零空间与低方差约束

设保护输入 B、编辑输入 K、期望输出差 D，P=I−B†B。若 (I−(KP)(KP)†)D=0，则约束 BΔWᵀ=0、KΔWᵀ=D 的最小 Frobenius 范数解为 ΔWᵀ=P(KP)†D。任意可行解列均在 P 的像中，在该子空间解 KPZ=D 即得到结论。条件不满足时应返回不可行证书；加入 ridge 之后不能仍声称严格满足原约束。

官方 `nullspace_linear_patch` 默认保留背景协方差最低的 35% 特征方向，不检查这些特征值是否为零；它是低方差约束。其诊断在 F64 解上计算，返回值才转 F32，必须对提交后的实际参数再测保护误差。数值 SVD 截断阈值也必须声明，数值零空间不是精确代数证明。

满列秩 B 的真零空间只有零向量，并有 ||BΔWᵀ||²_F ≥ λ_min(BᵀB)||ΔW||²_F。四个固定满秩反例中，官方背景平方漂移为 1.422376、2.773738、0.705786、9.129968；硬约束返回零补丁、目标相对残差 1、不可行。这提供可检验的能力边界。

## SwiGLU 实际输出与保护项

SwiGLU 族输入维 32、隐层 64，训练正例 12、负例 16、背景 24，三类保留集各 64。真实评价使用 SiLU。只改 ΔW_up=uvᵀ、固定输入与门时，精确输出差为 (vᵀx)W_down diag(SiLU(W_gate x))u；官方构造用 0.72 倍平均 gate 预激活作代理。四种子代理相对误差约 0.400–0.837。

| 方法 | 保留目标 gain | 保留背景 RMS 漂移 |
|---|---:|---:|
| background_removed | 0.466076 | 0.02383435 |
| background_strength_zero | 0.469119 | 0.02418025 |
| noop | 0.000000 | 0.00000000 |
| official_protected | 0.469767 | 0.02438700 |
| random_rank1_same_norm | -0.103023 | 0.02517797 |
| reverse | -2.506478 | 0.02438700 |

这四种子没有显示该背景保护项改善保留背景漂移；关闭强度和移除独立背景结果相近。其判别输入并不完全相同，不能扩大成所有分布上的结论。随机与反向控制明显损害目标。

另有三个源代码问题：`min_pos_gates` 入参未使用，设为 1 与默认的补丁四种子逐字相同；`active_pos_gates` 实际返回隐层宽度 64，真实正均值门仅 27–33 个；docstring 声明 `delta_factors`，实际返回仅 `delta_w`、`u`、`v` 和 diagnostics。Agent 不能把这些字段直接当作解释性证据。

## 映射到实际 Hepta 结构

| 实际结构 | 可复用部分 | 必须独立验证 |
|---|---|---|
| Pocket W1 768×768，精确 erf GELU，scorer3 1×768，共享七选项标量；支持行 0–3、rank 2 | 状态对比、支持/秩约束、保护几何与预检 | 没有独立 SwiGLU gate/up；编辑 W1 进入 GELU 非线性，需实际 F32/PRICE/ACT 验证 |
| Pocket 40×7 输入构成 280×768 保护矩阵 | 数值 rank280、nullity488 提供保护空间假说 | rtol=1e-10；开发矩阵投影剩余范数比 0.000520657，不能误称某个候选 v 的能量。高维零空间可能几乎无开发信号 |
| Hepta147=3×49，即 w2 前三行 3×48 加三个 bias | 冻结隐层后可用增广状态 [h,1] 做线性编辑 | 85→48 tanh 核、第四行 Belief 冻结；三行是 Continuation actions1/2/3，Call/Put 仍依赖冻结 Belief |
| First-Passage/Reset、Belief、NDU | 解析约束为候选提供结构与反例 | 读出 MSE 或局部分类改善不保证路径、reset、风险聚合后的全局收益 |

结构依据是同轮 Pocket `pinned_sources/model.py`、`local_a4/AGGREGATE_DIAGNOSIS.json`，及 Neuron `fit.py`、`common.py`、`freeze_confirmation_models.py`（提交 `9086680955cd4105f10bdfa23b628fc607856031`）。本目录没有重新运行这些私有 checkpoint。Pocket A4 的 72 点资格属于独立 NumPy epoch，不是本 toolkit 或云执行结果。

Agent 规划应绑定 checkpoint、状态集、可修改支持和约束，给出可行性证书、真实算子效果与端到端保留门，最后生成原字补丁和逆补丁。几何候选失败时应保留反例，而不是把训练改名为无界编辑搜索。

## HIA 接入：原生与宿主职责

旧 owner v2 的固定 ROG 资格覆盖 F64 参数预检/修改/逆修改、READ49、policy step、递归 value、CVaR 核；SQLite 所有权、完整 head CAS、规划、质量回调、文件哈希和发布由 Python 宿主承担。旧参数核上限为 8,192 F64 word、1,024 edit，不能承载 Pocket 4×768 密集修改。

最新 Runtime `c1a3ddcc87db61ec6a67047acc00f68d20db55df` 另有 live-v8 单 F32 原字核和真实官方 MCP 参数事务：33 个 native/VM 用例、单字正反向、完整 9,988B 恢复。这是可复用基础，但没有证明 3,072 词、多页、支持集变化或模型质量。

下一机制应包括：显式 F32 原字、不可变全张量版本、页计划与完整 write-set、事务预留、逐页核验、全部通过后一次发布 manifest。页产物先隔离，最后一页失败时现行模型仍完整指向父版本；逆向按保存原字恢复，不用浮点减法。未知调用保留锁与原身份，不重复派发。宿主控制与 HIA 算术须分别声明，挂工具名不能当作原生化。

本轮默认 `hia_describe` 返回一个旧 x230 请求，其原身份终末为缺失解释器、exit127；该旧回执不能独自证明当前正式路由状态。默认入口恢复与新 F32 多页资格继续单独推进，隔离验证不替代生产可用性。

## 存储与未闭合问题

发布源码、固定上游许可、协议、结果及全部失败记录。Library 创建因配额返回 `library_storage_limit_exceeded`，没有成功保存的 Library ID；成果保存在 Git 与工作区。

证据支持用几何约束和解析目标减少无效训练，尚不支持 GPT 理解全部电路、无梯度普遍提高真实模型，或全部 blocker 已闭合。剩余实质门槛是实际 checkpoint 的可实现目标、支持变化后的质量结果和完整 F32 参数事务。
