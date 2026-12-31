# 外部 MCP 提案采纳与后继原请求：独立静态审查

审查对象为 `2cd353d147a07db1baf788a6f531cdbaf1e4143d` 的六个接口/说明路径，以及其后继 `ae0885854e40994cc88211fe8679aad289150cb9`、`116abe9e745ff4e32190670f0e1403898a00d67a` 的实际 owner 回归源码。最终树为 `6f723bfe2084c566d81b38e88c71940f51627154`。六个接口路径及后继八个唯一路径均逐字节计算 Git blob 并与对应固定 commit 元数据一致。这里的哈希只用于标识审查内容，不代表授权。

**结论：在已阅读的源码中未发现确定的新私有访问、错误转换、借用关系或已承诺回执丢失缺陷。四个后继测试确实接到了现有 owner 和真实外部请求入口；它们尚未执行，不能据静态审查宣称编译、断言或生产资格通过。** 本次没有运行 Rust、格式化、模型请求、MCP 请求或科学控制，没有修改被审源码，也没有干预另行运行的 42ca 组件 CI。

## 1. 原规则与接口身份

读取固定 commit 的 `AGENTS.md`，Git blob 为 `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`。本地 source 缓存的 AGENTS 仅多一个末尾换行；已把远端准确原件另存 `AGENTS.fixed.md`，未修改根代理缓存。六个正式变动路径不含该缓存差异。

新生产模块分别为 `external_mcp_cell_adoption.rs`（118 行，blob `5a5f2b2fb7e42bb05967d3e94a44671a5d45013e`）和 `external_mcp_cell_prediction.rs`（143 行，blob `2263fcd38e21f9ec8aa48ff02344190a11173178`）。它们位于原模块的子模块内，访问的是 Rust 可见的父模块私有字段；两个必要的跨子模块 helper 限定为 `pub(crate)`。错误类型使用已有的手写 Display/Error/From，没有再次引入 Worker 未声明的 thiserror 依赖。

原实际 owner 接口一并读取：Agentd `cell_head_adoption.rs`、`cell_head_adoption_session.rs`、`cell_head_adoption_use.rs`、`cell_head_adoption_binding.rs`，以及旧 Native 对应包装。没有发现新增替代 owner、可反序列化来源能力或根据任意 source hash 放行的入口。

## 2. 采纳与已发生工作的保留

`ExternalMcpCellProposalV1::adopt_published` 先比较完整 prepared update，再由原 owner 核对 publication 的 dataset/source-use lineage。它重新从真实 CognitiveStore 读取原 opaque Replay，随后调用已有 `PublishedCellHeadAdoptionOwnerV1::adopt`。successor definition、calibration、artifact selection 与可写 owner 均由原受信宿主单独提供，封闭来源记录不创建这些权限。

原 `PreparedPublishedCellHeadAdoptionV1::adopt` 的所有可失败验证和准备位于 `prepared_state.commit()` 之前；随后 state commit 与 staged bundle 安装之间没有新的 fallible 调用，最终返回真实回执。因此，新包装在调用原 adopt 时使用 `?` 不会遗漏一个由原 API 返回的“已提交但错误”对象。新包装自身在拿到回执后，再验证来源、实际当前 owner 和新鲜有效期；这些后检查若失败，`AfterAdoption` 明确保留原 adopted 对象，`adopted_receipt()` 可读取已发生的历史 ACK。后检查失败不被描述为回滚。

`ExternalMcpAdoptedCellHeadV1` 仅持原回执和训练 Replay，没有 public 构造器或 Deserialize，权限姿态为 DENY_ALL。该状态是进程内关联；artifact 文件的持久发布并不等于 bundle/state 双 owner 已获得跨进程恢复能力。

## 3. 新原请求与实际当前 head

`predict_adopted` 先核对两份 Replay 的 consumer（含 workspace）、purpose（含 parameter scope/artifact consumer）、当前 Cell 的 agent 和完整采纳回执。随后分别读取新请求和训练来源的真实 Memory owner。原请求正文从本次 opaque Replay 再读取，保持完整 JSON bytes，按照既定 `byte << 16` profile 构建输入；request identity、input digest、generation、encoder 继续交给原 `CurrentAdoptedCellHeadV1` 检查。

实际当前 owner 检查并非只看回执：它核对 state 的原采纳历史、definition、writer epoch、revision、source frontier，核对当前 bundle 与其回执，再读真实 artifact CURRENT、完整 V2 关系、独立 selector 和冷载 head。新 head 数值计算前，原 owner 闭包在 CURRENT/文件读取之后取得新鲜时钟并重新检查两份 opaque source window；返回后新包装再读两份 Memory owner、实际 current owner 和有效期。

**此处没有联合原子撤回事务。** 两个 Memory owner 的顺序读取，以及末尾的时间窗口检查，不能排除最后一次某 owner 读取之后到函数返回之前的撤回竞争。这里保证的是源码明确列出的重新准入点；不是返回瞬间的跨 owner 线性一致撤回保证。opaque window 校验解决的是等待后的到期，不是替代数据库撤回查询。

一旦开始调用当前 head owner，成功或失败都形成 `ExternalMcpCellPredictionAttemptV1`。`owner_calls = 1` 是实际 API 尝试次数，不冒充一次已完成的 head 算术。`output_returned_before_final_source_admission` 仅说明原 owner API 是否已返回输出；末尾来源检查拒绝时，这段工作和经过时间保留在 `AfterPrediction`。早期 scope/source 拒绝无 head-owner attempt。先前 capture/parser/Encoder 的成本没有被再次计为新增工作。

## 4. 后继夹具与四项回归的静态核对

`ae088585` 的 Pair 只在原 Single/Empty/Multiple/Failed 序列后追加第二轮；原四种分支的事件主体保持。第二轮在同一实际 Agentd/home 和 ordinary client 上调用真实 `thread/start`，使用新 RPC 3/4、新 user-message identity 和新完整文字请求。原 Remote API 的 `request_typed_observed_response` 实际签名为 `&self`，且返回带私有 connection/version/home provenance 的观察响应（remote.rs blob `7935dbe2ce86c2f3760e39380b389f637246e0e3`）；这里没有将调用方自填 DTO 代替真实响应。

原 production capture 要求新 thread 的 turns 为空，检查完整请求/响应/连接身份、实际 TurnStarted 与 TurnCompleted，完整观察单次 MCP lifecycle 并读取实际治理回执。第二轮重新生成 thread，符合这一限制。其余 thread 的非选定通知不会自动变成该次工具事件。预期每个顶层 case 的两次 MCP HTTP、四次模型 Responses 是真实 fixture 收到的计数；是否确实达到该计数仍待运行。

publication helper 用真实 prepared payload、原 trajectory、source binding 构造声明，经原 writer admission/CURRENT/ACK 发布并冷载。错 dataset 和错 source-use 都在 prepare 时拒绝；实际 publication 只追加一次，bundle 尚未被发布动作修改；冷载新代 head 必须拒绝原旧代 batch。随后才由真正的 bundle/state owner 完成采纳。

新请求不是给旧 batch 改 generation。`adoption_next::observe` 从第二次原请求重新读取 input，并重新经过实际 selected base/adapter、独立 FinalUse 和原 metrics WAL。原 Q24 fixture 的 base 第二行还含第 1024 列系数；新控制明确要求完整输入长度小于 1024，因此该补齐列为零，独立 i128 oracle 省去该项是成立的。两次矩阵输出与新 head 逐行向零除法均有独立标量核对，且要求新旧 logits 数值不同。旧系数仅用于数值反事实，旧 serving API 对新代 batch 仍必须拒绝。

四个顶层函数实际覆盖：

1. 正例完整发布/采纳/第二次原请求消费，错误 request identity 拒绝；后续真实 state frontier reset 后读取历史 ACK 不得重装旧 owner，也不得恢复 current-use。
2. 撤回训练 Replay，第二次来源仍然有效；新预测应在 head-owner 调用前拒绝。
3. 撤回第二次 Replay，训练来源仍然有效；对称检查避免双重撤回遮蔽错误。
4. 两份来源都有效，但第二次 Replay 授予不同 parameter scope；在 head-owner 调用前拒绝，真实 current owner 本身仍有效。

两条撤回 case 后，还调用现有 `install_withdrawal_frontier` 的实际 owner 路径，核对 artifact current-use 拒绝但采纳历史仍在。这是既有受信 owner frontier 安装/消费测试，不新增生产撤回消息发布协议，不表示物理删除参数或完成 unlearning。

借用范围按实际生命周期释放：physical driver 与学习 host 在 fixture 可变 publication 之前显式 drop；current-use 借用在 mutable frontier/reset/withdrawal 之前释放；两个 loaded head handle 分别服务 physical 与当前 head 消费，避免对一个可变 head 同时借用。未从源码发现确定的 Rust 借用冲突，最终仍须原生编译确认。

## 5. 资格范围与未覆盖条件

当前四个新顶层函数全部是未运行源码。它们使用同一个真实 Memory store 的两份独立 grant，未测试两个不同运营商/store 的联合部署。错 owner、恰在两次来源读取之间的撤回竞争、真实采纳后检查失败注入、跨进程 bundle/state 恢复仍未由本组覆盖；PHASE7 已明确列出这些边界。

教师 SSE、数值张量、successor calibration 及测试签发者均为明确夹具。它们验证具体组合的功能和权限关系，不能成为自然任务质量、校准有效性、useful-work 奖励或 foundation model 优势证据。新请求已由外部教师完成后才被采集；建议性 head 输出没有提前控制或执行该 MCP 动作。

对应真实资格命令为同一冻结源码 CLI 下的 `just test --locked -p codex-hepta-agentd --test external_mcp_cell_adoption --test-threads=1`，共享 Pair fixture 的原 `external_mcp_cell` target 也需要在该源码下回归。42ca 的 4＋3 组件作业与 3c3 的独立外部捕获资格不能转记为本组通过。后续仍按原仓库顺序完成相关 tests，再 scoped fix 和最终 fmt；没有以本次审查替代执行。

## 固定源链接

- [接口源码提交 2cd353d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2cd353d147a07db1baf788a6f531cdbaf1e4143d)
- [真实夹具提交 ae088585](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ae0885854e40994cc88211fe8679aad289150cb9)
- [四个顶层回归提交 116abe9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/116abe9e745ff4e32190670f0e1403898a00d67a)
- [原当前 head owner 消费](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/116abe9e745ff4e32190670f0e1403898a00d67a/codex-rs/hepta-agentd/src/cell_head_adoption_use.rs)
- [本次独立 integration target](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/116abe9e745ff4e32190670f0e1403898a00d67a/codex-rs/hepta-agentd/tests/external_mcp_cell_adoption.rs)
