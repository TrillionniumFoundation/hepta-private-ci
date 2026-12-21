# Encoder → Cell → NDU → 输出提交：固定版本架构审计

审阅日期：2026-12-21（America/New_York）。本文件核查实现、调用和研究／产品边界；新增风险数学、重评分和训练分别记录，不混入原实现审计。

## 1. 固定证据与覆盖方式

- **M，指定 main**：[`7e6060e2290d126527565933ba74a50836990ed0`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7e6060e2290d126527565933ba74a50836990ed0)。
- **B，本地研究对象**：[`6bbb200946fc62dc32f817dbdbb80099738ac5ca`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6bbb200946fc62dc32f817dbdbb80099738ac5ca)。
- **R，指定研究头**：[`48d0160fee7c567fb0593591873050caa9832ff7`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/48d0160fee7c567fb0593591873050caa9832ff7)，分支 `research/ndu-completion-control-20261219-ec2b`。
- 本地使用 `GIT_NO_LAZY_FETCH=1`、`GIT_OPTIONAL_LOCKS=0` 的 `git show`、`ls-tree`、定向 `grep` 和对象差异；没有 checkout、完整 clone、修改源对象库或他人脏工作区。
- GitHub connector 的固定提交比较确认 **R 在 B 之后 8 个提交**；增量是研究源码、协议、审阅和结果文件，未修改下述 Rust 接线或 `joint_low_cost_training_20261221`。另按 R 读取 selected-path 与 raw-F64 后继文件，避免把 B 当作最新头。
- 下文 `B/R · 路径:行` 表示在 B 阅读且由 B→R 差异确认未变；`M` 明确指主线。行号是证据入口，不代表只检查该行。
- 覆盖根 README、状态索引、相关 crate、encoder/Cell/NDU/native 提交关键函数及研究训练／结果；**不是逐行全仓审阅**，也不以文件清单数量替代正确性证明。

## 2. 结论先行

1. **存在真实实现和真实小模型参数训练，不是全部停留在概念或仿真。** 但不能将这些局部成果合称已经运行的全模态 large-model 端到端训练系统。
2. **当前 `joint_low_cost` 实现的是其明确声明的仿射 NDU，非线性风险训练属于扩展范围，不是现有实现错误。** 其训练对完整有限叶分布计算期望质量减线性 MAC 费用，再执行 Torch 反向传播和 Adam；不能把独立 entropic/递归模块的存在当成该训练已接入风险递归的证据。
3. **Encoder → Cell 的通用接口和状态提交链已实现；自然四模态学习型 encoder 的普通产品装配未闭合。** Q24 特征、模态标签、摘要或 identity driver 不能代替真实媒体编码。
4. **研究分支已有真实 AppServer 生成和 V2 原候选提交代码；主线 M 尚无这些新增文件。** Cell 状态 commit、模型生成、最终输出提交是不同操作。
5. **普通 Agentd 的全链路仍缺 concrete invocation provider 等装配。** 本次没有普通入口全模态训练／推理的运行验收证据，也未启动或重跑此类任务。

## 3. 模块职责与实际实现

| 模块 | 已实现的内容 | 不能据此声称的内容与固定证据 |
| --- | --- | --- |
| `hepta-ndu` | 候选可行性、聚合、Pareto/advisory；另有递归效用、有限生成控制及状态协议 | 不是模型训练器或执行授权者。B/R · `codex-rs/hepta-ndu/src/lib.rs:1`；`Cargo.toml:16` 的生产依赖是 contracts/types。 |
| `hepta-neuron` | 有界 temporal/sparse runtime、模型端口、Cell 决策、journal/恢复、shared encoder、Q24 heads/stem | 数值和状态机制不自动激活 daemon，不授予外部输出权限。B/R · `codex-rs/hepta-neuron/src/lib.rs:1`。 |
| “hepta-cell” | Cell 类型和生命周期主要位于 neuron 的 `cell*.rs`，另有 `hepta-cell-population` binary | M、B 的 `codex-rs/hepta-cell/` 树均不存在；不要把概念单元误写成已独立实现的第三个 crate。B/R · `codex-rs/hepta-neuron/src/cell_types.rs:50`。 |
| 多模态 stem | 已有每模态 Q24 affine 投影、缺失模态补零和 mask、维度／范围校验 | 输入本身就是 `features_q24`，不是文字 tokenizer、声学 encoder 或视觉／视频 backbone。M/B/R · `codex-rs/hepta-neuron/src/multimodal_stem.rs:124`、`:178`。 |
| 共享 encoder | owner 调用 driver 一次，将同一不可变特征批共享给多 Cell | driver 是宿主插口；查到的非测试 CLI driver 为原样返回特征的 `IdentityEncoder`。B/R · `codex-rs/hepta-neuron/src/shared_encoder.rs:146`、`:204`；`src/bin/hepta-cell-population/models.rs:136`、`:169`。 |
| Cell 学习接口 | 准入不可变数据集、预算、参数集合与下一代候选 | `propose_cell_update` 不更新 live weights、不自动发布候选；实际 learner 由端口提供。B/R · `codex-rs/hepta-neuron/src/cell_update.rs:1`、`:59`。 |

## 4. 接线逐段核对

| 边界 | 当前源码事实 | 关键限制／证据 |
| --- | --- | --- |
| observation → encoded state | `prepare_from_snapshot` 调用 `CellInputEncoderV1::encode`，校验消费／截断字节，再绑定 encoder/head/weights/generation 到模型请求 | M/B/R · `codex-rs/hepta-neuron/src/cell.rs:113`。接口完整不等于已安装真实四模态 encoder；所查 `hepta-*` Rust 中该 trait 的具体实现见测试支持，未找到普通产品实现。 |
| encoded state → model → Cell | admission 在先，随后 `execute_feature_view`、记录实测排队时间、核验模型回执；population 串联 infer → decide → commit | M/B/R · `codex-rs/hepta-neuron/src/cell_inference.rs:111`；B/R · `codex-rs/hepta-neuron/src/cell_population.rs:93`。这是有实际端口的执行机制，不是媒体解码器。 |
| Cell → NDU | `decide_cell` 读取 `ndu_snapshot_digest`，运行 sparse/calibration、预算检查与合法激活选择 | M/B/R · `codex-rs/hepta-neuron/src/cell.rs:196`、`:227`；没有在这里重新求全局联合 NDU，snapshot digest 不等于控制目标已被求解。 |
| Cell commit | `commit_cell_step` 交给 owner 提交 checkpoint、decision 和成本回执 | M/B/R · `codex-rs/hepta-neuron/src/cell.rs:255`、`:287`、`:301`；回执为 `DENY_ALL`，不是将文本／音视频交付给用户。 |
| canonical utility → neural → intuition | B/R 调真实 evaluator，保存同次完整 NDU receipt；intuition 所选必须在本次可行集合内；neural 仍只消费预先提供的 sparse config/tick | B/R · `codex-rs/hepta-agentd/src/intelligence_product.rs:383`、`:427`、`:477`。可行性已约束选择，但不强制采用 advisory 第一名，也未在此调用 encoder/Cell/model。 |
| finite NDU → 实际生成 | `run_generation` 按 profile 建 session、规划动作，再实际调用 `self.run`，用输出更新状态 | B/R · `codex-rs/hepta-infer-worker-host/src/native_generation.rs:108`、`:136`。初态来自 profile；不是 encoder latent 自动形成的联合状态。 |
| 最终输出 | V1 的 Refine/Emit 都调用生成；显式 V2 的 Emit 只 prepare/commit 上次成功 Refine 的原始字节 | B/R · `codex-rs/hepta-infer-worker-host/src/native_generation_exact_candidate.rs:108`、`:128`、`:180`。V2 校验同一状态、观察、源请求与输出，未知提交保留 `Indeterminate`，不能混淆两版语义。 |

### 普通入口的未闭合点

- `AgentdConfig` 默认 `intelligence_invocation_provider: None`；启用 canonical 同时需要 runner 和 provider，随后才调用 `provider.build`。证据：B/R · `codex-rs/hepta-agentd/src/config.rs:221`、`:552`；`codex-rs/hepta-agentd/src/state.rs:641`、`:666`、`:685`。
- 对所查 `hepta-agentd/src` 非测试 Rust 调用点，未找到该 provider 的具体实现／安装调用；这是限定仓内范围的阴性发现，不排除仓外宿主。
- 生成 profile 至多八个 JSON 文本字段；`project_output` 检查字段、非空及字节长度后映射 mask，不检验跨模态语义质量。证据：B/R · `codex-rs/hepta-infer-worker-host/src/native_generation_profile.rs:160`、`:394`。
- CLI 明确拒绝 output-generation 与 intelligence/context-query 组合，错误要求逐步独立绑定。证据：B/R · `codex-rs/hepta-infer-worker-host/src/native_cli.rs:129`。不能绕过此限制宣布产品链已贯通。

## 5. main 与研究分支不可混写

| 内容 | M | B/R |
| --- | --- | --- |
| shared encoder、multimodal stem、Cell prepare/decide/inference、scalar recursive | 已存在；上述相关文件与 B 的 blob 相同 | 同一实现基础，不应重复算作研究新增 |
| canonical NDU 硬可行性消费 | `intelligence_product.rs:379` 返回 evaluation digest；未保存完整回执以约束后续 intuition | `intelligence_product.rs:409` 拒绝无非-abstain 可行候选，`:489` 取同次回执并检查选择 |
| `generation_control.rs`、`generation_completion.rs` | 指定路径不存在 | 新增有限控制／完成求解实现 |
| `native_generation.rs`、`native_generation_exact_candidate.rs` | 指定路径不存在 | 有真实生成调用与 V2 原候选提交源码 |
| `joint_low_cost_training_20261221` | 指定研究目录不存在 | 有训练代码及已保存执行回执 |

根 `README.md:3`、`:5` 指向 readiness 并明确文档不等于运行；M/B 同一 `docs/STATUS.md:41` 仍列 L0/D0/N0 基线、`:56` 说明 authority posture。它是静态基线索引，既不能替代最新研究进度，也不能用旧等级否定后继真实实现。

## 6. 风险递归是否真正进入 joint_low_cost

**核查结论：当前训练是仿射 NDU，尚不属于非线性风险递归训练；这是范围区别，不是实现违背声明的 bug。** B/R · `research/ndu_completion_20261219/joint_low_cost_training_20261221/THEORY_ZH.md:30` 明确排除额外方差／协方差目标及一般递归 driver；执行目标、数据流和更新入口与此声明一致。

| 训练链 | 固定证据 B/R | 实际行为 |
| --- | --- | --- |
| 输入／参数 | `research/ndu_completion_20261219/joint_low_cost_training_20261221/common.py:101`；`model.py:15`、`:38` | 1078 个训练输入，128维观察（含64个可见性位）、64维图像目标、0–9标签；小型 128→32→16 encoder、十类 text head、64维 image head、两个 refiner 和96×3 actor。 |
| 动态有限律 | 同目录 `model.py:97`、`:128` | STOP/T/TI/I/IT 共320叶，动作 softmax 与生成概率共同形成完整 terminal mass；不是大模型自然语言／音视频生成律。 |
| 优化目标 | 同目录 `model.py:138`、`:156` | 质量为数字正确指示乘图像质量；`utility = E[G] - 5e-6 * E[Linear MAC]`，没有 entropic 聚合、风险参数或一般递归 driver 的调用。 |
| 权重更新 | 同目录 `train.py:85`、`:110` | 建立 `torch.optim.Adam`，对负平均 utility 执行 `loss.backward()` 和 `optimizer.step()`；joint 解冻 generator 与 actor。不是权重编辑替代 BP。 |
| 已保存执行 | `research/ndu_completion_20261219/joint_low_cost_training_results_20261221/TRAINING_EXIT_RECEIPT.json:1`、`TRAINING_RESULTS_ZH.md:3` | 回执记录 exit0、12 fits、7200次更新；本次读取并核对其与源码计划一致，未重新执行或独立恢复全部 checkpoint。 |

独立存在的递归能力应分别归类：

- M/B/R · `codex-rs/hepta-ndu/src/recursive.rs:1`、`:62` 是 scalar、zero-noise、带投影的有限事件递推，明确不是 learned FBSDE。
- B/R · `codex-rs/hepta-ndu/src/generation_control.rs:1`、`:19` 与 `generation_completion.rs:121`、`:136` 确有 ExpectedValue／固定风险系数 nested-entropic 反向归纳；只优化调用者提供的有限状态／转移／效用，未接入上述 Torch 更新图。
- B/R · `codex-rs/hepta-ndu/src/modality_portfolio.rs:1` 比较外部提供的 action values、记账并等候执行确认，不自行运行 decoder 或求 Bellman。
- B/R · `research/ndu_completion_20261219/conditional_bridge_20261219/check_recursive_ndu.py:123` 将范围明确限定为解析标量核对、无神经训练。历史其他 entropic 训练存在，但不改变本次 joint 的目标。

## 7. 全模态 large-model 训练：有何证据、缺何证据

| 已有研究 | 已实现／已记录 | 不可跨越的结论边界 |
| --- | --- | --- |
| S32 四模态 | 缓存四塔表示，827123参数 adapter/flow/policy/四输出 head，真实梯度提案与媒体序列化 | 基础 encoder 未训练；不是全模态大模型端到端训练。B/R · `research/ndu_completion_20261219/persistent_s32/task/sources/neural_media_model.py:17`、`:75`、`:175`；`neural_media_worker.py:31`、`:219`。 |
| S32 输出质量 | 原报告保留文本常量退化、图像／视频近灰度等失败 | 有四种输出不等于任务完成。B/R · `research/ndu_completion_20261219/README.md:17`；`CURRENT_RESEARCH_STATUS_20261220_ZH.md:477`。 |
| 冻结 Qwen | 有真实 pretrained 模型生成，guide 改变输出分布 | Qwen 未更新，输出控制不等于训练 backbone。B/R · `research/ndu_completion_20261219/generative_controller/guided_generation_v3/cloud_runtime.py:188`、`:244`；`CURRENT_RESEARCH_STATUS_20261220_ZH.md:526`。 |
| joint_low_cost | 真实 encoder/head/refiner/actor 联合更新，已有验证律和实际路径 | 仅数字文本＋8×8图像机制实验，无音频／视频生成器；359验证输入已复用。B/R · `research/ndu_completion_20261219/joint_low_cost_evaluation_results_20261221/RESULTS_ZH.md:9`、`:13`、`:15`。 |
| R 的 selected-path 增量 | 已实现 selected-trajectory 训练、资格与诊断源码，并有冻结与静态审阅；不是 design-only | R · `research/ndu_completion_20261219/selected_trajectory_training_20261221/train.py:1` 是新增实现；同目录 `BCD_INDEPENDENT_REVIEW_ZH.md` 的“未执行”只限定该次静态审阅，不能反推实现缺失或分支没有其他运行。运行资格需各自绑定实际退出回执，不能扩大为全模态模型。 |

因此，在固定范围内**未取得全模态 large-model 联合训练成品及普通产品闭环的可核验证据**；不能抹去真实小模型训练，也不能用小模型训练、冻结大模型推理、CPU随机小 Qwen 接口检查互相替代。
质量与模式仍有实际差异：joint 相对 generator_only 的随机期望 ΔJ 为 +0.000191102176207，greedy 期望为 −0.0000926597387416；见 B/R · `research/ndu_completion_20261219/joint_low_cost_evaluation_results_20261221/RESULTS_ZH.md:5`。这不是所有部署模式均改善的证据。

## 8. HIA 与交接事项

- HIA 已有旧96×3 actor 控制核的实际构建／调用／部分路径记录，并非只有规划；见 B/R · `research/ndu_completion_20261219/low_cost_control_20261220/quantized_actor_native_results_20261221/RESULTS_ZH.md:25`、`:64`。它支持控制算子原生实现的可行性，不证明整体大模型训练加速，旧资格也不覆盖新 joint 权重。
- R · `research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_actor_native_20261221/STAGE_DEF_ROOT_REVIEW_ZH.md` 是后继融合接线静态审阅，明确尚无该轮构建／调用结果；不能把预定32236次调用计入已完成。
- **后继运行补查**：`dd9bed3fcea0fb7fd6513bb12f7a7414ee3153ec` 的 `research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_actor_r2_release_20261221/README_ZH.md` 记录 R1 已实际退出失败，4个 diagnostic target 共5412次调用核验通过，但 actor 调用为0；故障为 `E_HIA_CFG` 不可达 `reject_15`。R2 修复发布不等于重新取得科学运行成功，不能将5412次诊断调用混作 actor 资格。
- **新增风险目标**：本报告只锁定现有仿射 joint 与非线性风险扩展的范围，不把扩展尚未接入判作原实现错误；新增数学与数值资格见本目录独立文件。
- **产品接线闭合**仍需真实 encoder／联合状态适配、ordinary Agentd provider、逐步 intelligence/context 绑定及 Cell/control 装配；保留 admission→模型→原回执→commit 顺序，不用事后包装回执替代真实调用。
- **交付与成本闭合**需在同一运行身份核对最终候选原字节、实测 provider/token/时间/内存与 modeled MAC/units，不能把局部状态提交或模型化预算当作全系统交付与结算。
- **验收闭合**需固定新权重、任务及独立评价的端到端证据；已有研究收益、旧 native 测试或 HIA 算术资格不自动转移到普通产品入口。

此源码审阅本身不证明训练、Rust suite、云任务或产品验收已经执行；实际新增执行和提交另见本目录回执。未对全部历史归档、二进制／LFS对象或仓外部署作存在性证明；涉及摘要／身份仅核对正常接口与来源绑定。

## 9. 发布期间的并行研究增量

本报告整理期间，同一研究分支新增 `466b4d4606b4b7cb30d37783bdcc560bfffacdb8`。其 `research/ndu_completion_20261219/selected_trajectory_training_results_20261221/RESULTS_ZH.md` 与 `ACTUAL_TERMINALS_PUBLIC.json` 已逐项读取：另一条工作线完成9组、每组600步、合计5400次 Adam 更新及691200条随机策略轨迹，工具与科学程序均报告成功终态。该成果应计入仓库进度，但不是本目录新风险训练的执行次数。

该训练优化仿射路径收益，三组是零基线、双副本LOO及 greedy 比较下界；它们不是本目录的条件指数风险／OCE三组。零基线组的训练集随机策略均值0.8198268624高于LOO的0.8177177460和事件下界组的0.8153166671，三组均未超过已保存完整树训练均值0.8302012456。不能把LOO理论无偏或较小TV写成实测更高效用，也不能将不同运行的软件环境和总耗时拼成加速比。

这批结果也记录了一个重要区别：所有18个张量的 Adam 时钟均推进，但其中一组仅14个张量初末字节变化，四个 image_refiner 张量保持初值。后继开发集入口已发布在 `da3b608fc843cc2bcb74f05d6ee160fa3d2ba445`，该入口存在本身不证明开发集执行成功。本目录保留上述不利比较和证据范围，不覆盖或重写并行作者的文件。
