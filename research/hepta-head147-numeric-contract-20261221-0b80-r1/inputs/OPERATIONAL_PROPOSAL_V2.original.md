# 147 参数行动间隔修复：实际接口与下一协议草案

状态：仅准备；新增 fit / forward / advantage / DP / PMF / 世界均为 0。本文不授权科学执行。

理论依据是根代理文件 /workspace/scratch/0b80cd98f64f/stop_decoder_geometry/Hepta_Action_Margin_Reward_Risk_Proof_20261221_0b80_ZH.md，9,725 B，SHA256 8816647564038ac6e491e640b98c2a358cabb343679f27b673850681134074e9。已全文静读：own-law DAG 改进、固定父根 eta 的 hinge 充分条件、pooled CVaR 边界、索引平局和单间隔最小范数式正确。实际“可达”应相对于事先指定的初始状态集合；不能从一个根的可达闭包延伸到未覆盖的初始状态。

## 1. 修复族与明确不承诺的结果

固定 E6 core、W1、H48 和 Belief 第四头，只改前三行 W2[3,48] 与前三个 b2，共 147 个 F64 数。原 Q0/Q4/Q5、sigmoid、合法掩码和 first-legal 规则不变。完整读取原 48 项 @ 加 bias 的数值 producer，不使用拼接 49 项 dot 冒充实际执行。

已成功诊断发现 development_174/state18 的父 E6 已 own-C 最优；新编辑把 Continuation1 改为 2，造成 0.7402208371551873 own regret，全部归入 Continuation。此状态上的修复属于撤销损害，不是相对 E6 的新提升。六组 H/mask teacher 冲突也不证明不能改善根收益；安全集合交集仍包含共同父动作。

## 2. 已核的真实数据接口

原比较提交：TrillionniumFoundation/hepta-private-ci@ee71992b317f7af6de27b6fd554d91e5303804c3，research/wsp_ownc_head196_comparison_20261221_0b80。

完整原 CAS ZIP：152,472,944 B / SHA256 0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641。保存诊断 manifest INPUT_MANIFEST_V3.json：6,128,785 B / bd1af650be939e7929250246099856100105bdcaceadbd7755597180f00b5d52。文件索引是 files[logical_name]={bytes,sha256}，ZIP 成员为 assets/<sha256>。

| cases[] 字段 | 已实际核验的合同 |
|---|---|
| ordinal / output_name / case_id / group / split / states | 固定世界顺序、边界和状态轴 |
| world | root=0、states、六列 masks；候选进程不能得到其中 evaluator-only 内容 |
| hidden | 解码长度 states×48×8，每行 384 B，F64 little-endian |
| forward50 / out0 | Q6+诊断+mass33+bank9；out0 与 forward50 索引 [1,2,3,7] 逐字相同 |
| baselines.e6.actions | 实际父动作；已按保存 Q/mask 核 first-legal |
| baselines.e6.laws.learned.canonical | 父 canonical 二元支付的全状态剩余回报 value；必须与同 canonical PMF/fee 相符，不能取 legacy 或 teacher optimal value |
| baselines.e6.laws.learned.pmf | 父 occupancy / 完整 PMF；固定 eta 只取 own 父根分布 |
| baseline_summary | calls 等原 producer 字段，不能假设 baseline PMF 自带 calls |
| candidates.direct_q147.tail / actions | 已封存旧参考编辑的输出与动作 |
| teacher_optimal / teacher_witness | C 目标与原 Bellman 资格，只有解释用途；不是 Q^E6 |
| top.parameter_seal / action_seal / original_protocol | 参数、实际动作、源与旧事件绑定 |

字段出处已完整静读：pinned_io.py a2c11e3e290e35f891c496707eb237b1c20e2f1aa8dc830a7ec30f48640953aa；state_diagnostics.py 2f8d95662390e49a85c2f82c63a29358171b79729430fd0b90923d66744d4758；causal_diagnostics.py 78e935531d16fea13aad604f1a8c60154fc8bd82cdd23f9565b8c6e851b1f0b2。

分析 manifest 是联合资料，不能直接作为候选 loader 的权限。需生成独立 allowlist，只包含 checkpoint tables/confusion、public、完整允许状态、父 H/Q/action、own law graph/value/PMF 与固定 reference 参数。own graph 应绑定已验证的 checkpoint-only C_RAW_OWN_GRAPH 来源。truth NPZ、independent transitions、independent value/PMF 不交给构造进程；只在参数 seal 后进入评价进程。

仅 development177 的 76,984 状态构造约束。两个已曝光的 64-world 共 128 世界作固定外审计，不用于目标、margin、reference 或 solver 选择。全部 305 仍属已曝光数据。

## 3. 建议的固定双臂

两臂均以已封存 direct_q147 的实际参数差 delta_ref 为参考，目标 0.5||delta−delta_ref||²，沿旧前三头同一 rho 球：

- reward-safe：禁止 own reward advantage 为负的动作越过父 anchor。
- reward-and-hinge-safe：再禁止固定父根 eta 的 hinge advantage 为正的动作越过 anchor。

E6、R3、旧 direct_q147 作控制；不重新拟合。固定选 q147 是因为其参数范围及 belief 不变与新族一致，不在新结果后改选 PGD 或 epoch。只最小化 ||delta|| 而只施加保持约束会得到平凡零解，因此不使用这种含混目标包装“修复”。

对 unsafe b<a0，固定保护余量可取父实际正分数差的一半；b>a0 使用零余量。其他 safe 动作可以超过 anchor。相同 H/mask 可按 unsafe 并集合并，必须保留全部成员身份。中心为保存父分数+phi·delta 的线性 surrogate，不声称与新 F64 @ 的舍入逐字相同。最终必须按实际参数、原 producer 和真正赢家重新核安全集合。

在理想闭凸约束包含零的前提下，投影的范数不超过参考差范数；实际序列化仍做 Fraction 球检查。加入数值误差裕量或促进行为后不再无条件假设零可行。

首版不强加任意“促进行动”。若随后需要，应另冻规则，例如只在 177 个根中按既定顺序选首个 reward 严格正且 hinge 非正的动作，并对所有合法竞争动作加索引一致的胜出约束。该扩展可能不可行，不能扩大半径或改阈值追通过。父可达的非根状态也不保证在新策略中可达。

## 4. Hinge 输入和新增计算

先核原 CVaR95 的实际 loss/tail-mass 定义；若 tau=1/20，按 exact PMF 规则固定父 own 根的最优 eta0，整 episode 不变。每个 world/eta0 需一次新增 scalar hinge backward DP。

累计 fee、终端总回报及必要 history 必须包含于状态。若原图合并了不同累计 fee 的路径，必须先明确 state augmentation 与数量上界；未经审阅不能默默扩图。reward 即时收费与终端总回报两种记账不得混用。

两臂的约束覆盖 177 的所有状态，不能只覆盖父 occupancy 正的状态。封存后实际赢家同时满足 reward>=0 和 hinge<=0，才能套用根证明的 own mean/CVaR 条件。它不保证 independent law、R3、pooled CVaR 或所有风险度量。固定旧 0-DP 诊断记录不变；新增 hinge DP 另计。

## 5. 约束数量与资源实现

每状态最多五个非父动作，故 development177 每臂最多 384,920 条约束。密集 147 系数表需要 452,665,920 B，不能在 512 MiB 合同中再叠加输入和求解器。全部 305 类似密集表需 789,160,680 B。

使用 H 行引用、anchor/action、右端和严格位的稀疏记录。每条最多涉及两个 49 维块；两动作均固定时系数为零，要核常数可行性。开发 H 原字为 29,561,856 B，可按 world 流式处理。固定约束顺序与 hash，乘子与可行性残差记录 绑定原记录。存在不超过 147 个独立方向不等于算法只需 147 次更新。

下一源码包必须固定一种有界 active-set/dual 算法、退化/rank 处理、最大更新与扫描次数、独立乘子、可行性和最优性残差核验 和失败规则；目前没有选 solver 或执行。不得把 F64 success 当最优性证明。约束证书、球和实际动作三个门分别记录。

在执行协议前完成 metadata/code 闭包：每 world own 边数、fee 状态合同、Fraction 字符长度/位界、reference/rho 原字 SHA、输入 allowlist、profile、操作上界及 writer 分区。可供审阅的初始资源提案是单核、1 GiB AS、600/660 秒 CPU、900/960 秒 wall、256 MiB 写前输出；必须由实际源码/计数证成后再冻结，不允许运行中扩容。这不是执行授权。

计账分开列 own Q^E6 一步计算、hinge DP、约束生成、solver 更新/扫描、参数 seal、实际 cached-head、两 law DP/PMF、证书及回滚。旧失败和重复工作成本保留。

## 6. 前瞻性验证草案

现在不取熵、不生成新世界。只有新候选通过预先固定的 305 资格，才申请一次 prospective64：32 IID+32 OOD，完整历史 public-signature ledger 更新并排重，不沿用猜测的历史数量。

先封存两个候选、评价/失败门、生成器和 ledger，再一次取新熵，先封存全部 64 世界后任何 Actor。同一新数值 epoch 匹配 E6、R3 两父以及旧 q147 和两个新 tail；固定原 @，不混用 BLAS/checked_mm。优先正式可用的 Colab/Kaggle CPU，具体 profile 或输入限制确实不适用时才记录后使用 ROG，不借 UNKNOWN 或 owner 不明会话。

independent 数据只在参数 seal 后供评价。两 law 均保留 root/state 回报、完整 PMF、CVaR、调用、费用；不能在新 cohort 上调 margin、重投影、换 reference 或补抽。仍须真正的 NDU objective/price 和生产 owner 准入，任何有限研究通过都不自动 adopt。

## 7. 下一步边界

本文件可用于根选择并授权源码准备，不能直接运行。需要补齐具体允许图 schema、参考参数/半径 pin、求解器与资源证明，才形成可审的唯一执行协议。数据操作、候选优化和新 cohort 均尚未发生。


## v2 语义与充分性修订（零新增科学执行）

根理论已发布于 private-ci commit491afc9faac5849b6bbd061eba4706c07b622a28；本目录保留本次逐字副本与SHA。原v1提案5f7f3666…原样保留。

1. canonical 全状态 E6/R3 values 已在既有305资料保存。evaluate_heads.py 对每父、law核 complete binary PMF 的 exact mean == canonical_values[0]，另核同PMF CVaR。新 reward advantage 使用 canonical V_remaining、同 normalized own graph 和即时fee；前缀已付费在 advantage 中相消。legacy仅历史对照。
2. exact_graph.complete_pmf 在每个原state下另存 masses[i][累计fee]，不能据state编号断言费用唯一。若state/history不能唯一恢复费用，hinge须在(s,f)定义。STOP为max(f−eta,0)；SUBMIT按正确/错误概率混合max(f−1−eta,0)、max(f+1−eta,0)，Continuation沿child,f+fee。覆盖所有合法新路径，父policy的费用桶不足。先纯源审字段与构造；若仍需扩展，先冻结计数算法/上限/资源，再申请一次有界计数。当前没有做扩展传播或hinge DP。
3. 允许输入应物理导出为单独CAS包，除逻辑allowlist外也不包含 independent/truth 资产。准备器按固定源索引取允许字段和原字，不按oracle结果选择记录。候选进程不能打开完整联合评估ZIP。
4. 两安全子族仅充分，非所有可行改进的最优集合。父STOP R=0、tau=1/20、eta=0；候选R=+1概率99/100，R=−1概率1/100，均值49/50且最坏5%损失CVaR=−3/5均改善，但固定父eta hinge期望1/100>0仍被充分门拒绝。不能由投影无改进推论任何编辑都不可能。
5. 0在闭凸安全集时，q147-ref投影范数不增，向父缩回也保持理想线性安全；实际F64球/decoder仍单独核。加入强促进行动后不沿用零可行。返回父动作只算去损。
6. 有界solver达到预算或乘子/可行性残差未闭合，明确incomplete；不自动pass，不扩预算或换solver追成功。
