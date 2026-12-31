# 最小有理概率投影与共同保护恢复：接口设计 V1

## 1. 状态与对象

本文件是设计，**没有实现、import、求解或资格执行**。数学依据为两份冻结主稿及 SPARSE_HEAD_KL_INDEPENDENT_PEER_V1_ZH.md。本方案不修改 typed bridge V1、现有 Cell/HIA、Pythia V3 或任何已冻结实验。

首版只用 Python 标准库和 Fraction。交付两种可分别核验的对象：

1. 对严格正的有理父概率，求精确有理最优概率 q，以及 exp(d_j)=q_j p_O/(p_j q_O) 的有理比值。
2. 对有理特征块，求共同保护恢复系数 E_s=(H_s−K_sT)G⁻¹。

通常 d_j=log(exp(d_j)) 是非有理数。本版本不计算 log、不生成 F32 权重、不给数值 KL、不宣称完成真实模型验收。即使真实父 logits 是 F32，数学 softmax 概率也通常不是有理数；用小有理概率通过参考控制，不能替代真实 softmax、KL 或存储误差验收。

## 2. 类型与共同身份

固定 schema sparse-head-rational-reference-v1。各消息显式记录 role、axis 和 schema，不能只因矩阵尺寸一致就交换角色。共同 Context 至少包含：

- 父头与主体版本；输入/特征来源；前缀顺序与目标行顺序；
- 保护特征身份与顺序；完整物理坐标所有者清单及各块坐标顺序；
- 编辑行集合及顺序、目标 token、固定 bias/温度语义；
- objective=forward_KL_then_min_Frobenius、数学 ratio-margin 定义；
- storage=exact_rational_reference、算法/源版本及 budget/cost schema。

概率对象另绑定父概率完整有理向量和 alpha；几何对象另绑定各块 H_s/K_s 的规范字节身份。身份检查比较完整规范字段；摘要仅绑定字节，不充当来源真实性或远端可信执行证明。

多前缀权重须固定为严格正的有理数；每次概率入口绑定全局前缀顺序中的具体 index，target 必须匹配该条记录。若未来支持零权重，需要重新定义字典序最优范围，不能静默沿用当前结论。

所有标量只接受标准 Fraction 或规范整数对。拒绝 bool、float、NaN/Inf、隐式近似、零/负分母、未约分 wire、重复字段和额外字段。所有输入转入不可变 tuple，输出不可变记录；调用不得修改原对象。该设计限定可信、串行标准库参考程序，未建立敌对远端节点的安全协议。

概率和几何都绑定同一语义 Context，但不把不同前缀的独立完整权重解相加。每个前缀的最优比值只是共同端点数据；各物理所有者必须使用同一 T、G 和后续 D。

## 3. 概率接口

拟议接口：

project_parent_probabilities(context, parent_probabilities, editable_rows, target, alpha, trace)

parent_probabilities 是完整的小型正有理向量，总和精确为 1；J 是非空 proper 子集，target∈J，alpha>1。这里 alpha 精确代表 exp(gamma)，所以隐含 gamma=log(alpha)，不是把指定实数 gamma=1 的指数近似成 Fraction。

内部直接从完整向量得到 p_O、max_O p，构造 a_j=alpha、a_O=alpha*max_O(p)/p_O。这样有理参考入口不接受无法核对的外部“outside mass/max”声明。真实大词表的来源适配以后另审，本版本不从 logits 静默生成近似有理概率。

算法按 a_c p_c 降序排序，以稳定的竞争项标识打破排序 ties，扫描有限前缀，求 t=(p_y+Σ_Bp_c)/(1+Σ_B1/a_c)。最终用严格 a_c p_c>t 生成 active 列表，等号另记 zero_multiplier_ties。输出重新检查 F(t)=0、正性、归一、margin 和 KKT。

返回记录至少包含：

| 字段 | 含义 |
|---|---|
| compressed_parent / compressed_q | 同序 J 与 outside 的精确概率 |
| t / active / zero_multiplier_ties | 唯一目标概率与确定分类 |
| lambda / mu | 精确 KKT 数值；lambda 必须为 1 |
| exp_logit_shift_by_edit_row | q_j p_O/(p_j q_O)，正 Fraction |
| q_full | 按 q_v=q_O p_v/p_O 恢复的参考完整概率 |
| logit_shift / numeric_kl | null，明确未求对数及数值 KL |
| source_context / work | 共同身份和真实工作记录 |

外部直接代回 A=p_O+Σp_j exp_logit_shift_j 可核对 q；无需调用 exp 或 log。正的 KKT 记录证明本有理参考概率问题的最优性，但不证明某个浮点预算已满足。

## 4. 物理统计、共同解与所有者恢复接口

拟议三个几何接口：

- make_physical_statistics(context, owner, coordinate_ids, H_s, K_s, trace)
- aggregate_protected_statistics(context, complete_statistics, trace)
- recover_owner_coefficients(context, local_block, local_statistic, common_solution, trace)

第一接口计算并返回三种带角色的精确统计：

A_s=H_sᵀH_s，Q_s=K_sᵀK_s，M_s=K_sᵀH_s。

axis 分别为 target×target、protection×protection、protection×target。统计与本地 H_s/K_s 完整规范内容绑定。它们不是 data-shard 的 normal-equation S/g，也不是独立 full-target 权重解。

聚合入口要求完整、无重复的固定所有者清单、物理坐标无交叠且覆盖被冻结分区、共同 Context 一致。按固定清单顺序求 A/Q/M，并执行独立门：

1. Q 精确对称 PSD；A 精确对称。
2. RREF 解 QT=M，所有右端列均可解；free variables 固定为 0，记录秩、pivot 与约定。
3. 重新精确核对 QT=M，构造 G=A−MᵀT，要求对称 SPD。
4. 精确求 G⁻¹并核对左右逆。

PSD 可采用精确对称消元：剩余对角全零时只允许剩余矩阵全零；否则选首个正对角并置换，取 Schur 补。负对角或零对角下非零交叉项拒绝。SPD 需每步严格正 pivot。所有 Fraction 运算和检查都计费；不以浮点特征值阈值代替。

仅 Q 的值域选解使用 RREF，不要求 Q 可逆。返回的 T 标为 rref_free_zero_solution_of_QT_equals_M，不称 Q†M。任何该方程的精确解都给相同 K_sT 和 G，依据 peer §5.2 的 lemma。

G 奇异时返回 TARGET_GRAM_NOT_SPD；含义是本满秩直接构造接口不适用，不能写成“所有目标不可达”。本版不新增伪逆或耦合 KL/QP 求解器。

所有者恢复先重算本地统计并核对绑定，再求 E_s=(H_s−K_sT)G⁻¹。不强加 K_sᵀE_s=0 的局部门，因为保护可能依靠不同物理块的贡献抵消。共同输出可用以下三个全局恒等式核验：

Σ_s K_sᵀE_s=0，Σ_s H_sᵀE_s=I，Σ_s E_sᵀE_s=G⁻¹。

任意后续实数 D 都通过 ΔW_sᵀ=E_sDᵀ 恢复。当前返回 E_s 和概率比值，尚未将非有理 D 物化。若另用一个小有理 D 检验三个恒等式，那只是几何控制，不是把概率比值误作 D。

聚合检查 PSD/值域/SPD 本身不证明统计来自声明的真实父模型；实际来源仍需完整冻结和读取绑定。在这个参考设计中，所有统计由同一有理块构建；未来远端提交需另有可信来源或验证流程。

## 5. 有限预算与失败语义

拟议参考常量如下；实现时随源码冻结，不能在失败后自动放大：

| 项目 | 设计上限 |
|---|---:|
| 单个局部矩阵轴、m、n、小型完整有理词表 V | 32 |
| 编辑行 k | 3 |
| 逻辑物理所有者 | 4 |
| 每所有者物理坐标 d_s | 32 |
| 累计物理坐标 | 128，即四个局部块的总清单 |
| 规范 Fraction 分子/分母位长 | 512 |
| 每次主要入口的受检查有理算术/比较工作 | 100000 |
| 规范单消息 | 65536 B |
| 聚合输入或结果 | 262144 B |

m×m 的 Q 和 n×n 的 G 分开处理，不组装 (m+n) 阶大矩阵或 36/44 行 margin-QP。任一实际 dense 矩阵轴仍≤32；累计 128 是四块清单上限，不能据此调用旧 typed V1 的 128 维对象。当前只提出新接口，既有 typed V1 不因此自动获得新 schema 或运行资格。

不同上限不能同时推出任意数据必成功；位长和消息预算可能提前拒绝。小有理完整词表的上限也不表示支持真实 50304 词表入口。

每个入口接受 caller-owned 的空普通 dict trace。进入即记 attempted、stage、source/context，建立整数 work counters；所有成功或异常路径 finally 保留 JSON-safe 的已观察计数、completed/status/error。输入拒绝也有记录；失败不能增加成功数。非空 trace 在入口拒绝，不覆写来访对象。记录投影候选、比较、Fraction 运算、pivot、统计乘加、重算验证、身份字节、实际读取与输出字节；不把投影称为“零优化成本”。

规范位长每次有理运算后检查；两个最多 512 位操作数产生的临时整数也需有明确有限上界。比较产生的交叉乘积和规范化 gcd 属于真实工作。输出写入 create-only；失败原件保留，不能覆盖后重试。

所有失败都保持输入不变，不发候选，不做自动精度提升/预算提升/重试。资源未知终态不能记完整 CPU/RSS 为 0，须 null 并另列已观察数据。未来有界 operator 可逐字复用已审 cleanup，但新 source/input freeze、输出库存和 wrapper 仍需单独审查。

## 6. 最小有限资格方案

详见 FINITE_QUALIFICATION_PLAN_V1.json。计划 8 组，单个标准库有界 child；仅覆盖新增公式/统计角色/失败边界，不重跑旧 typed suite。公共 API 尝试硬上限 64，内部专用矩阵门调用上限 16，独立活跃子集候选检查上限 32。它们是执行前预算，不是已观察调用数；实现完成后须先列出精确预期调用清单再冻结。

核心独立判据：

- 概率 oracle 枚举小例的所有活跃子集，用原始 p/a 求候选并检查阈值，区别于被测排序前缀扫描；随后独立逐项核对完整词表 margin、KKT、反向比值恢复。
- 几何 oracle 从原始小 H/K 直接 Fraction 乘加，检查 QT=M、三个 E 恒等式、实际端点与保护；不调用被测的统计/矩阵函数作为答案。
- 只做固定原顺序和一次交换顺序，不做阶乘排列、随机搜索、维度扩张或任何真实模型/NPZ。
- 有限成本包括所有参考 oracle、分数规范化、序列化与校验；不给参考函数漏账。

计划接受的公开手算答案包括：非活跃竞争项概率保持不变、outside max 与总量不同、零乘子 tie、局部保护贡献相消、奇异 Q 的不同 T 但相同 K_sT、奇异目标 G 的范围拒绝。不能仅检查“函数返回”或将实现自己的中间输出作为唯一 oracle。

拟议 wrapper 预算为 1 CPU、256 MiB、CPU 15 s soft /16 s hard、wall 30 s 加 5 s cleanup，工件总上限 1 MiB。实际 operator 未编写，资格尚未准入。只有 root 全文审查实现、封装与调用清单后，才可唯一执行；本设计文件本身不构成派发授权。

## 7. 下一步接线边界

概率输出、E_s 和 Context 可作为一个新的类型化理论对象交接。若要进入原生编辑，仍需要：

1. 从冻结真实 logits 得到带误差界的概率/exp/log 处理，不把它们重命名为精确 Fraction。
2. 由比值求 D，并控制 log、矩阵恢复、存储写回和原生 forward 的误差。
3. 复核实际物理 head、别名、父版本、保护和目标 margin；按真实前缀/stop 语义检查 greedy。
4. 单独统计特征、概率投影、求解、通信、写回与原生验收成本。

本参考的消息是规范有理记录，字节数不能与论文的 F64 数值载荷账本混用。115 轮只是该指定账本的代数门槛，当前没有对应摊销实验。
