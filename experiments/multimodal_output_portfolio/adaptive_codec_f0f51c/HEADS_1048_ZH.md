# 多模态研发期间的仓库变动

以 2026 年 12 月 26 日 10:48 UTC 读取的远端分支头为第二个快照。此时[主线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da9e4800954dba524804a4e5ad93ca60c29af66e)有 20,263 个路径，含 6,970 个 Rust 文件与 29 个 HIA 文件。本研究分支此时为 [33082984](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/33082984c3141ccdca08c72c85fd613cbd1266a0)。此后的新提交不计入该次覆盖。

| 项目 | [初次全仓核对](SNAPSHOT_ZH.md) | [本次回执](heads_u1048.json) |
|---|---:|---:|
| 分支头 | 5,902 | 5,907 |
| 不同提交 | 5,898 | 5,903 |
| 不同根树 | 5,862 | 5,867 |
| 不同目录树 | 94,986 | 96,385 |
| 不同文件对象 | 323,667 | 336,807 |
| 原始对象总字节 | 24,687,226,638 | 25,021,750,951 |

[增量程序](rescan.py)逐个核对现有分支头提交和可达目录树。文件以 Git 对象为单位。先重建此前 317 批对象的排序摘要、总数与字节数，和已发布结果逐项比对。仍在当前根树可达的 323,528 个对象沿用先前已核实的字节回执。139 个对象不再被这些根树引用。对新增 13,279 个对象重读 339,884,274 字节，按 Git 格式复算对象标识并独立计算 SHA256。共有 12 个旧分支变动，新增 5 个，未发现消失的分支。覆盖范围限于此时分支头指向的内容，未逐一审读所有文件的语义、所有历史和外部 LFS 载荷。

## 对项目方向的影响

- [自然输出分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6374207c4f607ea3b28705a8abcd007f1c2b18b8/experiments/multimodal_output_portfolio/natural400_image_coordinate_20261226/first_pilot_v1/REPORT_ZH.md)保留了八个训练样本的两次硬生成更新，每次五行改善、三行退步。经验确定性等价从 0.73431856 升至 0.73431987。可借用它对实际输出进行逐次重算的方法，但该轮没有新基础模型前向和新留出质量。联合效用上升也不保证各行都改善。
- [PEN 后续控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b699b0a7d5dc7b42c4a71776d8868ae98084baa/research/ndu_completion_20261219/pen_pair_task_critic_20261222/constrained_followup_v1/CONSTRAINED_FOLLOWUP_ZH.md)明确保留原先的质量失败。该工作从已知完整输入的共同计算前缀选择继续算哪一侧。GRID 付款前无法读到未来声音或画面，后续控制必须另加信息可见性检查。
- [HCSN 目标批处理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a35a68359871462c6526982ac76f621de8af5f38/tools/hcsn/strict_output_20261225/proper_logit_edit/matrix_free/batch_targets/README.md)把成对约束的投影和线性选择批量计算。原实现和加速版都仅 2/6 达到设定的最优性界。[另一分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26cec04b62cdc4e0b3fc9ac36dfd188e67f01d82/tools/hcsn/paired_renewal_20261225/active/renewal_lbfgs.json)保存三次 L-BFGS 拟合。本文区分算子加速、全模型目标和外部收益。
- [跨工作流路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/245063520f22a3cc88028d7f939bec4c9b7a8c09/research/cell_routing_20261226/ROUND2.md)只通过 1/2 个主条件，保持是否调用也可能选错工具。[固定表示下的编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/245063520f22a3cc88028d7f939bec4c9b7a8c09/research/cell_routing_20261226/ROUND3.md)与可学习表示的优势各有适用条件。建议同时保留内容准确率、动作和费用的分解，避免把命中是否付款当成交付正确。
- [七类细胞的候选数检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0c794d82416eba5e232a5d204cff85ef9c6e187e/research/seven_cell_robust_credit/REPAIR_STRUCTURE.md)发现数据结构可以暴露类别。这里同样需要防止文件名、人物顺序和采样分块进入模型。两个文字字段均有四个候选，评估只给前缀和问题。
- [HIA 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4331aff6588f9521230471c5662768717b8b6a61)相对前次变更 29 个路径，没有改动 HIA 源文件。逐项比较可见，提示组合的缓冲契约更新了校验脚本的长度和摘要。校验脚本增加记忆置信度的原始源文件和祖先核对。服务控制保留一次确认和后续重新验证，删除了重复确认段。这些工作有助于独立核验与归属判断。当前分支仍有 7,813 个 Rust 文件和 13 个 HIA 文件，没有看到四模态端到端训练迁入 HIA 的证据。

以上参考其他研究线时核对了相应文件和报告，不把报告中的拟合或计时列作本实验亲自复跑的结果。主线的原生调用与参数恢复另见[第 26 批](recourse/MAIN26_ZH.md)。
