# Hepta 干细胞的真实运行接口与验收差距

以 2026-12-29 读取的 [hepta-private-ci 主线快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5b4cf1fe2305c1c620dc2a8c77754936e439fae) 为准。下文区分主线源码、研究分支记录和本轮 CPU 复验。版本固定后新增的提交不在本节覆盖范围内。

**建议把共享 HCSN 作为冻结的事件表征层，每个 Cell 持有单独的适配器、读出、时钟与检查点。** 当前最短集成路径是保留已有 Cell 状态所有者与推理入口，先接入可重放的特征和读出。若把 HCSN 的连续状态也移入持久的 Cell 内核，需在原 crate 内扩展封闭的内核和检查点类型，补齐日志编码、恢复、版本协商。主线已有 [泛型 Cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_types.rs)、[封闭内核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_kernel.rs)、[混合分派](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_mixed.rs) 和 [角色绑定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_role.rs)，旧报告中只支持 Sparse、缺少角色封装的判断已经过期。

## 1. 分化所需的七族与十一角色

[角色枚举](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-types/src/cell_role.rs) 与 [族别检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_role.rs) 一起定义了下表。族 tag 和角色 tag 的编码不同。Communication 的角色 tag 为 10，绑定时还要具体指定一个族。总共有 10 种专属配对和 7 种通信配对。绑定时检查 Cell、scope、目标、代次、参数包、状态 schema、评测配置和证据所有者。角色所属模块不能同时担当自己的证据所有者。

| 族及 tag | 角色及 tag | 建议最小可验证能力 |
|---|---|---|
| Perception 1 | Representation 0 | 对照输入来源、时序和缺失掩码。验证未见表达与模态缺失时的决策保持 |
| Memory 2 | MemoryRead 1 | 区分短期迹、来源事实、可撤销记忆。测改写、冷恢复、长期覆盖和撤销后的旧事实复活 |
| Prediction 3 | Predictor 2 | 输出后继及不确定性。按时间拆分，比较持续性、线性动态和无状态基线 |
| Control 4 | Value 3、Decision 4、Planner 6、Router 7 | 对同一合法动作集计入整体 NDU 目标、时限、通信及工具成本，比较固定路由与直接搜索 |
| Action 5 | ActionProposal 8 | 逐步提议明确负载与终止条件，由外部执行者观察终态。统计误动作、超时和对账 |
| Verification 6 | Evaluator 5 | 读出残差与弃权。用独立观察者检验未知输入误接受、校准和缺失证据处理 |
| Learning 7 | Plasticity 9 | 产生可复现的下一代局部参数候选。测编辑成功、局部性、保留、回滚和改进器本身的增益 |

## 2. 一次有效调用实际穿过哪些接口

1. **投影。** [MultimodalStemProjectionV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/multimodal_stem.rs) 每次最多 32 路，每路输入宽度 1 到 4096，输出宽度 1 到 1024，权重矩阵最多 262,144 项。输入是各模态已编码向量。按声明次序拼接投影，缺项填零，末尾逐模态追加 Q24 缺失标志。全缺失、未知、重复、代次不符均拒绝。总宽上限 4096。源摘要按模态 ID 排序，清单摘要则保留投影器次序。原始媒体编码、音视频生成与真实内容质量另验。
2. **共享。** [SharedEncoderOwnerV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/shared_encoder.rs) 可将一份不可变特征供至多 4096 个 Cell 读取。[SharedStemQ24BufferV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-infer-core/src/stem_feature_binding.rs) 的借用视图要求宽度不大于 512。每次借用均核对当前 scope、principal、generation、权限 epoch、租期和头绑定。宿主独立验证权限。若上一步宽度超过 512，需显式投影并把投影版本、词元化、预处理、权重、特征宽度和代次绑定到 encoder_digest。静默截断会丢失末尾缺失标志。
3. **读出有两条不同路径。** [CellHeadV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_head.rs) 对宽度不超过 4096 的共享特征做有符号 Q24 仿射变换，得到 1 到 16 路动作 logits、value 和非负 uncertainty，严格大于阈值弃权。[NeuronModelPort](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/runtime_types.rs) 接收 1 到 512 项 Q24，返回与状态等宽的 drive_q24 和 prediction_q24，每路 1 到 256 项，均在实际值 [−8, 8] 内。返回还要包括真实 LocalModelRuntimeReceiptV1，绑定模型、manifest、权重、编码器、头、预处理、量化、运行时、设备和实测开销。不能把 logits 或语义标签直接当作双通道结果。
4. **数值与字节。** [Neuron 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/readiness/NEURON_RUNTIME_EXECUTION.md) 的实数转 Q24 使用最近偶数；投影与头源码的整数矩阵累加用 i128，最后除以 2²⁴ 时向零截断。例如 −1 除以 2²⁴ 的结果是 0，Python 的向下整除会给 −1。全宽 4096 行的绝对累加值至多 2⁵¹ + 2⁶⁶，适合 i128。Stem 特征摘要和 Neuron 输入摘要各自有不同的域，前者用大端 u32 长度，后者用大端 u64，两者均为有符号大端 i64 词。[Digest32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-types/src/digest.rs) 使用 SHA-256。模型输出摘要还要带入实际运行收据的语义摘要。
5. **决策与恢复。** [CellPopulationRunV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_population.rs) 依次进入、推理、决策、提交。已完成的重试直接读原结果，悬而未决时走 recover_step 读回。传入 [CellStepInputV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_types.rs) 时要包含 scope、操作 ID、前沿、目标、NDU 快照、时间与完整有序候选掩码。[决策实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell.rs) 要求 Abstain 保持合法，超过预算、校准失效、没有正合法激活均弃权；同分按原序，记录确定性单点概率。仅凭它生成的历史，其他动作可能没有任何支持度，不能借离线评价推出替代动作收益。

## 3. 分裂、组织与真实执行

[TemporalTrace V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/temporal_trace_v2.rs) 存储有符号 i128 的 Q61 迹，外露 Q24 只读。设 F = 2³⁷、d 为 Q24 驱动、τ 为时间常数、Δ 为实际时间步，内部转移为

\[
X' = \operatorname{trunc}_0\frac{\tau X + \Delta Fd}{\tau + \Delta}.
\]

[既有数值核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_theta_20261229/LATEST_CELL_V2_DELTA_ZH.md) 给出一个重要反例。τ = 86,400,000,000、Δ = 1、d = 1 时，X = F 和 X = F − τ 都是不动点，Q24 读出却分别为 1、0。这两个状态不能通过低精度重建互换，也无法由有界性推出唯一吸引子。

[分裂定义](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_split_typed.rs)、[子分区上限](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_split.rs) 和 [种群入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_population_genesis.rs) 已支持来自见证快照的 TemporalTrace V2 影子分裂。2 到 64 个子分区无重无漏覆盖原坐标，保持 agent、run、principal、前沿、写入 epoch、模型、编码器、归一化和时间常数等绑定，代次加一，下一步校准必须仍有效。[源日志隔离](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_journal_fence.rs) 是独立动作。高维 b、ready、隐变量、残差和头部权重的迁移另需验证。对于跨分区耦合矩阵 A 及坐标选择 P，独立子动力学若要求对任意状态 x 均有 PAx = A_child Px，则必要且充分条件为 PA(I−PᵀP)=0。必要性由代入 x∈ker P 得到，充分性取 A_child=PAPᵀ。若跨分区项非零，必须保留相应通信或共享只读状态快照。两个子核各自回放成功无法替代散射重组与未分裂父核的逐步对照。

[参数包实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/cell_parameter_bundle.rs) 要求 manifest 精确包含共享基座、适配器、头三项引用。克隆引用必须与来源内容相同，重新初始化不可带克隆来源。记录独立子 ID、父包、状态 schema、优化器谱系、回滚目标。权重直接编写时也需明确编辑规则与无优化器的谱系语义。[PFT V1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs) 限 2 到 16 个逻辑 owner，每个一片、每片至多 64 MiB、F32LE 或 F64LE。全 F32 上限 268,435,456 项。0.5B、1B 全量权重需另行版本化物理分块，或采用冻结外部基座与真实可验证的小型编辑引用。单纯生成 NPY 文件没有完成该发布过程。

[器官契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/cns/TECHNICAL.md) 要求显式观察、动作、终止端口、预算和外部结果路径。循环有轮数上限、排队上限、收敛或退出条件与后备策略。[OrganHostV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-control-plane/src/organ_runtime.rs) 的该入口为进程内只读处理程序，每条消息至多 64 KiB。[运行时状态处理实例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-runtime/src/organs.rs) 提供可追踪的只读接线。真实电脑或手机操作还需要 [CellExecutionIntentV1、RuntimeReceiptV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-types/src/execution_contract.rs) 绑定操作、器官、代次、最终字节、时限与终态。已接收的动作若状态不明，只对账，不重发。文件渲染、模拟点击和设备达成目标需分别记账。

## 4. 从直接赋权到可衡量的自我改进

[CellUpdatePortV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/cell_update.rs) 接受不可变数据、信用规则、1 到 1024 个互异可编辑参数 ID 及有序掩码、当前版本、预算。可选择 NoUpdate，候选必须为严格下一代，变更集合在掩码内，保留工件身份、步数、时间和内存。前后检查 scope、定义、前沿和写入 epoch。此函数没有比较整个状态版本和 checkpoint，也没有自行采用候选。依赖实时状态的编辑还须另行绑定精确快照。

主线 [Agentd 配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/config.rs) 有 provider 安装入口。[主程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/main.rs) 可选装 runner 和 plasticity bootstrap；[状态入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/state.rs) 对 runner 与 invocation provider 不完整的配置返回 canonical_composition_required。[输入提供者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/intelligence_ingress.rs) 必须从真实所有者构造各阶段材料。[塑性接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-agentd/src/plasticity_learning_producer.rs) 将参数与拓扑提案交给长期运行的所有者。另一个分支的 [原子安装设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4c70ce172c273b4acd582653c9253a76ae28609f/research/cell_rsi_audit_20261228/agentd_intelligence_bootstrap/README.md) 已能组合四项依赖，仍要求部署方提供真实 provider。上述文件没有证明一条普通请求已从输入贯通执行、结果、信用分配、独立采用与下一次冷启动消费。

建议对同一父快照执行配对实验，使未来数据对生成器不可见。比较冻结父模型、固定编辑器、继承编辑器、同预算从头重置编辑器四臂，保留无变更选择。令 U 包含任务成功、运行时、通信与失败成本。先测编辑带来的任务增量，再对同一个输入父代比较两种编辑器产生的后继，报告后者的净差；仅当差异持续跨未来任务成立，才支持改进器本身变好。对已知键的精确重写、局部保持和跨领域迁移分别计分。

- [Cell 规模验收矩阵](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json) 包含 1、8、64、256、1024、4096 个 Cell，并列无变更、固定路由、学习路由、单头、共享编码、重复编码六臂。还需零增量字节一致、崩溃重开、旧代拒绝、队列公平、消融、延迟分位数、吞吐、迁移与恢复成本。
- [纵向规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/readiness/LEARNING_EVALUATION_EXECUTION.md) 要求至少三个独立标识快照、两个未来自然时间窗，训练与验证分离 episode 和 principal 谱系。默认各登记切片退化上限 2%，候选效用置信下界超过基线上界，同时通过支持度、资源与保留要求。未完成结果按待定或删失处理。单次合成实验不能替代这些窗口。
- [迭代规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/docs/readiness/SELF_ITERATION_EXECUTION.md) 要求独立评估、选择与回滚。候选生成者只能推进到沙箱测试，不能改动当次运行的权重、评估器或权限。[当日分支复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d4afa0fa7d6b82cb619b491ba4a84582e97c39b/research/cell_system_review_20261229/SEVEN_FAMILY_RESEARCH_AND_DELIVERY_ZH.md) 区分了任务能力改善、编辑器可继承变动和编辑器本身变好三个命题。[真实内容记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9d4afa0fa7d6b82cb619b491ba4a84582e97c39b/research/cell_system_review_20261229/upstream_main_036e_review/REVIEW_ZH.md) 中图像与语音共 28 次前向是方向与梯度验证，参数更新为零，不能记作新编辑后的模态质量收益。

## 5. 本轮实际新增与复验

- hepta_q24.py 提供投影、特征和流水线摘要、双通道校验、独立读出头及掩码摘要。test_hepta_q24.py 在 CPU 通过 11 项测试，含 [两个 Rust 源码样例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/multimodal_stem_tests.rs) 的预期向量和 512 次独立精确分数核对。当前环境未编译 Rust，未生成宿主运行收据。代码在缺少真实 runtime_semantic_digest 时不生成模型输出摘要。
- hia_q38.hepta 来自 [固定汇编](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/native_v1/core.hepta)，hia_q38.py 校验 [上游构建记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/native_v1/build.json) 指定的原生 ELF，另有仅实现该固定程序指令子集的解释器。该 HIA 程序同步读取 32 个 Q24 输入，每行使用两个索引、三个非负 Q38 系数和一项原余数。令 Q = 2²⁴，S = 2³⁸，行系数和不超过 S，则 0 ≤ axᵢ + bxⱼ + cQ + r ≤ SQ + S − 1 < 2⁶³。相除的商与余数仍在各自合法范围内。该不变量适用于这 20 行非负递推，不能直接涵盖前述有符号投影或反馈策略。
- hia_check.py --native 在 x86-64 Linux 上实际调用固定 ELF 和独立源码解释器各 520 次。每个后端与整数公式一致的状态和余数共 20,800 项，14 类无效输入进入执行前即被拒绝。小增量原生轨迹前三步为 1、1、2；若第二步后清空余数，第三步变成 1。必须将余数纳入检查点。使用了上游二进制，本轮没有重新编译，也未据此认定全模型完成 HIA 原生化。

在包含对应 Git 对象的工作树，进入这些 Python 文件所在目录，可按以下方式复验。第一项只运行 CPU 适配测试，第二项只运行源码解释器与整数对照，最后一项同时运行原生 ELF。

```bash
python -B -m unittest -v test_hepta_q24
python -B hia_check.py
native_dir="$(mktemp -d)"
git show 4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0:tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/native_v1/hcsn_positive_affine_carry_q38.so > "$native_dir/core.so"
HEPTA_Q38_ELF="$native_dir/core.so" python -B hia_check.py --native
```
