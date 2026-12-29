# ck04b：旧 J 独立读回与 F3 全模态前向核验

本次发布保留两个已完成的独立消费结果，以及各自完整原始请求、终态、结果、源码和失败历史。基线为 49e322eb6cade4b247e63226ec446eb0df7de122；仅新增本目录，原 04a 与既有源码保持不变。

| 对象 | 实际结果 | 可据此确认的范围 |
|---|---|---|
| 旧 iterative J | 原实验 HOLD；V1R2 reader PASS | 独立消费 producer 全部 29,130 成员与 6,360 typed 图；一次 proposal、一次 trial、零接受，保留原 W。 |
| F3 producer | PASS | 固定原输入上的文字、图像、声音、视频四次 foundation forward；12 个边界调用、42 captures、44 frames。 |
| F3 saved reader | PASS，6.720175378024578 秒 | 完整消费 F3 producer 的 205 成员；零新增模型、pool、normalization 或 VJP 调用。 |

旧 J 的 reader 通过支持原 HOLD 的保存关系。正的条件方向点积没有转化为实际 J 改善，因此未采用该候选。F3 证明本次固定模型前向与保存关系，不证明 foundation 参数训练、泛化或动态全局最优。

## 完整原件

旧 J R2 source b3a33972、F3 producer source f3c4c464、F3 reader source 2b61314f 的完整源码 ZIP、manifest 与原控制包均已保全。F3 producer 的原 ZIP 共 24,357,575 字节，SHA256 40c14c255b3e3cdd20b1a9ef911c93e1a2461943eda0ef10eb7582a509b48b19；本目录以可逆 gzip 保存，解压后逐字相同。

旧 J V1R1 tuple ABI 失败全原件保留；F1/F2 失败由 90 条既有发布路径及精确身份继续引用。没有把历史失败、source-only HANDOFF 或 null 模板改写为成功。

两 reader 自身 ZIP 仍以远端精确 pin 和实际终态引用：旧 J R2 为 18,858,908 字节，F3 reader 为 12,167,550 字节。root 本次没有声称在本地逐成员消费这两个自身 ZIP；旧 J producer 大档的完整消费由实际 R2 执行。

ROOT_RELEASE_REVIEW.json 是本次 root 发布审阅。provenance/CANDIDATE_README.original.md、INDEX.json、CANDIDATE_ORIGINALS_INDEX.json.gz 与 MISSING_AND_BOUNDARY_ZH.md 保留审阅候选建立时的原文；其中尚未发布或 candidate 状态描述的是其建立时点。本 README 给出审核后的发布范围。完整字节映射见原件索引。

独立读回、实际计算和数学结论各按原执行范围报告；本批不增加一次科学或模型执行。
