# 本轮实际结果与独立分析发布索引

本目录索引只整理已经完成的实际执行、源码固定记录及后处理；发布准备没有新增模型运行、测试或 Git 写操作。

| 主题 | 发布入口 | 证据范围 |
|---|---|---|
| 固定 J 的实际 F32 有界纠正 | [ACTUAL_RESULT.md](../full_parameter_inverse/frozen_j_correction/actual_v1/ACTUAL_RESULT.md) | 三组全部 12 点；95 成员 JSON 归档，排除 38 个 NPZ |
| 参数安装与前向路径归因 | [ACTUAL_RESULT.md](../full_parameter_inverse/forward_rounding_attribution/actual_v1/ACTUAL_RESULT.md) | 预注册六点；46 成员 JSON 归档，排除 16 个 NPZ |
| HeptaTorch 固定提交增量 | [增量审阅](../repository_audit/heptatorch_cf54502/HEPTATORCH_CF54502_INCREMENTAL_REVIEW.md) | 五份已有执行 JSON；没有重跑 native/Torch，也不扩大资格 |

机器索引 [ACTUAL_PUBLICATION_FILES.json](ACTUAL_PUBLICATION_FILES.json) 列出 Git 路径、字节数、SHA256、Git blob SHA1、文本行数和二进制标记。它不包含自身，避免自引用哈希；实际推送 commit 由主任务另行记录。

原早期紧凑审阅与后续完整证据补充分别保留。固定 J 发布摘要是工作区丢失旧未发布文稿之后依据固定结果新写的版本，明确不冒充旧文稿逐字恢复。既有生成图、脚本、回执和旧 manifest 均保留原字节；其原工作区路径或旧输出清单不被改写为新的发布路径，本索引提供本次映射。

原归档清单中 `scientific_process_returncode=1` 与固定 J launcher/outer 的退出码 2 不同；本次保留清单并在新摘要显式注释，科学结果仍为全部点未过 1e−6 门限的已知 `point_limit`。

分析脚本保留已执行版本，重建工作区的输入布局见相应 `actual_v1/analysis/REPRODUCTION_LAYOUT.md`；共同祖先结果和两份安装源副本在 [publication_inputs](publication_inputs/)。这些输入用于只读后处理，没有扩展本轮科学执行范围。
