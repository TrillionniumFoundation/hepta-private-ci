# 12 月 25 日双仓源代码与分支复核

美东时间约 19:43 至 19:55。[两仓主线](fresh.json) · [Hepta 分支树](hepta_trees_25.json) · [跨版本源码](variants.json) · [上轮范围](TREES.md)

| 独立签出 | 所有路径 | 按原 15 种后缀验证的常规文件 | 字节数 |
|---|---:|---:|---:|
| [Hepta](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5bb826a44b29a15edfb3edafcae25be5f0c24461) | 18,918 | 11,518 | 129,226,030 |
| [Chain](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e) | 41,872 | 5,123 | 75,525,027 |

两仓重新签出固定提交后按[首次规则](../audit_trees.py)校验原始内容。Chain 的统计与此前逐项一致。Hepta 相对 c85ff8b8 新增 592 条路径，全部在 [WSP 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5bb826a44b29a15edfb3edafcae25be5f0c24461/research/wsp_continuation_20261225_3b67)。其中 272 条在上述常规文件扫描范围。上游记录保留了 ACT2 冻结缓存 888 项观察以及原阶段未过质量门的结论。缓存核验不能证明在线收益。

## 版本交集

在一次本地裸仓快照中遍历 5,902 个可见分支、5,898 个不同提交、5,862 棵不同根树和 94,979 个可达目录对象。去重内容标识 323,655 个。对包含观察、记忆、神经元、路由、推理、采纳与撤回等路径的 17 个包，逐份读取其所有分支下 29,789 个不同的常规 Rust 内容对象，共 537,337,092 字节。对每份重算 Git 对象身份，统计结构体、枚举、trait 和函数的文本声明。各目录有重用，按包相加可能重复。其余内容仅在主线选定范围内展开或核查对象身份。

11 个指定声明在同一分支同时出现的共有 466 个分支，形成 280 种不同的包目录组合。只有 23 个分支的 17 包全部等于主线。在这 466 个分支中，有 371 个神经元目录和 321 个学习工件目录与主线不同。程序用每棵根树单独取交集，即使一个版本有读出、另一个版本有采纳，也不会合并计作同一条路径。声明共现不能证明调用、运行资格或获准使用。

## 接入缺口

主线全部 6,970 个 Rust 文件中，观察所有者名称出现于 5 个路径，包括两处导出、[宿主接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5bb826a44b29a15edfb3edafcae25be5f0c24461/codex-rs/app-server/src/external_agent_migration/session_observation.rs)、单元测试和 RPC 测试。两处直接实现都为 FixtureOwner。17 包全分支去重搜索中直接实现也只匹配到 FixtureOwner，共四条。文本扫描可能漏掉别名、宏生成或外部嵌入者，也可能统计条件编译或示例代码。首版检索未包括 trait，人工回看主线纠正了这个漏检，回归测试包含该情况。

接口要求每个请求有当前授权。仅展示不能调用捕获，观察也不直接授权训练、保留、工具执行和奖励。[离线 SDK 宿主](../host/replies/TOOLS.md)是另外的入口。当前普通运行时仍需接入独立授权、绑定指定修订和撤回机制，不能因找到观察接口就推断可自动训练。

## 重读

主线检验需要包含选定后缀文件的固定提交工作区及完整 Git 树。跨分支检验在独立的本地 heads 快照执行，禁用自动拉取。可先列出需准备的对象标识。若本地对象不齐即报告失败。分支随时会移动，原始引用集合不可从摘要逆推。结果只发布聚合值。

~~~bash
GIT_NO_LAZY_FETCH=1 python3 -B -m recheck.refresh "$CHECKOUT_PARENT" | cmp - recheck/fresh.json
python3 -B -m recheck.census "$BARE" | cmp - recheck/hepta_trees_25.json
python3 -B -m recheck.variants "$BARE" --list > "$work/needed"
python3 -B -m recheck.variants "$BARE" | cmp - recheck/variants.json
python3 -B -m unittest recheck.test_census recheck.test_variants
~~~
