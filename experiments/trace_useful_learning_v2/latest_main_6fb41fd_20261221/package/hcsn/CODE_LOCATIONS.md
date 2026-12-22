# 关键源码与审阅定位

固定提交6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f。行号对应原字快照；SOURCE_MANIFEST.json含固定来源URL、Git blob与SHA256。实验源码只读，没有执行或导入。

| 快照 | 行 | 核对内容 |
| --- | --- | --- |
| [inverse_force.rs](snapshots/tools/hcsn/inverse_force_20261221/inverse_force.rs) | 1–29、40–84、86–140 | 无tangent/reverse导入；真实原forward；允许坐标patch/冻结控制 |
| [force_solver.py](snapshots/tools/hcsn/inverse_force_20261221/force_solver.py) | 24–93 | 输出CE解析误差、8×8求解、整向量cap、残差修正 |
| 同上 | 96–175 | 标准化ridge、两gain下界四active sets、KKT、全部cell成功 |
| [force_collocation.rs](snapshots/tools/hcsn/inverse_force_20261221/force_collocation.rs) | 141–220 | 原trace、forced前边界、逆q严格拒绝、真实phase/law_step和Gram |
| [baseline_reverse.rs](snapshots/tools/hcsn/inverse_force_20261221/baseline_reverse.rs) | 96–135 | 全VJP后取32 mutable raw坐标，真实SGD和计数 |
| [run_feedback_edit.py](snapshots/tools/hcsn/feedback_edit_20261221/run_feedback_edit.py) | 107–173 | 四effective点、patch/fit、按fit选择、开发一次、forward计数 |
| 同上 | 49–54 | sealed_sources身份门；当前training_common失配 |
| [run_reachable_inverse.py](snapshots/tools/hcsn/reachable_inverse_20261221/run_reachable_inverse.py) | 150–170 | v2_sources身份门在worker前执行 |
| [train_compare.rs](snapshots/tools/hcsn/qvi_sensitivity_20261221/train_compare.rs) | 18–25、159–217 | BODY76/K4/25步/batch32/lr.01，三路线梯度与四维z更新 |
| [reverse.rs](snapshots/tools/hcsn/qvi_sensitivity_20261221/reverse.rs) | 21–54、54–181 | 166参数和输入梯度；一次逆序时间遍历、初始deposit回传 |
| [training_common.rs](snapshots/tools/hcsn/qvi_sensitivity_20261221/training_common.rs) | 全文件身份 | 当前4953字节与v3/v4 pin要求5014字节不同；不推断语义等价 |
| [CONTINUUM_AND_TRAINABILITY.md](snapshots/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md) | 9–28、458–518 | 概率律、局部Call/Risk与动态QVI区别、连续条件与原生网格资格分离 |
| [REVERSE_DERIVATION.md](snapshots/tools/hcsn/qvi_sensitivity_20261221/REVERSE_DERIVATION.md) | 全文 | transport/FIFO/new-boundary reset/readout/initial deposit，时间与trace内存 |
| [TRAINING_RESULTS.json](snapshots/tools/hcsn/qvi_sensitivity_20261221/TRAINING_RESULTS.json) | preflight/routes/comparisons | 332梯度检查，4D×25更新，质量、计数和时间 |
| 各EXECUTION.json | phases/input_manifest | 主机、编译/科学过程状态、时间层次与实际输入身份 |
| 各SAVED_RESULTS_AUDIT.json | metrics/counters/costs/outcome/limits | 保存复核的结果与范围，不重跑其全部断言/归档检查 |

源码全文取得不等于全文件逐行审计。主模型hcsn_qvi.rs、tangent和其他shared helper原字用于依赖身份绑定，本轮未重新完成它们的全部数学或实现审计。

SOURCE_BINDING_CHECK.json记录12项当前协议source pin比较：10匹配、2引用同一失配文件。没有运行owner制造失败；没有改pin使其通过。历史执行输入与当前文件差异另列。
