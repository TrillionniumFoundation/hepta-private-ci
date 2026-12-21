# B48：多代理、扩展接口与浏览器真实消费者的完整静态审阅

## 结论与边界

本批完整阅读固定 `9b849ab60cb26677831b3fcac409317093e9585e` / tree `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` 的 50 个原文件，316,033 字节、8,900 行。结论来自逐段可见原文及完整消费语义，不来自检索命中或文件名。70 次片段显示中，68 次完整；原 b48r040、b48r041 的工具返回被截断，均保留零信用，分别由新身份 b48r069、b48r070 原字补全。原快照没有改写。另读已在 B47 完整覆盖的 Controller 三段作为上下文，不增加路径信用。

**本批没有确认新增的生产正确性缺陷，因此没有制造一个生产补丁来充数。** 确认了三个真实产品边界：多代理工具操作的是 agent/session 生命周期，扩展层提供的是宿主注入的接口与观测，浏览器提供的是认证文本聊天和治理操作。它们都不是现成的 NDU 数值执行或训练后端。既有研究模型每叶四输出、joint mean/min 评分及最多两次修订的结论完整保留；本批没有否定该研究能力，也没有把其证明或旧固定类 upper 外推到产品和 fullθ。

正式 ROOT 接受仍为 B36 的固定树 1,793 路径 / DD25 快照 1,795 路径。继承 B47 作者候选 2,343，再加入这 50 个互异原路径，作者候选成为固定树 2,393 / DD25 快照 2,393；后者已排除四个旧 prompt blob、保留四个已接受 DD25 新 blob，不再机械加二。未把覆盖转移到当前 main `7e6060e2290d126527565933ba74a50836990ed0`。全仓 12,636 blob 中仍有 10,243 条固定路径未获得完整阅读信用；25 条继承分类仍待原 classifier 合同核对。具体完整并集在 CURRENT_COVERAGE.json，全部范围/拒绝/替换在 COMPLETE_READ_LEDGER.json。

## 一、真实多代理工具：会话与操作身份完整，不能解释成模态资产组合

`codex-rs/core/src/tools/handlers/multi_agents.rs`（blob `87afc2b7cffac4b1d25363af8e6f29c3016fa8e4`）实际声明并调度 spawn/send/resume/wait/close，不是只有类型定义。

- `multi_agents/spawn.rs`（`d7a69f5a898de24837db18baa8efcccba7bd702c`）在当前 turn 配置、深度、role、model、service/runtime 与环境选择的约束下调用 AgentControl。传递的 UserInput 是会话输入类型；没有在此求多模态隐状态、共享数值头或 NDU。
- `resume_agent.rs`（`7f5b2e9c1702f1e61dfc2b40da91f4cb7460043a`）处理已知状态及从 rollout 恢复。这里恢复的是 conversation/agent session，不是训练 optimizer 或 827,123 参数数值 checkpoint。
- `send_input.rs`（`b4ea2e2c5eafa99d1e97427285c1155a1eb67f23`）把原 parent/root turn 和 typed 输入交给真实 AgentControl，返回 submission id 或原 Err。submission id 不能作为模型输出完成证明。
- `wait.rs`（`84ebc35c1eb840b2e32b8fe021f882bc1de85b79`）对既有 agent 订阅状态、保留一个总等待截止并识别实际 final 状态；等待超时不会自动取消或重放。
- `close_agent.rs`（`cdaf4233bbb98318d6d9f8fad1b4766f6eedfa83`）明确保存并返回 previous_status。完成事件中的状态来自调用前状态，原 close Err 仍经 result? 传播；不得把该字段解释成关闭后的新终态或资源释放收据。
- `wait_for_environment.rs`（`0f3a1628fb2c50df5be0fe72eea2a8c79b793935`）等待已选定、已存在的环境 ready/starting，未知环境失败。它不创建计算资源，也不证明 Colab/Kaggle、Torch、GPU、配额或模型加载均已可用。

close/send 完成事件的状态字段仍需实际 UI/消息消费者合同确认；本批把这一点记录为未证实的语义核对项，而不是确诊缺陷。后继固定范围包含 app-server 的 bespoke_event_handling/outgoing_message 来完成此链。

request_user_input 的 handler、spec 和原测试也完整阅读：root-thread 与 mode gate 保留，Plan 可以阻塞，默认模式可非阻塞；规范建议的题数/选项数不能偷换成代码已经执行的硬限额。原测试仅静态阅读，没有运行。

## 二、扩展接口：注入能力、数据范围和实现必须分开

`ext/extension-api/src/capabilities` 的 agent/internal_session 是构造注入的 trait/Fn 实现；其测试中的简单 closure 不代表生产 agent 已启动。EventSink 是宿主负责持久化/顺序的通知接口，Noop 丢弃；ResponseItemInjector 的不可用返回必须保留原 items，不能写成成功注入。

`contributors/context.rs`、`conversation_history.rs` 提供 turn/history 观察。它们没有证明该状态对未来转移和奖励充分，所以不能仅凭“有 context/history”直接套 Markov/HJB 表达。`world_state.rs` 区分 absent、unknown、known 并给文本 snapshot/diff；这是提示层观察，不是已经实现的动态价值函数状态。

`contributors/prompt.rs`（`cc4e261925e55fe27a82c68eca46ab907d701135`）输出带类别的 developer/prompt 文本片段。`mcp.rs` 绑定当前 step 已准备好的能力根与 discovery 视图。Neither type 声明都没有执行神经 encoder、连续 utility、跳跃成本、伴随梯度或数值权重冷加载。

`contributors/tool_policy.rs`（`73ffee2400c0a69c009509a71458589938b9cdd4`）的 ToolTerminalMaterial 是最多 64 KiB 的规范 terminal body。B47 hepta-governance terminal-observation 的 16 KiB 元数据限制是另一层，二者不互相替代，更不意味着真实 tool body 已被批准作为训练数据。`ToolTerminalObservation` 的 opaque attempt 身份与 host_accepted 必须保持本义。

`state.rs` 及 `tests/state.rs` 是 typed Arc/Mutex 存取、一次初始化和 turn gate 测试。完整 registry 测试说明各 contributor 如何被枚举、approval 如何短路，但其 AllContributors fixture 并非生产 NDU policy。普通 metrics counter/histogram 也没有定义 NDU reward、风险或质量。

## 三、浏览器实际消费者：文本 chat 与治理操作分别闭合

WASM 主入口 `apps/hepta-control-ui/rust/web/src/lib.rs` 明确只在 wasm32 编译 app/dom/shell 并导出 start/destroy/close_session/reconnect/read_view；native test 只启用 storage/transport 合同模块。这一编译接线实际存在，不能把静态 test fixture 当成真实浏览器验收。

`app.rs`（`8832db4a018217686e57f63de76d84934517c24d`）持有 Controller、ChatState、同源 transport、scoped recovery 与生命周期 AbortController。start/destroy Promise 缓存；UI 事件使用 weak Rc，Listener Drop 解绑。确认动作捕获显示 revision/confirmation 后才交 effects。read_view 是 presentation 导出，不是权重导出。

`app/chat.rs`（`21574e9fb5400f1d9e180b53c9c0a9a1c1ef98c3`，298–370）将 session_id/connection_generation、app epoch 与页面选择 epoch 绑定到请求。Send 保留原 operation_id/text；offline 只保留草稿与原 pending，不自动重发。projection（`1bca0c26a2a158ceed95c2115da199e8b347e650`）明确区分 queued、persisted、missing、cancelled；只有匹配的 persisted 才清理未被编辑的对应草稿。取消回执显示 cancellation requested，不声明 worker 已终止。响应 identity 或 generation 不符时丢弃内容。

`shell.rs`（`67ef24b68b8302e173d16813dea76f76b4108bb8`，198–272）目前挂载的是 maxlength=4096 的文本 textarea、会话列表/消息文本、历史分页、对账与停止回复按钮，以及独立治理 console。没有本地音频/图片/视频上传与 encoder 初始化入口，也没有联合四输出呈现合同。这个局部结论不否认其他研究代码已有四输出生成；它精确指出当前 UI 消费者缺少该连接。

对孤立 reconnect/busy 疑问，已重新完整读取 B47 Controller 的 1–120、190–245、452–506：`begin_connect` 在 session 已存在时返回 AlreadyConnected（60–63）。因此不能把 “调用 reconnect 总会替换活跃 session 并永久保留 busy” 当作已确认缺陷。本批未这样归因。

## 四、持久恢复与 deadline：保留 UNKNOWN 和所有权

`effects.rs` 的提交先经 core admission，再写 recovery record、读回并 revalidate_dispatch，之后才发请求。只有明确未接受才 discard；timeout/模糊响应保留原身份查账。恢复 lookup 最多四个并发、core 每批 32 条，完成清理后保留 poll idle 窗口。

`recovery.rs` 与 `recovery/directory.rs` 使用 Ready/Reserving/Removing 目录中间态。Reserving 尚未派发可在冷开修复，Removing 失败保留原身份恢复查询；这是有意可恢复的多次存储写协议，不能要求每次 Err 都无存储变化，更不能借修复把未决原操作重发。重复同身份记录返回 AmbiguousSubmission。整个目录仍受原 scope、容量与字段一致性约束。

WASM storage adapter（`168e0d857044930d097b5b6f76760119cd7ef2d0`）使用既有 Web Crypto SHA-256 API，仅用于 scope 身份；本批没有密码算法研究。写操作通过 scope Web Lock 串行，等待实际 lock Promise 结算后才销毁 callback。五秒 AbortSignal 限制获取锁，并不抢占锁内同步 JavaScript。

同源 HTTP adapter（`01e5dbde99e3afa43df66a02153e819b0854c2a1`）保留原 origin、CSRF、credentials、redirect 与 deadline 规则；无自动 retry。request 的 64 KiB / response 的 1 MiB 有界 JSON 合同不能解释成 tensor/权重协议。Deadline（`80c4f75a5610fc8924779658cc9461af9d1bdfe0`）复用单 Rust Waker，Drop 先解绑计时/事件再 abort 本地 controller；它不证明服务端操作已停止。

19 个 storage 合同测试、10 个 transport 合同测试均完整读到 EOF，但未执行；它们检验普通序列化、存储恢复和有界传输，不检验多模态生成质量。

## 五、实现工作的精确剩余边界

GOAL_INTERFACE_BOUNDARY_ZH.md 把研究模型与本批产品消费者逐项对应。需要新增并实证的内容包括：原始媒体到数值初值的真实调用、参数版本/形状/dtype 与冷加载合同、联合四输出 law/预算/风险和 global NDU 的同语义执行、训练更新与 checkpoint 的可追踪提交，以及 HIA backend 的有限算子/梯度实际支持。现有 agent 调度、history、world state、metrics、canonical_json 或 readiness 均不能代替这些证据。

无新增已确诊缺陷意味着本批不修改生产源。FUNCTIONAL_FOLLOWUPS_ZH.md 给出普通接口/回归闭合设计及两个未证实事件状态核对项；任何后继实现仍需 ROOT 统一审阅、原门和实际执行，不能在本批静态结果上预填通过。

## 六、交付与后继

所有本批源是固定 Git 原 blob 的完整读取；所有交付文档使用 normal immutable create_blob 后 full fetch 全字相等。当前没有本地落盘成功声明，planned Library 路径仅为恢复目的。标准文件完整性校验与作者 metadata 检查不执行项目源码、AST、训练、测试或 H。

原 F44 V8 默认下载 404、项目 helper 静态路线以及 ROOT 后来实际获得配对 archive/binding 的成功分别保存于独立 `f44_rusty_v8_project_prebuilt_contract_v1`；其 DELIVERY 为 `2fd5ac61304a997e2399d45def73255b4b089cb8`。ROOT 正常构建/测试结果归 ROOT 原回执，本批不冒称依赖构建或原 suite 已通过。

下一批固定 50 个未读源共 848,431 字节，NEXT_SCOPE_PLAN.json blob `1aabca2d4f4cce3f09103c2f0a48f233d9efafaa`：优先 Hepta memory extension 实际 lifecycle/replay/writer、goal accounting/continuation、app-server 消息事件与恢复消费者。当前信用全部为零。全仓审计尚未完成。
