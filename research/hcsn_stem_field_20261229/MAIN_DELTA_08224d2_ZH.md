# 最终固定主线增量审阅：a73eafa → 08224d2

审阅日期：2026-12-29，America/New_York。**本次审计截止固定为`08224d23147d45716c604c9da0f314483bba46b7`，不再追逐之后的并发main更新。** 只读Git对象及新增公开源码/保存记录，没有更改本轮源码或远端分支，没有重跑训练、HIA验证或既有资格，也没有读取私有视频/权重产物。

## 1. 截止身份与接口结论

| 项目 | 固定值 |
|---|---|
| 比较起点 | a73eafa8c5b99c4383c07b321d3d71b3c6f9c798 |
| 比较终点 | 08224d23147d45716c604c9da0f314483bba46b7 |
| 终点父提交 | 81039cbe0469b8b509256c763851f6ab61ffeee8 |
| 终点提交时间 | 2026-12-29 09:37:28−05:00，即14:37:28Z |
| 终点标题 | research(cell): retain guarded timeout artifacts and audit legal selection forms |
| 区间提交数 | 17 |
| 净路径变化 | 130：129新增、1修改，无删除 |

变化分布为：Cell系统研究目录41条路径、video_prediction_v2研究目录85条、tools/hcsn/cell_graph_20261229四个builder/test文件。**整个codex-rs目录和tools/parameter_field在本区间没有路径变化。** Cell、Population、SharedEncoder、artifact owner、witness、PFT等本轮依赖的生产接口均未改变；本轮冻结实现及实际资格仍绑定其原始源码身份，不因这批上游材料重新定基。[D1]

因此无需修订已完成的CellHead、DatasetIndependent artifact发布、研究外层stateful owner等实现或其旧运行协议。需要补充的是新的研究证据及其范围，尤其不能遗漏视频V2的正面结果或对HCSN不利的MLP比较。

## 2. HIA fixed-gain：新增真实尝试，精化门仍未通过

新增guarded builder在已有数值域和商/余数检查支配下，将11个不可溢出的checked addition改为wrap addition；实际53个操作及其余guard保持。masked builder再将两处mode选择改为合法u64 mask/xor/and组合，实际57个操作，保留mode检查及六个carry select。它们是实际新增源码，不只是研究目录占位。[S1][S2]

已保存的资格结果为：

| 候选 | 保存记录 | 当前精确结论 |
|---|---|---|
| constant-product linear | 53 ops；机器终态路径399；验证约60.83秒；最终精化义务timeout | lowering_refinement=unknown，evaluate rejected，native_cases_executed=0 |
| guarded addition | 53 ops；机器终态路径138；验证约60.10秒；最终精化义务timeout | 同样未获lowering_refinement，evaluate rejected，native_cases_executed=0 |
| masked selection | 57 ops；保存7项本地测试、512冻结用例、1,280整数组合、136个字片段用例及150个非法输入检查 | 仅本地Core语义/代数等价证据；native_execution=false、lowering_refinement_established=false |

guarded另有7项本地测试通过记录，覆盖512冻结用例、1,280整数组合和150非法输入。512用例中399返回、113陷阱；它们不是512次native workload执行。linear和guarded的core_admission、canonical reflexivity、同实现reemission不能替代独立lowering_refinement。构建了.so/.o也不意味着正式native evaluate已经通过。[S3][S4][S5][S6]

新增Safe Core审计还澄清：bool不属于int.cast接收的integer类型，不能把布尔内部0/1表示当成合法转换；合法u64 mode mask保留旧guard。安装版本存在正式machine-plan中申请cmov_scalar的路径，但该记录没有提交或执行新plan，也没有替代四项required claims。[S7]

**本次只审阅这些源码和已保存回执，未重新执行上述7+7测试、solver或512用例。** 这些是特定fixed-gain候选的资格状态；不能据其超时推翻本轮另一份已固定renewal/readout ELF的实际运行，也不能反过来用本轮ELF资格替这些新候选通过精化门。

## 3. 视频V2：新增具备有效输入路径的有限视频预测证据

这85条新增路径包含真实训练源程序、实际运行回执、四臂训练日志、checkpoint选择与功能资格、数值汇总和第二份独立记录审查。源码明确调用AdamW、loss.backward和optimizer.step，每臂400步。**它是CPU上的数据驱动梯度训练，不是本轮零优化步的直接知识赋权。** 不应将其训练步数或媒体能力转记给本轮26/27/28维直接构造模型。[S8][S9]

保存协议固定34个新DAVIS capture，分为21训练、7验证、6测试；32×32 RGB，4帧context预测4帧future。每capture17个重叠窗口；统计单位明确为完整测试capture，102个测试窗口不能当102个独立样本。HCSN使用64个4×4 patch cell、width16、两层状态核和残差head，各patch没有新增跨patch状态通信。[S8]

固定两seed的结果如下，均来自该commit保存的资格汇总，本复核未运行模型：[S10]

| 模型 | seed | 选中step | test MSE | 梯度更新总秒数 |
|---|---:|---:|---:|---:|
| HCSN | 2993 | 400 | 0.009725623136563034 | 9.567085641967424 |
| HCSN | 2995 | 200 | 0.009829453985708718 | 8.410608891033917 |
| MLP | 2993 | 400 | 0.009559629192578857 | 0.9454233739670599 |
| MLP | 2995 | 400 | 0.009513757851858654 | 0.9573199370206567 |
| 复制末帧 | — | — | 0.010498451034763283 | — |

HCSN两seed平均相对copy的MSE差约−0.000720912474，六个测试capture均改善；MLP平均差约−0.000961757513，同样六个改善。MLP总体误差更低，两个对应seed下HCSN梯度更新时间约为MLP的10.119和8.786倍。这是有限同机任务比较，不是完整系统延迟或跨硬件普遍结论。不能仅保留HCSN优于copy而遗漏MLP的较好误差和成本。[S10][S11]

四臂保存的功能门均通过：全部context帧的输入梯度非零，保持末帧而改变前三帧顺序会改变输出，移除neural state也会改变输出；选中checkpoint均大于0。实际重新加载和state-only replay误差记录为0，但恢复对象是**同一OS进程内的新model对象**，restored_in_fresh_os_process=false；不能称作已经完成独立OS冷恢复。[S11]

HCSN分配/optimizer参数为6,656，任务活跃参数为6,112；末层gate/out的544个参数未连到本任务head，但相应计算仍执行并计入成本。每样本四帧预测记录2,193,408 dense MAC，MLP为762,880。该视频模型与本轮小型直接构造stem的参数数目、语义输入及状态owner是不同对象。[S8][S11]

上游第二份独立审查记录核对了1,600次更新、20套validation和六套test矩阵、20个checkpoint及四份snapshot；它自身没有重跑神经模型或媒体解码。本次又只是只读审阅这些公开记录，没有重新取得私有媒体、权重或验证原实验。相关共享owner、跨OS事务恢复、四模态NDU调度、全模态语义和foundation规模泛化仍没有由这些结果确立。[S11]

## 4. 旧阶段记录如何更新

唯一修改的ARCHITECTURE_AND_PLAN_ZH.md补充了并发NDU有限策略改进：18个反转基线中发生66个状态动作替换。这是对更早主线执行的阶段说明更新，已在本审计的a73eafa增量报告中承认；此次区间没有再次新增该Rust生产算法，不能重复计为新实验或新实现。[S12]

最终总说明需要保留以下更正：

1. 如果仍笼统写“仓库没有有效HCSN未来帧候选”，应补充视频V2已保存的有限梯度训练与输入/状态功能证据，并保留V1失败历史。
2. 如果把HCSN称为已验证普遍最优，应收窄：本组视频MLP更低误差、更短梯度更新时间。HCSN的结构可解释性或状态接口优势不等于所有任务性能优势。
3. 不得把fixed-gain局部测试或构建产物写成native workload通过；linear/guarded仍精化超时，masked仍是Core层证据。
4. 不改本轮既有源码或运行证据；不把新视频梯度训练、同进程状态恢复或本轮研究外层owner互相转记为对方的资格。

## 固定来源

[D1]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798...08224d23147d45716c604c9da0f314483bba46b7
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/tools/hcsn/cell_graph_20261229/build_hia_fixed_gain_guarded.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/tools/hcsn/cell_graph_20261229/build_hia_fixed_gain_masked.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_linear/SUMMARY.json
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_guarded/SUMMARY.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_guarded_local_validation.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_masked_local_validation.json
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/HIA_SAFE_CORE_SELECTION_AUDIT.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/README_ZH.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/source/train_video_v2.py
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/actual/QUALIFICATION_SUMMARY.json
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction_v2/review/INDEPENDENT_REVIEW.json
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/08224d23147d45716c604c9da0f314483bba46b7/research/cell_system_review_20261229/continuation_7ecbb/ARCHITECTURE_AND_PLAN_ZH.md
