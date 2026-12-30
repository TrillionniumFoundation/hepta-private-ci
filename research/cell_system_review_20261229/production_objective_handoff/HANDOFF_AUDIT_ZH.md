# 已认证 objective 材料交接：固定源码审计与最小增量

本轮基线固定为 `4cafa23b2d2d080d7ea18ae1e37275a8bcad311c`。这是恢复后重新读取实际源码、建立独立工作区并实施的一项生产入口增量，不是此前三份丢失审计文件的重造，也不把归档候选补丁的历史测试算作本轮执行。

## 已实现的边界

普通调用链在修改前为：`ObjectiveRuntimeHost::submit` 验证签名请求、解码原始 envelope、使用主机选择的 profile/context 编译并持久化 RunStart，读回记录并再次检查当前信任，然后调用 `AgentdState::start_canonical_intelligence(record)`；后者只把 identity 与 record 交给 provider。原始三项材料仍在 submit 的局部变量中，provider 无法从摘要恢复这些完整值与配置。这是实际运行路径中的信息缺口。

新增 `AgentdCanonicalObjectiveMaterialV1<'a>` 借用原 envelope、profile、context、已发布结果与读回记录。字段私有，无公开构造器、无反序列化入口，构造器只对 `objective_runtime` 父模块可见。唯一生产构造点位于既有认证、持久化/读回和当前信任检查之后。对象不复制 owner 权能，不新增 wire 字段，不提供模型、采纳、训练或外部执行权限。

`start_canonical_intelligence` 保留最先执行的生产 intuition host 门、半配置拒绝及既有 current trust/Fleet 校验。调用 provider 前，新增对象将原始材料的 profile、来源身份、编译语义、发布结果、admission 与记录绑定。provider 的 build 方法增加第三个只读参数。返回后，框架要求 invocation 内 envelope、profile、context 与主机材料**完整相等**，随后才执行原有 invocation 校验及 runner。provider 不得另选 profile、重写 envelope 或“刷新”原编译 context 的时间字段；运行时当前性仍由现有 host 门独立检查。

## 实际变更与范围

七个已有 Rust 文件只有 43 行增加、2 行删除；另新增 129 行材料模块及 328 行回归测试。实现只向已存在的生产调用链增加材料传递和校验；其它新逻辑没有放入已很大的 state 模块。测试复用已有 fixture 的形状，未构造真实生产 owner 凭据或安装普通生产 provider。

历史参考来自固定基线中 `research/cell_system_review_20261227/validation/canonical_objective/recovered_candidate/recovered-c8f88207ae0a.patch`，Git blob 为 `4ad4536a7d71d0633119a17e6288d89ea566f636`。本轮仅重新审读并提取其中的材料交接子集；没有应用它的 prompt owner、deadline 或其余候选改动，也没有采用其历史执行结论。

这是 Rust 源码接口变更：外部实现 `AgentdIntelligenceInvocationProviderV1` 的代码需要增加 borrowed material 参数。固定基线的整个 `codex-rs` 检索未发现生产实现；本轮检索只命中新加入的测试 observer/substituting provider。JSON 控制协议、命令行参数、权限、CI 和依赖锁文件没有修改。

## 本轮验证约定

三个新增测试经既有 Unix 控制 socket、真实测试签名、AuthBus、SQLite/Fleet fixture 和持久 journal 到达交接边界：

1. 观察到的 envelope/profile/record/发布摘要与实际签名请求和读回记录一致；provider 明确返回其它 owner 尚未就绪。重复已认证请求保持相同 journal 字节和 idempotent 语义。未签名篡改、错误 generation 和撤销信任不得再次到达 provider。
2. runner/provider 半配置仍拒绝；Production 即使装入测试 runner 与 provider，缺少 intuition host 仍在 provider 前拒绝。
3. provider 返回时分别替换 envelope、profile、context，每一项均由新边界先行拒绝。未配置的 authority 文件仍不存在，运行未进入成功准备或 context admission。

这些测试既不模拟七类细胞学习完成，也不把观察器的拒绝当成 owner 准备成功。

**本轮真实结果：** 独立 ROG 工作区、target 与 Rust 1.96.0 上，`just test -p codex-hepta-agentd --lib` 默认 feature 的第二轮执行 **279/279 项库测试通过，0 跳过**；新增三项测试明确列于原始 stderr 第 690–692 行。第二轮总计 72.499865 秒，nextest 测试阶段 17.021 秒。第一轮在 453.870658 秒后退出 101：稀疏检出漏掉编译期引用的 `docs/modules/MODULES.json`，该轮未执行测试。随后从同一固定提交补齐 docs，MODULES.json 的 Git blob 为 `e4a5965a06b0af917130bd929158e714684a91bc`；两轮原日志和源码绑定回执均完整保留。

之后按 AGENTS.md 运行 `just fix -p codex-hepta-agentd --lib`（退出 0，存在原有警告）与 `just fmt`（退出 0）。fix 自动改到 compaction_checkpoint_host.rs 的两处无关闭包写法，已恢复到精确基线，再运行 fmt（退出 0）。最终 Git 差异只有九个目标文件、500 行增加及 2 行删除；`git diff --check` 与补丁反向只读核验通过。八个最终文件与测试时的 SHA 完全相同；第九个新增测试文件仅一处 assert! 断行格式变化，保留其测试时原始文件与两个 SHA。遵循仓库规则，fix/fmt 后没有重新运行测试。以上是指定 crate 的库测试与代码检查，不是全工作区测试或真实生产 owner 成功证明。

独立审阅由 neuroscience_research 完成：只读五个目标文件及三个既有文件的基线差异，没有发现权限扩张或调用顺序的阻塞问题；审阅者没有重跑 Rust 测试。

## 仍须来自真实 owner 的输入

| 边界 | 本轮之后的真实状态 |
| --- | --- |
| Objective 原始输入 | 认证发布路径现在能够向配置好的工厂传递完整材料；必须保留返回值全等绑定。 |
| Utility / NDU | 仍缺由当前 authoritative owner 产生的 contributions、profile、scalarization 与 policy；不能从“合法动作”推定收益。 |
| Neural | 仍缺实际 pinned model/config、真实 tick 及前一 checkpoint 的 owner 读取与当前性绑定。 |
| Prompt | 仍缺当前 registry 与实际候选、成本和支持证据的产品来源；本轮未引入历史候选中的 prompt 接口。 |
| Intuition | 仍需当前 product host、profile、scoring/assignment commitments 及合格签名证据，不能由工厂自授。 |
| Context | 仍需实际 CompilationRequest 与运行主体/选择结果的一致绑定。 |
| Evaluation | 仍需真实评估请求、独立签名/信任及学习账本前驱；可选字段存在不等于已完成评估。 |
| 普通启动 | main.rs 目前能安装 intelligence runner；没有普通 provider 或完整 intuition host 的默认组合。 |
| Cell update | 整个 codex-rs 的 `CellUpdatePortV1` 实现检索仍仅命中测试；材料交接未实现该更新/采纳闭环。 |

因此本次可关闭的是“认证后的 objective 材料缺少合法交接接口”这一局部工程断点。不能据此宣布普通 Agentd 已完成七 owner 组合，更不能把七 owner 与七类分化细胞混同，或宣布 LEARN、严格 RSI、自然任务泛化与全 blocker 闭合。

## 基线定位

- [实际认证、持久化与调用入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/objective_runtime.rs)
- [原 state/provider/runner 调用顺序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/state.rs)
- [provider 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/intelligence_ingress.rs)
- [七 owner 的实际输入字段](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/intelligence_product.rs)
- [配置与运行时安装点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/config.rs)
- [普通 CLI 的现状](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4cafa23b2d2d080d7ea18ae1e37275a8bcad311c/codex-rs/hepta-agentd/src/main.rs)

## 无法精确恢复的三份旧审计原件

原 `PRODUCTION_BRIDGE_FEASIBILITY_ZH.md`（10715 bytes，SHA-256 `ebe96d731e09a94d29778667d66fe843fe98256dfd8a501c9bb229de4a45b0f3`）、`SOURCE_BASES.json`（19507 bytes，`dd6e71b250f78f78a329095634d479be24d406f920028d7f6012ac8cd2a4ccd9`）及 `VALIDATION_ENVIRONMENT.json`（791 bytes，`c64c0c69f8602a1c5c4ffd03053660aa5a42269b36fab15443519ce9c87305a6`）只有原摘要与部分旧工具收据仍可确认，完整原字节未找回。本报告是新工作，不冒充这三件旧证据；其文件名与 SHA 不被重新用于近似内容。
