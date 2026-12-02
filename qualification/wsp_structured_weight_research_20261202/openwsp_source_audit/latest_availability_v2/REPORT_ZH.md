# OpenWSP 官方交付物可用性复查

本回执追加于原静态源码审计；没有修改原审计结果或执行 OpenWSP 模型。

2026-12-02 18:02:10 UTC 的官方 GitHub 查询中，`MoreiraP12/OpenWSP` 的 release 列表返回空数组。固定 commit `e2e6ba0828730b006d80764fe922c226f7729013` 的完整递归 tree 返回 404 项，`truncated=false`。按 `.safetensors`、`.pt`、`.pth`、`.bin`、`.gguf` 检查，没有权重文件路径。包含 harness 的路径只有 `scoring/harness` 与 `scoring/harness/scoring.py`；后者是评分代码，不能作为完整 agent harness。

这与原包固定 README 所述的“27 个微调 checkpoint 和 agent harness 尚未发布”一致。没有取得新的 release、实际 checkpoint 或完整 agent 运行接口，因而本轮仍只能完成论文与公开源码审计。没有将其记作模型复现，也没有把公开 practice 答案评分替代完整原实验。

这项检查覆盖指定的官方仓库快照、release 接口与文件扩展名，不是关于所有外部下载链接或镜像的穷尽不存在证明。查询后的新发布也不在本回执范围内。

原始连接器响应保存在 `release_lookup.json`、`tree_lookup.json`；`RESULT.json` 列出精确字节摘要与筛选规则。

官方来源：

- [release 接口](https://api.github.com/repos/MoreiraP12/OpenWSP/releases?per_page=5)
- [固定递归 tree](https://api.github.com/repos/MoreiraP12/OpenWSP/git/trees/e2e6ba0828730b006d80764fe922c226f7729013?recursive=1)
- [固定 README](https://github.com/MoreiraP12/OpenWSP/blob/e2e6ba0828730b006d80764fe922c226f7729013/README.md)

本轮新增模型、评分器、agent harness、训练与 GPU 执行次数均为零。检索与静态审阅耗时未单独计量，不报告为零端到端成本。
