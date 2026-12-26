# 12 月 26 日 03:29 UTC 双仓抽查时点

Hepta 主线更新到 [e97eadd7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e97eadd75d6da5222614c97b18b021cb025544c8)。[按原规则重扫](v5_snapshot.json)覆盖 19,467 条路径，其中 11,796 份常规文件共 131,642,037 字节，28 份新增和 3 份修改对象均逐字复核，合计 201,879 字节。变化均在 e044 研究目录。相对[上次扫描](LATEST.md)，codex-rs 子树没有变化。

## 新证据的边界

- [运行时记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/runtime_actual_q3/RUST_MCP_TRANSACTION_RESULTS.zh.md)在 48 个输入角色和 72 行旧缓存上记录一次 P321 两字修改、质量拒绝和完整 9,988 字节恢复，含 218 次事务调用。此处查阅发布报告和回执，没有重放远端数据库。该记录与 E6 的 4,324 个 binary64 参数及本分支的 147 字写入试验分开。
- [六模块证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e97eadd75d6da5222614c97b18b021cb025544c8/research/wsp_continuation_20261225_e044/six_module_evidence/review.md)仍报告费用列不可辨识、终端概率校准与教师预算错配。直接法能给出较小二次目标误差，不足以保证任务得分。v1 到 v3 同一 172,222 字节控制器的汇总与既有复算一致，不能将另一个 152,955 字节的历史控制器算作复验。
- 本分支[独立完整 LDL 内核](../hia_online/rn64/ldl/README.md)复现先前 3b67 研究输入。主线的文档更新没有改变这次已锁的程序。
- Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)。[354 分支核验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a910521180c75dd96fccc6f8ffaab77de357cf72/qualification/trajectory-useful-learning/public_fit_next.md)找到 352 棵根树和 206 种 crate 树。取旧范围外路径和内容都不同的匹配，原 60 份要求最多可供 31 份。过去 345 分支之外没有新增候选。

## Hepta 全部分支

[目录遍历](hepta_trees_26.json)覆盖 5,903 个可见头、5,899 个提交、5,863 棵根树、95,390 个目录对象和 327,394 个文件内容标识。重复引用计 85,333,786 个普通文件、560,896 个可执行文件、5,908 个链接，没有子模块。目录遍历只处理路径和标识。

[逐字读取](variants_26.json)覆盖选定 17 个包的 29,829 个不同 Rust 文件对象，共 537,793,891 字节。相对[上一批](variants.json)，六个包的文件集合有变化。新版引用 46 个此前本地没有的对象，去重集合净增 40 个。hepta-neuron 仍有 327 种树，全部 11 个被跟踪神经元源文件的对象集合都未改变。hepta-plasticity 多出 1 种树、3 个内容对象。hepta-learning-artifacts 多出 1 种树、14 个内容对象。

全部 11 项声明特征同时出现的分支从 466 增到 467，包组合从 280 增到 281。和主线这 17 个包完全相同的仍为 23 个头。按既有匹配式发现的 ExternalSessionObservationOwner 实现仍仅为 4 份包含 FixtureOwner 的对象。该检索受范围、宏和书写方式影响，不可当作全部实现不存在的证明。没有执行旧分支的代码。

复算需要同一时点的裸仓快照、标识完整且变更内容已取回的主线仓库。两者的 main 树应相同。

```sh
python -B -m recheck.v5_snapshot "$MAIN_TREE" | cmp - recheck/v5_snapshot.json
python -B -m recheck.census "$HEADS5903" | cmp - recheck/hepta_trees_26.json
python -B -m recheck.variants "$HEADS5903" | cmp - recheck/variants_26.json
python -B -m unittest recheck.test_census recheck.test_variants recheck.test_v5
```
