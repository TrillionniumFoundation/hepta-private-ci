# ck04b 候选：旧 J 的独立读回与 F3 前向／读回

本目录是供 root 审阅的新增候选，尚未发布；基线为 `49e322eb6cade4b247e63226ec446eb0df7de122`。只建议新增 `root_checkpoints/04b_J_R2_F3_saved_admissions/`，不修改已发布的 04a、旧核心或 checkpoint01–03。

## 已完成事实

| 对象 | 原任务与终态 | 本次保留的范围 |
|---|---|---|
| 旧 iterative J producer | `1a2bf726a2b-49c7-f2ce`；正常完成，HOLD | 实际一次 proposal／一次 trial，0 次接受；最终保留起始 W，初末五值相同。 |
| 旧 J saved reader V1R2 | `1a2bfe0fc6c-49c7-10bd5`；PASS | 实际完整消费 207,359,477 B producer ZIP 的 29,130 成员与 6,360 typed 图；0 新模型、native、codec、目标或科学调用。 |
| F3 producer | `1a2bfa47032-49c7-fee6`；PASS | 固定 02 输入的四个 foundation forward、12 个边界调用、42 captures／44 frames；0 模型更新、0 目标读取。 |
| F3 saved reader | `1a2bfebaffb-49c7-10ce7`；PASS | 6.720175378024578 s；完整消费 F3 producer 205 成员及 42／44 保存记录，0 新前向、pool、normalization 或 VJP。 |

旧 J 的 reader PASS 证明其声明范围内保存关系通过；原实验仍为 `HOLD_NO_STRICT_J_PROGRESS`，没有外部采纳。`00_current` 与 `00_trial` 的实际返回、费用、native／typed 关系及候选拒绝均保留在完整 RESULT 中。

F3 的 producer ZIP 已在本地完整回读，本候选又仅以标准库逐成员核字节、SHA、CRC 和 EOF，并将完整 ZIP 可逆 gzip 保存；本次没有重跑 typed 语义消费者。F3 consumer 的环境与资产关系来自保存原件，不声明当前文件系统、模型文件或 OS 仍保持当时状态。

## 原件与版本边界

三个冻结源码 ZIP、完整 MF、原交付控制和 F3 独立 source-only peer 均保留。旧 J R2 是 `b3a33972…`，F3 producer 是 `f3c4c464…`，F3 consumer 是 `2b61314f…`；完整 SHA 位于 manifest 与原交接内。历史 HANDOFF 中的 pending／source-only／actual-null 字段原字不改，后来的 actual 另以 root normal、结果与 review 证明。

旧 J V1R1 的 tuple ABI 失败及完整 normal、FAILED_PREFIX、PROCESS、RECEIPT 保留为独立原件包；其失败没有改写成成功。F1／F2 的旧超时证据通过 90 条逐原字核对的已发布路径引用保留，部分同字历史也自然包含于冻结 F3 source ZIP；旧失败不被 F3 成功覆盖。

F3 producer 的 standalone metadata builder 与原模板嵌入版本的 `_v3`／`_v2` 输出差别按原 peer 和实际 CONTROL 记录保留；不改名或重构实际执行脚本。

## 读取与发布范围

两 reader 的 own ZIP 尚未由 root 下载到本地：旧 J 为 18,858,908 B／127 成员，F3 为 12,167,550 B／146 成员。本候选保留实际 receipt／正常终态和已有报告，明确不把它们写成本地全档复验。旧 J producer 207 MB 全档也不在本候选中重复下载；其完整消费是上述实际 R2 的结果。

本批没有新数学、模型或 reader 执行；只做保存原件的身份／normal 元数据核对与无损打包。不证明实数 NDU 全局改善、foundation 参数训练、全模型梯度正确性或因果加速；F3 性能样本也不把 wall−CPU 解释为 I/O 实测时长。

`CANDIDATE_ORIGINALS_INDEX.json.gz` 给出全部原件路径、大小、SHA256、Git blob SHA 与 ZIP member 映射；所有工具封套原字保留，未通过 JavaScript 解析再写回内部大整数。`MISSING_AND_BOUNDARY_ZH.md` 列出当前未收录的远端全档及建议范围。这里只拟一阶段新增，最终 tree／commit／ref 仍由 root 决定。
