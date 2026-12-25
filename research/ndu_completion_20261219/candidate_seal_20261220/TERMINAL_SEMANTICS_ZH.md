# 先固定终端动作：封存已有候选，或重新生成最终输出

本说明补上一个训练、Bellman 模型与实际执行之间的语义条件。它不判定现有 V1 结构合约错误；现有代码没有承诺终端效用来自自然内容质量。问题出现在把“当前 candidate 的停止价值”直接接到一个仍会调用模型的 Emit 动作时。

## 1. 精确源码范围

本地隔离工作树固定于研究提交 `aa7b639acd3b3708f004fc6ee0c9791af3797a39`。审阅的主线快照是 `e0385bd113d27568abcb475562941a243409f9c0`，不是关于未来最新 main 的断言。逐文件 Git blob、字节数、SHA-256 和缺失路径在 `SOURCE_IDENTITIES.json`。

以下 generation 文件属于研究分支；固定 main 中不存在 `generation_completion.rs`、`generation_execution.rs`、`model_worker_generation.rs`、`native_generation.rs` 或 `native_generation_profile.rs`。主线已有 native 模型调用 journal 和新增 CellPopulation 执行，并不表示已经合入这些研究接口。

- `codex-rs/hepta-infer-worker-host/src/native_generation.rs`：循环先为任何选中 action 渲染 prompt 并执行 `self.run`。因此 Emit 也会生成新输出。只有随后结构投影等于原选中状态，才递交 completion evidence。
- `native_generation_profile.rs`：state 由唯一的 `field_mask` 标识；`project_output` 检查字段、非空和字节界限。同样字段但语义相反的内容可以得到相同 state；`previous_candidate` 进入 prompt，但不进入此投影。
- `codex-rs/hepta-ndu/src/generation_completion.rs`：`GenerationEmissionV1` 给每个状态一个标量 utility 和费用；refinement 才显式列出概率后继。求解器忠实优化调用者提供的有限模型。
- `generation_execution.rs`：completion evidence 绑定 task、validator 和 output digest，但不要求终端 output 等于此前 observation bytes。该层明确不认证 validator，也不授权实际执行。
- `model_worker_generation.rs`：host validator 可以读取实际输出并返回后继 state，但同步 session 的记录是内存态，尚没有独立的 candidate seal journal 协议。

## 2. 两种有效但不同的动作

令 h 是公开可用的完整历史，包含任务、已观察候选 c、模型/tokenizer/critic 版本和剩余预算；Q 表示给定目标下的终端质量，d 表示该动作的效用费用。

**封存已观察候选。** `SealObserved(c)` 输出的字节与先前检查的 c 完全相同，没有一次新的 decoder 抽样。若此模型下 Q(h,c) 已是给定历史的确定评分，则终端值是 `Q(h,c)-d_seal`。若真实质量仍有未观测不确定性，critic 应表示该条件风险，而不能因候选字节已知就宣称真实 Q 已知。

**重新生成终端输出。** `GenerateTerminal` 从声明的条件核 `K_emit(dy | h, action, model_version)` 生成 Y，终端净质量是 `Q(h,Y)-d_emit(h,Y)`。固定 rho 的终端 entropic 值应为

$$g_{emit}(h)=-\rho^{-1}\log E[\exp(-\rho(Q(h,Y)-d_{emit}(h,Y)))\mid h].$$

这个值可以折叠成有限模型的一个标量 emission utility，前提是核、成本、rho、历史条件和成功/失败支持都已匹配。它一般不等于当前 c 的停止价值，也不等于先取均值的质量。如果状态压缩成 s=E(h)，同一个 s 下的合法动作和有关条件指数矩必须一致，或明确计入近似误差；只有字段一致不能保证这一点。

不应在旧 V1 profile 中悄悄将 Emit 改名后保留原数值。若保留“最终再生成”的动作，就显式建模其终端分布；若要做候选上的 optimal stopping，就必须让 stop 对应实际封存已观察 bytes。

## 3. 已执行的有限反例

`check_terminal_semantics.py` 不读取自然目标、不调用模型。它使用同一个 JSON 字段 `answer`，所有路径都通过同一字段存在性投影。当前好候选的质量为 0.9，封存费用为 0.01；另有以下选择。

| 动作 | 实际净奖励分布 | rho=2 的 CE |
|---|---|---:|
| 封存当前好候选 | 确定 0.89 | 0.89 |
| 重新生成最终输出 | 1/2 得到 0.95；1/2 得到 −0.05 | 0.2331095847584864 |
| 修订后封存 | 确定 0.60 | 0.60 |

若误把当前候选的 0.89 赋给会重新生成的 Emit，求解器选择 Emit；在实际重新生成协议中，正确选择应是修订后封存，CE 损失为 **0.36689041524151356**。若还允许真正封存好候选，相对它的损失为 **0.6568904152415136**。这些数值只属于该有限反例，不是 Qwen 的实测质量。

当前候选改为质量 0.1、字段不变时，真正封存的值变为 0.09，此时应该修订。两个历史拥有相同 field_mask，却需要不同 stop/refine 选择，说明该投影不足以表达这个内容任务。

核验覆盖 rho=0、1、2、5；正 rho 用 80 位 Decimal 与独立浮点公式互查。脚本还验证条件 terminal CE 折叠保留其指数矩，以及一个两阶段树的四种 contingent policies：完整路径枚举与嵌套 Bellman 都选择“高质量历史封存、低质量历史重新生成”，值为 **0.44064666456343715**。执行原件、源码 hash 和 wall/CPU 时间在 `terminal_semantics_checks.json`。这里只验证数学和字节引用语义，没有执行真实发布。

## 4. 当前最小实现评估

复用已提交的 `NativeRunOutput.output` 作为候选 bytes 是可行的数据路径；它已经存在于模型调用的 durable observation 中。新动作不需要再次调用模型。但是，当前 `NativeRequest` / `NativeRunRecord` 绑定的是模型、prompt、dispatch、turn 和 terminal correlation；`settle_native` 只结算这一类调用。现有 `native_turn_capture::publish` 同样要求本次真实模型调用得到的 fresh terminal 和既有 durable settlement。

因此不能为 seal 伪造一条新的成功模型 observation，也不能直接调用 capture publication 冒充 fresh turn。只在内存中调用 `observe_emission` 也没有建立 crash 后的 seal 结果、真实存储费用和对外发布资格。

`CANDIDATE_SEAL_CONTRACT_ZH.md` 将可实现的新动作拆成明确前置条件、准备/提交/恢复和费用语义。它指出必须由 owner 明确的两个边界：本动作只是内部会话完成，还是向某个外部 sink 发布；以及哪条 durable receipt 证明 seal 已提交。此轮没有发明一个接受 caller digest 的宽松新口子后宣称生产封存已经完成。

## 5. 工具链与验证事实

本地没有 cargo/rustc，已创建独立工作树 `/tmp/hepta-candidate-seal-cbdf`。远端 desktop 的只读实际检查确认 Rust **1.96.0**、just **1.51.0** 和 cargo-nextest **0.9.137** 可用；这与仓库要求的 Rust 版本一致。远端仓库分支也解析到上述 aa7 提交。主共享远端工作树未被修改，尚未运行 Rust 构建或测试，不把版本检查当测试成功。

当前闭合的是动作语义反例、精确源码范围和可审阅的 seal 接口契约；真正 owner 的 seal journal / 发布语义仍需实现并执行恢复、成本和权限边界测试。v4 评分源和输出冻结不受此研究影响。
