# MEM consumer 交付索引

源码已由主代理在远端提交并读回确认：`b7bc7b017162b8aea614f5ff0ef1830d0bd54e01`（8个小提交，父290969只含2个不相交QA文件）。该发布身份来自主代理的实际ref回读；本轮Rust资格基线仍为34d，未在新组合head追加重测。

## 不可变原包

- RAW_EVIDENCE_V1.tar.gz：2,030,110 B，SHA256 `ad36a34d5628c06aa835866ade0e62c2048b1384d96108d51133923ebcad6fc0`。
- 256 regular成员；解压总量4,408,836 B；RAW_MANIFEST_V1.json SHA256 `78c70a890e474925488686b6e8fc26269d97d5d57025db793d063e22efd64d79`。
- RAW_COLLECTION_CHECK_V1.json逐项验证所有成员、实测25源、最终25源、原gate与原native结果身份，并确认两个case各9个原NATIVE行。检查本身额外Rust/native0。
- RAW_PACKAGE_TRANSFER_RECEIPT_V1.json保存原打包durable回执和31块同版本传输记录。
- Pocket原包：`/home/alex/work/cell-fcf2-mem-agentd-raw-evidence-20261223-v1.tar.gz`，原任务证据目录仍原样保留。

原包封存先于收到源码发布消息，所以其中README将发布commit明确留给独立发布回执；本索引补上已知发布head，不改原包、原README、原manifest或任何原执行证据。

## 源码包与实际边界

FINAL_SOURCES_V1.tar.gz：112,236 B，SHA256 `ddcee21b12ceb98f2224710ba54a774d87a5e5e4a6c8faca28d20987649a268a`；25源+4份材料。完整静态差异解释在FINAL_STATIC_REVIEW_V1.md。完整原始证据已解包到raw-evidence/。

实际门槛为定向5/10、全测363/353（0/7 skipped）、显式native1 passed且18次f0、原结果独立checker PASS。定向与全测集合重叠，不能合计成独立样本。原native wrapper的单例摘要regex失败、原fix wrapper的越界scope失败各自exit1保留；两者内层实际命令0，闭合不重复Rust/native。最终fmt/diff-check0，之后不测试。

功能范围是原MEM结果经真实owner/currentness/Agentd/v4/selected-evaluator链被实际消费；fixture A/B的真实值改变实际选择。没有默认生产安装、训练策略收益、组合Sparse+MEM读取、七细胞事务或RSI证据。
