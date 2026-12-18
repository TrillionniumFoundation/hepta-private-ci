# 实读来源与候选身份范围
基线：f2db14d04e31a842105cc7ae7454cdf804333b4f。只读源、纯文本差分、JSON/UTF-8/SHA 与 Git 原文回读；未 AST/import/编译/测试/模型/H/ref。
最先完整控制流审计：1099a369e6edd77db32501ccd490e66ec35d2828，保留其逐文件实读范围；本件补充具体实现所需来源。

## 追加实读
- hepta-agentd/Cargo.toml，75b207828f8d29d9eab70aed62ece44ddbf05337，全文；不加 dependency。
- hepta-neuron/src/witness.rs，e9e4e7301a7a244c54afc681befd8796b23e496b，全文；复用其独立 File 锁、header、sync/CAS 与 poison 语义。
- hepta-neuron/src/journal.rs，37222cef754551cd0434effbeb86feaba460e708，1–84；JournalScope/Anchor。
- hepta-neuron/src/runtime_types.rs，79eb64c6dbbcb8cf09f6178352fc73c626eae2f4，325–385；现有 anchor/witness 接口。
- hepta-neuron/src/lib.rs，ecd691d622a7fd3f9dc5f76076382ffc20d7250b，相关公开导出；未声称全文语义审计。
- hepta-learning-artifacts/src/owner_service.rs，b20bd96b5756f1b0dfd37636b68299d0c2d764d6，1–285 与方法索引；现存 publication owner 的真实 reopen，不当训练 append。
- hepta-agentd/src/shared_terminal_cell.rs，2efef6b9ce61e266e4f1d0592b1da49b9aa59237，91–189、390–435 及新增 getter 上下文；原 private candidate 只给 cached commitments。
- hepta-bellman-operator/src/owner_terminal.rs，52f862f75510273f3e41a4b63f30228102548b5d，全文。
- hepta-bellman-operator/src/learned.rs，bb394b1c32311e52a813fd22705c175f2b1db61a，200–330；实际 sample/cell counter 与不足样本错误，不把调用次数当完成数。
- hepta-agentd/src/shared_terminal_runtime_test_support.rs，49fae80e42ff7692fe9260c3bce604f9fc194de8，全文。
- hepta-agentd/src/shared_terminal_runtime_training_tests.rs，f71eb65b93faf8efeea1f85c0d9fcfdbab2829df，全文。
- hepta-agentd/src/shared_terminal_table_update_tests.rs，8ec2a40075aa33f01d9d97c14922fcf984d38d1a，全文。
- hepta-agentd/src/native_terminal_owners_test_support.rs，79a74c952a1e9f2ef8c2b3cbf21216670cb94096，1–70、202–288；原 trust/lease 与真实 artifact owner 配置。
- hepta-agentd/src/shared_terminal_runtime_tests.rs，0b4d7e3177fc72492ad4cf7a33d197fa41de94ae，模块/前50及末55行；核真实 fixture 层级，不另构造公开 authority。
- 根 AGENTS.md，faa57cc0db48123e1011f1eb47692cd3bbbcfc3a322，全文；相关 crate AGENTS 路径未发现。

## 候选与验证边界
13 源全部 Git create_blob 后 fetch_blob 原字回读；九个旧完整前像来自固定基线，四个新增路径在基线正常返回 404。
23 个逐字替换逐个要求唯一匹配，九旧文件正反向重放完全相同；新增四件完整独立绑定。
补丁新增生产约 400 行；六 storage 测试和一个复用完整 signed native 链的测试是未执行候选。
最终源码文本存在不等于 Rust 类型/borrow/平台/正常 whole-crate gate 已通过；独立 peer 也不替代工程门。
按 ID 查询是版本化历史事实，不验证不同新请求与原请求等价；原有旧训练 API 仍未迁移。
