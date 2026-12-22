# B67-03 / B67-07 最小功能修复候选

当前交付是两个产品文件和一个新的回归文件，尚未执行本轮 Python 或原生门。ROOT 是唯一 H 执行者。正常 Git 前像按 R18 d29a61fe0ffafcd5d7676c1a12b9034dae616567 核对，固定审计基线仍为 9b849ab60cb26677831b3fcac409317093e9585e；这两个产品前像与固定基线一致。

## 产品行为

B67-03：注册端一直按技能集合的排序值计算 worker profile。claim 原先直接使用 plan 中的技能顺序，因此一个合法的多技能 worker 可以获得 assignment，却在 claim 时被误判为 worker_profile_drift。补丁只把 claim 重建 profile 的技能元组按注册端的既有规则排序。注册和验签代码逐字不变，签名的原始 receipt 不作重写。

orchestration.py 完全保持 c745e071a2e669d5e1d984c03b92dd1f13ae1e54。调用方输入顺序仍留在原持久化 plan 中，历史 generation digest 和原样重放规则不变。早期仅供静态讨论的 planner 排序草稿已撤回：它会改变旧 generation 的摘要。此处不承诺把不同原请求自动当作同一 generation。

B67-07：发布 queue 时，在同一个 owner transaction 内读取完整 plan_json，先核它与持久化 semantic_digest 的一致性，再比较 EngineeringPlan 的全部11个公共字段；三个 authority 字段必须保持 false。调用方自行重排或删减 assignments、integration_order、merge_queue，即使彼此看似一致且保留原摘要，也会在任何 queue/audit 写入前被拒绝。queue 顺序不排序、不重选。

后续 integration_context_binding 还会核实际 queue 的有序(position, packageId)序列确实来自该 plan。一个按旧逻辑留下的、队列摘要自身有效但顺序/成员不属于原 plan 的 queue，会明确失败，不会由本补丁自动改写历史记录。

## 测试和原生入口

三个旧源码反例：多技能合法 claim 被误拒；自洽的 queue 重排被错误接收；自洽的 queue 成员省略被错误接收。它们必须在真实 SQLite 数据库里得到指定 AssertionError 证据，不能以导入错误、skip 或普通运行失败充数。

修复后运行9个新行为测试和34个既有邻接测试，共43个。新增覆盖注册顺序、原样 plan replay、输入顺序仍属于 generation 身份、旧形状持久化后 reopen claim、真正的技能增删、queue 重排/省略/其余字段绑定、完整持久化 payload 改动、旧 queue 派生不一致，以及优先级顺序保持和 reopen 幂等。测试使用独立临时数据库；旧 queue 反例是明确构造的兼容性夹具，不冒称历史实际 receipt。

四个已经通过 B67 V2 的产品后像在控制组和候选组共同应用：git_security、candidate、deployment_inventory、control_plane。实际 V2 RESULT ff775aa4e480fe6aaed73084a8349ba7b4b0be38 与 ROOT 接收 f6abc4523c7d68b625f65bc75d533e5e8ec124cf 已正常全文取回，确认67/67和格式化后同字节。本轮只比较03/07的两个产品变化；不把 V2 成功代替本轮43项。

H_PROCESS 只供 ROOT 审阅后发射一次：rog、360秒 H / 330秒工作期限、1 CPU、512 MiB、nice15，fresh目录 /home/qian-qi/HeptaRuntimeTasks/ndu-b67-plan-binding-native-v1。两个 checkout 独立，借用只读对象库；基于固定9b849完整源加明确的common4覆盖层，不声称完整R18/R19 checkout。private TMPDIR 在临时文件使用前建立。原始 stdout/stderr 全部保留，身份、工具、源码与日志有前后检查。失败没有自动重试或预算延长。

顺序为旧3反例 → 候选43全过 → just fmt → post-format/source/tool/log身份核对；fmt 后不再测试。当前仓库 just fmt 的 Python selector 不覆盖这些 tools 文件，因此必须如实记录其命令结果，不能称 Ruff 已校验本轮三文件。若格式化改变已测试源码字节，门会失败。

## 范围和保留事项

本轮只提供普通 Git 对象，无 H/native、工作树、ref、commit 或 push。最终 publication parent 由 ROOT 在 R19 实际存在时绑定。

没有修改 SQL schema、签名实现、密码原语或既有测试；没有新增依赖或改变计划优先级/资源分配算法。B67-04/05/06、B67-01 的输出捕获子项继续开放；全仓审计、全模态训练和其他科学 blocker 均不由本轮支持组件修复推定闭合。这里的源阅读不增加正式全仓覆盖计数。
