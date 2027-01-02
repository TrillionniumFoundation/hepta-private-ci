# HCSN 组合干细胞的架构决策

日期：2027-01-01，America/New_York。此文区分已实现部件、架构建议与未闭合能力。推荐以多尺度连续状态、联合belief、不衰减事实/程序记忆、类型化读出和既有Cell owner组成基座。它是依据现有证据选择的工程路线，尚未证明在开放任务上全局最优。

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
| Action | 参数化动作提案、状态机 | 实际桌面/手机执行owner |
| Verification | 后置条件、迟到/重复反馈处理 | 独立真实结果识别 |
| Learning | 局部编辑、继承、保留检查、版本选择 | 无人工预定修复模板的持续净改善 |

SharedEncoderOwner输入已经是Q24特征；这个接口本身不是多模态encoder。仓库另有真实自然输入encoder与decoder，应复用它们接入新共享状态。CellSplit的七阶段接口尚未在启动时安装全部真实ports；现有history→plasticity bootstrap、shared-terminal owner和publication-history恢复也需要接上采用与下一任务使用。保持已有owner/journal作为唯一状态提交链。

## 构权与分化

先固定特征坐标、状态和算子，再把已知算法、先验、约束编译成参数。闭式最小二乘即使在CPU执行，仍属数据拟合，与完全根据知识构权分开记录。PFT在有限约束下选择局部更新，不提供把所有知识自动写入任意网络的假设。

基座共享不可变参数，子细胞持有独立状态、角色头和增量。编辑连续本体后需要重放并重提特征；固定头编辑以实际存储后的参数差检验保护。分裂不自动令旧状态适配新生成元。

object_tasks有264整数程序参数、10个F32几何参数和7个独立固定选择器系数。恢复分化只改四个数字，保留其它143个单步映射及point字节。它不含连续belief；接续工作应在原owner内消费Pair预测状态，并通过消融验证连续状态对决定的因果贡献。

Pair现已接入CellMixed，六种内核之间的分派、交错日志和恢复经过真实包测试；[最终源码提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5d7cd63d0b8b4fa4c33e41bc99dfe81def5be0a2)。这不自动赋予Pair现有Temporal split或单轴Phase warm-clone能力：联合后验和嵌套Program都要在原见证历史下重绑定子代身份。影子复制是同一历史的分支，不能把已发生的执行与预算消耗重复计作两个新主体的资源。

## 全局目标与采用

NDU绑定整项任务的终值质量、行动代价、时间、风险、观测成本和资源预算。各细胞输出候选或条件量，不能把每个局部头的完整效用独立最大化后求和。已有四模态decoder与共同owner可复用，条件状态与语义质量须分别验证。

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

已有自然输入encoder及decoder接入新干细胞、共同语义、一般电脑/手机任务、CellSplit真实ports、生产SequenceBridge接入、参数变更后的历史重放、未来任务多轮编辑净收益仍分别需要实现与证据。全仓目录清点不等于每篇证明逐行复核。新增对象HIA路径不自动修复旧ProgramCell消费者缺失历史模块的问题。

## 手机消费者的已验证范围与参数接口

已有027版在本机NPU完成并独立重开一项NotallyX笔记任务；[原运行摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc8f8db5ab9bc4c5fb279ba13a210af7ce6bff75/tools/hcsn/mobile_razr_20261227/candidates/027/continuation030/ACTUAL-NPU-NOTES-AND-RELEASE.json)记录16次模型forward、176次dense与195份JNI回执，无CPU dense回退或外部模型。这是一项已存在的真实设备成功，不能抹去，也不能记成本轮新编辑收益。

其实际316维F64状态、39368个F32输入权重和独立28×71读出，与[当前GPU模型4092参数及28×33头](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f2a70f9a28cfc224261149d2c66e2674d1013e60)不是同一ABI。原JNI逐位校验编译进产物的权重；换头需要现有生成器产出新C/header、JNI与配置身份及新代际，不能只替换asset。[真实轨迹与ABI核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/864fd4b4c658c6ce0fb780b93856d83a01509894/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/README.zh.md)从同一episode提取12个候选、336个坐标，仅4个有实际动作、独立结果与owner提交支持的正标签，其余332个未知。不同轮次不能充作独立保留集，未知输出也不能填为零目标。

同一历史工作流的[成本记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/079125d24aab6e799b5865233b44f8b4de38bbb9/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/cost/results-r1/SUMMARY.json)中，界面读取调用区间并集占所列22751ms边界的58.885%，所列14次模型event边界占4.252%。这指向整条观测—决策—执行链的优化，不能由算子更快直接推导任务加速；该比例限于一项历史任务。

## 复用已有多模态生成与联合owner

固定提交da473d8下的[四模态共同owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1/README_ZH.md)已经实际运行文字16 byte、图像encoder→HCSN→decoder、PCM encoder→HCSN→waveform decoder与视频预测反馈。32协调轮、44模型动作与提交后崩溃恢复已验证。四个输入来自独立请求，shared semantic context仍未建立；这条功能资格没有NDU求解和新训练。

[H36 NDU联合调度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/README_ZH.md)另有一槽一动作合同，实际进度(32,2,2,0)，视频没有初始化、TAIL恢复未覆盖。不能与32轮四模态全完成结果合并。

[同capture图像/视频](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/README_ZH.md)验证共同来源和fresh恢复，30次实际模型前向；图像MSE 0.03301285仍劣于直接复制0，视频未来未评分，text/speech不可用。[条件selector](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da473d8f121fbe6284374b4a166592bc97e9111d/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1/README_ZH.md)在10计划中选择，162次神经调用和11次native尝试，四个请求相对最强列入基线净优势均负。

新架构应接续这些真实生成器、统一提交和计费恢复能力，新增共同状态与可编辑条件价值；不重复建设平行owner。已有训练权重和本轮直接构权成果分别记录。功能接通、语义对齐、生成质量、经济净收益是分别需要证据的结论。
