# PFT / Hepta Neuron 当前集成增量审计

日期：2027-01-02，America/New_York。主截点固定为 `hepta-private-ci@33cff08d967a2e46c67bf4792bb3153c54266289`；随后仅追加审阅 decoder/future 冻结提交 `9e91eafae0b76db20f32a6663382d2b49e0f12a5` 的明确范围。没有修改 main、重新运行历史实验、训练、生成或执行新的 owner 操作。本审计不代替根任务的跨仓清点，也不把读到的仓库数量当作全仓语义证明。

## 1. 当前判断

新增成果是真实而有限的：QVI 固定路径费用已完成原生与独立参考资格；Pair 的当前 witnessed state 价值读出和两子体 genesis 已有具体候选及旧上下文测试；Task B 已把未来目标、原始 decoder、真实 owner 提交和冷读回的采集流程冻结。它们仍不构成“从输入/输出反解任意模型权重”的算法，也没有自动形成全模型去中心化训练。

本次读取的 [当前审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/hcsn/CURRENT_AUDIT_20270102_ZH.md)、[统一入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/hcsn/README_ZH.md)与 [机器台账](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/hcsn/BLOCKER_REGISTRY_20270101.json)包含 50 个已闭合限定包、12 个父级 blocker、5 个进行中包和1个暂停包。台账的 `all_project_blockers_closed`、`all_proofs_semantically_audited`、`twenty_hours_completed_claimed` 均为 false。50 个包存在范围和检查重叠，不能换算成50次独立实验。

| 研究线 | 此次实际读到的进展 | 尚不能继承的结论 |
|---|---|---|
| QVI cost/backward | 保留原 `law_step`，新增49状态固定路径费用转置；单次 Colab 734原生、1090参考，后继3873保存核验 | 控制最优性、参数梯度、域外续值、真实任务收益 |
| Pair population | 909389 上77次正例、34个去重用例、1次预期前像失败；13件候选有精确身份 | 当前 main 已合入或新依赖已通过 |
| Future collection | 208成员源码冻结，21 capture、两条完整模式、四阶段实际 owner/冷读回协议 | 预声明210次神经调用已执行、27计划真实收益已通过 |
| Decoder prefix reuse | 固定分离状态递推的归纳证明；六份关键源码 SHA256 与冻结表一致 | 任意网络都可复用、全局条件 law 已校准、样本外质量提升 |
| 本轮凸 logit 读出 | 已保存 B 可用严格梯度区间与强凸性进一步界定最优差；静态公式审查未发现阻断 | 单凭普通浮点 gradient norm 即获得严格目标值证书 |

暂停的 PRED R2 在台账中明确因平台自动审核拒绝而保持0测试；本审计没有恢复、重新提交或绕过该暂停。

## 2. Pair：旧上下文通过不能迁移为当前主线通过

[FUNCTIONAL_RESULTS_909389.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/hcsn/pair_population_integration_20270102/FUNCTIONAL_RESULTS_909389.json)的实际固定执行 head 是 `909389cbf88945e123493b0a9ba6c4f2a61a6e8e`。本次重新解析其 case 列表，得到77次正例执行、34个不同的完整测试名及1次预期失败，与报告总数相符。具体阶段是 fixture 3、value 默认/HIA 各29、clone 默认/HIA 各8；这些重复后端/阶段执行不能称为77个独立用例。`just fix`、`just fmt` 退出0且最终源等于被测源，格式后新测试次数仍为0。

当前 main 的 `codex-rs/hepta-neuron/src` 与909389的完整单目录清单分别为279和257项：15件修改、22件新增、0删除。本次独立比较复核了台账所说的37个源码变化；这是目录层级身份比较，不是37文件功能验收。差量主要涉及 Gaussian migration、origin、genesis、lineage/fence 和共用 journal/owner。完整清单见 `NEURON_DIRECTORY_DELTA.json`。

13件 Pair 候选中，当前 main 的7件既有文件仍为原前像，6件新增 `cell_population_pair_*` 文件在该目录清单中不存在。例如：

| 文件 | 已测候选 blob | 当前 main blob |
|---|---|---|
| `cell_population.rs` | `b8eaf40c47c3c4153aed2a2b7e988336b338be20` | `2b870983d3c3daf2e9b497ada0faf9fa161d833a` |
| `phase_pair_program.rs` | `bec2c590031093014815a14da40891924f95ab64` | `9f9f462637ab8276817445d548f665b25d2a80be` |
| `cell_kernel.rs` | `497e3107ab86224de4b240d312592b273a4995dd` | `e430641ef95a0fc8fbfc8422f95692b3b6fc7988` |
| `hepta-learning-artifacts/src/owner_service_tests.rs` | `a76712e3593760ca6ed2fba8d89041a0f20a24c2` | `56ff31f0e40bbf1579ed267ee422ed819a825b85` |

候选的 `cell_population_pair_value.rs`（blob `e75748f60f87f288442ba3baac32bea6c14cb5f1`）确实从本 run 的当前 owner 获取完整 witnessed checkpoint，按原 operation/request 与时钟调用 `head.advise`；重验证重新读取当前状态，不接纳调用者任意 checkpoint。候选 genesis（blob `39a9d750a3f53374e0f693f6eb5b09f5362f16fe`）沿用 journal，恰好生成两个 compatible children，继承共享过去；父体仍可写，继承状态不伪造 child 决策回执，也不等于 parent cutover。这些是真实源码行为，尚非去中心化权重优化器。

当前已存在的 [phase_pair_gate_value.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/codex-rs/hepta-neuron/src/phase_pair_gate_value.rs)是17个 authored F32 系数：16项固定成功集合的 benefit，加一项负 cost。它给机械 C4 gate 的一次净值建议；不是由 PFT 反求的 learned 权重，也不授予 dispatch/effect 权。当前 [cell_population.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/codex-rs/hepta-neuron/src/cell_population.rs)已有冻结定义表、原 journal、commit/recover/witness 路径；可以复用这条状态与身份链，但本次未取得本轮 PFT saved residual head 已接入该消费者的证据。

台账的新上下文资格计划为65次执行，确认数为0；候选仍未合入。后续应该在当前准确依赖树上关闭该指定资格，而不是重新运行无关旧实验或沿用587项旧分支 PASS。此次只读审计没有执行新 Rust 命令。

## 3. QVI：固定路径价值配对已经落地，参数反向仍是另一接口

当前 main 原 `codex-rs/hepta-neuron/src/hcsn_qvi.rs` 仍为 blob `2494aed61430e9b3b712dd669d8b1e8de253cc67`。新增 [cost.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/tools/hcsn/qvi_cost_backward_20270102/cost.rs)通过全部49个基向量调用原 `law_step`，取得每个来源状态的转移列；一般概率分布的前向推进仍调用原函数。它保留40 active、8 FIFO age、1 escape，区分已在 escape 的质量与首次 escape 入口费。

在固定 boundary/velocity 路径、源时刻运行费用 c、步末事件费用 h、终端 g 和折扣 β 下，代码实现

\[
u_N=g,\qquad
u_n(s)=c_n(s)+\beta\sum_tP_n(s,t)\{u_{n+1}(t)+h_n(s,t)\}.
\]

同一路径的前向费用与初值点积通过望远镜恒等式配对。本次全文审阅 cost/reference 与原 `law_step`，未发现费用时钟或转置方向的阻断错误。`FrozenPath::new` 在调用原语前明确拒绝 `FeedbackBellman` 和 `ParameterGradient`；这一拒绝边界是正确的。

[真实结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/tools/hcsn/qvi_cost_backward_20270102/runs/colab_r1/RESULT_ZH.md)与 [OUTCOMES.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/tools/hcsn/qvi_cost_backward_20270102/runs/colab_r1/OUTCOMES.json)给出：

- 一次 Colab 科学，734/734 原生、1090/1090独立参考；保存产物另有3873项读回，未重执行科学。
- 七案最大前后向差 `1.7763568394002505e-15`，按预声明 `2e-12*(1+|a|+|b|)` 门接受；16,807矩阵项、686向量项完整保留。名义 Fraction/Decimal120 参考与 binary64 通过容差比较，不是全域有向区间证明。
- 6,493 law 尝试、6,491成功、51,928完整 Cell 更新；后者等于成功次数乘原8 Cell，不能只计单列有效工作。
- 科学 wall 1.793714440秒、CPU1.678567秒；工具准备33.961534081秒、归档前包装35.796775515秒。数字有包含关系，不能相加或与另一语言的局部函数时间直接比较。
- 原年龄 Risk 与当前离散费用配对的差仍为正，约0.000864890646247396；原理论使用年龄半格时钟及严格 Jensen 不等式解释差异。它是指定合同下的不配对见证，不否定原 Risk 作为分类特征，更不能把后继另有 waiting-source 的模型误判为同一缺陷。

[费用/误差推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/hcsn/qvi_forward_backward_20270102/QVI_DISCRETE_COST_BACKWARD_ZH.md)还明确：小 escape 质量只有在域外 continuation 有界时才给完整成本误差；固定路径转置不包含参数变化引起的转移、boundary、控制器导数。已有 JVP/VJP 不应被这项成本接口取代。

这对 PFT 的实际价值是提供可核对的“同一前向—同一费用—同一回传”接口。它没有从终端输出唯一识别底层权重，更没有把一般非线性网络的 inverse boundary problem 变成一个49维线性解。

## 4. Future Task B 与 decoder 前缀复用

后继提交 [9e91eaf](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9e91eafae0b76db20f32a6663382d2b49e0f12a5)只新增5件文件：installed map、208成员源码 freeze、执行协议、前缀分离证明和 staging 程序。installed map 明确 `actual_execution_completed=false`；freeze 明确 `includes_future_payload=false`。这些字段应保持为准备状态，直到原实际回执出现。

已有 [Task B 结构读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33cff08d967a2e46c67bf4792bb3153c54266289/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/future_task_b_20270102/ACTUAL_READOUT_ZH.md)为174项；[paired law 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9e91eafae0b76db20f32a6663382d2b49e0f12a5/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/future_task_b_20270102/paired_law_actual_v1/ACTUAL_READOUT_ZH.md)为73项。二者明确是结构/合成数据资格，真实 Tensor/模型/owner/native 均为0；旧图像重建 decoder 没有因此变为已训练的 future decoder。

新协议固定原21个训练 capture，每个只收集 learned/learned/full4 与 persistence/persistence/full4 两条完整轨迹。程序使用原 JointOwner / JointForward，按 setup、plan、8 slots、cleanup、close 留下12个 committed batch；输出先从 committed outbox 按 operation ID 读回并核 tensor digest，再序列化。错误 raw 在收费后拒绝，失败不退款、不换身份自动重放；冷恢复与训练原子分开计数。全部42条轨迹及冷读回闭合后，另一独立冻结评分器才可首次打开训练 FUTURE。

预声明总量为210次神经调用、52,631,040 dense MAC、9,996 events、2,196,096输出字节和924次 owner 操作。它们是科学预算与静态推论，当前不能称为实测完成数。模型载入、原始读取、哈希、clone、SQLite、序列化和冷读回另计主机成本；persistence 的0神经调用不等于0成本。

### 前缀复用的实质与局限

本次读取并核对六份关键源码与 freeze 的 SHA256：`NeuralAdapter`、`state_codec`、`HCSNImage`、HCSN stem、`HCSNPatches`、`VideoAdapter`。全部逐字节匹配。三个原部署布局路径在活动目录404，实际相同字节从已发布 Copy5 原件目录及原 stem 路径取得；没有把相似源码当同一冻结版本。具体映射见 `DECODER_SOURCE_IDENTITY_READBACK.json`。

数值递推只接受成员自己的显式状态；图像 decoder 的输入是本成员最终 boundary/ready，视频 advance 使用本成员实际上一预测，adapter 拒绝外来 future/feedback。输出保存时 clone，另一成员的选择只影响预算准入，不改变数值输入。因此，对成功准入且固定确定性环境的计划：

1. 图像/视频成员输出不随另一成员 learned/persistence/absent 选择而改变。
2. 同一模式 k 帧计划的前 k 个输出等于4帧计划的前缀。
3. 两条完整轨迹足以构造 `3×(1+2×4)=27` 个计划的数值输出；成本和准入仍按各计划独立计算。

这些是条件下的程序递推恒等式，不要求图像和视频损失统计独立。损失必须按同一 capture 配对，保留协方差；不能把边际 law 相乘。共享可变 encoder、跨模态 attention、依执行顺序变化的 RNG、运行中编辑权重或反馈数值耦合都会破坏原证明前提。动态观察中途输出再选择的最优性，仍需要过滤信息下的 continuation law，而不是一次静态27目录选择。

前缀复用提供值得复用的成本削减设计，但“可复用一次生成的输出”不等于直接训练更快，也不构成任意大模型权重场的分解定理。

## 5. 对本轮 PFT 继续工作的具体约束

1. **参数与消费者绑定**：复用已有 immutable definition、witness、journal、pending/recovery 接口；本轮保存 Gaussian residual / convex logit 模型要另做数值 profile、原 parent 绑定、实际保存字节、成本和消费测试。源码接口同名不提供自动采用权。
2. **统计复用条件**：固定 parent、固定 gate、固定数据与目标时，原始 loss/gradient/Hessian 或经过证明的 sufficient statistics 才可加和。改变 parent 或 decoder 后不能沿用旧统计声称完成去中心化训练；跨节点通信一致性与物理多机成本必须各自测量。
3. **价值、梯度、权重分开验收**：QVI 的49维条件价值、Pair 的17项机械收益头和 PFT 的 learned readout 是不同对象。FBSDE 的 Y/Z 或 boundary value 不自动等于 dU/dθ，也不提供 θ 的唯一反解。
4. **严格数值界**：`STRICT_GRADIENT_STATIC_REVIEW_ZH.md` 单独给出本轮保存凸 logit B 的精确 Q24/dyadic 点积、160-bit 外舍入 exp、完整 softmax 分母与强凸目标差公式的静态审查。没有运行真实证书数据，不能抢先宣布已取得实际严格界。
5. **真实任务质量**：未来 collection 的资格、HIA 构建、owner恢复和保存模型数学性质都不能代替 untouched panel 的真实质量。新面板必须在唯一候选与保存门绑定之后读取；当前本任务的新 train-origin 留出仍为未读取。

交付的 source manifest 将全文、选段、结构字段和目录身份比较分别记录；所有失败、未执行、已暴露样本和旧上下文资格保留原义。当前没有依据声称全部 blocker 或任意模型的去中心化高效权重反解已经闭合。
