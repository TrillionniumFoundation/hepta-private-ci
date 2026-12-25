# 当前 main 与 HIA 集成分支的增量审计

审计日2026-12-25，引用观测15:09:58 UTC（America/New_York 10:09:58）。
本文补充13:36的原路径清单，旧来源和新来源分别保留。

## 1. 来源与覆盖

| 来源 | 固定窗口 | 本次覆盖 |
| --- | --- | --- |
| main | `c85ff8b89a7111f5deb37e0c42434ab78dac2026` → `ace1a657dbf6fb6782db82fac17465eb04e18c9d` | 4提交、38新增路径；均在WSP续行目录；核读总结、证明、公开结果、不可达见证及关键实现 |
| HIA集成 | `2196bbf23f32abb3ad93e8ceab6014fa161c62e6` → `86b606cd8c77e700faf0eca27fa5563ad33b7e24` | 两个Git树完整列出953变更路径；定点核读Cell数值、Memory退休／交接、构建与总计划 |
| 远端heads | 5920 → 5923 | 新增3、变化6、删除0；引用枚举不等于全部正文审计 |

GitHub compare只返回HIA增量前300项。补用固定Git树的
`git diff --no-renames --name-status`得到953项：codex-rs 28、docs 1、hia 12、
experiments 52、research 437、tools 365、qualification 42、evidence 12及另外5项。
见[完整路径差分](results/hia_integration_changed_paths.json)、[main增量](results/main_incremental.json)、
[引用差分](results/remote_heads_incremental.json)。未逐行审计953个文件。

main此次未修改产品Rust或canonical架构文件，既有DecisionCell／Circuit／Organ方向未变。
已撤回材料仅记录当前树元数据，不从Git历史重建私有原件。

## 2. main：权重编辑的阻断已定位到执行合同

固定目录：[WSP续行研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67)。

### 原159参数头的固定终端冲突

结果为 `fixed_decoder_unreachable`。原头仅编辑WAIT、READ、REPAIR；正概率可达的deadline行
只允许STOP与两个SUBMIT。目标STOP分数0，固定竞争分数
`593601072100493/2251799813685248 > 0`；两者不依赖任何可编辑参数。
因此固定目标在原执行合同内不可达，且不依赖参数半径或优化器状态。

核读 `SOURCE.py`：先核mask、原特征字节和固定解码，使用精确dyadic数比较终端分差，
发现冲突后保存返回，另处理最低索引tie。原结果记录12次Actor预测、8个目标行、
0次新LP、0梯度、0权重候选、0新世界。本次未取私有checkpoint／特征或重跑科学实验。

来源：[精确见证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67/continuation159_fixed_decoder/FIXED_DECODER_WITNESS.json)、
[公开执行结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67/continuation159_fixed_decoder/PUBLIC_RESULT.json)。

LEARN必须区分PERC特征、PRED状态、CTRL风险参数、ACT合法动作／终端解码与权重。
增加同一continuation头的维数或BP步数不能改变固定终端分数；修复须另立控制合同并验证完整策略。
这不证明所有159参数策略的质量上限，也不排除其他可行策略。

### 三预算NDU与整数根门

既有396节点、437边来源世界完成276个CVaR阈值LP；数值候选另经精确算术检查。
新策略primary J=0.0041372423770511925，上下界仍有约1.1334e-15非零差距。
相对support_safe的primary增量约0.0005254113；已曝光secondary J却由0.0260678232降到0.0243582548。
secondary不是新确认环境。

新根门使用均匀u32输入与 `draw < 427465620`；固定续行下K通过两来源law预算，K+1违反风险预算。
向下舍入的浮点概率仍可能与离散随机格点组合产生向上的真实接受概率。
来源质量、原生比较、159续行可实现性、episode恰好一次和参数联合发布是不同环节。
终端冲突意味着单独合格的根门尚未构成完整策略部署。

来源：[三预算结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67/ndu_budget_lp/README.zh.md)、
[根门结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ace1a657dbf6fb6782db82fac17465eb04e18c9d/research/wsp_continuation_20261225_3b67/root_coin_math/RESULTS.zh.md)。

### LoopedWSP机制复现与最新研究

新增归档报告Colab执行官方固定权重：八个迷宫均合法最短并与独立BFS相同；四个小迷宫generic执行器匹配；
同八例只运行一个循环时零例完成；Hanoi三例合法最优。这是已有权重的机制复现，未产生新Agent发现轨迹、
梯度或生产checkpoint改善。本审计未重跑这些基准。

2026-12-24的 [Looped Weight-Space Programming](https://arxiv.org/abs/2612.41432)
把算法一步写入循环网络块；2026-12-22的
[Weight-Space Programming as Knowledge Editing](https://arxiv.org/abs/2612.36214)
报告编辑Agent仍常采用已有方法，部分新机制迁移有限。两篇均为预印本，已核官方arXiv页面。
可解释小模块适合作为LEARN对象，独立确认、保留性和全流程时间／质量比较仍须执行。

## 3. HIA集成的工程增量

### 成对经验模型与受控价值表

`hepta-bellman-operator` 新增(outcome,next-state)成对经验模型、固定eta的entropic backup、
1至64动作完整候选表及原冻结数据准入接缝。已核读 `joint_entropic.rs`、
`joint_action_table.rs` 与 `NATIVE_MAPPING.md`：count/sample_count用于原经验质量；
全部正支持后继须提供固定continuation；net reward已扣费用；中心化、expm1/log1p、补偿求和
稳定F64点值；正质量下溢拒绝；整表预检查结构工作量并传播取消／截止，失败不返回部分表。

这些是CTRL／PRED的Rust积木，名称native不表示这些函数已HIA lowering。
数值与总体误差界仍为None，无隐式STOP、reset、时钟或在线选择；结构工作单位不是MAC、
墙钟或跨调用累计预算。本affine分支的ROG测试不覆盖这条不同集成分支。

来源：[映射说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/codex-rs/hepta-bellman-operator/NATIVE_MAPPING.md)、
[backup源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)。

### Memory原writer退休与handoff

增量永久关闭退休generation的新guarded write，先排空原owned tasks，再捕获／关闭原pool，
pool关闭后再次等待owner任务确认。`OwnerFences`同时持有原writer锁及原CognitiveStore恢复fence，
随原生session保留；清理物理状态未知时继续保持fences，防止误放行另一恢复generation。
本次核读实现差分与新增handoff测试位置，没有执行该分支门禁或宣称默认生产完成。

这支持沿用原MEM生命周期与单写者。参数with-current、Memory退休fence和FinalUse分别保护
不同事实，不能合成一个笼统权限，也不应为每个cell另建数据库／恢复服务。

来源：[退休实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/codex-rs/hepta-memory/src/production_sqlite_owner_retirement.rs)、
[handoff测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/codex-rs/hepta-memory/src/production_sqlite_owner_handoff_tests.rs)。

### HCSN参考和真实HIA子算子

集成收纳已有共享时钟移动边界网络、已知目标的隐式编辑和Q30边界更新。
共享时钟按宏步起点的旧层状态传连续margin/Risk，L层有明确L−1步pipeline延迟。
已知下一margin/Risk的编辑先反解控制目标，再作仿射回归；16-anchor验证带完整数值预算，
但没有从任务标签发现内部目标或完成真实数据拟合。

Q30边界核是真正HIA direct-machine子算子，历史402例及七组4096步、共28672次native反馈已记录。
它不代表完整HCSN浮点场／伴随；独立lowering仍记录unsupported，有限运行不替代缺失证明。
本审计只读这些公开总结与元数据，未重跑。

来源：[共享时钟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/tools/hcsn/fixed_upper_moving_network_20261222/README.md)、
[条件编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/tools/hcsn/fixed_upper_moving_implicit_edit_20261222/README.md)、
[Q30子算子](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/86b606cd8c77e700faf0eca27fa5563ad33b7e24/tools/hcsn/hia_q30_boundary_20261222/README.md)。

## 4. 对七谱系下一步工作的修正

1. 保持DecisionCell／Circuit／Organ与唯一durable owner；数值内核、逻辑细胞和进程分开建模。
2. 区分状态、表征、权重、风险／停止控制及动作／解码合同，先检查可实现性，再投入拟合。
3. PRED明确实际时间、缺失、reset和pipeline延迟；长记忆不能以更多行冒充物理时长。
4. CTRL保留结果与后继的联合关系，避免把风险价值误算为边缘均值组合。
5. VERIFY分别核实际执行、owner生命周期、任务质量与下一代收益，保留对应来源。
6. LEARN将共同改变行为的权重、控制和解码版本一起采用／回滚，复用原生命周期。

本次未合并外部分支、改变线上服务，未把其他分支的历史通过数累计为本轮测试。
