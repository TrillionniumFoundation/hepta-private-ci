# Batch22：qualification、数值冷加载与 owner 当前视图静态审计

## 主要结论

本批完整审读固定 main 9b849 的 50 个原文件。新增普通功能缺口 F22-01：qualification driver 的五个异步写入点在 write/flush 完成前推进阶段，取消 Pending future 时缺少失败状态收束。交付最小修复设计和常规回归需求；未改源、未执行复现或测试。

工程链有明确正面证据：support/tabular_reload.rs 使用真正拟合并编码的数值参数，经新进程、独立选择与 fresh current view 后加载并 predict。相邻的 durable policy 测试则加载两个字面策略，Lane E 的 heldout 概率由 fixture 手填，没有来自刚拟合模型的预测边。这些范围不能混成已完成全模态 NDU 训练。

owner 历史 ACK、服务 current view、独立 reader、最终使用资格也须分别解释。生产交叉源支持这种区分；独立 reader 的 pending-ACK 可见性需要显式契约和回归，不未经确认记成新缺陷。

## 1. 固定范围与覆盖

- 仓库：TrillionniumFoundation/hepta-private-ci。
- source commit：9b849ab60cb26677831b3fcac409317093e9585e。
- source tree：87bc796d1993c52fb13ebd1a45edd7b0cc446af2。
- 本批选择：49d5932425b3988cc31da76155b16b147f7c6f64；原 SELECTION 保留创建时状态。
- 前置 ROOT 接受：b415c570dd4642e9e887ad89f20236d57d014a29，cd9665 exit0、1215 检查，正式 1043 路径。
- 新增：50 路径、385,992 字节、10,918 行、69 个完整可见段；零截断、零拒绝段。
- 范围：47 件 hepta-shadow-qualification、三件 artifact owner 回归；历史路径分类 22 implementation_candidate、28 test_or_test_support_source。
- 三个已接受生产文件补读七段，文件总字节 77,571，新增覆盖零。
- 候选精确并集 1093，等待 ROOT 接受。本固定树 12636 文件，仍余 11543 路径未获完整语义覆盖，不宣称全仓完成。

每文件摘要、pins 和段标识见 SOURCE_REVIEW_MATRIX_ZH.md、SOURCE_READ_NOTES.json、READ_SEGMENTS.json。元数据程序只核字节/哈希/行段连续性/固定树/并集，不创造语义信用。

## 2. F22-01：预推进阶段与发送 future 的取消

driver.rs 的 app start_turn（189–214）、app send_control（224–249）、MCP start_thread（312–334）、MCP continue_thread（336–361）、MCP send_control（371–397）先把本地 stage 设为 next/Complete，再 await write_wire。399–405 包含 write_all 和 flush 两个可 Pending 步骤；显式 Err 调用 fail，取消 future 不会执行该分支。finish 在 216–222、363–369 只看本地 Complete 与 Active RunStage。

普通取消后驱动可能仍保留推进状态，局部状态不能证明发送完整。完整 qualification closure 还有子进程/HTTP/数据库/语义门，不能由此直接推断完整报告会错误成功。本项是正常 API 取消语义审阅，没有运行取消或网络复现。

最小设计保持持久化顺序，在首次 await 前将本地和共享 run 预先置失败，只有 write_all+flush 完整成功才同步恢复预期 next 与合法 Active。保留 pre-send 记录与未知发送后果，不自动重发或复用 token。现有测试 writer 的正常和 BrokenPipe 均为 Ready，缺少 Pending/取消。详见 F22_MINIMAL_DRIVER_CANCELLATION_DESIGN_ZH.md。

driver blob 690d684dc5151c0250ece07fb1fdeda4c692ef6b；tests blob fd8953e77bd0b46ebf12ca6762771e5273cc97b4。五个实现点承载九条逻辑消息。历史 READ_PROGRESS_027 中六处措辞另附更正，原件保留。

本项与 F19-02 supervisor 的进程清理、F21-01 host 构造前 task owner 对应不同路径与生命周期，不重复计数、不关闭旧项。

## 3. 训练与推理链的确认程度

| 链条 | 源码中确认的行为 | 本批未证明的行为 |
|---|---|---|
| 固定产品 qualification | 子进程/stdio/HTTP 记录、精确库存、私有数据库 checkpoint、import/seal/report | 模型 forward；provider 是固定 loopback 响应 |
| value_learning / Lane E | 有限候选 Pareto、真实 freeze/fit/evaluation API 调用 | fitted model 产生 heldout 预测；当前概率手填 |
| durable_learning_roundtrip | ledger/registry reopen、新 PID、选择/撤销/rollback | 数值神经更新；策略是两个字面字符串 |
| tabular_reload | 严格 tabular fit、数值编码、独立选择、fresh current、精确 pin 冷加载与 predict | 本批实际运行通过、全模态 encoder、递归 NDU 收益 |
| owner current / selection | 当前 head/trust/lease/floor/final-use 门 | 一次 ACK 或快照永久授予后续 inference/effect 资格 |

关键缺边是“同一个数值模型实际产生预测，再进入评价、选择与持久化”的生产或受控测试证据。tabular 冷加载提供了落点；相邻 fixture 不能替代连接。原研究目标中的 encoder→随机 forward process→全局 NDU/portfolio 控制仍需与这些消费者绑定，模块名和 Trained 状态不能证明已完成。

详细来源、行范围、完整 pins 见 TRAINING_AND_CURRENT_VIEW_CHAIN_ZH.md。本审阅不改变 ROOT 既有研究结果，也没有新增模型运行或训练计算。

## 4. owner ACK/current 的准确契约

三个本批 owner 测试覆盖文件发布、持久重开、同操作重试、lease expiry、signer revoke、head change、只读 reader 共存和独立 floor 回退拒绝，具有具体行为验证逻辑。

生产 owner_service.rs 162–205 使用 recovery_required 拒绝 current；527–569 允许历史 Acknowledged 只读恢复，但不授予当前使用。owner_current_reader.rs 35–100 则最多两次 discover/snapshot/rediscover，是 point-in-time；111–154 对匹配 current head 接受 phase >= RegistryDurable。selection.rs 260–347 绑定 independent selector、manifest 和资格，387–397 要求 RevalidatingCandidate 每次最终使用 fresh current。

不能把 service 的 pending recovery 测试泛化成独立 reader 也一定禁止 pending ACK。现有 reader 测试主要从 completed publication 出发。后续须定义各持久阶段可见性并补普通回归，保留独立 floor 和撤销边界，不放宽资格。这是契约/回归边界，不未经设计确认另计功能缺陷。

交叉 pins：owner_current_reader 019ec47d3b0507b11dde9d9fd1f4019c4d17246e；owner_service 09a2c265cc427e41f7957ed1fe193b65c3de6842；selection 509777a4727fccd7716d7490d0b0cdd6e2d529e2。七段交叉阅读均零新增覆盖。

child.rs 的 abort 请求停止后忽略 wait 结果，调用者不能把其 Ok 单独表述为已观测 stopped；固定 trial 的正常 shutdown 检查仍需独立证据。这是返回值范围说明，不推断任何历史远端失败原因。

## 5. 验证状态与原件保全

本批未执行项目、Rust 测试、模型、研究脚本、H/native、远端进程、Git ref/tree/commit。所有原源正常 Git fullfetch 后与本地完整字节和固定树一致。元数据运行只核文件/段/集合，不支持编译通过或产品运行成功的结论。

状态历史保留：开始正式993，随后 ROOT 接受1043。ROOT 早先 receiver 曾机械误改固定 tree 字面量，仅修 receiver 后正常接受，源与交付未改。被消息打断的调用均在 dispatch 前结束且零信用；一个正常 rg 后的 JavaScript 元数据类型错误也没有产生语义信用。下一范围元数据工具正常 exit0，其显示超上下文后已检查存储结果；该操作不含新源语义阅读。

READ_PROGRESS_027 的五/六处措辞以独立附录更正，SOURCE_IDENTITIES 等最终文件使用正确五处。旧批次、生产候选与当前分支均未修改。

本批准备过程中 ROOT 报告 live main 已推进至 dd25ea192c1be82044066706d38d894f74865ee6，正常 compare 仅四个 prompt delivery/pipeline 文件变化。这是 ROOT 报告的后续独立 delta 任务，当前 Batch22 仍固定 9b849，未给 dd25 的变更 blob 自动覆盖信用；将在本包完成后单独全文审阅并给出旧/新身份映射。

## 6. 剩余与固定下一批

本批候选之后 repository implementation_candidate 剩3574、test_or_test_support_source 1768、example_source44；Hepta 对应313、339、11。其余类别完整保留在 CURRENT_COVERAGE。分类按固定树路径，不隐藏非源文件余量。

下一固定菜单为50个未读路径、498,116字节，优先 artifact owner/load/revocation、Bellman 数值加载、learning ledger、heldout/OPE/evaluation 和 neuron/plasticity/evaluated-shadow 的测试消费者。NEXT_SCOPE_PLAN 只建立身份与不重复集合，全部 unread、read_credit=0。ROOT 新派 live-main 四文件 delta 优先于执行此下一菜单；菜单本身不提前增加覆盖，也不代表测试通过或 blocker 闭合。
