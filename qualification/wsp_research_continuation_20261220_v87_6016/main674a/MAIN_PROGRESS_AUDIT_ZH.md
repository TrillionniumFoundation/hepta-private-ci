# Hepta Neuron：固定 main 674a3ce 的新增研究审计

本次审计固定 `hepta-private-ci@674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac`。从上次固定的 `2ab6b604e32ba201ef10403bf54b60d6e3ac7a96` 起，逐段取得全部 61 个线性提交，核对完整父链，枚举 494 个不同变动路径；随后读取并保留 16 份关键报告／表及 3 份 CE 原始结果／审阅。19 份原文合计 332,597 字节，全部重新计算 Git blob 身份并与来源一致。`SOURCE_READBACK.json` 和 `SOURCE_SNAPSHOT.json` 给出范围和身份。这是固定来源的实质审阅，没有重新运行这些科学实验，也不是声称逐行审完 494 个文件。

报告日期采用本会话用户日期 2026-12-20；来源中的 20261221/20261222、原提交日期和原事件编号保持不变，不据这些异步环境时间推算本会话持续时长。

## 1. 新结果把端到端缺口定位到了哪里

目前支持的结论是：固定特征的局部参数编辑可以带来开发集收益，但可达性、决策边界、风险目标和表示容量共同限制收益。解析算子正确不自动使这些条件成立。以下结果来自同一固定来源，原始数字及限制均保留。

| 新增证据 | 实际观察 | 对后续编辑的含义 |
|---|---|---|
| 147 参数 root-occupancy 编辑 | 8 个闭式方向、24 个直接候选，对照 4 条 Adam 轨迹、20,000 步、24 个候选，48 个均保留 | 比较的是相同读出范围及固定目标下的具体方法，不是全模型训练的普遍替代 |
| 最佳 anchored occupancy 方向的可达性 | 392 个状态动作改变，但只有 16 个改变状态根可达；15 个世界出现首次策略分歧 | 需要针对占用概率和首次分歧定位，单看全状态拟合会把计算花在无收益区域 |
| 精确 conservative safe-ray | 三个方向、两种安全律；所有最终候选 0/76,984 个动作改变、177 根收益全零 | 参数移动和安全门通过不能算能力提升；保守全状态门可能限制在原行为区间 |
| 固定 C 终点保留控制 | 305 个精确最优候选、1,044 个固定 η 子问题；两律逐根门交集 232/305 | 该控制族能降低风险，但仍留下 73 个至少在一律失败的根 |
| 固定 C 的 66 根上界 | own 风险约束下，该族精确最优均值仍低于 E6/R3 中较强者 | 继续细调同一终点概率或在同一族内训练无法修复这 66 根；必须改变策略族的某个固定条件 |
| 全局混合风险 | all/IID/OOD × 两律，相对 E6/R3 的 12 个比较均提高均值、降低 pooled CVaR95 | 局部门失败与总体目标改善可以同时成立；验收前必须选定目标 |
| 精确参数字层 | 32 个合成点最终均可行，其中一个新失败点回退零；另有 12 个布局夹具通过 | 数值落盘资格已增强；此结果没有实际 checkpoint／模型前向，不能作为收益结果 |
| Belief49 安全区间 | 方法和代码准备，尚无本方法实际结果 | 保持为待执行研究；不能与已完成实验合并计数 |
| real147 安全投影 V1 | Python 3.14 延迟 AST 依赖在第一轮模型调用前被原白名单拒绝 | 是依赖装载缺口，不是投影或模型质量失败；源码修订须另立版本保留旧结果 |

来源：[root 编辑及完整表](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_root_policy_edit_20261222_a467)、[safe-ray](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_safe_ray_r2_20261222_a467/RESULT.zh.md)、[固定 C 完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/rog_audit_migration_v6/final_results/Hepta_FixedC_305_Completed_Results_20261221_ZH.md)。

## 2. 直接编辑与传统训练：目前真实比较支持什么

以下是保存的 177 个开发世界的平均净支付增量，相对于 E6。所有世界此前已曝光；independent 指另一个固定转移律，不能改称独立样本集。

| 固定组内选择 | learned 均值增量 | independent 均值增量 | learned pooled CVaR 损失增量 | learned 调用数增量 |
|---|---:|---:|---:|---:|
| anchored + occupancy 直接编辑 | +0.007527058 | +0.007476381 | -0.002967413 | +0.018223994 |
| absolute Q + occupancy 直接编辑 | +0.009438424 | +0.009364419 | +0.000553102 | +0.000705084 |
| anchored + uniform 直接编辑 | +0.005246645 | +0.005225248 | +0.003114466 | -0.014938990 |
| absolute Q + uniform 直接编辑 | +0.001463777 | +0.001825857 | +0.008838061 | -0.053508630 |
| Adam anchored + occupancy | +0.007632082 | +0.007469825 | +0.000472720 | +0.030951074 |

直接 anchored 编辑在 learned 平均收益上略低于 Adam，在风险及调用成本上更好；在 independent 平均收益上略高。两者不构成无条件排序。在简化目标 `J = E[R] - κ CVaR95(loss) - c E[calls]` 下，保存表给出的 learned 差值约为

`J_direct - J_Adam = -0.0001050247 + 0.0034401324 κ + 0.0127270792 c`。

这里仅是原表小数的代数显示，不是新实验，也不是已经登记生产价格的完整 NDU。不同组选择的 alpha 并不全部相同，组内赢家比较不能冒充严格单因素消融。

同样，177 个世界的总体微小优势不能代替目标分布的结论。在原 IID72/OOD72 等权子集，直接方法减 Adam 的平均收益是 learned -0.001036284、independent -0.000894605。main 的 1,024 新世界设计已经据开发方差冻结，但 `new_worlds=0`；20,000 行 bootstrap 资格和已有 16 世界运行资源资格均不是新样本确认。其正向 0.01 效应功效只是设计假设，不能拿来证明当前负的开发差值将转正。

来源：[AUDIT_RESULTS.tsv](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_root_policy_edit_20261222_a467/AUDIT_RESULTS.tsv)、[CONFIRMATION_DESIGN.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_root_policy_edit_20261222_a467/CONFIRMATION_DESIGN.json)。

## 3. 从 head 修复到完整控制仍有实质距离

固定完整 learned 图上的 C 策略是具有全部已保存图信息的期望收益参照，不是同容量的 147 参数网络，也没有优化风险 NDU。直接 anchored 编辑相对它仍有 learned 0.108972304、independent 0.113922226 的平均差距，132/177 个根严格落后；只填上原 E6 至 C 均值差距的约 6.46%。这既不能当作可直接部署的 oracle，也表明当前小读出编辑远未耗尽任务中的可用控制收益。

终点控制给出了更强的局部结论：在原 C 的信息收集路径、停止时刻、提交方向、cell 轴、风险预算和零新增控制价格全部固定时，66 根的最优上界已经不足。对这 66 根继续增大终点保留概率的精度没有作用。需要离开至少一个固定条件，例如允许改停止时机、获取信息、双通道选择，或增补真正可用的状态表示。这一结论的范围不能扩大为所有权重编辑不可行。

新增 first-passage 费用审计还发现 6,252 个状态／law 节点存在多个精确累计费用前缀，最大分歧仅 `3/144115188075855872`。经济量级很小，但固定 η 的路径尾风险 DP 若依赖累计费用，状态键必须表达真实费用前缀，或给出明确误差界。不能把原状态的一个 F64 charges 值自动视为所有历史路径精确相同。

来源：[C_REFERENCE.tsv](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_root_policy_edit_20261222_a467/C_REFERENCE.tsv)、[BOUNDS_AND_PREFIX.zh.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_root_policy_edit_20261222_a467/BOUNDS_AND_PREFIX.zh.md)。

## 4. 全局 NDU 与逐根安全必须分开登记

固定 C 终点候选的全部 305 世界等权混合，相对 E6 的均值约提高 learned 0.040096298、independent 0.041019631，pooled CVaR95 损失分别降低 0.056059706、0.056981199。相对原 C 则牺牲均值换取风险下降。简化风险价格 κ 的临界值约为 all 1.365/1.402、IID 5.538/5.490、OOD 0.608/0.615；世界权重和风险偏好改变排序。

这些结果来自对全部保存支付 PMF 的定向整数包络，保留所有世界和原子。它们补上了混合尾风险的数值可核验性，但没有消除原逐根失败、注册真实世界到达权重或部署成本。真正的全局目标若允许风险预算内的根之间权衡，就不能同时把每根严格非回归当作已由目标推导出的必要条件；若产品必须逐根非回归，现有候选仍不能通过。

来源：[全局混合风险报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_global_mixture_risk_20261221_0b80/Hepta_Global_Mixture_Risk_20261221_0b80_ZH.md)。

## 5. 先修真实数值缺陷，再评价算法

`7de66ac4127a4053dd6722c56c65fb0a0d2e3266` 已在四个 Rust/Python CE 实现中把 `max + logsum - target` 改为 `logsum - (target - max)`。它防止大公共 logit 偏移导致本来同分布的模型被错误判为 CE 改善。根审阅读了完整八文件 diff、原 native 结果及其 root/独立审阅：原普通控制 4 项通过、原指定语义失败 6 项复现、修订后 10 项通过，格式化后八个有效文件保持与已测试字节一致。

本轮只复核已保存证据，没有重跑该事件。这个缺陷已由实际函数夹具定位；证据没有声称历史 checkpoint 曾产生这些极大偏移，也没有把 CE 修复当作交易或控制收益修复。未修改历史训练结果。

来源：[固定 CE 修订](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7de66ac4127a4053dd6722c56c65fb0a0d2e3266)。原结果 Git blob `3454097111a091bbf881a2d7d21824c6026bdb4b`，root 接受 `9510f7d82085e06972b8f25b9c6140dd99134afb`，独立审阅 `72b70773da9e4f7ca535e6bc7812cdfeccce1731`，完整保留于本包 `sources/git_blobs/`。

## 6. 当前并行实验应如何使用这些结论

本次最新 main 审计不改写已冻结的 E3 GPT 编辑、C82 Adam 对照、N85 八参数增广或 H85 HIA 字级生命周期。

E3 用真正独立启动的 GPT 提出程序，已产生实际 2,688 个 F32 字候选；质量须等 B 的固定实际生成和恢复记录。C82 的模型和相同参数范围已真实训练并评价；比较端点读取器在 B 质量揭示前冻结。两者的生成成本、验证成本和失败历史各自保留。N85 针对旧 147 维的实际表示限制，检验固定八个额外槽能否突破原精确分离见证及是否改变收益。H85 则证明实际 HIA 来源与参数写入／恢复的连接，不能仅因事务成功就推断质量提升。

Pocket4 当前观察仍只读；其训练内存门、真实输入与共享 marker 评分语义独立保留。上述 HCSN/J196 世界和公开 Qwen 并不等同于 Pocket4 正在训练的 321M 交易模型，证据不跨任务外推。

下一份 `REACHABILITY_NDU_DERIVATION_ZH.md` 给出本次推导：如何以候选真实占用和单一全局 η 连接权重编辑与 NDU，以及费用前缀、Reset 和浮点落盘应怎样进入验证。这些推导是方法论增量，实际模型提升仍以各固定事件结果为准。
