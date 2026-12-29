# 路径之外的 HCSN 研究增补核查

公开 [hepta-private-ci 固定主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f8348ee430fcb6ec201c673b10bda82125c4d060) 上，[路径核对](../causal_body_audit_20261229/README_ZH.md)之外另读 2,444 个 Git 对象。合并后取得 4,674 个不同对象、168,066,420 字节、1,501,562 个文本行。计数按 Git 对象去重，限定为这两次读取，不代表全部历史或每个实验都重跑过。

## 取样和交叉核验

全树按 blob、十进制大小、路径三个字段排序，以制表符和 LF 分隔。每行都含末尾 LF。23,725 条路径包含 22,407 个对象。目录信息见[树校验](../causal_body_audit_20261229/tree.json)。旧版[主题清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/hcsn_rollover_theta_20261229/coverage/CURRENT_TEXT_MANIFEST.json.gz)含 19,777 条记录，其中 19,751 条在本次快照保持路径、Git 标识和原始长度，3,125 条带非空主题。

排除已经验过的对象和名称中含 HCSN 的路径。保留旧主题记录，同时为未能按旧清单原样对应的文本候选补查指定后缀且小于五百万字节的文件，完整规则见 [expand.py](expand.py)。2,542 条路径按优先级各取一个代表，依次是 385 个带 HCSN、参数场或 Cell 标签的对象，760 个补查对象以及 1,299 个其他主题对象。对全部 2,444 项重算 Git 标识和 SHA-256，其中 1,685 个和旧 SHA-256 交叉比对相符。一项在不同路径上同时满足补查和旧主题条件，优先级只记一次。旧清单标签未覆盖的无变化文本可能漏选。

## 哪些判断因此改变

- 新扫描中 8 个对象同时出现宿主、恢复和迭代的关键词。核对 [Cell 断点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/cell_system_review_20261229/INTEGRATION_PATH.md)、[阻塞项](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/cell_system_review_20261229/BLOCKERS.md) 和 [NDU 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/ndu_portfolio_audit_20261228/ARCHITECTURE_AUDIT_ZH.md) 后，仍缺同一普通请求的实际交接、独立结果和下一次使用。既有 Run 记录内的摘要不能恢复上游 objective 原件，执行完成也不能充当独立评价。当前证据可支持版本化数值核和有界消费实验，单靠上述材料无法证明 INT-02。几份审阅使用不同历史版本，必须在同一提交重新查调用点。
- 另有 35 项同时命中权重、对照和留出。[E6 直接权重编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/wsp_continuation_20261226_29b5/math/E6_Weight_Editing_Findings_20261226_ZH.md) 的保护约束排除了特定线性计划，缩小编辑范围后与 Adam 在训练世界取得相同动作收益。[原生时钟消融](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/wsp_continuation_20261226_29b5/clock_scope/audit/E6_Native_Clock_Ablation_Audit_20261226_ZH.md) 中执行成功，联合质量门失败。这里的 Actor 只有 4,332 参数。对本基座的启发是先检验可达性，再把局部保持与独立后继收益分开，不能借用其数据给三档模型背书。
- [七族能力](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f8348ee430fcb6ec201c673b10bda82125c4d060/research/cell_system_review_20261229/SEVEN_CELLS.md) 固定的是角色、权限和持久接口。HIA 词法角色系选择器的局部行，与 17 个 Cell 角色绑定没有一一映射。七族共享一个显式计时的事件基座仍值得测试，现有结果没有证明语言、规划、控制都应采用相同读出。

## 复算

本目录运行 `python -B verify.py` 核验已交付清单、交集和总数。取得上述固定树清单及按 Git 标识存放的原始文件后，运行 `python -B verify.py "$TREE_TSV" "$BLOBS"` 重做选取、身份核对和正文计数。第二条在交付前已执行。分组关键词存在重叠，详情见 [overview.json](overview.json)。不会执行所读源码。
