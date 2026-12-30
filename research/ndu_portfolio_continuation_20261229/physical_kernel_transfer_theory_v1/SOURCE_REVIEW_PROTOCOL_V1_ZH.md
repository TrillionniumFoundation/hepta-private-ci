# 物理条件核迁移稿：范围、接口与独立审阅协议 V1

状态：SOURCE_ONLY_DRAFT_REVIEW_REQUIRED。两主稿是作者推导，尚待 ROOT 独立 peer。本文没有候选入口、RUN、数值实验、native、模型调用或新 executor；所有实际和发布门仍独立。

## 1. 固定交付与逻辑组

- PHYSICAL_KERNEL_TRANSFER_V1_ZH.md：概率集合推送、精确物理 RN、overlap、weighted completion 与联合到条件 TV。
- ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md：状态充分性、改坐标、encoder 分区、HCSN 条件耦合、共同环境原语、价值和 gain。
- BASIS_REFERENCE_V1.json：六篇原数学正文的逐字来源；不重建原14文件包、私有数据或实际原件。
- 本协议：只记录接口与审查范围，不授予执行权。
- 每个手工正文组少于500行。元数据/协议单独组，不用压缩包隐藏源码行数。

原 Law V1 的两项前提缺口及 V2 修复继续保留。本稿明确 D 是有限整数补全，C=conv(D) 是凸松弛；既有 C 覆盖、距离和 NDU 界不改。

## 2. 真实转移接口应包含的字段

| 字段 | 要表达的实际约束 | 缺失时 |
|---|---|---|
| task_preference_identity | 同 M/beta/rho/lambda、评分含义、任务输入总体和成本口径 | 不比较 gain |
| old_generation / new_generation | 实际 encoder/HCSN/decoder、随机化与源身份 | UNKNOWN |
| history_and_action_contract | 可见字段、揭示时点、合法动作、epoch/revision、预算和停止 | 不授予新权限 |
| old_calibration_event | 已确认访问、全部失败/missing、原校准行及共同覆盖预算 | 不制造置信事件 |
| row_map_and_outcome_map | 新旧 history-action 对应、联合结果及所有费用/失败分支 | 不重标签继承 |
| physical_transfer_kind | EQUIVALENT / TV / EXACT_RN / OVERLAP / PRIMITIVE_PUSHFORWARD | NONE/UNKNOWN |
| physical_relation_evidence | 实际生成机制的证明/有效事件及精确来源；不是 caller bool | 不以 Q 替代 |
| ratio_and_normalization | 精确 w、support、w·p=1、有限 W；或完整倾斜分母合同 | 拒绝伪正规化 |
| novel_support_mass | 新分支语义、kappa 范围与合法 fallback | 全不确定或 schema 拒绝 |
| encoder_abstraction | 受控充分性、公共 refinement/coarsening 或显式误差 | 不仅凭 shape |
| selection_scope | 冻结时间、菜单/统一事件、是否后选 weights/partition | 不套固定函数半径 |
| cost_evidence | 已付费事件、实际新输出/重建/求解/host、成本所在层 | 未知项 NULL |
| numerical_output | 集合、上下界、完整同一策略、向外算术依据 | 待独立实现 |
| execution_authority | 始终 DENY_ALL；运行由原 Owner/Runtime 合同独立准入 | 不可由此字段转真 |

这里是限定当前 encoder→受控状态→输出组合训练迁移的数学数据合同，不是通用权限框架或已实现 validator。没有新写入 Owner 状态、提交 checkpoint、替换 bank、更新策略或原地修改旧 source。

## 3. 必须区分的三种选择问题

1. 代数传输：旧完整概率共同事件已成立，所选版本具有同时有效的物理关系。可对数据后选映射直接做集合包含，不再把它误称新的独立采样。
2. Weighted 统计：直接用旧样本计算 w(Y) 指示量的半径，要求 w 在该批数据前冻结或被一个有效统一事件覆盖。后选权重不能无条件套单个 w 的 Hoeffding。
3. 新 encoder 分区：能从原始 h 重算标签不等于覆盖有效。需要预冻结分区、有限菜单、完整有限原语概率事件的后处理，或另有统一证明。

所有 ratio 来自实际物理生成律；Q_new/Q_old、网络置信分数、训练 NLL 或相同参数维度都不能单独担任该来源。未知权重、κ、条件覆盖或 host 费用保持未知。

## 4. 独立 peer 的固定纸面问题

A01 共同事件 E0 与传输事件 ET 的联合覆盖，不依赖独立性。
A02 随机映射 TV 数据处理及后选映射的选择有效前提。
A03 物理 RN 的绝对连续、归一化截面及空集处理。
A04 自归一化估计量的 n=1 非无偏反例与式(10)保守界。
A05 新支持 κ=0/1、空 S^c 及未知 support 的处理。
A06 D/C 凸包关系、weighted completion 非概率总质量和所有确认访问分母。
A07 Weighted 坐标半径的2K_jN并集、τ_n可无穷、W和missing范围。
A08 后选 ratio/critic/partition 与代数传输的区别。
A09 联合TV到条件TV的 d/max(u,v) 方向及稀有/零旧支持反例。
A10 受控lumpability是否保留动作、时钟、终端、费用和联合后继。
A11 改坐标核共轭的完整策略等价；不把它当输出质量改进。
A12 粗化的混合占据条件及细化后不可识别的配对反例。
A13 HCSN扰动积和界只在同合同分支成立；C恒等块/事件margin未免费获得。
A14 条件内部耦合到完整joint emission TV；原始确定输出Dirac反例。
A15 实际softmax采样器与预测Q softmax严格分开。
A16 共同环境原语的条件律、实际新decoder映射与future隔离。
A17 闭盒 beta*M 单调、均值/方差TV常数及非等深误差倒推。
A18 T推送比较模型与原旧模型的价值等价不能省略。
A19 随机费用净continuation域、费用不双计及可行域变化。
A20 严格gain/2e+plan/旧epsilon最优式的共同策略和误差预算。

这些是纸面审查点，不是执行过的20案例。所有公式只作符号证明；没有生成小数根或预求值以选择阈值。

## 5. 后继实现仍须独立批准的部分

一般 weighted/RN/overlap 集合未必属于现有 Completion-TV 核的专用 U 族。不得仅改 metadata 后调用旧 core 并声称已解一般集合极值。需要新的具体表示、精确可行性、有限工作预算和向外求解方案；或仅使用已证保守点误差路径，并明确实际 gap。

任何有理实现必须按既有概率/位数门验证乘积、LCM与归一化后的输入；超门拒绝，不能截断 denominator。统计平方根/对数需有效有理上界。当前新有理radius模块若后来通过，也只补其已审半径合同，不自动提供物理ratio或state充分性。

准备新 bank 所需真实 decoder 输出、目标评分、host和重建成本须后续单次获准取得。原训练集经验表、同capture多profile、450派生计划都不自动增加独立条件样本。现有自然核/完整主机费用未知，输出仍 UNKNOWN 或保守全集。

本稿只以不可变源 blob 供 ROOT 独审。创建该草稿不创建 commit/tree/ref；真正发布由 Runtime 串行处理。原论文、实际失败、未知H请求和所有执行计数均不修改。
