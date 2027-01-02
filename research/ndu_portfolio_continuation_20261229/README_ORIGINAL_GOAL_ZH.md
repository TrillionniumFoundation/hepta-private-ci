# 原始目标与当前证据：HCSN 的全模态 NDU 训练和推理

## 1. 结论与审计覆盖

**encoder→初始状态→多路 forward generation→递归全局 NDU 控制，在明确条件下可以成为训练和推理框架；当前已经闭合若干有限数学及执行环节，尚未形成经过完整验证的全模态 foundation model。** 不能把一个选择器、少量生成算子或求根资格当成整体模型能力已经成立。

本轮基线做过 **56,534 路径的全仓树级盘点**，没有完成全分支、全部历史归档的逐行审计。针对固定提交 00b776 的当前 Rust 调用链，完整枚举/读取 hepta-neuron/src 与 hepta-ndu/src 的 **166 份非测试源文件（113+53）**，关键 Cell/kernel/owner/journal/evaluator 另作逐函数审阅。这证明当前接口事实，不能替代实际调用资格：现役 Cell 仍按校准、预算和 activation 选择；相关全局/递归 generation solver 尚未接进该选择路径。

2027-01-02 的[实际方向与目录归约更新](RESEARCH_DELTA_20270102_288D085A_ZH.md)汇总原 fullfit、四个 OOF 输出、Copy5 裁剪和原视频 V2 的不同证据；下文按对应合同更新，不把一次局部执行等同于整个目标。

## 2. 原始架构应怎样精确定义

初始已知输入 x 可以包含文字、声音、图像和视频。encoder 产生内容记忆 C、初始隐状态 z0；推理状态还应包含已生成前缀、读取指针、剩余预算、时间、pending/receipt、模型版本及合法观测。HCSN/Hepta Neuron/Cell 承担状态演化、候选控制和输出；全局控制器选择模态、计算深度、生成器、继续/停止和资源分配。

若 E_t+C 每步只读取初始已知内容，扩充初态为 (C,z0,pointer) 后仍是自主演化，仍符合 encoder→初值思路；这没有证明一个短 latent 足以保留全部任务信息。未知 future 与完成后才得到的 receipt 必须按实际时钟进入观测。checkpoint 为复现保留 PRNG 状态，也不意味着控制器获得未来随机噪声的观测权。

完整训练至少需要三类对象：生成模型给出各模态状态与输出；条件 law/critic 估计同一可见信息下、不同动作的联合后继回报；策略在合法动作和预算内选择。三者的模型版本、训练分割和误差要共同绑定。把真实轨迹换成一个不随内容更新的 loss 表，只能得到该有限表上的控制结论。

任务 manifest 应事先固定质量定义、必要输出、缺帧/未完成惩罚、费用及约束。多模态风险应描述**同一合法 context 下后继结果的不确定性**；把不同任务/模态的 loss 混成一批所得 variance，不自动等于这种条件风险。

## 3. 有限问题、连续极限与 Merton 类比

取 h>0、rho>lambda≥0、beta≥0。先在完整可达净值域上验证 continuation utility 的坐标单调性；在此资格下，固定槽最优递推可写为

\[
V_N=g_\theta,\quad
V_k(s)=\max_{a\in A(s,b)}
H_{h_k}^{-1}\{\Phi_{\beta,p(\cdot\mid s,a)}
[V_{k+1}(S')-\kappa]-h_kc\},
\]
\[
H_h(u)=(1+h\rho)u+h\lambda\log\cosh u,\qquad
\Phi_\beta(Y)=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1).
\]

必须同时指定费用、约束、终止、信息树和条件 law。随机持续时间、pending 中的未完成观察、完成后的 receipt 不能仅靠合并平均费用处理。在合法信息、可行性和 continuation 单调性条件下，这个递推与所声明模型的动态最优选择相容；每步重新最大化一个静态批次分数不能替代它。若不满足单调性，逐节点只保留最大 continuation value 可能丢掉根节点真正偏好的策略。有限信息树仍可保留完整可达 continuation 集合，按动作和各 child 可行集合的笛卡尔积递推，再在根节点取最大值；其集合规模、信息约束、共享状态耦合与实际规划费用必须另外处理。这时根节点的全局最优首先是承诺策略最优，不能自动推出每个后继重新最大化自身标量 NDU 仍会执行同一计划。执行中若保留根偏好，应把根目标上下文、剩余承诺及兼容约束纳入重规划状态，并证明替换子策略保持原目标。

例如 Euler jump law 中，事件概率 hq、净增量 \(\Delta_e=V_j-V_i-\kappa_e\)，原 unscaled 风险在合适正则条件下给

\[
0=\partial_tV+\sup_a\{\sum_eq_e\Delta_e
-\tfrac{\beta}{2}\sum_eq_e\Delta_e^2-c-\rho V-\lambda\log\cosh V\}.
\]

这是明确缩放的极限，不是任意 NDU 都有同一个 HJB。有限步还需单调性和不变域；若节点值在 [-M,0]、fee≤κmax，β(M+κmax)≤1 是一种充分资格，不能只检查节点域而忽略净 atom。

Merton 的可用类比是“状态、条件随机转移、资源配置、跨期效用与最优控制”。其经典闭式解依赖特定财富动力学、齐次偏好、连续控制及约束；多模态生成具有离散动作、语义状态、非线性 decoder、不同信息时钟和未知条件分布，不能直接套资产比例公式。先落实有限可审计模型，再以已证明条件扩展，才有可验证路径。

## 4. 已经真正运行的控制与恢复

[R4 实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/91ac25c66dd8f39c407775ffab440ae848431179)包含两项正常请求和一个独立进程恢复：真实四成员 JointOwner/JointForward、预算、原子状态、outbox 与重放全部参与；实际输出为图像和视频，共 30 次神经根调用、156,864 字节。没有训练、未来 target 读取或 terminal 质量评分。

两请求虽内容不同，但同属 cell0，支持数 10/11 的差别来自训练 capture 自排除；均选 image1_video4。它没有证明跨 cell 动作改变或 generated-output feedback。崩溃点在 slot0 提交后、尚无输出；丢失的两次逐次 paid-read 耗时仍是未知。

[九根实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ff7a0dc462821bdfc168728f29168cc189846fab)在原经验支持、价格及目录下利用严格支配，保留所选八槽再加 setup 一根。四例 generation 值与旧结果完全相同，完整预算净 NDU 增益约 1.99784e-6，来自已计费求根工作减少。120 项是离线预算有理检查；实际为 38 根及另 36 次诊断 H，没有新神经调用。该离线 response 仍无 owner commit 权。singleton cell 的训练请求自排除后支持为空，明确拒绝，不能写成 21 个训练条件全部通过。

[R5 原冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/637c3b70f703058baa67514f387014019e4c2fab)的科学任务现已实际完成：17/17原输入恢复，原请求和预算下完成27逆根、30神经调用及输出后的slot1崩溃恢复，训练更新为零。[后续执行与跨仓原件](R5_EXECUTION_CROSS_REPOSITORY_UPDATE_20270102_E789_ZH.md)保留全部身份、成本和功能范围。witness仍保留初次完整合法bank校验的来源链；本次完成没有把它升级为子集对全库的独立认证。

[原 Copy5 执行复用审计](content_conditional_control_20270101/copy_catalog_20270101/existing_copy5_audit/REUSE_AND_DELTA_AUDIT_ZH.md)已独立核对 243 项，覆盖正常执行、已提交前缀恢复和计费失败；已有 native、真实工厂、owner 与输出，不再以新草稿替代这些完成件。新[可选前缀门实际结果](content_conditional_control_20270101/copy_catalog_20270101/optional_prefix_gate_v1/ACTUAL_READOUT_ZH.md)完成 22 个预声明案例，在原十 atom law 上以四条严格有理 margin 将 Copy5 进一步归约到 copy_video4；门失败保留旧五路，旧来源/覆盖失配则拒绝。此次 0 模型/native/owner/逆解，单计划 native、全成本和新 owner 接线分别待实际资格。

[未来任务原输入恢复](content_conditional_control_20270101/video_future_recovery_20270102/ACTUAL_READOUT_ZH.md)已经实际完成：固定34 captures的136个第4–7帧，经原RGB32处理得到train/validation/test三份FUTURE，共417,792字节，全部长度和原SHA256完全匹配。数据成员、顺序和136个帧块另经独立读回；此次未运行模型或质量评分。Task B可据此进入新27路任务、真实persistence输出、配对未来law与费用资格；旧known-frame3任务的零copy误差不能移用。

## 5. 全局组合最优与模型能力训练是两件相连的事

固定节点参数、只改变后继得分时，单层 \(U=H^{-1}(\Phi_\beta)\) 的 argmax 与 \(\Phi_\beta\) 相同，且 \(\nabla U=\nabla\Phi_\beta/H'(U)\)。若更新再乘 H'，rho/lambda 在该方向中消去。因此单层 scalar loss 的“神经效用”命名不能证明已经训练了跨期生成控制。

真正动态训练须沿完整状态轨迹和条件后继律求导，纳入上游 encoder/decoder、模型版本、观察和计算费用。mean/NDU 之外的逐模态保留门、validation 保留门或最低质量要求会改变可行域，必须明示；它们不自动保证原目标或测试质量提高。

廉价基线还会造成真实平台区：若各模型策略都比固定基线差至少 κ，且统一 L-Lipschitz，则在假设邻域与半径 κ/L 的交集内，最优组合值保持为基线常数。局部模型已经改善，组合选择仍可不变；只接受即时全局值严格增长可能阻止能力积累。实际 floor 终值需额外计量化误差，不能直接套光滑 Lipschitz 结论。[平台区与递归误差证明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/00b776c041b6861273df65d41462869a76b9d17e)

文本语义、音频可懂度、图像内容、视频时序一致性及跨模态对应，最终都需要与真实任务一致的评分或约束和独立评价。现有小图像/短视频重构、有限 MSE 及控制器功能门，不能证明这些能力已覆盖，也不能把严格求根精度当作语义质量。

可分别产生有完整成本记录的拟合/权重候选，再按预先声明的任务与保留门验收；若研究本身也由一个全局 NDU 管理，应把未来任务分布、候选成功概率、随机耗时、失败回滚与研究费用放进扩充状态。不能把研究动作视为免费。

最新 HCSN 有界终端投影的实际结果进一步暴露了判别缺口：[run 53254910938](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53254910938) 在原 768 条轨迹上把正确数从 637 提到 643，但新冻结 192 条从 150 降到 148，两条 static 轨迹回退；该版本未采用。62,465 次原生产者调用支持这个有限结果。聚合扰动门通过，没有推出新轨迹分类保持；这批新样本已被观察，不能在修改候选后继续称作未见验证。下一步需要改善合法观测下的 belief、判别和 continuation 目标，而不是继续把数值算子资格等同于模型泛化。

之后因果 belief 加局部记忆的另一固定版本已产生[实际正结果及本轮原件读回](hcsn_progress_readback_20270101/CAUSAL_BELIEF_ACTUAL_AUDIT_ZH.md)：原 768 条 637→643，新 pairs512..543 的 192 条 153→156，0 回退。它使用预给三族生成律的六状态 Bayes 和两条旧有监督轨迹记忆；新面板未命中记忆球，有限改善发生在其外的 Bayes 一致分支。旧 pairs384..415 的 150→148 失败保留，两批样本不同，不能写成 148→156。原件明确 full_model_FP32、device_or_HIA_qualified 和 live_adopted 均为 false；收益未外推到全模态任务或未知 law。

并行 HCSN 的 [Colab V3 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/78af6c81eb56cdc490f812f20d49975697a5cc0a)表明优先云资源确实有实际执行：398 项 helper 检查通过，连续包围 panel 在约 120 秒 CPU 后以 SIGKILL 结束，保存了 1,368/2,584 个 cell、18/34 段及 9/17 块，最终风险区间未产生。接近 CPU 上限是回执支持的解释，不能写成已取得独立内核终止原因。全部已产原件保全；该未完成 panel 与本轮已完成的离散链资格属于不同范围。

V3 未完成记录继续保留。后续[连续反馈 V4 与当前 HCSN 审计](../hcsn/CURRENT_AUDIT_20270102_ZH.md)已有固定单 Cell 的完整 2,584 格包络，风险上界约 0.32432，低于 0.35 门；森林预算 V5 另有 2,110 项检查及独立远端运行。它们分别资格化指定反馈和有限预算问题，多 Cell、部分观测、真实内容收益与端侧采用仍按各自接口推进。

## 6. 为什么当前反馈可能不改变动作，下一种候选是什么

原 21-row bank 支持与原价格下存在目录支配；仅重新加权这些 atoms，未必能使另一个后缀获胜。119 个历史 validation 窗口的精确分析也表明，在声明的共同 cadence 和费用合同下，廉价 copy 可支配较昂贵生成路线。这是特定支持/费用的结果，不是未知真实分布的普遍定理；这些历史 validation 也不能重称新 holdout。[记录数据与成本证明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/01fd7690d2efc2bbdd372d13cb911c2aa9fc866b)

较有意义的新目录是已有 copy_last 与 clipped_constant_velocity 的整段路由，摆脱“同一前缀多做几步”的嵌套关系。只有从合法 train 数据估计配对未来残差/回报及协方差，才有依据选择；past motion 大不等于 CV 更好。已有合法输入结构的交叉例是合成证明，没有真实 feedback 收益。

若逐槽费用、时钟、终前信息完全共同，严格递增的 H 复合使 route 排序归约为原 Phi 排序；新有理比较原语不必为全部 route 求根。总费用相等却收费时点不同，不满足该定理。真实算子成本、条件校准和 owner 资格仍需补齐。[同费用精确比较](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/48bfa1eef76b2f5717d80290bd9580c688ab91e8)

## 7. Native 语义修复、完整 JVP 与 HIA

native 使用 \(\beta\delta(\sqrt{1+v/\delta}-1)\)，原目标使用 \(\beta(\sqrt{1+v}-1)\)。保持 utility 单位与一般非退化 law 时，严格映射为

\[
\delta'=1,\quad\rho'=h\rho,\quad\lambda'=h\lambda,\quad
\beta'=\beta,\quad r'=-hc.
\]

物理 h 仍进入 Euler 概率与 horizon。旧 graph 缺逐 mark fee 字段，另有 count、共享 profile、tick 和 B≤4 的区间接口限制。F64 独立舍入的概率质量不一定恰为 1；TV 只比较正规化 law，不能吞掉 mass/arithmetic 误差。[映射](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/909a431d13d597e5a6c3a880148f8ea487484cf2)；[独立算术读回](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/eac704da28717abf2f4b39d14d8f9a204558ed3f)

完整 unscaled JVP 的数学链包含 h/rho/lambda/beta/c、正规化概率、rate、fee 和多时期价值。v1 的五组有限样例曾通过，实际 180 根；后续独审发现三个错误接受反例，原件和失败记录完整保留。新 v2 对输入 F64 words 使用精确有理矩、稳定方程和独立向外误差门，已真实完成 15 次根尝试：13 次接受、2 次按预声明条件数值拒绝（一个根超出 F64，另一个固定精度下的导数包围未收敛）；另 9 个非法输入在求根前拒绝。三个旧反例与独立严格参考包围比较均通过，原五组的 40 个已保存差分比较仍通过，未重跑 170 个参考逆解。根代理已独立读回 6 份源身份、13 个接受节点的有理误差不等式和全部工作计数；新增模型/native/HIA/owner 调用均为 0。

v2 冻结为 `c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831`，实际结果 SHA256 为 `b0df885406bcf9cc776b3d53283a1c4e3e42a32061d175833e8cc2d34f0f2bfa`。v2 接受区间针对每个节点当次给定的 F64 输入。随后冻结 `62ddb740…` 的整链扩展已真实完成：三期两状态链直接传播 child value/tangent 区间，8 次节点包围中 7 次接受、1 次预声明宽输入拒绝；10 次 law 构造、8 次 H 守门、7 次 JVP 守门，0 新点 proposal、参考逆解或模型调用。该固定策略链根值误差上界约 2.2484e-16、JVP 约 1.7933e-17；两份独立读回核了跨层连接和原工作账。[整链实现与实际原件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9f2f2da659b5e430ff4cc7eba5b40f966ff7f154) 已发布。这关闭的是该固定策略夹具的整链误差资格，还没有运行真实模型的最优策略训练。完整源码、旧版失败与原件已[推入仓库](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7793fef9df928a396c66a1069e90c6e85d68b4f3)，[复核命令](content_conditional_control_20270101/unscaled_full_jvp_20270101/README.md)可只读验证封存结果。

完整有限策略集合 `16da8b16…` 已[真实完成五例](content_conditional_control_20270101/finite_policy_frontier_20270101/ACTUAL_READOUT_ZH.md)：20 个组合、2 个共享 key 冲突提前拒绝、18 个点提议与 18 个完整区间包围。非单调例选择局部较低 continuation，微小 gap 例在两个 F64 proposal 同为 -0.5 时仍按真实 2^-56 差选择 A；重复 marks 保持同一 child 决策和各自费用。五例 H=2u、0 提议二分迭代、0 模型调用；根端与独立理论读回均通过。该资格限于固定根目标的有限预承诺策略集合。另四个[根目标上下文精确例](optimal_policy_derivatives_20270101/root_objective_context/ROOT_OBJECTIVE_CONTEXT_REPLANNING_ZH.md)核明祖先/兄弟/共享费用导数，完整例为 23/144，child-only 为 1/24。

HIA 有用的角色是把动作、资源、观察、提交、恢复和执行回执变成明确协议。它不能替代条件 law 或凭语言本身产生 NDU 最优性。现 HIA 数值分支不自动等价于本 unscaled 目标；manifest/verify 或真实调用必须有独立成功证据。Cell 的 committed witnessed_checkpoint 可提供真实只读快照，但 digest 不等于 owner 认证和持续 freshness。新 advisory binder 保持 DENY_ALL；合成元数据检查不代表已调用真实 Cell→solver。[Cell v2 已发布](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e8696780039a2e15dbb26ac5eea307be3b4f717c)：20 项真实功能检查覆盖动作/报价绑定、快照和不可变输入，仍为 advisory，不授予提交权。

## 8. 真正的 output portfolio 与执行准备

随机挑选一个完整输出与同时交付多个输出具有不同的条件律。前者的混合方差含动作间均值方差；后者若支持固定任务评分下的线性贡献 Y=wᵀR，则风险为 wᵀΣw。在条件联合律固定、费用确实可线性计量、可行集合凸的子问题中，组合目标是凹函数，可以使用 KKT 条件及严格全局值差上界。两个完整生成器同时运行的费用不能因输出贡献各乘 1/2 而减半。固定策略的 JVP 也不能直接称为最优策略的导数。新增[最优分支证明与 8 个实际精确例](optimal_policy_derivatives_20270101/OPTIMAL_RECURSIVE_DIRECTIONAL_DERIVATIVES_ZH.md)给出有限完整策略 max 的方向导数、非单调域的集合值替代和根上剪枝条件。根动作唯一仍可能因 child tie 不可微；F64 同点也可能掩盖真实严格 gap。只有精确 active 集才可取方向导数 max；仅知道可能 active 集时应返回保守 hull。8 例未运行生产策略优化器，0 NDU 数值逆解、0 模型调用。新证明和 12 个精确有限算术检查分别记录于 [联合输出组合补充](joint_output_portfolio_20270101/JOINT_OUTPUT_PORTFOLIO_ZH.md)；0 新 NDU 根、0 模型调用。真实跨模态配对律、可交付配比及非线性语义评分仍要由实际任务给定。

解析语音读出的 14 份原始输入已全部恢复，共 3,248,049 字节，逐件通过原 SHA256、长度与 CRC 校验；没有替换权重，没有解码 Tensor 或训练。恢复利用已保存 Git checkpoint 的 42 个原始页及有界 ZIP 输入区域，未重建整个历史结果归档。[早期原输入恢复账](content_conditional_control_20270101/implementation_r5/exact_input_recovery_20270101/EXACT_INPUT_RECOVERY_V1_ZH.md)保留当时R5已恢复6/17件、尚缺11件的历史截点。后续已找回其余533,912字节，17/17件全部匹配原pin，原科学执行已经完成；实际结果与完整原件见[R5跨仓更新](R5_EXECUTION_CROSS_REPOSITORY_UPDATE_20270102_E789_ZH.md)。

语音解析读出已完成唯一一次真实执行，科学源仍为 `9915839…`，实际本地包装冻结为 `2c5a7769…`。Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5；36 源、14 输入和包装在执行前后保持相同。监督阶段实际约 19.028 秒，72 个 B8 模型前向批次、512 个缓存 head 行、180 个 65 维线性解、0 BP，518 条事件；326 次采样的最高合计 RSS 为 368,762,880 字节，完整进程树已回收。它是观测 RSS，不是 cgroup 硬限或连续峰值。

**实际选中 silence，候选功能验收通过、没有 rollback，但语音开发 MSE 没有优于 silence。** 选择文件在 test 读取前固定，结果及失败边界全部保留，生产采用为 false。这关闭了这次冻结科学的“没有真实执行”缺口，尚未关闭语音内容能力问题。不能因零输出在当前 MSE 和共同 NDU 比较中胜出，就声称完成语音训练或全模态 foundation model。

[原始结果、执行包装与独立读回](speech_analytic_readout_actual_20270101/README_ZH.md)及[失败诊断](speech_analytic_readout_actual_20270101/READOUT_DIAGNOSIS_ZH.md)已发布。四个 ridge 都改善 train MSE，但 validation MSE 分别为 silence 的约 67.804、6.126、1.354、1.000054 倍；180 个方程均通过原残差门。train 静音能量为 validation 的约 16.08 倍，64 行样本拟合 65 个增广系数且跨 speaker，支持读出泛化失败的诊断，不能推出真实条件均值必为零。这里 MAC/时间属于工作账及硬限，common_value 没有扣除候选相关计算费，因此本轮不等同于动态成本组合优化。随后固定 rank 8 并在四个原训练 speaker 内分组选择的候选现已实际完成，旧 validation/test 继续作为已暴露开发数据。

**rank8 实际仍选择 silence。** 冻结 `e4701ca5…` 的四折 OOF 选择 λ=1000；四个候选的 OOF 均值都未胜过静音。full-refit train MSE 为 0.0049277569034791874，低于静音 0.004929705529560645；validation 为 0.0003065081519211146，高于静音 0.00030650454992974256，劣化约为原容差的 1747.44 倍。最大 PCA 重构残差 7.24e-15、正规方程残差 1.51e-16，相关数值门通过。失败保留了明确的拟合收益与泛化缺口，不能推出真实条件均值恒为零。

本次实际 72 个 B8 前向、5 次 PCA、589 个 9 维分组求解、17 次参数折回、384 个缓存 head 行、15 个 NDU 根/1200 二分步、608744768 声明 dense MAC、0 BP。科学进程 9.9293 秒、外层命令 13.7359 秒、整树 ECHILD 回收；峰值观察 RSS 358850560 B。原 42 源、14 输入、8 件 wrapper 前后身份一致。独立只读审阅完成 2218 项检查，CV seal 1204 先于 validation 1303，最终 seal 1343 先于 test 1344；未采用 rank8，故没有其 test 预测。实际原件、监督投影和失败诊断见 [rank8 读出](speech_speakerfold_rank8_20270101/actual/ACTUAL_READOUT_ZH.md)与[独审](speech_speakerfold_rank8_20270101/actual/RANK8_INDEPENDENT_READOUT_ZH.md)。

云资源仍优先通过 HeptaRuntime 接入。本轮既有 Colab 环境探测返回的 Python/Torch/NumPy 与冻结组合不一致；后续只读入口发现请求已实际发出，但正常读回返回原 deadline 超时，终态未知，未重放。完成这次科学使用的是恢复后逐项匹配的本地 3.12.3 / 2.9.1+cpu / 2.3.5 环境，不写成云 GPU 执行。

### 8.1 直接优化原 NDU 的下一连接

仓内 WSP 已证明仿射输出 SOCP、固定概率盒域的锐单调条件，以及保留真实 tanh 和原 MSE 的凸编辑域。[既有结果与接续说明](RESEARCH_CONTINUITY_ZH.md)绑定原稿和当前用途。本轮新增的是同一 hidden 上多末层组合的真实数据、一次末层折回、费用与最优差界合同，而非重复提出这些定理。

在同一冻结 hidden 上令 W(w)=Σw_kW_k、b(w)=Σw_kb_k，并将训练 logits 约束在既有 tanh 平方损失凸域内，原固定经验 NDU 的 argmax 等于相应凹 F 的 argmax。固定 image atoms 仍进入共同均值、方差和边际权重；不能删除它们后继续称为原共同目标。候选可以由低维浮点方法提出，再用真实梯度包围及线性上界核验指定域内的最优差，最后合成一个实际末层。[完整合同](content_conditional_control_20270101/theory/FROZEN_HEAD_CONVEX_NDU_CONTRACT_ZH.md)给出原参数、mask、slab、误差、成本和失效条件。

历史 Torch 图像 atoms 的 44 个初始参数、原输入及行序身份已对齐，仍需闭合 Torch 与后续 NumPy 的归约误差桥；不能把旧 atoms 直接替代 e470 未单独保存的原 image atoms。本轮已恢复最小图像输入；[HeptaRuntime Colab 导入探针](image_law_reconstruction_20270102/import_probe_v2/README_ZH.md)实际完成并释放，四份输入与22个参数张量身份核对通过。实际环境为 Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6；本次0模型构造、前向、loss及逆根，producer数值同一性仍待后续实验。实际 speech 输入为 signed PCM 和有序帧，经 64→32 每帧映射、HCSN 末状态和 hidden64；当前证据未把失败归因于相位或符号丢失。

[fullfit 精确方向实际](content_conditional_control_20270101/frozen_head_direction_stdlib_20270102/actual_local_v2/)已完成原输出/权重整数点积与 45 项独立检查；image 支持 [-4,0] 下方向严格正，但 α=1 仍是原 validation 已拒绝的同一 fullfit 头。[四个 OOF 输出的实际结果](content_conditional_control_20270101/oof_output_portfolio_20270102/actual_v1/RESULT.json)则给出四个严格负方向；[独立读回](content_conditional_control_20270101/oof_output_portfolio_20270102/independent_readback/v3/INDEPENDENT_READBACK.json)81 项通过，当前聚合 256 行、连同两个保留失败共 320 行，没有重跑模型或原点积。结合[输出组合凹性](content_conditional_control_20270101/oof_output_portfolio_20270102/OUTPUT_PORTFOLIO_CONCAVITY_ZH.md)，零输出是该四输出非负 simplex 的唯一全局最优。下一有限步任务改变为有号输出族，预先固定方向、步长与验收下界；它仍须实际执行误差、PCM 量化与新独立任务证据，不能作为未见泛化结果。
[聚焦 CI 原件与读回](cell_global_ndu_interface_20270101/focused_ci_20270101/README_ZH.md) 已发布：实际 [run 53258012931](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53258012931) 编译固定源码 `ac39908cc18c1528bc5f0b4978985f01f1593f58`，32 个指定 Cell 和 5 个 NDU identity 测试全部通过，0 重试；原 candidate/workspace/lock/source-policy、Clippy 与 Neuron 格式门全部通过。24 个原 artifact 成员、10 对执行记录/日志和精确测试名称均经独立只读核验。首次 run 53256122657 在检出全部分支/标签历史时超时，0 Rust 测试；修复为完整工作树和固定源码/直接父提交的 depth-2 检出后取得上述成功。它仍只资格化固定源码的聚焦范围，不覆盖全仓、反向消费者、HIA 原生或全局 generation solver 接线。

其他 Cell 研究新增了含费用 ACT 的逐结果保持投影及独立 profile 启动检查，分别有其有限验证。[当前材料](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/91c360607c06b196e1c60646db7da779e5eb439a) 的 ACT 参考验证包含 225 组区间、2,025 条投影记录与 12 项非法输入拒绝；其原始计数不并入本轮 NDU 实验。固定模型中的逐路径退化预算不等于正收益，也不自动解决策略改变转移后的反事实比较；profile 的精确重试修复不自动补齐 F2 完整原件绑定。后续 [F2 真实研究消费者](../cell_system_review_20261231/composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md)已实际绑定 18 件完整原产物并完成采用、历史重试、撤回和三个进程冷读；该范围为 qualified_research，新增独立样本、训练和 HIA 调用仍为 0。

## 9. 闭合范围与仍开放的工作

| 环节 | 已闭合的有限范围 | 仍开放 |
| --- | --- | --- |
| 审计 | 树级盘点；166 源当前调用链 | 全分支/历史逐行覆盖；实际全局接线 |
| NDU 数学 | 有限递推、域/费用/时钟、支配与误差 | 真实同 context 条件律与动态反馈校准 |
| 控制执行 | R4与R5实际owner/生成及输出前后恢复均有原件 | 同一新任务的质量、条件law与生产采用 |
| 选择效率 | 九根实际等值；原 Copy15→Copy5 执行复用；新 Copy5→单路的 22 例有理门 | 单计划 native 实测、host 证明定价、新非链式目录收益与生产采用 |
| 模型训练与微分 | 平台区；v2 旧反例修复；固定策略整链区间传播；最优分支 8 例；有限完整策略实现 5 例；根上下文 4 例 | 真实模型轨迹的端到端训练、无限/大规模策略与全模态独立质量证据 |
| 本轮解析语音读出 | 原 ridge/rank8 实际与 2218 项独审；fullfit 正方向及 45 项读回；OOF 四负方向及 81 项读回；指定非负域零组合唯一最优 | 有号有限步与真实输出桥、紧 image 算术绑定、可交付内容收益及新的独立质量证据 |
| HIA/Cell | 可复用快照接口；advisory 合同；固定源码实际 32+5 测试通过 | 全局 solver 的真实 Cell/owner 接线、全成本和新模型资格 |

后续推进应保留每一项的源、数据、费用、信息时钟和失败状态；优先完成已冻结资格，再取得真实配对条件证据、形成非支配候选，并把完整微分接到真实模型轨迹。当前不能宣称全模态模型完成、所有 blocker 闭合，或仅凭这些回执证明已连续运行了某个指定时长。
