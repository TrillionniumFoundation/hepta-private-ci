# HCSN 组合干细胞的架构决策

日期：2027-01-01，America/New_York。此文区分已实现部件、架构建议与未闭合能力。推荐保留输入条件化的双状态 HCSNStem 主干，以局部联合 belief、不衰减事实/程序记忆、类型化读出和既有 Cell owner 组成基座。它是依据现有证据选择的工程路线，尚未证明在开放任务上全局最优。


## 审计范围与当前入口

固定基线的目录清点覆盖41个可见仓库HEAD、207个HCSN模块目录及4768个文件；research元数据另有固定提交下32,469个blob路径和6,529棵含根树的完整枚举。元数据枚举不计作源文件内容审阅。随后152个模块报告内容审阅，加上[b803的55模块入口补审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b803dc5da5fe0bb6ce53404b8d6ba08784d38af9/research/hcsn/audit_fbsde_20270101_ee51/source_supplement_55/MODULE_PROGRESS_SUPPLEMENT_55_ZH.md)，构成207模块的分层入口覆盖。后者读55个主要入口及12个相关旧报告，共67文件527010字节，没有新科学运行或完整历史归档重验。根代理核对范围与综合结论，没有独立重读全部55个源文件。旧55目录UNKNOWN记录保留为当时状态，不能继续用作当前未读计数。

并行仓库仍在推进；本文的结论与表格绑定所列固定版本，不把设备历史结果或其它线程的候选当作本轮新产物。

## 共享主干的选择与约束

采用现有 `tools/hcsn/direct_stem_20261227/upstream/model.py::HCSNStem` 作为共享连续主干候选，保留每层 boundary/ready 两份状态。输入为有合同的事件/潜变量，输出由角色规定；下一词预测只是可选包装。Pair 负责需要相关性的局部回路，不替代整个感知和表示主干。

冻结输入驱动下的三角仿射映射为 `b_next=d_b*b+g*ready+r_b`、`ready_next=d_a*ready+r_a`。映射复合有结合性，现有实现支持顺序或并行 scan；成立条件是同层速率只依赖该层输入。把前一 boundary 的反馈加回后，不能继续沿用该精确 scan。

逐层仍有 drive/time/gate/out 四个 D×D 稠密矩阵；单步主体 O(LD²)，核心状态为 2LD 个标量。现有 portable parallel scan 为 O(T log T) work、O(log T) depth，并非已融合硬件核。额外模态状态、Pair、事实、日志和设备峰值内存另计。主干 time_pre 决定的是模型时间单位内的有界 duration，不是未经标定的物理秒；可编辑的 model-time 头不能延长外部 deadline。

[共享主干及资源公式](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bf1a28e55f85c57cb66e2a0e67466d51baaa8568/tools/hcsn/direct_stem_20261227/upstream)；[直接构造程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf1a28e55f85c57cb66e2a0e67466d51baaa8568/tools/hcsn/direct_stem_20261227/program.py)。

### 复用已有的大张量、角色与应用能力

Grounded 分支曾实际写入和读回 100,824,092 / 503,687,196 / 996,692,508 个 F32 参数，三档共约6.4GB、784个张量。六份共享构建源与固定主线逐字节一致，无需重造。DCT、时间表与置换的展开不自动产生同数量独立知识；原七个四维 probe 也不是已校准的七种智能能力。

既有离线浏览器在23个已知页面×6个新种子完成138/138，整数直接控制也为138/138；1263系数提取头可复现该有限行动能力。已有私有 xcalc、七角色 owner 提交、语言头切换和冷恢复也应复用。原记录的长延迟遗忘、跨域劣化、故障失败及同源验证误差继续保留，不能拼成一份全能模型。

[分支复核](DIRECT_STEM_BRANCH_REVIEW_ZH.md)、[六份共享源身份](DIRECT_STEM_MAIN_SHARED_SOURCE.json)、[分支内容身份](DIRECT_STEM_BRANCH_IDENTITIES.json)。历史成果与本轮新增直接编辑、clone/value 及消费者修复分别记账。

## 基座状态

状态可写成 S=(b,z,f,g,a,N,r,t,n)，其中b是需要保留相关性的联合后验，z是连续多尺度状态，f是持久事实，g是目标/程序状态，a是物理不应期年龄，N是任务成本所需的各细胞计数，r是资源与动作回执状态，t是物理时钟，n是事件序号。动作时钟另设，不把事件数当物理时间。各项应按任务的充分状态需求取用，并非每个部件当前都实现了这个总状态。

已知生成元的连续预测和观测校正分别为 b_minus=b exp(Q dt)，b_plus=normalize(b_minus * likelihood)。未知且跨路径共享的速率必须进入联合后验；逐步重混合成相同先验会改变路径律。事实和目标通过显式事件改变，不应随连续核自然衰减。

Pair当前使用已知快慢C4生成元、16维联合概率与持久目标位，已经有实际Rust P32实现。HIA Phase路径和新对象ProgramCell整数路径各有独立ABI/产物身份，不能因为开启同名feature就视为同一后端。

累计成本依赖各细胞计数时，不能只保存总资源。例如交叉势J N1 N2中，(N1,N2)=(2,0)与(1,1)具有相同N1+N2，但下一次细胞1触发的增量成本分别为0与J；未来控制问题不同。原终点、预算和固定对偶参数也须随任务保留。最新[固定双细胞全状态核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b892c6542b3b52fc780efdcdfb300feb9aa6862b/tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/THEORY.md)明确保存计数层和年龄原子；其有限数值协议不等于一般随机系统或开放任务已解决。随后[64bea0bc发布的Colab原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/64bea0bc04ed9ac7e9bc4aa38a39e076159bac0e/tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md)在三个固定面板14,735次候选调用和44,273项检查通过；整包回收仍缺原主面板数组，科学通过与回收未完成分别记录。该有限求积不扩展为一般强解、任务性能或RSI收益。

## 沿用七类细胞

| 家族 | 共享内容与分化位置 | 实际缺口 |
| --- | --- | --- |
| Perception | 复用自然输入encoder、共享输入规范、事件与特征 | 新干细胞共同语义、开放任务泛化 |
| Memory | 非衰减事实、时间状态、来源与作用域 | 长期检索容量及真实观察接入 |
| Prediction | 条件后验、预测时域和不确定性 | 跨任务观测律与校准 |
| Control | 明确效用、资源约束、动作选择头 | 全局NDU真实成本/目标闭环 |
| Action | 参数化动作提案、状态机，已接入隔离xcalc | 一般跨应用、手机多步任务与共同owner接线 |
| Verification | 后置条件、迟到/重复反馈处理 | 独立真实结果识别 |
| Learning | 局部编辑、继承、保留检查、版本选择 | 无人工预定修复模板的持续净改善 |

七家族承载11种角色：Representation、MemoryRead、Predictor、Value、Decision、Planner、Router、ActionProposal、Evaluator、Plasticity、Communication。Communication仍绑定具体家族，重放时不是通配角色。

SharedEncoderOwner输入已经是Q24特征；这个接口本身不是多模态encoder。仓库另有真实自然输入encoder与decoder，应复用它们接入新共享状态。CellSplit的七阶段接口尚未在启动时安装全部真实ports；现有history→plasticity bootstrap、shared-terminal owner和publication-history恢复也需要接上采用与下一任务使用。保持已有owner/journal作为唯一状态提交链。

## 构权与分化

先固定特征坐标、状态和算子，再把已知算法、先验、约束编译成参数。闭式最小二乘即使在CPU执行，仍属数据拟合，与完全根据知识构权分开记录。PFT在有限约束下选择局部更新，不提供把所有知识自动写入任意网络的假设。

基座共享不可变参数，子细胞持有独立状态、角色头和增量。编辑连续本体后需要重放并重提特征；固定头编辑以实际存储后的参数差检验保护。分裂不自动令旧状态适配新生成元。

object_tasks有264整数程序参数、10个F32几何参数和7个独立固定选择器系数。恢复分化只改四个数字，保留其它143个单步映射及point字节。它不含连续belief；接续工作应在原owner内消费Pair预测状态，并通过消融验证连续状态对决定的因果贡献。

Pair已接入CellMixed。随后新增同模型exact-clone：当前已提交且无pending的父代，生成两个Prediction/Predictor/InferenceOnly shadow子代；16个F64联合分量、嵌套Program状态、时间及序号完整继承，generation加1，配置与作用域重新绑定。两子代随后独立推进；冷开核验宿主保留的精确genesis身份与独立witness，不重新查询parent journal。父代继续存在，没有fence/cutover、设备权限转移或预算复制。

[九阶段最终源码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/eb5e0863f4049e45f4e8072bb5865e10d8480bc4)的22个最终文件与受测及远端字节一致。组合门27项定向、580项默认包通过，另1项原有私有fixture测试忽略；计数重叠。最后scoped fix/fmt零改动。[完整资格及首失败](pair_clone_value/QUALIFICATION_ZH.md)、[发布核对](pair_clone_value/PUBLICATION.json)。这闭合有限同模型影子分裂，不等于Agentd七端口生产切换完成。

### 直接填写的条件价值头

新头有17个实际F32系数，表达16状态收益与固定成本。它消费owner当前已提交checkpoint并绑定model/config/epoch/sequence/time。同系数绑定子代后继承时价值逐位一致，独立观测后可有不同决定。

在两C4机械闸门、均匀先验、等概率相关报告、一次动作、成功收益1和成本1/4下，8个预声明确定性案例的128个状态比较最大绝对差4.163336342344337e-17，冻结阈值2e-11。2秒时联合策略期望净值0.00465217829725223，边缘乘积策略0，停钟策略−0.00465217829725215。[原输出与逐状态值](pair_clone_value/VALUE_RESULT_ZH.md)。

这是连续状态与联合信息改变行动方向的有限机械证据，不是UI净收益或全局NDU解。未知环境仍需可检验的观测律、未来收益和成本；同输入的更大读出不能补回已删除的信息。

### 旧ProgramCell原生消费者修复

qualify/cold_consumer/cold_validation已明确迁移至新NativeIntegerCell，三个最终源远端读回一致。四个原变体各560参数，新编译4份HIA产物；552检查通过，53,792次warm native调用，38,432行独立cold比较零差异；15个冷合同进程含1个正控制、14个预期拒绝。原场景及独立语义参考未变，比较完整Step。无GPU、梯度或优化器。

[源码提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3236769ddefe475fd3590faa4de6b119e35e63bc)、[实际执行与完整原包](program_native_repair/REPAIR_RESULT_ZH.md)、[发布核对](program_native_repair/PUBLICATION.json)。这是新后端迁移，未恢复缺失历史ABI；有限任务资格不是新增通用知识。



## 当前Session的真实应用接线

当前object_tasks.Session及冻结NativeIntegerCell父/子模型已在独立Xvfb内实际驱动已安装xcalc。父代6/12完成、四系数恢复子8/12完成、独立直接恢复8/12完成；提案分别12/16/16，总试验左击92/104/104，native调用48/62/0。新增两次完成均来自一次抑制点击后的重新观察与恢复；持续抑制仍失败并增加成本。共36项有限合同符合预案，其中22完成、8停止、6提案过期后保持pending。

每次派发使用模型proposal.point并向下取整，在实际widget坐标内命中；原owner执行身份、pending及250ms年龄重验。206次原始LCD像素观察被独立解码，与同应用PRIMARY观察对照。11字号码本在第二尺寸的新应用进程复用。包含校准、读取与清零共336次实际左击。实际worker墙钟11.61954576秒不包括先前编译和后续归档，不能当作一般性能基准。

若单位完成收益为1且只给提案收费c，本矩阵子减父的平均差为(2−4c)/12；若只给全部实际左击收费c，则为(2−12c)/12。它们是两种独立计价假设，分别在c<1/2与c<1/6时为正，不是已标定全局NDU。直接规则参考与子在任务/点击结果上相同，未体现HIA质量优势。

[四阶段14个源](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3c3aedf949ffbc8cf1dc6518b43501b912b24972)、[首次原报告](xcalc_session/LIVE_XCALC_SESSION_ZH.md)、[原始结果](xcalc_session/SUMMARY.json)、[完整12文件归档](xcalc_session/evidence_attempt1.tar.gz)、[源与归档身份](xcalc_session/PUBLICATION.json)。后续[独立离线绑定复核](xcalc_session/trace_audit/SUMMARY_ZH.md)逐条检查44提案、38派发与38反馈，没有再运行应用。原TRACE前后不变，20份新证据文件已在f792a28960881dd3585f512c2e04e932c957f243逐字读回。

按钮语义来自已知资源表。未知glyph或双读矛盾会终止worker，本轮没有覆盖其进入Session uncertain→stop的完整路径。原X11 tree仅保存摘要与Nodes，后续审计没有独立重放原树。真实应用成功没有把Pair联合后验接成UI成功率，也没有验证通用视觉、语言或跨应用任务。

## 全局目标与采用

NDU绑定整项任务的终值质量、行动代价、时间、风险、观测成本和资源预算。各细胞输出候选或条件量，不能把每个局部头的完整效用独立最大化后求和。已有四模态decoder与共同owner可复用，条件状态与语义质量须分别验证。

物理执行器有幅度约束K时，受限最优控制使用受限价值函数V^K自身的梯度并在K内求解；把无约束反馈截断只是候选。Cole–Hopf后仍有依赖梯度的非线性余项，不能保留无约束线性化结论。候选损失应沿候选的实际路径律计算，原业务收益还须扣除对应风险差。[受限执行器推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a609fb859425294f779d9d59c55dfb981f75f4e1/tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/ACTUATOR_CONSTRAINT_EXTENSION_ZH.md)属于既有理论扩展，原API和数值资格未据此变成受限执行器资格。

采用流程：冻结父代与开发失败，定位允许更新区，构造候选，重放开发轨迹，检查独立保留集及未参与选权重的任务，核验实际存储与原生前向，再按净效用采用或保留父代。评估任务、原始日志和判分规则独立于可编辑权重。持续RSI需未来任务上的累计净改善。

本轮受控脚本中，父代完成48/96、96次提案；子代64/96、128次提案。单位完成收益1、每提案成本c时，平均效用差为(16-32c)/96，只在c<0.5时为正。此式限于六类等权脚本，不是已校准的真实任务NDU。

## 架构筛选和Transformer比较

原三档参数场结果保存于research/hcsn_foundation_20261227/RESULTS.md。998,191,653个参数来自低维解析规则展开，不能视为相应数量的独立知识。其固定任务成本仍高于零动作；紧凑1438参数实现也比大网格更快。保留原始负结果，把新增容量用于实际新特征、知识和任务能力，而非重复展开。

| 比较维度 | HCSN组合基座的候选优势 | 验证条件与代价 |
| --- | --- | --- |
| 流式状态 | 固定维核可避免随上下文增长的KV缓存 | 外部事实/日志另计；固定状态可能丢细节 |
| 不规则时间 | 显式生成元、物理年龄、首达与复位 | 正确时间单位、模型律和边界条件 |
| 事件计算 | 稀疏输入可触发局部更新 | 必须实际跳算；不能直接推断GPU/NPU节能 |
| 编辑 | 已知坐标可局部写权重并保护列明能力 | 冲突、病态方向、量化和特征变化需检验 |
| 组织 | 共享骨干、独立状态和差分头 | Transformer也能这样组织；通信路由有成本 |
| 原始语义 | 当前未验证优于Transformer | 已有生成器，缺共同语义与稳定强基线优势 |

不存在由脉冲形式或FBSDE可解性推出全任务优势的结论。基准应固定输入信息、任务、工具权限、时间、内存和总成本，同时比较状态机、解析强基线、SSM与Transformer；至少加入关闭连续核、打散联合相关、去持久目标、取消权重编辑四种消融。

## 记忆界、读出坐标与精确时刻的补充约束

固定8403ecd研究源的111/151模态记忆库log10(eta)约为−326972.525/−2935250.483，正eta均无法用F64表示，所测t=10^8归一化W1上界仍为1。原始坐标转换v2已修复并通过19项检查，实用时限问题仍在。应明确迁移/重置和有效期，不能以渐近遗忘代替状态迁移；这不等于证明系统不遗忘或不稳定。

固定32维特征上8448参数的概率坐标头，已暴露测试NLL约2.99475/2.99745，优于旧头约4.75–4.77，也优于同一冻结特征上BP头的3.280389382/3.200161463；仍劣于CE全模型2.71381/2.70352和同池bigram2.37733。新头未更新主干。权重包须绑定目标编码、归一化、投影和解码；闭式SVD/ridge仍属数据拟合，不能解释成开放语义基座完成。

R19以输入F64的精确有理数表示做边界扣除，最后才舍入；原第二事件尾概率0的反例已修为0.3173105079，820项检查0失败。时钟域、分辨率、扣除顺序属于状态合同，前向与价值读出须共享解释；该资格不外推至model-time、Pair时钟、rate edit、HIA/Rust和真实owner。

[原件与限定](AUDIT38_ARCHITECTURE_IMPLICATIONS_ZH.md)、[六份源码身份](AUDIT38_SOURCE_RECEIPTS.json)。以上是既有研究的只读复核，没有重新运行。

## 并行语音读出与信息时钟增量

封稿前固定c1a79e58的语音方案只冻结了266240系数最后层ridge编辑候选，未发布真实语音质量结果；它无BP但使用训练数据。03695343已实际通过8个80位Decimal的pending信息树案例，神经/native/owner调用均为0。需把observer可见receipt的信息时钟加入状态合同；事务pending本身不是已校准的物理存活证据。该有限结果不等于异步生产执行或全模态语义完成。[固定原件与适用范围](PENDING_AND_SPEECH_INCREMENT_ZH.md)。

## 文献依据

最新核对的Weight-Space Programming系统研究为2026-12-30预印本；最强程序往往仍依赖数据拟合。WeightCode在已训练网络中安装可复用计算。Agent直接改权重的研究显示行为控制和故障修复有收益，新推理能力证据较有限。这里采用其程序构造、独立评估和保留思想，未据此宣称从零构造全模态大模型已解决。

- https://arxiv.org/abs/2612.48142
- https://arxiv.org/abs/2612.44245
- https://arxiv.org/abs/2611.25476
- https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
- https://aclanthology.org/2026.findings-acl.728/
- https://aclanthology.org/2026.acl-long.1384/
- https://proceedings.mlr.press/v235/dao24a.html

## 仍需闭合

已有自然输入encoder及decoder接入新干细胞、共同语义、一般电脑/手机任务、CellSplit真实ports、生产SequenceBridge接入、参数变更后的历史重放、未来任务多轮编辑净收益仍分别需要实现与证据。全仓目录清点不等于每篇证明逐行复核。旧ProgramCell的缺失模块已通过上述迁移修复。连续主干、Pair、对象策略、模态输出与手机JNI仍是不同接口，须逐一以明确的单位与身份接入。

## 手机消费者的已验证范围与参数接口

已有027版在本机NPU完成并独立重开一项NotallyX笔记任务；[原运行摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc8f8db5ab9bc4c5fb279ba13a210af7ce6bff75/tools/hcsn/mobile_razr_20261227/candidates/027/continuation030/ACTUAL-NPU-NOTES-AND-RELEASE.json)记录16次模型forward、176次dense与195份JNI回执，无CPU dense回退或外部模型。这是一项已存在的真实设备成功，不能抹去，也不能记成本轮新编辑收益。

其实际316维F64状态、39368个F32输入权重和独立28×71读出，与[所审固定GPU候选4092参数及28×33头](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f2a70f9a28cfc224261149d2c66e2674d1013e60)不是同一ABI。原JNI逐位校验编译进产物的权重；换头需要现有生成器产出新C/header、JNI与配置身份及新代际，不能只替换asset。[真实轨迹与ABI核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/864fd4b4c658c6ce0fb780b93856d83a01509894/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/README.zh.md)从同一episode提取12个候选、336个坐标，仅4个有实际动作、独立结果与owner提交支持的正标签，其余332个未知。不同轮次不能充作独立保留集，未知输出也不能填为零目标。

同一历史工作流的[成本记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079125d24aab6e799b5865233b44f8b4de38bbb9/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/cost/results-r1/SUMMARY.json)中，界面读取调用区间并集占所列22751ms边界的58.885%，所列14次模型event边界占4.252%。这指向整条观测—决策—执行链的优化，不能由算子更快直接推导任务加速；该比例限于一项历史任务。

## 复用已有多模态生成与联合owner

固定提交da473d8下的[四模态共同owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1/README_ZH.md)已经实际运行文字16 byte、图像encoder→HCSN→decoder、PCM encoder→HCSN→waveform decoder与视频预测反馈。32协调轮、44模型动作与提交后崩溃恢复已验证。四个输入来自独立请求，shared semantic context仍未建立；这条功能资格没有NDU求解和新训练。

[H36 NDU联合调度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/README_ZH.md)另有一槽一动作合同，实际进度(32,2,2,0)，视频没有初始化、TAIL恢复未覆盖。不能与32轮四模态全完成结果合并。

[同capture图像/视频](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/README_ZH.md)验证共同来源和fresh恢复，30次实际模型前向；图像MSE 0.03301285仍劣于直接复制0，视频未来未评分，text/speech不可用。[条件selector](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md)在10计划中选择，162次神经调用和11次native尝试，四个请求相对最强列入基线净优势均负。

新架构应接续这些真实生成器、统一提交和计费恢复能力，新增共同状态与可编辑条件价值；不重复建设平行owner。已有训练权重和本轮直接构权成果分别记录。功能接通、语义对齐、生成质量、经济净收益是分别需要证据的结论。
