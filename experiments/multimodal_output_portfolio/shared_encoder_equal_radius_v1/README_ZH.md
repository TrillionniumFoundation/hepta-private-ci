# shared encoder：同初态、同名义半径方向菜单

这是一次新有限菜单的 SOURCE_ONLY 完整源稿。科学入口尚未执行，未来只由 `/root` 派发 `REQUEST.json`。

核心交付：

| 文件 | 用途 |
|---|---|
| THEORY_ZH.md | 方向、实际长度及严格端点接纳的数学范围 |
| PROTOCOL_ZH.md | 固定输入、计数、资源、失败和原始输出保留 |
| deploy/MENU.json | 16候选 × 4 context的64个固定case及299个输出路径 |
| deploy/INPUTS.json | 原17件物理输入的真实pins和metadata |
| deploy/source/radius_proposal.py | 从两份同初态构造全部候选并记录精确实际长度 |
| deploy/source/radius_case.py | 一次 B1 forward → 原solve → 同返回P160包围 |
| deploy/source/radius_compare.py | 全半径、全符号的方向/初态比较和train-only接纳标志 |
| OWNER.py / PAYLOAD.json / REQUEST.json | 新独占root的完整唯一请求 |
| STATIC_REVIEW.json | AST及原字/JSON/word接合；不代替数值运行 |
| SOURCE_DELTA.patch / DELTA_REPLAY.json | 完整before/after差分及正反重建 |
| COLLECTION_PLAN.json | 未来成功或失败前缀的定名物理回收清单 |

原网络和原控制求解源码不变；不导入原训练/FD入口。law仍为原八事件整数权重除20，未借用full20的w/16输入。八个原初态区间已经真实完成，本菜单只读取它们，不重算。

完整成功计划：64新forward、64原bounded solve、64新P160 pass/320保存root包围；0 backward、0 FD、0原32-update重放。四个半径、两方向、train/eval和负结果全部保留。名义半径相同不表示实际浮点参数差范数逐word相等；完整精确norm²及外向长度差会另存。

目标仍是合成fixed-law NDU。这里不宣称80参数真实梯度包围、实数encoder输出包围、外部生成质量改善或共同参数全局最优。原两seed的wrong终点优于joint仍保留；新的同初态方向菜单不会覆盖旧结论。

## 完整原包

完整原包按 `source_package/INDEX.json` 的顺序保存为三个 UTF-8 分片；顺序拼接后与原 Git blob 的 2,023,434 字节及 SHA256 完全一致。分片用于保留原件，执行仍使用冻结的 REQUEST 与 PAYLOAD。
