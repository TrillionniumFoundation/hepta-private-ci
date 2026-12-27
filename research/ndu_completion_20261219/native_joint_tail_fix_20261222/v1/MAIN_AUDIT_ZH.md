# 固定 main 8ff：联合模型及 NDU 联动审计

## 结论与覆盖

固定提交：8ff72549f6972c29fa4466e1b77be918ad353b83。联合样本律、冻结目标的单步 entropic 评价、完整请求动作表已经编入 crate；这并未闭合真实 encoder/decoder、普通四模态 owner、模型与目标版本、全成本观察、共享参数训练或生产部署。

本轮全文读取五个指定核心模块、WorkControl、四个相关测试模块、NATIVE_MAPPING、六份 native_joint 范围/理论文档、完整 experiment.py，以及 MP1 owner/protocol/binary、feedback owner、NDU lib/owner/recursive 和 Agentd cognitive_ranker。逐件身份见 SOURCE_READ_IDENTITIES.json。world_model.rs 仅阅读 1–95 行的样本/结构定义；不记为全文审阅。

为包验证逐件核对的 10,430 文件是字节闭包，不是全体语义审阅。e188958e→8ff 为 diverged、ahead10/behind667；此前62变更来自 merge-base17568f40→main，不是 e188 到 main 的完整差量。原限定比较的[已发布范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/43153db94dc1ff1d6a311da1cd09f2d0fbe7ceda/research/ndu_completion_20261219/main_e188_a7c6_8ff_material_delta_20261222)保持有效。

## 实际实现与声明

| 文件 | 已实现 | 尚不代表 |
| --- | --- | --- |
| joint_world_model.rs | next-state 与 reward 联合计数、全部样本及证据 ID、私有不可变模型、detached prediction | 真实模态观察、物理时钟、完整费用或 tuple 语义已经独立验证 |
| joint_entropic.rs | 固定正 eta / continuation；使用 count/N；数值丢失正质量等情况拒绝；保存 tilted sensitivities | 一般递归 driver、自动折扣/STOP、实际生成或可信误差上界 |
| joint_action_table.rs | 对整个调用者动作集合先核支持和总3N，再完整评价；错误不返回可选部分表 | 该集合已等于 owner 真实合法完整菜单，或3N等于实际费用 |
| dataset_bound.rs | 冻结 evidence membership 与正常来源门 | ID 相等自动证明每条物理 transition tuple 的内容 |
| lib.rs | 实际导出 joint 类型/API；结果仍 DENY_ALL | ordinary dispatcher 或执行 authority 已接通 |

上述来源均固定在[main8ff crate](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator)。

限定范围内未发现 count/N、三遍工作计数、中心化、共享后继 sensitivity 聚合或整表拒绝的确定数学错误。dataset_bound 旧通用文字“exact frozen dataset rows”应结合 joint 专项说明理解为 evidence membership；物理 tuple 仍需上游绑定。本补丁不把这个措辞问题混入代码修复。

确定功能缺口是 standalone controlled evaluator 的尾部检查位于 target clone/digest/对象收尾之前。独立两源候选将同一 checkpoint 移到完成对象之后，实际66/66测试通过；详见 FIX_REPORT_ZH.md。action-table 包装器已有子调用之后的检查，但不覆盖直接调用 standalone API 的消费者。

## 根 CE、一般 NDU 与统计界

[experiment.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/cloud/experiment.py)对每个训练重复先平均多个输入的真实指数矩，再取负对数；mean conditional CE 和 seed-mixture CE 另列。未发现把三者混为同一目标的错误。它是固定有限合成联合律实验，本次未重跑，也不是真实大模型训练。

Rust 是单状态/单动作部件。跨输入根目标仍需固定输入分布、共同 eta、收益单位和模型/目标版本，显式聚合指数矩再取 log。不能直接用 mean conditional CE 替代，也不能把固定 entropic target 静默改称原 affine 或一般非线性 NDU aggregator。

[理论与有限时域文稿](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223)明确限定固定eta、完整有限状态动作、分层独立样本、固定未来目标、已知全回报界和STOP。它们没有给实际模型的误差数值。当前 estimate 的 numerical/population error_bound 仍为 None，不能用0补齐接受门。

## 普通 owner 的实质差距

[MP1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/modality_portfolio.rs)的 choose 接受外部五个 value/cost，执行完成性/预算/稳定选择，但没有调用 joint model/action table。模块由研究 binary 的 path 引入，NDU lib 未把它导出为普通入口；CHOOSE文本携带值不证明真实evaluator已接线。

[NduAuthenticatedOwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/owner.rs)冻结现有 utility/evaluation/scalarization，evaluate 消费 ContributionSet，变更使用既有 final-use authority。没有消费 JointEntropicActionTableV1；新模型/digest不能替代原授权验证。

[普通 cognitive_ranker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-agentd/src/cognitive_ranker.rs)实际使用 LoadedTabularOperatorV1、当前registry/body generation和已准入认知项目。它是可复用的当前版本校验实例，但不是 joint portfolio generator。

先前 MP1 registered-cost / SessionV1 工作在71c95bc实际208项通过（[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/20ef25578c172e5b337b5fad6a6886c20f054326/research/ndu_completion_20261219/mp1_registered_cost_actual_20261222)），没有消费 joint action table、没有 generator/evaluator adapter。两个各自通过的资格不等于联调闭合。

下一组应先建立 owner完整snapshot、当前模型/目标版本、具名模态映射和完整合法菜单的适配；再接真实受管工作槽、observer、失败费用和持久化。具体合同见 OWNER_ADAPTER_NEXT_STEP_ZH.md。未知合法动作、缺 Emit 价值或未知模型版本都不能默默填0。

本审计没有新模型推理、训练、云资源动作、权限变更或合并；没有声称 CI 已全绿、原 NDU 已全局求解或全仓语义已审完。
