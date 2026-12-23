# main 新增内容与全模态目标的剩余接线

本次为只读增量审计。比较起点是已审的 379cf946f195d3a46fca7a08138da6b699d47deb，实际 GitHub GET 返回的 main 为 8ff72549f6972c29fa4466e1b77be918ad353b83。比较结果为前进 3 个提交、落后 0 个提交、45 个变更文件；全部位于 experiments/multimodal_output_portfolio/native_joint_20261223/。本次没有修改冻结的自然科学源码、读取器或运输协议，没有操作其他分支或其运行任务。身份和全部变更路径见 [MAIN_REFRESH_8FF72549.json](evidence/MAIN_REFRESH_8FF72549.json)。

## 1. 此次 main 实际增加了什么

| 提交 | 新增范围 | 对当前自然原型的含义 |
|---|---|---|
| 52eaffcde506eb07c23733f0af179b07ed3a0ae4 | 完整机制实验的 counts、配置、原件、独立重算与执行先后记录 | 提供一个有限四原子问题中保留 outcome/successor 配对的可复核例证；没有自然四模态模型训练 |
| d7b8b2c9f5bf3601becfcf8d7d37967abd7dbeb3 | 图表、绘图代码和分阶段 crate 验证日志 | 完善已完成工作的证据，不新增生成器执行接口 |
| 8ff72549f6972c29fa4466e1b77be918ad353b83 | 分阶段独立数据的有限时域证明、范围说明、云端前置校验失败诊断 | 进一步明确 learned continuation 的统计条件；没有把一般 NDU 求解器或自然训练接入主干 |

这 3 个提交没有改变 Rust、Hepta Neuron、Agentd 的源码。主干既有的 JointWorldModelV1、FrozenJointEntropicTargetV1 和完整候选表接口仍是限定的研究原语；新增证明没有改变它们的权限或误差字段。

新附录的有效增量是：在每个有限 state/action 单元有预定样本、各阶段数据独立、未来 continuation 不使用本阶段数据、总体 payoff 范围已知且全动作覆盖的条件下，对随机冻结 continuation 做条件集中，再分别归纳最优值误差和已学策略误差。它不能直接用于本原型共享参数、同一批 8 个训练上下文、有限梯度提案和量化实际输出的泛化结论。主干实现依然返回 population_error_bound=None、numerical_error_bound=None。

来源：[新增证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/FINITE_HORIZON_SPLIT_ZH.md)、[范围回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/SCOPE.json)、[原生估值实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)。

另一个任务记录了 private profile 配空 private inputs 的前置拒绝以及未知资源状态。本审计只读其已发布记录，没有尝试重启、停止或回收那个任务。本轮新的自然运输明确使用真实私有输入和对应 profile；两次任务的身份与执行证据不能合并。

## 2. 当前已经实现或验证的部分

自然生成接线不是从空白开始。原 neural_media_model.py 已有四路 768 维特征到 16 维状态的可训练 adapter、四个真实序列化输出头、五动作 policy，以及使用实际输出反馈的共享状态 advance。本轮 [model_bridge.py](model_bridge.py) 在原 initial 后插入 PhaseInitial，完整注册 base 的 827123 个参数和 phase 的 24 个参数；固定 phase 臂仍将初值梯度传回 adapter。clone、投影、完整 checkpoint 和全部 active gradient 保存已经写入冻结候选。

E64 的 64 次真实 encoder forward 和 16×4×768 bank 已完成，输出头没有因此自动获得生成质量证据。bank 来自无梯度 encoder inference；当前可训练部分从 adapter 开始。使用冻结 encoder 是可以执行的研究配置，但不能称为已经训练了原预训练 encoder。

标量、批量和 Torch phase 资格证明的是明确浮点/profile 下的接口与 VJP 一致性。bank/state 的 38 项首次合成检查证明读取器会检查完整原件身份、split 访问和完整 F32 布局；它们没有读取自然目标或训练任何自然参数。完整自然 pilot 和三臂结果必须另有真实执行及独立原件核验，不能由这些资格回执替代。

本轮固定候选的真实训练目标也已区分：连续 soft surrogate 只产生提案；是否保留提案由真实生成字节、独立 codec 评价和完整 8-context 联合律的 CE 区间决定。成功接受只能给该有限训练集合上的可验证增益下界；不推出评估集收益或全局参数最优性。

来源：[候选模型](model_bridge.py)、[先筛 split 的 bank 输入](bank_input.py)、[训练顺序](run_worker.py)、[接受规则](ACCEPTANCE_SEMANTICS_ZH.md)、[bank/state 首次合成资格](audit_v1/evidence/BANK_STATE_SYNTHETIC_QUALIFICATION_V1.json)、[E64 实际范围](../ndu_natural_p16_20261223/e64_verification/README_ZH.md)。

## 3. 三条现有接口不能直接拼接

### 3.1 枚举的模型律与经验样本律不同

主干 fit_joint_transition_model 接收逐条 WorldModelSampleV1，要求 sample ID 与 evidence identity 不重复，再按相同 outcome/successor 分组形成计数。这些身份约束本身不证明统计独立性。当前自然树的 73 个叶子、总质量 1024 来自冻结的五动作 dyadic policy 与两点 innovation 的精确枚举，不是 1024 条独立观测轨迹。

因此不能为一个已有叶子复制不同 ID，便把同一枚举质量解释为独立训练样本。接线应保留两种来源的明确区分：真实观测的经验联合律，或由冻结生成器完整枚举得到的模型律。若增加加权模型律入口，必须保留模型版本、完整分支和质量总和，维持研究权限；不能借用 empirical evidence membership 声称总体校准已经完成。

来源：[主干联合模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_world_model.rs)、[原实际树源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_tree.py)中的 build_tree、integer_policy、strict_batch。

### 3.2 随机 policy 与 MP1 的确定选择、成本 profile 不同

自然候选每个动作至少保留 1/16 的质量，STOP 是第五个动作；它训练并评价的是这张完整随机律。MP1 的 SessionV1::choose 对外部提供的五项值执行确定的最大值选择，并有固定的比较容差。把自然 policy 换成 MP1 argmax 会改变被训练和评价的策略类。

MP1 还限定预算 351232 MAC、初始化 3584、全部 decoder 330240、每次 refinement 8704、至多两次。当前自然神经头的尺寸、共同状态演化和 phase 工作量不等于这个旧 profile。原自然 fee 也没有给新增 phase 的计算收费。完整候选表的 3×Σatoms 是结构 work unit，并非 MAC 或实际延迟。

所以后续 owner 适配必须明确选择的是保留随机 policy 的执行合同，还是新增确定策略对照；必须登记与实际代码吻合的成本，而不能改变几个标签就宣称预算等价。

来源：[MP1 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/src/modality_portfolio.rs)、[完整表接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-bellman-operator/src/joint_action_table.rs)、[主干接线说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

### 3.3 四个缓存输出与一个共同神经状态需要分别管理

MP1 confirm_refinement 要求未选中的三个 latent digest 不变。自然模型 advance 通过两层全连接网络更新共同的 16 维 hidden；它没有声明只有被选模态的四个坐标可以改变。树中未选中的三个已生成输出字节保持原样，与共同 hidden 不变是两回事。

正确接线需要分别绑定共同 hidden、四个已有输出缓存、剩余次数/预算、公开历史、任务与模型版本。单凭四个输出 hash 或一次输入 context ID 不能替代完整控制状态。E64/typed codec 的顺序是 text、image、audio、video，而 MP1 是 text、audio、image、video，必须显式按模态名转换。

此外，主干的冻结 continuation 需要真实、可复用的 state ID；给每个新 session 强行生成从未出现的状态并不能获得经验模型支持。任何仍合法而不被模型支持的动作应拒绝估值，不能补零让它参加选择。实际执行后的 successor 必须来自真实更新，不能用预测或 hash 声称已经执行。

来源：上述 MP1 实现、[原共享状态与头实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_model.py)、[本轮模型接线](model_bridge.py)。

## 4. 从现在的原型到原始研究目标，仍缺什么

| 研究目标 | 已有的具体支撑 | 尚需的证据或代码 |
|---|---|---|
| encoder 将四种输入形成生成初值 | 实际 E64 bank；可训练 typed adapter；已资格的 initial phase | 自然任务真实训练与独立输出核验；若声称训练原 encoder，还须在线 forward/autograd 与资源接口 |
| Hepta 动力学参与完整生成过程 | 本轮只在 initial 后执行固定 4 步 phase；refinement 保留原 MLP advance | 在动作、预算和公开反馈下继续演化的受控动力学接口；任何 reset/age/变步长 profile 需另作定义和资格 |
| 全局 NDU 控制联合输出 | 固定 η=1 的有限 entropic 联合目标与严格经验接受规则 | 一般 driver、偏好状态、噪声/协方差和停止事件的训练接线；当前没有一般 FBSDE/HJB 求解或最优性结论 |
| 可部署 continuation / portfolio choice | digits 的 learned continuation 经验；主干冻结 continuation 点估值；自然五动作 actor | 在自然公开状态上学习可用的值/策略；不能在推理中使用未知 clean target 或事后 oracle 的真实质量 |
| 四种自然输出和跨模态语义 | UTF-8/PNG/WAV/AVI 的真实 codec 和输出头已存在 | 当前是短文本、32×32 图像、1 秒音频、4 帧视频的有限重建配置；须验证语义一致性、多样性、缺失输入和更大规模 |
| 净质量与计算优势 | 既有小任务正负结果均保留；三臂候选定义与科学源码已封存 | 自然三臂结果、强固定策略/风险中性/无反馈等对照，以及包含 phase、controller、decoder、数据和训练的真实成本 |
| HIA 参与运行 | 已有整数控制核的真实 compile/verify/run 与实际路径接入 | 自然五动作与新预算合同的专门接线；浮点网络、RK4、autograd 和通用 entropic 运算仍非 HIA 全模型后端 |
| framework 正式运行 | Rust 候选表和 owner 原语 | 实际 state/action/law/cost 映射、provider/状态 owner、来源合同、失败保全与真实单路径执行；研究脚本不能自动替代生产装配 |

这里不再把“完全没有 decoder”或“完全没有真实 encoder bank”列为 blocker。缺的是现有真实模块在明确 profile 下的训练/控制接通，以及超过限定小任务的有效性证据。完整枚举也有随时域快速增长的代价；把两次 refinement 延长为长生成过程，需要实际的 approximation/continuation 误差与成本实验。

当前主干给出的 tilted weights 是固定 law 下的 continuation 敏感度。联合训练会改变 policy 质量与状态，不能把该梯度直接当作所有网络参数的梯度；本轮 soft surrogate 和 actual serialized gate 的边界继续保留。也不能用没有数值区间的 F64 backup 替换已冻结的严格区间门，而仍声称原来的接受证明成立。

上述待办是依据源接口作出的范围判断；不是重新运行了相关旧实验。既有小任务与 HIA 的实际范围见 [结果报告](../ndu_continuation_20261223/RESULTS_ZH.md)。关于一般 NDU、噪声坐标、随机律变化梯度与 root 目标的限制，还可对照 [主干 THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)。

## 5. 下一项可执行工作的顺序

先按已封存科学定义完成自然 train-only 成本 pilot：真实 8 个 train 上下文、一次完整 soft forward/VJP、每个上下文一次实际 76-output 树、完整初始 checkpoint 和梯度、无参数更新、无 eval 解码。具体私有输入与请求完成审阅后才执行。收齐全部原件后，用独立读取器核对完整 media、状态、计数、CE 与输入身份；根据真实时间/RSS 判断已有四轮三臂配置能否落在明确资源合同内。不能拿 digits 的成本外推替代这个步骤。

正式训练协议冻结和单次运行准入后，执行原网络、初始 fixed phase、trainable phase 三臂，保持相同初始 base 字节、两 phase 臂相同初始 body、原 codec/policy/advance、四轮顺序和提案接受阈值；拒绝的 checkpoint/梯度/全部实际输出仍保留。评估仅在全部四轮后读取，正负结果均如实报告。这一步回答自然任务上的初值动力学是否有用，不自动回答所有 NDU 策略或大模型训练问题。

再做 framework 的真实接线实验：使用已经收齐的同一冻结自然生成器和实际媒体，把完整公开状态、来源明确的联合律、合法动作和实际成本接入 owner，使用另一个明确研究 profile。先核相同状态/动作/输出字节和失败前状态不变，再测单条真实执行路径的质量与全成本。数据依赖的 clean-target 值只用于离线训练/评价，不能伪装为部署时可观测信息。

这项顺序复用现有真实 bank、可训练动力学和四种 codec，不另建无输入语义的有限例子，也不修改当前尚待执行的科学定义来迎合后见结果。
