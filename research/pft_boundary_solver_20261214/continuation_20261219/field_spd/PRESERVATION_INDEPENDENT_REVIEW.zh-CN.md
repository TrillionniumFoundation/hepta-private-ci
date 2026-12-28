# 保持约束独立审阅与既有缓存可用性

日期：2026-12-19（America/New_York）。范围是数学审阅、源码写出 schema 和缓存清单／元数据。本次没有加载任何 NPZ 数组、读取原最终面板、重放历史作业、调用模型或启动质量评估。综合中文审计报告由集成者接管，本次未改动。

## 结论

PRESERVATION_CONSTRAINTS.md 的仿射 winner 条件、Frobenius 充分半径、双向 KL 的 1/4 常数和绝对 NLL 的 sqrt(2) 常数均正确。已补充实现所需的范围条件：固定误差预算、父／候选前向误差之差、理想问题与实际 FP32 舍入的凸性区别、非 writable 的父 winner、B 非正交时的范数，以及有限性与严格余量的浮点验收。未改变原实验候选、选择或阈值。

存在一个可复用的**历史校准缓存**：其原始写出源和 prefit 元数据表明，CALIBRATION_OBSERVATIONS.npz 保存了独立于原 final 分区的 parent 全词表 logits，包含 128 行 protection_calibration。它已用于原选择，因此只能作为新的开发／约束面板，不能称新留出集。TRAINING_OBSERVATIONS.npz 的 256 行 protection_train 仅有 hidden，没有对应 parent logits 或 margins。

当前远端目录清单及两份缓存 file-info 的三次只读请求均在原 SSH deadline 结束，未自动重试。故本审阅确认**历史文件身份与 schema**，不能确认这些大缓存当前可成功读取。下一步可以在恢复原文件读回并核验固定 SHA 后做纯缓存约束实验，无需访问 final 或重新前向。

## 一、数学核验

### 仿射条件

对唯一父 winner c、每个 j≠c，定义 m_j=z_c-z_j>0。总实际变化为 hΔ+η，且 |η_j|≤ε。若

\[
h(\delta_j-\delta_c)\le m_j-2\epsilon-\tau,\quad \tau>0,
\]

则新 margin 至少 τ，因为 η_c-η_j≥-2ε。该推导没有遗漏非 writable 类：相应列增量为零，c 本身不可写时也必须令 δ_c=0。

vec(Δ)=Bv 在固定 vectorization 下仍产生仿射约束。以列堆叠为例，左端为 ((e_j-e_c)^T⊗h)Bv。**ε、τ 必须是对所允许更新域有效的固定预算**；候选安装后测得的误差可以用于 postcheck，但不能挪作其他候选的统一预算。理想实数固定特征 CE 加这些半空间仍凸；将变量经过实际 FP32 rounding 后，不能沿用这条凸性证明。

### 半径条件与边界情况

\[
\|\delta_j-\delta_c\|_2\le\sqrt2\|\Delta\|_F
\]

由三角／Cauchy–Schwarz 得到，所以 sqrt(2)||h||·||Δ||_F≤m-2ε-τ 是充分条件。负右端意味着这个保守半径系统不可行，不能裁成零；它不证明整个仿射系统不可行，可写的 winner 有时能主动增大 margin。h=0 时直接检查右端非负，不能除以零；无偏置纯线性头的零 hidden 会产生全零 logits，因而落入 tie 情况。若 B 不正交，||Δ||_F=||Bv||_2，不能替换成 ||v||_2。

父 logits 有 tie 时 m>0 的假设不成立；需事先规定稳定 argmax／tie policy，并重新建立相应条件。不得在看完结果后静默剔除 tie 行。单类别词表没有 competitor，约束可单独视为平凡；空词表应拒绝。

### KL 与 NLL 常数

令 f(z)=logsumexp(z)、p=softmax(z)。Hessian H=diag(p)-pp^T 为 PSD，每行绝对和为 2p_i(1-p_i)≤1/2；因此 H≼I/2。D_KL(p(z)||p(z+v)) 是 f 的 Bregman 余项，积分权重总量为 1/2，得到 ||v||²/4；反向 KL 在 z+v 展开同理。故 ||hΔ+η||≤2sqrt(κ) 足以保证两个方向各自不超过 κ。

固定 target 的 NLL 梯度为 p-e_target，范数≤sqrt(2)，沿线积分给出绝对 NLL 改变≤sqrt(2)||v||。二者均针对全词表，不能只对 846 个 writable logits 套用后声称全词表保持。二元均匀概率和相反方向的小扰动达到 KL 常数的局部极限，说明 1/4 并非漏乘系数。

### 浮点范围

若 z 是实际舍入父前向，保持同一 exact h 时，η=hE+e_candidate-e_parent；只包含候选前向误差可能漏项。重新计算 backbone 或 hidden 还会产生额外误差，不能放进原固定 h 保证。

实数定理不自动为普通 FP64 矩阵乘法提供证书。实现需要真实 margin 的下界和左端的上界，或明确将结果标为浮点诊断。ε、κ 应有限非负，τ 有限且正；数据、范数、log-sum-exp 和所有中间值须有限。下溢丢失严格正余量或出现 NaN/Inf 时不得报 unique-winner guarantee。

## 二、缓存清单能够确认什么

原固定源 Git blob 为 dcbcc1ba4267fb1803c57b5dadb6fb0b2a4d6324，原字节 SHA256 为 4383e085391587ce082fd6836aff9de31e9b168303286d9bcf6734e638c90b32，均从本次取得的 blob 字节重新计算一致。源码只加载 train 与 calibration 四个分区；prefit 清单记录 no_final_test_loaded=true。

| 缓存 | 原写出字段与用途 | 本任务判断 |
|---|---|---|
| TRAINING_OBSERVATIONS.npz | hidden(2048×128)、class_logits、rest_logsumexp、maximum_logits、own_logits、parent_nll、parent_gradient、protected_hidden(256×128)、classes(846)、labels | 可重建受限 writable 头的完整词表 CE 目标；保护训练行缺 parent logits，不能直接形成完整 margin 半空间 |
| CALIBRATION_OBSERVATIONS.npz | adaptation_hidden／logits，protection_hidden／logits；校准适配 512 行、保护 128 行，全词表 50,304 | parent logits 原始全词表保存；margins 可从 logits 计算，但没有单独存储 margin 字段 |
| Newton training candidate NPZ | delta、classes | 只有理想动作，不能补回 parent 保护 logits |
| Newton installed candidate NPZ | delta、installed_delta、classes | 可核安装误差，仍不包含 parent 保护 logits |

训练缓存 SHA256：ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4。

校准缓存 SHA256：4fcb56b23ea5ba5f3e489ec245e013d8f7327f64338b92412e6567e18debd5b1。

训练缓存已在此前独立 FP32 诊断中成功读取并绑定；本次没有重跑。校准缓存的历史身份来自 prefit 清单，当前再次读回尚未建立。四个 train/calibration 分区与 final 的角色分离有源及清单支持；本次不通过读取 final 数据重新做跨分区去重，亦不把角色分离提升为新的统计独立性证明。

## 三、下一步可执行的纯缓存实验

建议先做**一个预先固定方向上的保持可行区间与 CE 代价**，其计算小于直接建立百万级一般约束优化器，并能给出明确的基线。

1. 读回上述两份既有缓存，先校验固定 SHA、schema、有限值与模型／类索引绑定，只解码 train 目标和 protection_calibration。原 final 文件明确不属于输入。历史选择的 N 仅作为一个固定方向 Δ0，不改变原选择，也不依据 final 选择方向。
2. 将 128 行校准保护集声明为已暴露的开发约束面板。预先冻结 τ 的规则、ε 误差模型、tie 和 h=0 的处理。第一阶段可明确使用 ε=0 的理想缓存 logit 模型，输出只称浮点可行性诊断；不能借此声称实际 FP32 部署保持。
3. 对 Δ=αΔ0、α∈[0,1]，令 a_ij=h_i(δ0,j-δ0,c)、b_ij=m_ij-2ε_i-τ_i。a>0 给 α≤b/a，a<0 给 α≥b/a，a=0 要求 b≥0。求所有条件与 [0,1] 的交集；即使有负 b，也按符号处理，不裁成零。若交集为空，报告该方向不可行，不能改门限求通过。
4. 非 writable 列增量相同且为零。在各行统一 ε、τ 下，可把这些 competitor 合并为最大的非 writable parent logit；若 c 本身不可写，则取排除 c 的最大值并检查不可写 winner 的静态竞争条件。仍逐项保留 writable competitor。这样约束扫描从每行约 50,303 个压缩到最多约 847 个，不改变该半空间族。
5. 在冻结区间上最小化原固定缓存正则 CE。仅需预计算 HΔ0，随后是一维凸函数的端点／导数检验与有界搜索；每次 objective／gradient 次数、预计算、缓存读取和失败成本分别记录。至少报告 α=0、α=1 是否可行、所选 α、最小数值 slack、KL/NLL、CE 变化及实际 wall／RSS。不能把约束面板上的零 winner changes 当作新泛化效果。
6. 物理部署另行处理：新 α 对应的 FP32 E(α) 不能从旧 Δ0 的安装误差直接转用。若之后执行新安装，需新字节读回、适用于新候选的总 η 界及独立前向；新的最终质量仍需尚未用于选择的独立协议。

纯缓存准备可预算为 CPU 2 核、1 GiB、300 秒、单方向且有界搜索次数；实际是否满足预算需要执行记录，不能预先宣称速度。Colab 可承接此独立后续任务，但它不应重放或改写原 Newton 最终身份。本审阅仅提出具体协议，没有启动上述实验。

## 修改与证据身份

- 审阅前 note SHA256：aff33e3bb0dc44b2893e17bc8f0b5d0fcec1d880543d9554dcdcb9ef6d5ac19b。
- 澄清后 note SHA256：b245df039fcd8a4d615c6aae247e82c5c8e835692590ece580ac5e5d3d14a5a5。
- 配套显式字段投影：PRESERVATION_CACHE_INVENTORY.json。只包含逻辑文件、来源摘要、schema、元数据失败状态，不含主机、账号或运行端点。

固定来源：[原 writer manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d/research/pft_boundary_solver_20261214/continuation_20261217/fresh_model/WORKER_MANIFEST_V5.json)、[prefit 清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d/research/pft_boundary_solver_20261214/continuation_20261217/fresh_model/partial_fit/feature_complete.json)、[原拟合恢复报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f3bc8e91cbf060066c1d8f1e0f040e941f5f27d/research/pft_boundary_solver_20261214/continuation_20261217/fresh_model/original_fit_recovery/RECOVERY_REPORT.md)。上述引用用于来源／缓存角色核验，本次未重新读取任何最终面板结果。
