# legal_actions 有界准入：独立工程修复审阅

## 结论

本候选仅给现有 additive DAG shadow evaluator 的独立菜单增加 1024 项上限，并增加三个固定边界回归。生产文件两个小替换，数值评分、chance 期望、动作 tie-break、memoization、digest framing 和 DENY_ALL 原字不变。修改两个现有 Rust 文件，总 +84/−1；候选尚未编译或测试，也未写入分支。

这不是上一轮 775 行数学/产品审计的“继续计数”。本轮新全文读了原 292 行 graph tests，另核完整相关构造/调用、Digest32 API、Cargo/Bazel 接线与实际规则。54 个 NDU Rust 文件的完整字节检索只用于限定调用范围，不记为 54 次全文语义审计。

## 1. 实际冻结来源

正常 Git ref 在本轮观察为 ed2639af8856cb0e6585d14ac2377e23d68d9668，tree 7ce23dc427d7bd7a69dc76365d0de91de3325aca。normal compare 相对已审 b45ee9 显示两个提交、21 个实验档案变化路径；实际 codex-rs 子树 f80b6f7f36effc689d53d54fce35648529cb561a 未变。

- 生产：codex-rs/hepta-ndu/src/sngr_graph_shadow.rs，b6d10c1645f6d66546bfe89e3530a5bdb4132471，371 行/12588 bytes。
- 原测试：codex-rs/hepta-ndu/src/sngr_graph_shadow_tests.rs，5f57f32d5d7a5b0d1ffca941024dd76c18229087，292 行/9498 bytes。
- 已有依赖：Cargo.toml d92d388b0c5bd29552ed0b2719551af973b5cfc4 明列 pretty_assertions；无依赖变动。
- root AGENTS faa57 全文复读；同一完整 codex/ndu 子树未包含三个适用祖先的 nested AGENTS。
- 后续实际应用仍须 ROOT fresh 对照两前像；本记录不锁住 ROOT 之后的正常档案提交。

## 2. 1024 的依据与兼容边界

原图限额为 256 节点、1024 总边、64 深度、每节点 128 分支、每个名称 256 bytes。legal_actions 是独立 BTreeSet，原来不受节点/边数限制；完整菜单随后逐名验证并写入 digest。

设 D 为图中所有决策边出现的不同动作名称数，则 D ≤ 决策边数 ≤ 总边数 ≤ 1024。新界沿现有总边数常量，容纳所有已声明图动作，不因将每节点上限误用为全图上限而拒绝跨节点动作。chance 边也占原总边数，故只会降低可同时声明的决策边数量。

但这个论证不等于“任何旧合法菜单都不超过 1024”。原 API 允许额外未使用的名称；本候选仍允许它们参与合法性与完整 digest 绑定，只把总菜单长度收紧到 1024。旧的更大菜单会收到 GraphSize。不会自动裁剪这些名称，因为裁剪会改变原输入及 digest。

新条件放在原首个 GraphSize 门，与无节点/节点超限同层：
1. 节点数越界或菜单 >1024：GraphSize。
2. 限内：保留原 root 名称及 root 存在门。
3. 保留完整菜单名称门，随后原节点/边数/费用/概率门。
4. 保留全图深度/环检查、合法可达评分及完整 digest。

因此超限时错误优先级有明确变化；限内原条件为 false，后续正文逐字相同。没有新增公共错误 variant 或 wire 编码。调用前构造 BTreeSet 的资源由 caller 负责，这个门不追溯限制该已发生工作。

## 3. 实际构造与调用范围

本轮从固定 NDU 子树逐字读取 54 个 Rust 文件，共 536245 bytes，检索 SngrGraphShadowV1 和 evaluate_sngr_graph_shadow。命中四个文件，完整清单与身份在 READ_LEDGER.json：

| 文件 | 实际用途 | 本轮读审范围 |
|---|---|---|
| sngr_graph_shadow.rs | 公开结构、私有验证、公开 evaluator | 旧 371 行完整复读，七个未改函数原字比对 |
| sngr_graph_shadow_tests.rs | test_graph、tie/DAG/depth 构造、11 个旧回归 | 原 292 行完整新读，候选 371 行完整复核 |
| information_action_tests.rs | original_graph_solver_agrees_on_fee_placement | 完整 96–153 行函数与其 imports/helpers，单一 plan 菜单 |
| lib.rs | 私有模块及明确 pub use | 完整 204 行复核，接口导出原字未改 |

原图测试的有效菜单最多两个名称或空集；费用摆放测试只有一个名称。对应值、chance 积分、拒绝、tie-break 与重放回归全部保留。未发现本 NDU 文字范围中的其它构造调用；这不排除别的 crate 的别名、动态封装或仓外使用。默认分支 GitHub 搜索仅作为正命中定位，不能作为当前固定 ref 的全仓负证明。

## 4. 边界回归为何有意义

第一叶在原五节点图上补入 1022 个未使用名称，完整菜单恰 1024。这既验 cap 的闭边界，又确认不擅自删除 unused names。手推值为 chance = 3、inspect = 3−0.5 = 2.5，大于 guess = 1。完整 receipt 检查全部 node_values、选择、节点/缓存计数、authority 与 digest。

黄金 digest eb8c2b4e4ced3d9f768e69d42f6bd24ad47ab2579db74894256d02ae280cd257 是原 framing 对同一 1024 菜单和上述有限手推结果的 SHA-256。GOLDEN_FRAMING.json 保留 19883 bytes 完整 hex、排序、位模式和原 API pin；只做文本/字节 hash，不运行旧或新求值器。它不是旧运行的实测 receipt，也不等于两名称原 fixture 的 digest。

第二叶对恰 1025 个短名称返回 GraphSize，随后在保持同样项数时加入 missing root 和空名称，仍应由容量门先拒绝。第三叶保持恰 1024 项，组合 missing root、空名称与负 cost，逐一修复后预期 MissingRoot、BadIdentifier、InvalidCost；它明确覆盖限内原错误次序。

所有新增构造仍只有五个节点、最多 1025 个短名称，不提供压力循环、服务调用、攻击或利用流程。新 helper 仅供三个测试共享。旧 11 叶正文原字保留；额外 import 使用现有 pretty_assertions，改变断言失败显示而不更改期望值。

## 5. 纯数据复核结果

STATIC_TEXT_CHECKS.json 中 114 项全部通过：两原件/两后像完整 SHA 与 Git blob、两个生产替换/测试 import 加 append 双向重放、完整 unified patch 双向重建、七函数和 shape 后续正文相同、54 文件身份、完整黄金 framing hash、旧 11 加新 3 叶以及实际规则/依赖接线。

这些是纯数据与文字检查。它们不能替代 Rust 类型检查、宏展开、Clippy、formatter 或正常测试。没有 AST、import、编译、候选求值、H、model、tree/commit/ref 操作。

## 6. 交付与验收

生产后像 8ce4645bcec18e2477d9ebba5a8018023bc47d44（375 行）；测试后像 881b4ee9b5203ee2971e54c70dbe0fc3994a6249（371 行）。精确差分包含完整唯一前像/后像与 +84/−1 统计，无新增路径。

后续最小正常范围是完整 codex-hepta-ndu crate：先 just test -p codex-hepta-ndu，再按既有流程 scoped fix 与 fmt，完整保存命令、JUnit、测试前后源和最终 patch。新增三叶必须真实成功，原 11 叶及 information_action 费用回归不能过滤。总 case count 待实际 JUnit，原 c911 或任何其它 source 的 CI 不能覆盖本候选。若后处理没有再测，仍明确 postprocessed_content_tested=false。

通用递归 NDU、风险算子、成本未知值、生产权限、真实科学实验和所有失败历史均不改。下一步只需独立源/测试 peer 与 ROOT 实际应用后绑定正常工程门。
