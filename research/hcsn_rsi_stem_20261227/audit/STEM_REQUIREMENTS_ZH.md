# 当前 Neuron / Cell / NDU 干细胞需求审计

固定来源：`TrillionniumFoundation/hepta-private-ci@bf0c17bac93e3cabe991dc5b399316f579554117`。已保存35份完整源文件，见 `stem_requirements/SOURCE_MANIFEST.json`；逐份Git blob相等，另列SHA-256与字节数。本文关注真实状态、任务、监督和持续学习需求，不要求基座采用AR或BERT目标。

## 1. 角色与真实输出

`codex-rs/hepta-types/src/cell_role.rs` 当前实际注册11种角色：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。前七种并不是完整枚举。角色描述层和验收指标已经实现，不等于各角色已有训练好的网络。

| 角色 | 已注册指标 | 可接受监督来源与当前边界 |
|---|---|---|
| Representation | OOD、校准、缺失、漂移、延迟、内存 | 获准原始观测、真实模态配对和后续观测；已有共享特征ABI，未因此证明通用语义能力 |
| MemoryRead | recall、矛盾、新鲜度、拒绝、来源 | 真实source owner记录、修订撤销和独立相关性结果；Memory V6可运行，但主评估为合成typed records |
| Predictor | NLL、Brier、多步误差、校准、OOD、world revision | 真正后续观测或独立outcome；`prediction`字段本身不提供belief/hazard/next-state标签 |
| Value | Bellman residual、偏差、risk/cost校准、negative transfer | 具有单位、时间和episode的独立终结outcome；已有窄范围constant-state终值训练 |
| Decision | regret、propensity、coverage、abstention、success | 完整合法候选、实际选择概率、独立outcome，或明确命名的蒸馏教师；行为克隆不自动证明效用增长 |
| Evaluator | false accept/reject、OOD、retention、rollback | 独立评价与实际故障/回滚事实；不能自己生成成功标签再自评 |
| Planner | validity、constraint violation、cost、horizon、recovery | 真实起终点、动作、消耗与结果的任务轨迹；枚举没有提供训练语料 |
| Router | coverage、load balance、latency、cost、fallback | 实际路由、排队与完成结果；保留强固定调度器基线 |
| ActionProposal | schema/precondition、effect class、expiry | 确定性验证器和真实前置条件；最终权限仍由原owner判断 |
| Plasticity | usefulness、retention、forgetting、rollback、cost | 编辑前后的独立未来评价、旧任务回放及实测成本；提交候选不等于学习收益 |
| Communication | delivery、ordering、dedup、expiry、backpressure | 实际发送/ACK/失败/重复事件；不需要伪造语言目标 |

角色blob：`b199071fc551314263d1904c537c83bae3e5084b`。指标实现 `codex-rs/hepta-types/src/cell_role_gates/metric_kind.rs`，blob `d149c7690b505884f50baa2c1823c328c65c684d`。

## 2. 可直接复用的数值契约

| 路径（相对codex-rs/hepta-neuron/src） | 实际契约 | 新基座应满足的要求 |
|---|---|---|
| `shared_encoder.rs` | Q24输入/输出1..4096，±8；每request一个driver forward，Arc共享给最多4096个Cell；绑定encoder/input/generation | 核心内部容量可独立扩大；对外必须有稳定语义、宽度和版本 |
| `cell_head.rs` | input<=4096；action logits<=16，再加value与uncertainty两行；affine params<=262144；uncertainty非负，超过threshold则abstain | 最直接现有多头接口；value单位和uncertainty校准由任务明确 |
| `cell_types.rs` | 输入source frontier/objective/NDU snapshot/monotonic/deadline/观测字节/合法mask；输出同宽drive与prediction，1..256、±8；另policy/confidence/OOD/cost | episode、scope和时间不能丢失；drive和prediction不自动变成真值 |
| `runtime_types.rs` | model port输出drive/prediction/queue age/allocation/runtime receipt；固定model/weights/tokenizer/preprocessor/precision/runtime/device | 非文本基座可对接；前端身份应对应真实确定性编码，不必假装文本tokenizer |
| `head_learning_contract.rs` | encoder/schema/normalization/target units/objective/prior/generation；该精确统计路径feature<=64、actions<=16、unique rows<=65536 | 64仅是此统计器界限，不是共享核心界限；合并只能在相同语义下进行 |
| `multimodal_stem.rs` | 至多32模态，投影输入<=4096、输出<=1024，融合<=4096；Q24与缺失/来源绑定 | 已有确定性投影边界，不代表训练好的原始模态前端 |
| `task_head_native.rs` | F32 gate/down/up/task；text/image/audio/video/ui_event mask；独立task类别 | task分类不应混同政策action/value或效果权限 |

关键blob依次为：shared_encoder `de693d7e60bbee25ce132f63c6c93d643e65f5a7`；cell_head `43e2259fd71a000c953cad69b85f024e506de1e3`；cell_types `712fe850d16abeea3dc859827e0082bf3343c780`；runtime_types `79eb64c6dbbcb8cf09f6178352fc73c626eae2f4`；head_learning_contract `591b360f9a251b9a7965cecd6afcc26879241e76`；multimodal_stem `624e4fcbd86d3d0b6604015db547d0a416b3afa9`；task_head_native `de86c6716dc495f257f16b3f17fea66d13f7b232`。

## 3. 已实现的监督管线

`codex-rs/hepta-learning-ledger/src/model.rs`（blob `ebdec3db9e6c28a7abacffc332d37c0fd6e2e22d`）有：

- AuthenticatedDecisionRecordV2：episode/run/objective/policy、完整candidate IDs、selected action、selected propensity、generator与support身份。
- AuthenticatedOutcomeRecordV2：独立observer、可空Q32 value、unit profile、observed/latest-observable/finalized时间、Pending/Censored/Terminal、correction predecessor。Pending和Censored不能算零奖励。
- RetrievalAssignmentFact：enumerated/legal/selected/delivered候选、真实assignment/delivery propensity、source completeness、实际context exposure与published digest。发布context不等于模型实际使用或任务收益。
- 守恒credit batch：terminal outcome、分配和residual；不能把任意latent命名成已识别的NDU preference。

真正训练入口位于 `hepta-bellman-operator/src/owner_terminal.rs`，blob `66563aa4ca9758d6f1d9491ece8eaef6d07f75c4`：`freeze_terminal_cell_from_owner_v1`、`fit_terminal_cell_from_owner_v1`。只取同episode、同objective/run/actions、同unit、已Terminal且非未来的真实outcome作为selected action target；最多4096源记录、128 actions，并要求每action最低样本数。它是constant-state tabular value基线，没有通用富观测状态。

`hepta-agentd/src/shared_terminal_bound_training.rs`（blob `50621d381ddb58eb795039694fb776761f164855`）绑定Replay source、已签署Decision/source relation、冻结dataset与上述fitter。当前 `shared_terminal_runtime_protocol.rs`（blob `e0c0e264320d166ecc1d90fba2ab394e95baa24c`）已有process-local Decision/Outcome/Freeze/Train/TrainBound/Publish/Load/Predict消息，另有已注册HCSN Pen的load/predict。实现存在不等于本次已取得生产dataset bytes或已运行新训练。

`docs/learning/NEURAL_BIOMIMICRY_SPEC.md`允许批准特征重建/对比、独立未来观测预测、校准、稀疏负载、稳定性、eligibility alignment与retention；同时明确是规范，不能用文档替代实验。当前generation基座不可变，更新产出后继artifact。

## 4. NDU与持续学习生命周期

`hepta-ndu/src/model.rs`（blob `aa09d1b00bd62f484f95a464f1523edb009fa9a2`）把每candidate/organ的utility、risk、resource、uncertainty绑定到axis registry与normalization。先做hard feasibility/risk/resource筛选，再做显式aggregation、Pareto与可选scalarization；可能输出abstain、slow path或tie。NDU不是未定义的单reward。

`hepta-neuron/src/cell_split.rs`（blob `8bb63c98841c35f1c387c7a96cfca5c1280f87bc`）实现parent checkpoint到child的temporal/activation/activity/threshold/eligibility分区，要求optimizer reset；它证明状态映射，不证明split有收益。

`hepta-agentd/CELL_SPLIT_OWNER.md`（blob `1c4f3c7c663ef8a68660d4f6618d72d956a91be2`）明确split owner未安装到canonical startup，还需live artifact CAS、checkpoint、shadow、独立future selection、FinalUse、parent fence、route cutover各adapter。`plasticity_learning_producer.rs`是内部参数/拓扑候选submit façade，不能自造选择和成功回执。

Memory V6离线EvolutionController覆盖refit、fixed-2/4、split、merge、sleep、replay、correction/revoke和clean rebuild。原报告0/5 seeds通过全搜索净收益门，并明确production organ/TaskFlow接线不完整。不能将可运行候选与有效自生长能力混为一谈。

## 5. 当前数据和资源证据

| 工件 | 已证实位置/身份 | 可以用于什么 |
|---|---|---|
| owner-bound Decision/Outcome | 固定main源码已读；本次尚未取得带Replay权限、完整观测和独立outcome的生产dataset bytes | 正确接入真实终值监督；当前不能称多角色大模型训练数据已齐 |
| Memory V6归档 | `qualification/memory-cell-v6/evidence/ARCHIVE.json`；报告1971文件、156471571逻辑B、压缩23993596B、25920评估记录 | 明确合成typed memory的持续编辑、撤销、retention和组合资格，不代表真实开放世界 |
| Pocket4 Laya | heptatrader@51bb798efd594d556bd13e6ba0c64b165986656a A14记录643835514B，SHA256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204`；32 PRICE/40 ACT输入在原Pocket4 | 既有encoder和小head对照、runtime兼容；不是新HCSN或fresh holdout |
| Current100k | `heptatrader/research/weight_edit/RESULTS.md`；54个已曝光真实历史labels；私有根 `/home/alex/.local/state/heptatrader/operator-evidence/current100k-weight-study-20261103-r1` | 单Value头校准和同预算比较；不能覆盖所有Cell或未来收益 |
| HCSN 1.016B CREMA-D | sustained/billion_recovery与billion_edit有实际CPU/GPU执行、checkpoint哈希、27patch；旧完整weights32.5GB留原host | 已有尺度执行和失败对照；无关分类任务不能替代stem目标 |
| 当前本地Torch | `/workspace/scratch/4ee13ef21c5c/py/bin/python` 已实际import2.10.0+cpu | 数值核查和适量实验 |
| Pocket4 Torch | A14固定 `/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python` | 由当前连接再次验证；历史路径不保证当前资源lease |

## 6. 直接可执行的研究顺序

1. 三容量核心实现与ABI。事件/latent前端、可配置heads、全部materialized参数真实参与前向；量测内存、吞吐、checkpoint恢复。没有标签的执行只算工程验证。
2. Value/Decision。获得既有owner数据后按episode绑定action/propensity和独立terminal value，保留units、mask和真实时间，先跑tabular/no-change/同位置BP与head-only。
3. Predictor。只有真实连续观测存在时才构造next-observation监督；保留censoring，不以自造状态或随机标签冒充观测。
4. Memory/Plasticity。使用既有归档做明确合成资格：持续编辑、retention、撤销、rollback，并与精确存储/固定路由比较。现实源未接入前不宣称通用记忆。
5. RSI验收。按源版本、时间、owner/episode分组做未来窗口，量测净效用和成本；把参数写入成功与独立任务收益分开报告。

当前关键缺口是多角色实际任务数据、已观测监督和足够独立未来评价，不能靠把head名称写齐来关闭。状态、发布、撤销和回滚应复用已有owner生命周期。
