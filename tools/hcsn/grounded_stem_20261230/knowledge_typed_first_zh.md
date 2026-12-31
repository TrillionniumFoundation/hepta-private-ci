# 州府分型的独立映射核对

按冻结提交 `5af5f446b934ada5dec247d62d2e09b86456606f` 的 [计分规则](knowledge_typed_zh.md) 首次读取外部 CSV。**50 条州与首府记录全部正反向命中**，没有空答。相同新语法与旧空槽表的两个方向都命中 0 条。两种方向共享一条事实，统计单位仍为 50 条。

冻结后才打开 [The Stdlib Authors 的数据](https://github.com/stdlib-js/datasets-us-states-names-capitals/tree/9db271d2b83834ce252d17d4ac1c52c91b9440a7) 正文。其 [许可](https://github.com/stdlib-js/datasets-us-states-names-capitals/blob/9db271d2b83834ce252d17d4ac1c52c91b9440a7/LICENSE) 指定数据库 PDDL 1.0，内容 CC0 1.0。原始 CSV 为 955 字节，Git blob `9c1edb17f976bceb6d0d7c27852695b3a68e33b6`，SHA-256 为 `19605b4c70b4e518854965d11ace100660a5dd45a3086f5da01f1ab2c3b2e6bc`。没有修改手填事实、别名、句式、筛选或阈值。只保留聚合信息。

使用 V8 实跑冻结程序的理想投影冷态 HCSN 响应。另从矩阵复查，全部 50 个州名对应的节点都能读出相应首府、逆边和州类型。此检查验证已知任务的外部事实一致性。问题由固定语法构造，不能据此声称通过自然问句泛化、World、加拿大外部评价或 24 层模型的物理验收。

## 重建

同目录运行 `node knowledge_typed.cjs hold ORIGINAL_CSV`。输出应与 [首次聚合](knowledge_typed_first.json) 一致，含末尾 LF 的 SHA-256 为 `c1721414dfbe1d1dfa77b6ed41d64e6781ba7125a28dccd8c75987d0bdae3b6a`。V8 已核对以下两个矩阵的逐字节摘要。使用不同的、尚未存在的输出名。

```sh
node knowledge_cli.cjs export base.i8
node knowledge_typed.cjs export typed.i8
```

两者均为按行存储的 1,017×77 有符号 int8，长度各为 78,309 字节，无文件头。非零符号分别为 13,002 个和 16,467 个。撤销 315 个新关系词后恢复原表字节。

| 矩阵 | SHA-256 |
|---|---|
| 原表 | `74a9a62c06412bcfee09c499f9fa50520508d59beb9e466513e2e185ab760c11` |
| 分型扩展表 | `e092512482e367e93e789d0ddfe8c863694fc28306e50d33d4d863012b2c0430` |

还需在相应物理布局下用完整权重前向核对可观测输出、其他角色及 ACT。将矩阵直接传回解析器不会构成实际模型证据。
