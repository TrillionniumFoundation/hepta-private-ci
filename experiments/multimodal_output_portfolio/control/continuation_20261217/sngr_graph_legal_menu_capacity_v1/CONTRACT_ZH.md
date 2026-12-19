# SngrGraphShadow legal_actions 容量修复合同

## 1. 冻结来源与权限

- 仓库：TrillionniumFoundation/hepta-private-ci；目标仅研究分支。
- 本轮实际观察 head：ed2639af8856cb0e6585d14ac2377e23d68d9668，tree 7ce23dc427d7bd7a69dc76365d0de91de3325aca。
- 对 b45ee9b0ecba603a79ba7d3fd363c953b6dd802b 的 normal compare：ahead 2；21 个变化路径均为实验准备或失败原件，codex-rs 子树仍 f80b6f7f36effc689d53d54fce35648529cb561a。
- 两个实际前像：生产 b6d10c1645f6d66546bfe89e3530a5bdb4132471；测试 5f57f32d5d7a5b0d1ffca941024dd76c18229087。
- root AGENTS.md 为 faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；实际完整树中 codex-rs、hepta-ndu、src 均无额外 AGENTS.md。
- 这是未应用的独立候选。无 H、AST、import、编译、测试、formatter、tree、commit、ref 或科学运行；ROOT 后续 fresh 前像复核并发布。

## 2. 唯一生产行为变化

- 新私有常量 MAX_SNG_GRAPH_LEGAL_ACTIONS = MAX_SNG_GRAPH_EDGES，即 1024。
- 在 validate_shape 的第一个 GraphSize 判断中加入完整 legal_actions.len() 上限；先于 root 标识、菜单名称遍历、节点遍历、深度遍历、评分和 digest 构造。
- 同一图的不同已出现动作名数 ≤ 决策边数 ≤ 已有总边数 1024。此界不要求把 chance 边当动作，也不把每节点 128 分支当全图动作上限。
- 允许至多 1024 个完整菜单名称，包括未使用名称；不裁剪、不截断、不归一、不改动作顺序或 tie-break，不把菜单过滤后才校验。
- 旧实现允许超过 1024 的未使用名称；新候选会拒绝这些旧输入。这是明确的准入收紧，不承诺对所有旧可接受输入完全兼容。
- 对菜单不超过 1024 且节点数正常的同一输入，新增条件为 false；原校验顺序、数值、计数、hash framing 和 DENY_ALL 原字保留。
- 超限输入先返回既有 GraphSize，即使另有无效 root 或名称。限内保留 MissingRoot → 菜单 BadIdentifier → 节点 InvalidCost 的既有相关顺序。
- 此门只约束 evaluator 已收到的 BTreeSet；不限制 caller 在调用前构建它的资源，也不声称测得 CPU/RSS 上界。
- 单个名称原有 256 bytes 上限保持；通过验证后菜单名称与其 u64 长度字段至多 1024×264 = 270336 bytes。此数只计菜单 hash framing。

## 3. 源码与兼容范围

- 修改两个现有 Rust 文件；生产 +5/−1，测试 +79/−0，总 +84/−1。
- 生产 375 行 < 500；未新增模块、公共类型/错误 variant、feature、依赖、wire schema、owner 权限或通用递归聚合语义。
- 旧 11 个测试函数正文保持原字；只增加已有 pretty_assertions::assert_eq 导入及 77 行 helper/三叶。Cargo.toml 已有该 dev-dependency。
- 当前固定 hepta-ndu 子树 54 个 Rust 文件完整字节做两文字检索；命中只在实现、lib re-export、图测试及 information_action_tests。
- information_action_tests::original_graph_solver_agrees_on_fee_placement 的完整构造/调用是一个 plan 名称，已实际读；现有图测试菜单至多两项或空集，均未超过新界。
- GitHub 搜索仅默认分支定位候选路径，全部正命中另读固定研究 ref；未把负搜索当全仓/仓外无调用者证明。
- 公共 API 下的仓外 caller 仍可能传入更大菜单，需按上述准入变化迁移；不静默删除多余名称以维持旧 digest。

## 4. 新回归合同

1. sngr_graph_shadow::tests::legal_menu_at_declared_limit_keeps_existing_value_and_digest
   - 原五节点 test_graph 加至恰 1024 个名称；仍只有两条实际决策边。
   - 比较完整 receipt：root 2.5、五个 node_values、inspect、5 个唯一节点、0 共享命中、DENY_ALL 与固定 digest。
   - digest eb8c2b4e4ced3d9f768e69d42f6bd24ad47ab2579db74894256d02ae280cd257 对应同一个 1024 菜单；不是原两名称菜单的 digest。
2. sngr_graph_shadow::tests::legal_menu_above_declared_limit_is_rejected_before_shape_walk
   - 恰 1025 个短名称的有效形状返回 GraphSize；保持 1025 项并加入 missing root/空菜单名称仍返回 GraphSize。
3. sngr_graph_shadow::tests::bounded_legal_menu_preserves_root_name_and_cost_error_precedence
   - 恰 1024 项，依次修复 missing root、空菜单名称后，按原顺序得到 MissingRoot、BadIdentifier、InvalidCost。

- 最大菜单 1025 个短名称、5 个节点；这是边界回归，不是压力或利用程序。
- GOLDEN_FRAMING.json 保存 19883 字节原 framing 的完整 hex、明确 IEEE-754 常量及手推 receipt。只做纯数据 SHA-256，不执行旧/新 graph solver；它不是一次历史运行回执。
- full receipt 黄金值来自明确有限图的手推值和原字 framing，未来正常测试必须实际验证；不能因预期值已写入就算通过。

## 5. 正常工程验收

- ROOT 应先应用实际两源并给固定 source commit；本包不填虚构应用 commit 或 run。
- 最小 crate 范围为完整 just test -p codex-hepta-ndu，保留原图 11 叶和 information_action 费用摆放回归，新增三叶必须在实际 JUnit 唯一出现且成功。
- 按既有正常流程 test → scoped just fix -p codex-hepta-ndu → fmt，并保存测试前后源快照、真实命令、完整 stdout/stderr/JUnit/final patch。
- 不删失败、不选择性跳过其它 crate 内测试、不提升既有预算；ROOT 如沿现有工程门应绑定新 source，而不是更改已排队门。
- c911/其它旧 source 的 queued/running/PASS/FAIL 都不代表本候选通过。
- fix/fmt 后像若未重测，继续明确 postprocessed_content_tested=false；未执行的三叶与完整 case count 均保持 unknown。
