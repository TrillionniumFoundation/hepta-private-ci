# 端点评价的最小分阶段修订：核心停写稿

## 状态与范围

这份稿只有源码、相对 diff 和字节身份，没有运行、导入或资格执行。它仍需父端保存结果检查、历史等价比较和装配绑定，不能直接派发科学任务。原 118 件源码与全部历史原件保持原样。

唯一科学基线是已发表提交 `45194c4f7a1bbd1c0cecd34248171d1e1da75936` 的 strict endpoint v2。原科学 H `1a2a69c1e46-d253-18aff` 实际 exit 1；原因是显式 678 件集合与陈旧 676 计数不一致。独立 retained 只读核验 H `1a2a6c99788-d253-190fa` 的实际 0 和发表 `4a9bfeae5712d1fd00ea92bd4fed7f5a16a77b56` 是另一事实，不改变原 H。这里不重新运行原作业、不补写其终态。

## 最小改动面

新增四个小模块；四个既有文件只接入这些模块。物理 row、320 叶联合律、scorer、160 位区间、实际角色拷贝、10 个 witness、所有源与输入/owner 验证均复用。新的 Work 继承原物理预留/观察器，保持原 1024 端点、393216 Dense、661946368 forward MAC/每完整 trial 上限；不伪称 forward 节省。

| 文件 | 具体责任 |
| --- | --- |
| source/staged_metrics.py | 原 validate、score_row、history_law、expectation 与 output_mass；只后移 CE，不改 F64 评分或整数 q+。 |
| source/staged_root.py | 先收齐 512 行精确均值与 I→IT MAC 恒等式；暂存不可变 reward/四 limb 数字字节；可选原逐行 CE/root 聚合。 |
| source/staged_decision.py | 原五门名字与原 Armijo；刻画 cheap_rejected、evaluated_rejected、accepted，禁止未计算 CE 填成 false 或零。 |
| source/staged_work.py | 原物理工作单位原样；预先保留完整 CE 上限，完成时按实际阶段登记 0 或完整 CE，全部动态 exp keys 保留。 |
| source/endpoint_pass.py | 相同物理循环与数组落盘，先写 cheap trace，最后调用可选 CE；CE trace 不计为 physical forward。 |
| source/backtrack_runtime.py | 决定使用 staged_assess；work.finish 明确消费实际阶段，原 finally 恢复未改。 |
| source/backtrack_state.py | 新增 cheap_rejected 终态；可选门严格验证，k-major 首过停止与失败不可续跑未改。 |
| source/backtrack_prototype.py | 采用新的 Work；输出明确 staged schema、禁用物理 baseline 缓存。 |

## 完成与失败的出口

先覆盖全部 512 行。quality≥0、pixel≤0、实际整数 q+ mean path MAC≤0 是精确均值门。任何单个输入失败不代替均值失败。

- 任一便宜门 false：decision.accepted=false、disposition=cheap_rejected；root CE 与 Armijo 为 null，check_evaluation 为 not_evaluated。逐输入 CE 的值、负行和计数也为 null，而不是 0 或空列表。
- 三个便宜门全部 true：完成全部 512 对逐行 CE，之后取相同 root mixture，再由原 assess 判定 root 严格增与 1/4 Armijo。五门全 true 才 accepted；否则 evaluated_rejected。
- 任意来源/物理返回/恢复/IO/费用/预算中断：failed_incomplete；不能凭便宜门已 false 将技术失败改写成科学拒绝。Search.fail 的不可恢复状态、未执行槽和 provisional 语义保持。

完整便宜拒绝只证明原五门合取为 false，不证明两个未计算门各自的值。

## 数值与状态等价的精确条件

CE 开始前保留每行两角色的 reward binary64 字节与 320×4 个 uint64 分子字。每行每角色是 2560+10240 字节；512×2 共 13,107,200 字节（12.5 MiB），新物理数据仍由原 NPZ/trace 完整保存。暂存不包含模型、梯度或重新拟合的值。

CE 阶段每个输入重新建立空 cache，baseline 与 candidate 共用这个 cache；后一个输入不复用。仍调用原 interval_score 和 actual_moment，保留逐行 outward rounding、按原输入顺序加区间、最后 over(512) 再 CE。没有平均 conditional CE 替代 root CE，也没有改变 rounding grouping。interval_math 的 _LOG2 只是相同确定区间的惰性缓存；COUNTS 只记实际调用，不决定计算值。

原模型/数值状态必须保持，CE 整数运算的后移不能改变模型可观察的 RNG、buffer、hook、rounding 或可变状态。当前物理算子是固定 CPU/F64/batch-one 纯前向，源码没有随机采样或写入这些状态；正式比较仍须固定实际 runtime、模型/输入字节和前后身份。不把源码阅读当成一次实际数值等价测试。

## 下一次唯一实际验证的预声明

保持原 24 槽、每 seed 的 k=0..7、同一 64 words/proof，按原首过规则搜索。性能回归目标是原 16 个已评 trial；不能挑选其中有利者。父端须完整比较顺序、全部便宜门、全部逐输入便宜负项、精确均值、实际选择 (7103,k4)/(8207,k5)/(9301,k4)。仅实际计算 CE 的候选比较完整原 root/conditional 区间和全部五门；便宜拒绝的 CE 只保留历史引用，不冒充新评价。

若新的决定或数值与历史不同，记 equivalence_failed/incomplete，完整保留，不调阈值、改候选或补跑旧 job。实际并发/硬件壁钟不预设等于历史。必须交真实 wall/CPU/IO、interval COUNTS、new_reward_exp_keys、CE rows、forward/Dense/MAC 与恢复费用。新 forward MAC 预期与同 16 trial 相同；CE 工作的减少需要新实际账本，不能现在写成已发生的结果。

原 process limits 保持 3000s / 2GiB / CPU200；child 2400s、owner 2640s、final 2990s；输出 4GiB、start free 6GiB、keep free 256MiB。增加的 CE trace/packet 验证工作须在这个既有预算内计账，耗尽仍 incomplete。

## 尚未完成的接线

父检查器仍须独立重折叠 cheap trace 与可选 CE trace、绑定两份 payload hash、根据实际有无 CE 建立输出清单并重算工作字段；不能只删除原 CE 检查。历史比较必须消费固定原 RESULT/manifest 与逐行原件，不能伪造参考。新 collector 应从显式 expected set 得到基数，修复旧已确定的 +10 陈旧常量，不能删去闭合集合门。

物理 baseline 缓存不在此版启用。后续独立补丁才可在完整模型/input/teacher/law/evaluator/runtime/numeric/RNG/状态身份及不可变完整 cheap-ready 字节下复用；还要证明省略 baseline 调用不改变 candidate 可观察状态。当前不能宣称任何 baseline forward 已被省略。

## 依据

所有实现对照均来自上述固定提交的已全文读取原源码；完整路径及 SHA 在 SOURCE_MAPPING.json。等价条件还对照 THEORY 代理 ROOT_GAIN_METHOD_ZH.md，SHA 4afb21b3514b57206792fb9dcf873b658ea58db2fd779e6e698e15d877bf9453，第 4–5 节。没有使用新模型或外部非 primary 数值结果。
