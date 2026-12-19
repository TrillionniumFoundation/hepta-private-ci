# SngrGraphShadow 菜单容量修复独立审阅

结论：冻结的两 Rust 源码、三条边界回归及合同范围内，未发现剩余静态阻断。没有编译、测试或运行求值器；实际应用和新 source 工程门由 ROOT 负责。
审阅包：7c18f001b1ee28437453e06af3a79ff3f531eed7；候选生产 8ce4645bcec18e2477d9ebba5a8018023bc47d44（375 行/12792 B），测试 881b4ee9b5203ee2971e54c70dbe0fc3994a6249（371 行/12304 B）。
全文读两后像、56 行合同、70 行作者说明和精确 delta；从 Git 独立取两前像 b6d10c1645f6d66546bfe89e3530a5bdb4132471 / 5f57f32d5d7a5b0d1ffca941024dd76c18229087 后，两个生产替换、测试 import＋append 正反重放逐字相同。
包内 11 件均独立全文取回并核 bytes/SHA256/Git；JSON 来源账只用于定位和身份范围，没有把作者 54 文件词法账冒称本人 54 文件语义全文阅读。

## 1. 容量与兼容边界

1. 新私有常量沿已有总边界 1024；菜单长度检查与节点数门处于 validate_shape 首个 GraphSize 分支，先于 root、逐名/节点/深度遍历、评分和 digest。
2. 决策边中不同动作名数不超过全部边数，因此 1024 容纳图中可能出现的不同动作；但独立菜单可含未用名称，旧超过 1024 的此类输入现在明确拒绝。
3. 不裁剪、不改排序、不先过滤后校验。对同一限内图，新增条件为 false，从 validate_name(root) 起直至文件末尾的校验/评分/hash 全文与原件相同。
4. 超限 GraphSize 优先于 missing root/空名称是本次显式准入变化；限内原相关顺序 MissingRoot → 菜单 BadIdentifier → 节点 InvalidCost 保持。
5. BTreeSet 已由 caller 构造；此门不能追溯限制构造消耗。通过名称验证后，菜单 framing 单独上界 1024×(8+256)=270336 B；不把它说成整个求值器 RSS/CPU 实测。
6. public 类型、错误 variant、chance 期望、additive 费用摆放、tie-break、memoization、所有图身份和 DENY_ALL 均未改；它仍是 additive shadow，不是新增一般递归 g 求解器。

## 2. 三条真实边界回归

7. 恰 1024：两原动作加 unused-0002…unused-1023 共 1022 名，完整 receipt 比较 root=5/2、chance=3、good=5、bad=guess=1、选择 inspect、5 个唯一节点、0 memo 命中和 DENY_ALL。所有数字是此固定图的精确二进制有理值。
8. 恰 1025：删除 unused-1024 再加空名称仍是 1025；同时设置 missing root 后仍先 GraphSize，确实覆盖首门而非仅一般 is_err。
9. 限内错误顺序：删除 unused-1023 再加空名保持 1024，负成本设在真实 root 的 inspect 边；依次修 root 和菜单后分别预期 MissingRoot、BadIdentifier、InvalidCost，路径可达且不依赖猜测的节点次序。
10. 11 个旧测试正文保留，只增加 pretty_assertions 的显式宏 import。已全文读实际 Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4，已有该 dev-dependency。
11. 已全文读 Digest32 c85e530f710878c4e0bcaaf58b3e0908a19e5b06：of_bytes 为 SHA256、FromStr 接受 64 个小写 hex，Eq/Debug 支持完整 receipt 断言。新构造的类型推断、BTreeMap、BTreeSet 的 remove(&str) 与现有公开字段相容；这不替代 Rust 编译。

## 3. 黄金字节与已读 caller

12. 对 GOLDEN_FRAMING 572204940946810b6662f25ef27ef8470dab7347 的 19883 个字节做独立完整字段解码：domain、root、两计数、1024 顺序名称、5 节点及 tag/边/f64 位模式、5 手推 node_values、最后 root/inspect 均与原 framing 和新 fixture 一致，无尾部剩余。
13. 独立原字 SHA256 为 eb8c2b4e4ced3d9f768e69d42f6bd24ad47ab2579db74894256d02ae280cd257，与新测试相同。此为固定数据编码核，不是调用旧/新 evaluator 得到的实际 receipt。
14. 手工计算 0.5×5+0.5×1=3，inspect=3−0.5=2.5>guess=1；所有可达节点只评分一次，无重复子节点，故黄金完整计数正确。
15. 已读取 information_action_tests 6a8b11b6ed2cf71e2a2429e403693034c98d4b81 的 imports/helpers 与 original_graph_solver_agrees_on_fee_placement 完整函数；该真实构造仅一个 plan 菜单，未触新容量边界。未另作全仓/仓外不存在 caller 的主张。

## 4. 验收范围

16. 32 项独立纯文本/身份/字节检查通过；初次纯数据 hash 调用的 Array 类型不匹配已保留纠正记录，只修审阅器输入，候选两源无改。
17. author 的 114 项检查和正常 Git 观察有单独原件；本 peer 不把它们加总为本人新增执行或测试。
18. 新三叶仍未执行；ROOT 应在 fresh 前像核对后应用，后续 whole codex-hepta-ndu 需保旧图/费用回归并明确三新叶，不可用 c911/旧 CI 覆盖。
19. 后处理后的源码若未重测，仍需保 postprocessed_content_tested=false；本 peer 未编造应用 commit、run、case count 或授权能力。
20. 全程仅 normal Git read/create_blob、纯文本/JSON/hash 与手工推导；0 AST、候选 import/运行、编译、H mutation、tree/commit/ref 变更。
