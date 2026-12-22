# 固定 dc6 WSP / CoreTab、Twig、REA、SCAN BP 审阅

入口：[INDEPENDENT_DC6_WSP_CORETAB_TWIG_REA_SCAN_REVIEW_20261221_ZH.md](INDEPENDENT_DC6_WSP_CORETAB_TWIG_REA_SCAN_REVIEW_20261221_ZH.md)。

固定源码为 TrillionniumFoundation/hepta-private-ci @ dc6deeb06c42da6d304a80c97817fe3ef43f577a。本包只保存该快照的关键研究材料及独立只读审阅，不追踪后续 main。

实际完成的是 94 份、546,406 字节源材料的 Git blob/字节核验，重点代码与原始执行记录阅读，以及 22 项保存记录的计数、身份和选择算术交叉检查。没有运行模型、梯度、编译器、Rust 测试或新的科学实验。

主要结论：

- CoreTab 的兼容环境 fixture 重放成立；它使用已知规则与标签统计，不是新的规则发现。
- Twig 的 51 个参数身份重建成立；此次没有新增模型前向或游戏，不能把 opaque 参数 bank 当作完整推理语义证明。
- SCAN 真正完成 80 次 BP 更新及 8 个短程候选。原训练加评分进程 exit 1；same257 后续独立评分 exit 0，新组合仍为 0/2568。其他三个固定选择均为 base，使用既有同身份缓存。
- 同 257 坐标没有匹配更新幅度、语义先验、监督、查询预算或选择器，不能据此宣称编辑普遍优于 BP。
- REA 的文件/声明审计可借鉴为证据合同，但不验证模型行为，也不代表 Hepta 已完成移植或安装。

证据索引：

| 文件/目录 | 内容 |
| --- | --- |
| SOURCE_READBACK_V1.json | 94 个固定源文件的 blob、字节和 SHA256 |
| EVIDENCE_CROSSCHECK_V1.json | 22 项保存记录一致性检查及输入身份 |
| audit_saved_records_v1.py | 上述检查的标准库程序；不运行模型 |
| sources/ | 实际取回的 94 份文本材料 |
| raw-fetch/ | 原 GitHub 取回响应 |
| FETCH_PLAN.json / FETCHED_INITIAL.json | 固定取回范围 |
| PACKAGE_MANIFEST.json | 封包时全部成员的字节、SHA256；不包含自身 |

本报告中的原科学结果来自保存的实际执行证据；本审阅没有再次计算模型预测、全部参数字、AUC 或游戏统计。此前 Linux 取消与 9AB overlay 的状态属于各自证据包，不受本研究审阅结论替代。
