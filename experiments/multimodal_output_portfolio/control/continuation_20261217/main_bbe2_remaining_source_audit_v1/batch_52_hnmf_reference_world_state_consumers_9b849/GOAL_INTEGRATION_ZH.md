# B52：编码初值、实际 forward、递归 NDU 与 Hepta 消费者的具体连接

## 1. 本文能确定什么

现有代码已具备一个有限、真实四输出的研究生成过程，以及可计算的条件递归效用和伴随。生产侧也确实有模型请求、受控推理入口、稀疏状态 journal、绑定 checkpoint 与恢复。仍需补齐的是**这些具体数值算子、参数文件、公共信息状态与生产 action consumer 之间的版本化适配和正常运行证据**。源文件存在、名字包含 encoder/NDU/Bellman、规范验证通过，都不足以证明这条组合已接通。

生产源固定为 9b849ab60cb26677831b3fcac409317093e9585e / tree87bc796d1993c52fb13ebd1a45edd7b0cc446af2；研究组件逐个使用下文的 immutable Git blob。本文不把该冻结 bank 的8条训练菜单、F32路径或旧报告自动延伸到所有后继数据/全F64协调器。后继研究若另有版本，应以其自己的源码、INPUT和实际回执为准。

B52的50件源已全部可见完整阅读，681650 B /19255行，143完整段、2拒绝段零信用并由精确新段补全。为确认下表另外进行了20个上下文完整片段阅读；这些旧模块/研究组件贡献**零新增全仓路径信用**。完整原身份和片段字节针在 CROSS_CONTEXT_PINMAP.json。

## 2. 研究链：已有的真运算与各自输入

| 环节 | 已核代码和运算 | 不能由这段代码推出的事 |
| --- | --- | --- |
| 原媒体到基础特征 | worker_helpers.load_bank读取并解码四模态input/target，核固定媒体变换、input/embedding/forward-record字节联系，读取3072个F32作为4×768 embedding。 | 此函数明确encoder_forward_reexecuted=false、encoder_producer_authentication_established_here=false；字节联系不是基础encoder本轮forward、所有权认证或联合训练。 |
| 特征到初值 | NeuralMedia.initial逐模态768→4仿射+tanh+mask，再拼16维初值；参数确实在ParameterDict里。 | 这是可学习adapter，不等于已回传到bank上游基础encoder。初值支持Markov/HJB还需对未来转移和收益充分，否则要history/belief扩充。 |
| 实际输出与状态转移 | build_tree_text_memory本棵树调用initial；四个emission各调用head→emit→decode→feedback。c固定为本棵树新初值，文本head读c，其他head读h；首次输出的实际反馈进入advance。 | c不是缓存文本payload；重新计算adapter也不是重新执行基础encoder。不能把hard codec内部的常值反馈当作处处可微的真实codec。 |
| 动态选择 | policy从h、两项剩余预算编码、mask算5动作softmax(1.5 tanh(...))；legal_actions校验模态请求和完成状态；Hamilton整数law保证合法菜单的质量。 | policy名称不证明策略全局最优；参数固定也不意味着沿变化h的动作概率固定。概率控制的是下一次修订/STOP，并不是“最终只输出一种模态”。 |
| 联合输出组合 | initial已经生成4输出，每个叶保存4个payload_ids；一次动作替换一个模态，其他三个继承，最多两次修订。固定物理树76payload、9actor、73leaf、总count1024。 | 这不是每叶最多两种输出。该有限组合仍不是任意长度开放域大模型，也没有仅凭codec指标证明音画、图文语义一致。 |
| 净收益与递归NDU | 实际joint=sum(q)/8+min(q)/2；fee(depth)在终端扣一次后按ties-even转Q32。公共root/continuation key分组；组内归一化计算效用，组质量作为上层权重，包含STOP。 | 不能把各组平均后丢掉reach，也不能在内部重复扣fee。坏域或不支持的law明确unavailable，不剪裁、不丢样本求部分平均。 |
| 参数更新 | 基础模块确有autograd和参数复制更新、完整checkpoint序列化/加载；独立recursive_ndu_adjoint确有child/weight/logit/profile导数与DAG累加。 | 旧propose的目标是exponential soft proxy，且自身写actual_serialized_objective_gradient_claimed=false；伴随库不自动完成共享神经参数Jacobian收缩。新global NDU协调器必须单独核其实际接线、梯度菜单及原filter结果。 |

上述第一行来源 worker_helpers.py147–241，Git97481871a5e3907985dc8bc9cbfa88364450a4d8。初值、policy、head、advance与checkpoint见 neural_media_model.py79–156，Git281650ab9c84f747bf87d44b771c5837e12ae51b；其159–213、733–799保留soft proxy和旧propose的明确范围。实际树见 neural_media_tree.py35–160、364–474，Gitae8ae423f7811f6b896e9da2039fe07a426b9b0f。公共条件组、净收益和domain见 actual_ndu_assessment.py129–283，Git496220f29ebef58f818ae9a0331ce38c8f664295。

这里的“global”是固定cohort的公共信息条件组向根汇总，不是全部世界、任意输入分布或所有共享参数的已证最优。scalar joint payoff的条件方差反映其联合law的风险；它不等同于已经实现一个以独立资产回报协方差矩阵和可交易份额为状态的金融portfolio系统。

## 3. 递归 NDU 与训练梯度的准确接口

已核implicit profile为

`h(u)=9u/8+u³/64,quad U=h^{-1}(Σp_i x_i-(1/4)Σp_i(x_i-μ)²)`。

actual_ndu_assessment.inverse用固定80位整数网格的端点多项式比较包围根；每个组先用未归一化weights形成局部p，再把总质量送到上一层。零reach保留记录并跳过该条件值，根law要求完整质量1。代码明确old_fixed_catalog_global_upper_applies=false，因此不能将早期固定catalog的上界套在改变全θ及公共状态分组的新模型上。[actual_ndu_assessment.py177–283，同上Git]

recursive_ndu_adjoint.local_value对未归一化weight求导，除child导数外包含归一化law变化的影响；evaluate把DAG共享节点的全部使用累加。它也明确固定观察图、不能证明信息等价、不微分quantizer、不调用模型、共享θ仍需Jacobian contraction。它的binary64近似根与exact80包围器是不同用途；后者给验收界，前者服务可微参考，不能把二者身份或误差保证混同。[recursive_ndu_adjoint.py1–5、65–140、167–229，Git12d44ff17840810bf24348e1d89343cb5563cf9f]

若后继采用anchored smooth feedback，须在模型/训练profile里单独标明连续代理，并核对应VJP；不得宣称其identity derivative就是hard rounding/codec精确导数。B52没有执行任何新的梯度、候选搜索或科学验算，也没有将ROOT报告“运行normal但原filter拒绝”改写为可采用模型。

## 4. 生产侧已有入口，缺的是具体适配

| 真实源/入口 | 已实现的合同 | 对研究组合还缺的连接 |
| --- | --- | --- |
| hepta-neuron/runtime.rs::model_request | 从已校验tick取Q24 feature vector和generation/model/encoder/head/weights身份，要求输入维度、输出宽度。 | 827123 F32参数layout、F32 tanh adapter/flow与此Q24端口之间的明确数值实现/版本与driver。不能靠同名digest或维度猜一致。 |
| tick_with_inference_control / tick_reference_memory | 进入prepare_model→commit_prepared；有pending witness的原tick先reconcile。非test任意callback tick返回MissingFinalUseAuthorization。 | 真实模型port及其原有合法准入、action/output回执必须接上；不能把测试callback当生产通道，也不为模型接入放松FinalUse/owner/UNKNOWN边界。 |
| recover / canonical_checkpoint | anchored journal与independent witness恢复；发布绑定tuple且无pending witness的checkpoint。 | 这是稀疏运行状态和绑定记录；单凭该API不能证明Python完整参数文件、optimizer状态或新训练结果已经由实际consumer冷加载。 |
| hepta-ndu::evaluate_candidates_with_policy | 有AxisValue、utility/risk/resource/uncertainty、聚合规则、Pareto/标量化和advisory receipt。 | 上游必须产生与当前模型/公共信息/单位一致的ActionValue。authority-free recommendation不是外部动作执行。 |
| hepta-ndu::evaluate_recursive_utility | 明确scalar zero-noise有限路径：project(instant+discount×next)，Q32 ties-even算术，DENY_ALL回执。 | 这不是上节条件方差+三次隐式逆。应新增独立profile/版本适配，不悄改旧标量语义。 |
| hepta-bellman-operator::build_targets / train | 按已给定next_value构造reward+γ next_value，terminal continuation为0；train只是兼容别名。另有独立tabular fit/loaded接口。 | 目标构造不等于拟合当前全θ神经模型；导出tabular接口也不证明当前media checkpoint已转换、加载并在真实cell使用。 |
| B52 HNMF reference | MemoryEvent→特征→PPM稀疏召回/eligibility/modulator→提案→clone后继；真实参考算法。 | 其线性调制分数、PPM状态和塑性规则不是当前四输出global recursive NDU；registry仍标shadow migration、not_composed、productionImplementation=false。 |

入口的具体版本：runtime.rs Git2495a6f7ade8534c8a144e592d83171d78194311，185–205、298–346、354–397；hepta-ndu/lib.rs Git77b4d9f9e90c3753cfcc231222f067044e41d8fd，1–8、63–64、132–181；model.rs Gitaa09d1b00bd62f484f95a464f1523edb009fa9a2，30–112、159–182；recursive.rs Gite471d92e69c160f9f5c82727e1ce6b7a1be0ed2d，1、62–138；Bellman lib.rs Git84a4e816121e2534a000906ba3a2c56993284bf1，1–8、172–249。HNMF参考源23573cbdd50d4357d709764de458d3e18060a1f4全2076行；脚本705dd54756cb18bb45a7cee39ee6a8d28106cb24第325–344行直接保存前述composition边界。

## 5. 本批 Bellman 参考为何不能被当作统一生产求解器

qualification/wsp_homogeneous_hepta33_bridge_20261201不是空壳：full_bellman_public_qualification_draft/main.rs确实调用compile/evaluate，固定两组公开case，先落完整retention再断言；function_tree使用33个质量坐标加独立b、最多6tick，所有合法action的值作精确比较，费用须按child b缩放后pullback。bank9只是已声明law/表上的确定性预测，不是读取当前训练权重。[main Gitf734923c711c35f7cda2a4aa00204c6c3bf602e2；function_tree Git05c5a9ee496afda41fc5c9944c021ab6baacfdca；represent85 Git88d887ae6e4e3057eaeab08004d3cadade276ae6；本批全部完整读段见ledger]

它能作为其自有有限law的算法资格参考，不应被抹成“没有执行器”。但它的b缩放、线性terminal functional、literal64费用与当前四输出的条件variance/implicit inverse、真实codec公共分组、共享θ参数域不同。retention是惰性可核的wire记录，不是默认把任意保存结果重新激活的接口；预算/精度/来源/外部接受旗标均须保留。这条新审读只确认源码语义，没有新跑这些公开case。

## 6. 最小代码级剩余工作及可判定的正常回归

1. **固定数值模型port。** 在已有受控模型入口下增加明确版本的media model adapter：包含参数layout/shape/dtype、输入mask、decoder route、完整参数文件身份与实际加载。正常回归应以同一有限输入核fresh load与冷加载的初值、head、advance、全部输出字节/允许误差；拒绝缺块或混版本，而不重新初始化补齐。
2. **提供实际NDU action-value producer。** 把公共历史、完整legal law、STOP、组reach、终端fee和profile传到新增版本化evaluator，再送原action owner。正常回归核相同信息同策略、零reach、每层总质量、成本只扣一次、四输出继承关系，以及预算耗尽的原终态。MP1协议/argmax本身不能替代这个producer；此前B43已明确其只接收外部ActionValue。
3. **把根效用梯度收缩到共享参数。** 用完整可见的叶/权重/组质量梯度，对adapter、flow、head及允许变化的policy块做同一θ的VJP；保留hard与smooth代理版本。正常梯度合同不能只查单节点价值或只查头层，不得漏掉probability law和group mass。科学可用性仍由原训练/验证/资源filter决定，不以优化器返回或loss下降替代。
4. **端到端encoder目标须另接基础encoder。** 若只训练adapter，继续准确这样报告。若目标确实包含原媒体到基础encoder的训练，则需明确真实原媒体预处理/基础权重/运行driver、计算图、optimizer与恢复；输入bank的已存feature不能自动承担此项。
5. **把更一般portfolio控制明确成模型合同。** 当前max2修订与depth fee可作有限控制起点。要增加可变算力、token/帧长度、停止hazard或跨模态约束，须把资源余额与真实成本加入状态/动作转移、确认可行域，再定义同一效用和数据评价。理论中的偏好时间一致不能证明共享神经参数策略域具有逐节点独立选择性质。
6. **HIA按算子合同接入。** 可以承载类型、预算、整数action/精确比较以及显式forward/adjoint接口。B52没有验证全F32张量、tanh/softmax、codec、完整checkpoint或共享θ梯度已在HIA后端跑通；要给逐算子支持表、误差/舍入/预算合同和真实调用者回执。语言存在不等于后端具备这整套模型。

这些是有具体consumer与验收对象的最小连接，不要求放松权限、owner、lease、fence或UNKNOWN规则。B52不创建生产postimage、不运行项目/科学/测试/H、不移动ref；ROOT仍唯一实际launcher与发布者。

## 7. 证据范围与阅读索引

- B52新源码：SOURCE_IDENTITY_MANIFEST.json、SOURCE_READ_NOTES.json、COMPLETE_READ_LEDGER.json。
- 跨批/研究上下文：CROSS_CONTEXT_PINMAP.json，原始source全文正常Git取回；仅20个声明片段计可见交叉阅读，未把其余取回正文算新语义信用。
- 先前已完整接收的目标附录：B43_GOAL_INTEGRATION_ZH.md Git88000224068844965fc78577c296f2839c7e0ddd，本批重读13–53行；其既有MP1/SharedEncoder/IdentityEncoder边界仍属那份固定证据，不虚构新增现场运行。
- 本批只有静态结论和独立元数据验收；formal覆盖仍B36的1793/1795，候选2593/2593待ROOT接收。全仓10043个固定路径尚未计入本累计覆盖，不能报告“全仓审完/所有blocker已闭合”。
