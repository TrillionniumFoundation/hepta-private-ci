# NDU 输出控制研究：V51

本目录保留 V51 的源码、原始失败、完成的实际记录与各阶段状态。42 个核心发布阶段及 checkpoint01 已在基线 `b61620ee94d4578b5f0a43f5d7515182f9f917a3` 中；checkpoint02 是单独的追加快照，不修改旧结论。

## 目录

| 路径 | 内容与状态口径 |
|---|---|
| [iterative_J](iterative_J/) | 最多两次 global-J proposal 的冻结源、来源审查及原准备记录；源码可审不代表训练已执行。 |
| [lazy_N1](lazy_N1/) | 单分支原版与 typed identity 修版；保留原错误和源审范围。 |
| [fresh_F](fresh_F/) | 新 F 接线和来源；其实际状态见追加 checkpoint。 |
| [cached_full94](cached_full94/) | 缓存后继的冻结来源与当时实际启动记录；不以缓存资格替代 FULL94 科学结果。 |
| [provider_reaccess](provider_reaccess/) | 当时 provider 原始查询；ready 不等于已分配。 |
| [checkpoint01](root_checkpoints/01_running_and_resource/) | 原运行与资源快照，保留历史状态。 |
| [checkpoint02](root_checkpoints/02_actual_continuation/README_ZH.md) | N1 `/data` 与 max2 实际路径 PASS；home N1、fresh F 与环境 R1 失败；环境 R2 当时 RUNNING；完整源码/理论/同行原件。 |
| [core_controls](core_controls/) | 原 42 阶段的十份完整控制文件，长文本以 exact gzip 附入。 |

checkpoint02 的 N1/max2 均完成所选路径，尚无质量测量、权重更新、owner commit 或大科学归档的独立全读验收。iterative J 的 `/data` 源安装通过；本快照没有 J 科学候选启动。各层结论以对应原 normal、RESULT、receipt 和来源 pin 为准。

完整新增路径与原字映射见 [checkpoint02 INDEX](root_checkpoints/02_actual_continuation/INDEX.json.gz)。gzip 是完整原件的可逆封装；解压后按索引 SHA256 核验，工具内层整数与文本不经重排。后续实际状态通过新追加记录发布，不回填本快照。


## checkpoint03：后续实际状态

[checkpoint03 原件与解释](root_checkpoints/03_preference_and_execution/README_ZH.md) 追加已完成的 ψ 两切口及独立 saved reader、F placement-v2 失败终态、J 环境 R2 全程失败与首次时点准入、CPU23 J 科学启动快照、J reader 源安装、原 FULL94 exit124 前缀、六案精确 allocation 的完整实际归档与保存验证。

ψ 有限切口归因没有改变原 J-priority HOLD，也不是已实施的新训练目标。F placement-v2 在原 1200 s 工作限内失败；21 原样本给出 model/environment open 大区间，不能把 wall−CPU 统归 I/O。iterative J 在本快照为 RUNNING，J saved reader 只有安装成功；原 FULL94 的 RESULT / RECEIPT 缺失证据保留。六案 QP 科学和完整保存验证通过，只限该固定有理资格。

本段保留以上 checkpoint02 的历史原字，不把旧 RUNNING 或当时未启动状态改写成后来的结论。十份 [core_controls](core_controls/) 逐字核同，见 [CORE_CONTROLS_SYNC](root_checkpoints/03_preference_and_execution/CORE_CONTROLS_SYNC.json)。新完整路径和 gzip 映射在 [checkpoint03 INDEX](root_checkpoints/03_preference_and_execution/INDEX.json.gz)。
