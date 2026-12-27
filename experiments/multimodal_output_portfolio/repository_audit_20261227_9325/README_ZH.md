# 全仓结构审计快照

审计基线为 main `c185339f0bdc1cfcd72ea3b63c2d217d32781984`，Git 根树 `67f29caa9bab38a5d2f8c568d3133c9002a07f02`。完整路径、模式和 blob 清单含 21,858 个文件；此前已通过自底向上的 Git tree 重建与该根树逐字节标识相符。此处完整覆盖结构，不表示每一行代码、每一个分支都做过语义审查。语义深入审查聚焦 NDU、multimodal_output_portfolio、HCSN 与运行时链。

- MAIN_C185_INVENTORY.json.gz：完整 main 文件清单。
- MAIN_C185_DELTA.json.gz：相对于前一个已审查 main 快照的差异。
- BRANCH_SCOPE.json.gz：main 与相关研究分支的范围差异。
- RELATED_BRANCH_DISCOVERY.json.gz：实际分页枚举的相关分支，仅为发现清单，不表示各分支逐行审查。

这些压缩文件的原始字节在本地容器重建之前已上传为 Git blobs，本提交将其接入可达历史。本地容器重建清空了临时盘，未推送的说明草稿和部分独立审阅文件不再可读；后续报告会根据已保留来源重新编写，并明确区分已保存证据与仅在工具消息中留下的摘要。已发布的核心源代码、严格区间原档及 ROG 上的实际 MM4 原档不受影响。

本次研究源码和结果位于同级 full_ndu_pullback_20261227、hard_output_gradient_20261227、recursive_hard_law_control_20261227 和 mm4_native_reverse_20261227_9325 目录。后续报告不会把有限模型资格结果写成生产级全模态基座的完成证明。
