# Natural46：冻结特征上的双 seed 残差读出实际结果

原双 seed 科学任务已单次完成，权威退出为 0，完整进程树清场已确认。35 件获准公开的科学原件已逐字保全，ROOT 已接受实际结果及外层控制证据。完整私有 ZIP 仍有传输缺口，本目录不将公开原件的完成交付描述为完整私有归档已交付。见 [ROOT 实际接受](reviews/ROOT_ACTUAL_ACCEPTANCE_V2.json)。

## 已测范围

本次复用历史 HCSN 冻结生产器与原文内划分，在同池 bigram offset 上拟合两个固定 seed 的残差读出。两个拟合各完成约定的 128 步预算；生产器参数保持不变。选择先按 validation NLL 固定为 seed 30301，再读取 test 结果。此处的残差拟合使用梯度，生产器 BP 次数为零不代表整个模型训练无梯度。

| 方案 | Validation BPB | Test BPB | Test accuracy | Test ECE |
| --- | ---: | ---: | ---: | ---: |
| 原同池 baseline | 3.487805 | 3.429766 | 0.337846 | 0.038832 |
| Residual 30301（预先选定） | 3.479956 | 3.420805 | 0.340003 | 0.035923 |
| Residual 30302 | 3.480610 | 3.421966 | 0.338861 | 0.035670 |

表格按六位小数显示；完整值以 [原科学总结](actual_public/SCIENTIFIC_SUMMARY.json) 和各原 RESULT 为准。两者的 validation ECE 均较 baseline 变差，不声明普遍校准改善。原测试划分曾用于探索，不将此次差异推广成未见外部领域、四模态联合质量或置信界。

原件记录 526 次特征方法进入、2 次读出拟合，以及 107,695,289,856 个已预留且已完成的 dense MAC。生产器 BP 与 native 调用均为零。梯度浮点误差的严格界、优化 gap、自然校准界与 NDU 净收益证明仍未闭合。

## 控制证据与留存

`actual_public/` 按原 35 件白名单保留完整相对路径与原字节，共 2,938,138 字节。

- [公开原件读取记录](retention/PUBLIC_ORIGINALS_READBACK_V1.json) 保留当时的传输状态及逐件身份。
- [外层只读核验](retention/OUTER_CONTROLS_READBACK_V1.json) 记录 135 项检查，来自已收本地 ZIP 前缀中的 13 个完整成员。
- [前缀读取源码](retention/READ_EXISTING_PREFIX_V1.py) 仅读取既有数据；补收没有新增科学或远端数据读取。

13 件原控制正文与原 H 私有 envelope 保存于私有 Library。原任务 cgroup 的 CPU 配额为 100%，memory.max 为 2 GiB；同一 job 的进入、退出与前后快照相符。内层 ENVIRONMENT 原先的 aggregate=false 字段原样保留，外层证据单独说明。没有峰值内存测量或完整物理费用校准。监督科学段约 12.927 秒、归档前外层约 13.253 秒，这些嵌套时间不能相加。

完整私有 ZIP 为 38,893,365 字节，当前仍为 TRANSFER_GAP。旧 56 次分块读取窗口、成功缓存与缺口均保留；此次发布不启动续传，不重跑原双 seed 科学。历史公开读取记录中的 pending 状态不被追改，后续范围以独立 ROOT 接受为准。
