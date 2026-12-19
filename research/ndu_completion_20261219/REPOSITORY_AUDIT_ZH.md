# hepta-private-ci：NDU 多模态联合生成审计摘录

更新：root 已对精确主线 `45f4d808` 的完整 Git 树重新计算，12595 个文件、176183843 blob 字节。下文旧主线字节数仅保留为历史口径。研究分支另于 `2fcd462a` 修复两项注册归属：compiled-use→runtime.codex、intuition/fuzz→intuition.policy；`--strict --pretty` 实际返回 aligned、53/53 绑定，已有四项注册测试通过。完整 docs 校验受当前浅历史的 cleanup-base 祖先检查阻塞，未跳过或修改该检查；不将此记为完整 docs 门已通过。主线尚未合入这些候选修改。

日期：2026-12-19（America/New_York）。本摘录基于固定 Git 树盘点、架构注册表、关键数值/执行源码和明确标注的历史研究证据；不是全仓逐行审阅或生产验收。

## 1. 固定源码与覆盖

主线 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573` 相对 `14454b96147fb56f24b9ac83fc61c0b08a2cc6d7` 只有四个 worker 文件修改、无文件增删。Root 已核对四个 blob 和完整树。以下计数从旧 main Git 对象重算，并据净差分确认文件数量继续适用。

| 项目 | 数量与口径 |
|---|---|
| 受版本管理文件 | 12,595 |
| 旧 main Git blob 字节 | 176,181,489；新 main 内容有变化，不能原样称作新 main 字节数 |
| Cargo.toml | 239 |
| `codex-rs/hepta*` 下 `.rs` | 1,498，分布于 49 个直接目录；不是 Cargo crate 数 |
| 规范模块 | 40 |
| 脚本发现的 Hepta Cargo crate | 53，其中 51 已注册归属 |
| modules / learning / readiness 文档文件 | 114 / 19 / 25 |
| 主线 `experiments/multimodal_output_portfolio/` | 5 文件；大量后续成果位于研究分支 |
| 主线 `.hia` / `.hepta` 扩展源码 | 0；不否认其他格式的 HIA 桥接/实验材料 |

实际运行 `python scripts/hepta_module_registry.py --pretty`：exit 0，但 JSON 为 `status="drift"`。未归属包是 `codex-hepta-compiled-use` 与 `codex-hepta-intuition-fuzz`；unknownModules、ambiguousRootBindings、unregisteredBindings 均为空。三个没有 Cargo 包的 UI/browser 模块应按其技术栈解释。退出码 0 不代表注册表通过。

全文或完整相关块审阅：根 AGENTS/README；readiness README、docs/STATUS、modules README、shared-stem design、utility.ndu STATUS；CELL_EXECUTION_IMPLEMENTATION、SHARED_ENCODER_STEM_CELL_EXPERIMENT；NDU_FBSDE_SPEC 主方程/训练/验证段落；NEURAL_BIOMIMICRY_SPEC cell 合约/参数因子化段落；主线 cell_types、multimodal_stem、generation_rollout、feedback_generation、planner_ndu；450722de 的 generation_control 及关联测试。其他模块覆盖注册表、源码根和文件/符号索引，不声称每行已读。

## 2. 四十模块与目标的关系

| 规范模块 | 联合生成训练/推理的职责 |
|---|---|
| platform.types, platform.wire | 类型、尺度、身份、模态与时间坐标 |
| kernel.authority, kernel.operations, kernel.evidence | 执行/故障/实际观测凭据；效用不能替代 decoder 结果 |
| runtime.supervisor, runtime.fleet, runtime.agentd, runtime.codex | 资源、运行、生命周期与可恢复闭环 |
| auth.authbus, secrets.heptabao | 身份和凭据 owner |
| inference.control, inference.worker | 模型调用与资源观测；main 四文件修正驻留内存 |
| objective.compiler, utility.ndu | 固定目标、硬约束、递归效用、协方差与评价 |
| neuron.runtime, intuition.policy | 共享 encoder、状态 cell、模型 port、head 与策略 |
| prompt.registry, prompt.optimizer, context.compiler, intelligence.control | 上下文与控制组合；压缩状态充分性需验证 |
| cognitive.types, cognitive.store, cognitive.read | 事件/状态与来源读口 |
| memory.retrieval, memory.federation, knowledge.graph, compact.engine | 记忆、来源完整性与跨模态上下文 |
| learning.ledger, learning.operator, learning.eval, learning.artifacts, learning.plasticity | 轨迹、训练、独立评价、参数候选与发布 |
| automation.taskflow, channel.matrix | 过程编排与交互通道 |
| browser.servo, ui.control, ui.native | 输入输出呈现和交互；大部分不是 Rust 数值模块 |
| control.runtime, control.engineering | 跨模块计划与工程变更 |

`docs/STATUS.md` 的 91 个工作包分布为 planned 43、source_implemented 25、execution_pending 20、semantic_review_pending 2、blocked_external 1。其 baseline NDU D0 是规范主张下界，并不表示无 NDU 实现；utility.ndu/STATUS 明确区分工作包、source candidate、运行验收。

## 3. 主线的实质基础

1. `multimodal_stem.rs` 执行有界 Q24 线性投影，检查 shape、generation 和 source/projector digest，拼接输出与 missing mask。它消费特征向量，不直接解决任意自然媒体的语义编码。
2. `cell_types.rs` 定义 encoder、准备/推理/提交状态、模型 readout、资源费用和持久化 owner，将 selected 参数与 checkpoint 分开，适合共享 stem 与局部 head/adapter。
3. `generation_rollout.rs` 将完成的联合输出观测接 evaluator，非 abstain 须精确满足请求模态集合，modeled work 与实测 wall time 分开。它是离线观测适配器，不是生成器或动态求解器。
4. `feedback_generation.rs` 有选择→等待 refinement/输出→封存的真实状态机。V1 固定 emit/refine 成本、单一 refine 动作，每步预留 emit 成本，不执行神经核或认证 caller 的 hash。
5. `planner_ndu.rs` 检查目标、generation、候选和 owner 完整覆盖，实际调用 evaluator 后绑定完整 planning receipt；这证明已有只读消费链，不等于完整在线训练链。
6. `NDU_FBSDE_SPEC.md` 使用中心化 `Z Sigma = B`，明确偏好、Z、参数梯度不同；一般训练需要合适 adjoint/unroll/likelihood-ratio，不能把 Z 直接当梯度。

## 4. 研究成果边界

`450722deee992bad518b357eb00d172372e5f2d7` 比旧 main 增加条件矩/系数数值修复、有限联合 Bellman 参考和反馈测试。其 V1 求解器保守地要求每个中间状态能立即 Emit。它已有预算约束动态优化，但不能表达“中间产物尚不完整，只能继续”的完整可行策略类。

只读历史快照 `f430cbd333d46f53f505372a935e78e062937b0c` 的状态报告记载有限 codec 四媒体联合训练、模型首 12 前向、共同状态/风险/策略界、HIA 有限整数核等，同时自然 64-bank、自然质量增益、一般 joint critic、部分 CellUpdate、HIA 浮点/张量/GPU仍开放。上述历史结果本轮未重新执行；较新分支由 root 最新读取补齐，不把该历史状态当实时状态。

报告保留 teacher CE 低于 static、count-tail 区间跨 0 等不利结果。应通过修正建模/实验，在独立样本、同等总资源下取得正净效用改善，不能靠省略负结果宣称闭合。

通用 DecisionCell 与已发现的专门模型端口不等于历史讨论的七类分化 cell 全部完成训练或形成可演化组织。本轮没有将“七类”当作已执行的完整事实。

## 5. 本轮新增源码

新增 `GenerationCompletionModelV1` / `solve_generation_completion_v1`，保留旧 V1 control 的接受域和保守策略语义。

- `emission=None` 表示当前不可合法输出，不是零效用或成功弃权。
- 当前 Emit 不可负担仍可继续，只要后续能在剩余预算内合法完成。
- refinement 消耗正预算与一步 horizon；任一正概率分支不能完成则整个动作不可行。
- 无完成策略返回 `Ok(None)`；坏输入、范围和工作量错误沿用 typed error。
- 支持期望与固定风险 nested entropic profile，f64 数值不提供自然模型/统计/严格舍入误差保证。
- 最多 256 状态、4096 预算、32 horizon；50 万表格单元、800 万边工作上限。
- 时间 `O((H+1)(B+1)(S+E))`，存储 `O((H+1)(B+1)S)`。

新增 5 项源码测试：多步未完成路径、预算/时域边界、当前不可负担但未来可完成、稀有死路/循环、坏输入/工作量，以及独立穷举 contingent policy tree。Oracle 对三种 utility、四个 horizon 查询值、七预算、四状态共 336 查询，直接算完整终端 payout law，不复用 Bellman 最大化或 CE helper。

反馈 owner 增加独立 `choose_with_completion`，新增 `FeedbackCompletionV1::{Incomplete,Emittable}` 与 `FeedbackCompletionError::{Owner(...),NoFeasibleRefinement}`，旧 Error variants 与旧 choose 兼容。Incomplete 拒绝 Emit，只接受满足本地预算/深度的 Refine，即使 continuation 为负也不会与制造的零值比较。未来可行性由 solver/caller 负责；真实模态完成由实际观察负责。

3 个新增集成测试将 solver→owner→fresh feedback→最终输出绑定串联，另验证未完成非法 Emit、旧入口 refine-only 拒绝及耗尽不花费/不伪终止。媒体内容是确定性 fixture bytes，证明的是实际状态机交互，不是自然媒体模型生成收益。

后续已完成真实 native 门：`128d50e7` 的181项全部通过；新增 TSV 完成状态入口后，固定 `c00e737b` 的185项全部通过，均0 skipped。两次执行均使用 `just test --locked -p codex-hepta-ndu`；fix无源码改动，fmt只有机械格式变化，Cargo.lock未变，纯格式后未重跑测试。来源和原始日志见本目录的 native 验证材料。这不是全仓 CI 或自然模型质量验证。

新增 `CHOOSE_COMPLETION` 采用10或13个TSV字段，明确接受 incomplete/emittable 状态。旧CHOOSE请求、响应和错误名保持原行为。四项新增协议测试覆盖负值继续、fresh feedback、非法Emit、预算/深度失败不改变状态和格式错误；说明见 `codex-rs/hepta-ndu/FEEDBACK_PROTOCOL.md`。

### 5.1 生产调用链的实际状态

| 文件与入口 | 当前可确认事实 |
|---|---|
| `generation_completion.rs::solve_generation_completion_v1` | 主线没有该 API；研究分支调用来自测试，协议调用者仍须提供求解后的 action values |
| `feedback_generation_protocol.rs::completion_command` | 新增 caller-observed completion 到 owner 的真实 TSV 入口；该进程不读媒体、不执行模型 |
| `hepta-infer-worker-host/src/model_worker.rs::InferenceWorker::run` | 调用 driver 的真实 inference 路径，尚无 completion solver/session 接线 |
| `hepta-agentd/src/intelligence_product.rs::evaluate_utility` | 已调用 `evaluate_candidates_with_policy`，存在候选效用评价适配代码；不是 generation solver |
| `hepta-agentd/src/config.rs` 与 `main.rs` | runner/provider 默认均为空，主入口可安装 runner；全 `codex-rs` 检索仅发现 `with_intelligence_invocation_provider` 定义，没有调用 |
| `hepta-agentd/src/state.rs::canonical_intelligence_enabled` | 需要 runner 与 invocation provider 同时存在；适配器存在不等于标准主进程已启用 |

已闭合的是完成可行性库、owner 及其研究进程传输缺口。真实多模态
worker→NDU求解→执行反馈→参数发布的产品调用链仍需实现和端到端验收。
当前研究工作树有1,504个 `codex-rs/hepta*` Rust文件，较固定main多六个
generation control/completion源码和测试；这不是逐行审阅文件数。

## 6. 根目标仍需的证据

| 缺口 | 最短可验收闭合条件 |
|---|---|
| encoder 状态充分性 | 固定自然输入/对齐，测试额外历史是否仍预测遗漏的转移/效用，必要时加入 belief state |
| 条件联合生成律 | 冻结模式/资源时钟/共同噪声，实际联合转移校准 drift、risk、cross-modal dependence |
| 合法多媒体终端 | completion 绑定实际媒体完整性与序列化结果；Option/enum 本身不是观察证据 |
| 全局 NDU 训练 | 固定外部指标，训练 encoder/generator/adapter/critic，成本计一次，验证敏感度与负迁移 |
| 自然任务优势 | 未见样本、多 seed、同总成本 static/greedy/router/BP 基线及联合一致性指标 |
| Cell 更新 | 实际 Decision/Outcome→训练→发布→载入→未来预测，覆盖来源变化/恢复/rollback |
| HIA 收益 | 同输入同精度核/dispatch/内存实测；有限整数核通过不代表 tensor/GPU可用 |
| 工程整合 | 当前固定源码与目标整包门，研究结果进入可维护实现；source count 不代表集成完成 |

判断：原始思想存在可实现的数学与工程结构，仓库也具备实质基础；目前不能声称自然四模态 foundation model 已训练完成、任意神经参数全局最优，或所有 blocker 全部关闭。
