# 当前研究状态：native88、整数 Cell 与四块合并已通过

## 当前最重要结果

固定 joint76 F32 候选已通过正常 HeptaRuntime Colab 真实模型验证：12/12 teacher margin≥1，两组各32保护通过，4/4递归生成正确到EOS。最小margin为1048783/1048576；两组保护最大分数变化均为9/2097152，低于原1/5000。

88/88前向完整返回并验证，680个输入位置，88次hidden逐位相同，仅lm_head.weight条目改变，完整76参数父状态恢复。完整科学子进程CPU19.244355秒、wall25.183856秒、峰值RSS593412 KiB；费用范围和重叠关系见实际报告。正常状态COLLECTED，Colab停止且资源released，无缺失预期产物。

[实际结果与完整原件](../joint76_native_actual_v1/ACTUAL_RESULTS_V1_ZH.md)；[逐次前向](../joint76_native_actual_v1/archive/native/science/FORWARD_EVENTS.jsonl)；[原科学JSON](../joint76_native_actual_v1/archive/native/science/JOINT_NATIVE_RESULTS.json)；[正常收取记录](../joint76_native_actual_v1/NORMAL_COLLECTION_PUBLIC_V1.json)。

四份完整捕获 NPZ 共17,754,984 B已逐件核对原SHA并补齐Git；[数组交付记录](../joint76_native_actual_v1/RAW_ARRAY_DELIVERY_V1_ZH.md)与[结果图](../joint76_native_actual_v1/figures/Native88_Recorded_Results_V1.png)同时保留。

本次没有backprop、optimizer、新solve、新候选或旧模型前向重放。原21科学源、原候选1536 B和原阈值不变。可选rho=1/512候选已暂停，保留未执行身份。

## 原目标的可解边界

有限token输入/输出一般不能唯一确定历史全权重。已有可辨识性反例、固定头共同Gramian构造与真实模型实验把条件说清：父模型、hidden、编辑范围、目标/保护及metric给定后，可以构造一个可用的最小编辑代表。FBSDE正向过程唯一不等于未知系数反演唯一。

已完成的实际链条包括精确rank76/228等式共同解、384词F32转换、数值Householder候选与精确RNE逐词一致、条件算术界、正常真实native88以及完整父恢复。原h≤128保护充分门0/192与teacher单位margin充分门0/12保留；真实结果通过不改写这些保守充分界。h=8证明仍要求对应实际点积图合同。

## 持续编辑的新证明

[完整稿](../continual_capacity_rank76_v1/CONTINUAL_CAPACITY_AND_INCREMENTAL_CELL_CONDITIONS_V1_ZH.md)及[Root独立审阅](../continual_capacity_rank76_v1/ROOT_INDEPENDENT_REVIEW_V1_ZH.md)。

在全部76列精确保持这一较强合同下，当前128维三行头有52个特征自由方向、156个实参数自由度。新增F的投影创新Z=ΠF，S=ZᵀZ；目标残差R可达当且仅当R ker(S)=0，最小新增量为RS†Zᵀ。不可达时给出完整物理零向量矛盾。条件数/能量、F32旧自由分量、共同Cell乘子、陈旧误差和部分提交反例均已证明。

该维数不是任务数，也不是实际容差与margin可行域的终身上限。当前每Cell96词，而某共同系数表示须3m+228个数；去中心化效率不能仅由分解公式推断。

## 仍在推进的具体 blocker

| 工作 | 已有证据 | 剩余步骤 |
| --- | --- | --- |
| 当前候选真实行为 | 原四门全部通过，88前向与恢复完整 | 此固定实例已闭合；四份完整NPZ已补齐Git |
| 新未用于设计输入 | 新64文本、排重、128次配对调用源码已冻结并独立审阅；尚无新结果 | HeptaRuntime恢复后按原计划执行，保存完整词表原件与原阈值 |
| 物理Cell数值合并 | 4/4完整响应、228精确零残差、384候选有理数与原解相同，真实wait4成本完整 | 此固定数值分解已闭合；多运营商执行、消息压缩及owner原子接纳仍待接线 |
| 活跃模型闭环 | Runtime有inactive存储与来源版本接口 | 独立Outcome、owner接受、完整切换、下一次正常使用及回滚 |
| HIA数值执行 | Core/资源/借用/机器身份接口；定点opcode与backend审阅 | 与此浮点工作负载相符的数值原语/FP环境/完整机器图和性能 |
| 跨来源跨任务质量 | 有限正面构造；既有HCSN两候选质量失败保留 | 新任务的真实收益、跨族保持和长期回归 |
| 一般非线性参数场 | 条件性数学与事件桥实验 | 真实特征/导数/余项、观测合同及可达性 |

## 当前相关仓库审阅

[六仓固定提交增量报告](../current_repo_increment_review_v1/READONLY_INCREMENT_REVIEW_V1_ZH.md)列出14件直接全文、24件协作全文、1件定点覆盖，另有目录/commit/branch元数据。它没有把清单当源码全文，也没有把受API上限截断的跨分支compare称为全仓审完。

HCSN已有固定观察律的typed停止参数消费者；多通道H/M缓存提供新目标值和全域Bellman再接受公式。HIA当前重新准入仍为READMITTED_UNEXECUTED；HeptaTorch有限功能通过但原CPU预算失败；Chain有模型来源/版本/有界读取接口，尚未接入本线完整数值merge。CI成功、cancelled与queued分别保留，定点观察不当部署资格。

## 新增：整数 Cell 参数场已实际构造

[实际报告](../cell_gated_parameter_field_v1/actual_v1/ACTUAL_RESULTS_V1_ZH.md)与完整原件已加入。旧12teacher及64保护隐藏锚点全部合法；9728词精确量化、768个完整距离、12个正D_i与R_i=floor(D_i/4)已实际计算。7776B数值体SHA为61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744，所有teacher选W1、保护选W0的整数分离成立。生产构造并未额外运行76query或gated-native模型。

规则先于新64揭盲封存在6b3a5c9a；未使用新64输出。一次V8构造Date.now观察366ms，CPU/RSS未知；完整JSON保留所有距离、中心、半径、body和计数。原native88结果可在相同body/state/完整head求值图条件下继承，真实门控模型接线仍需执行。独立数值复算另记，不预写成功。

## 新增：一般端点反演的数学结论

[非退化耦合FBSDE完整证明](../nondegenerate_fbsde_identifiability_v1/THEORY_V1_ZH.md)取sigma>0、alpha>0的耦合系统dX=(theta+alphaY)dt+sigma dW，dY=Z dW，YT=XT。给定每个theta都有唯一平方可积解；任意零积分扰动theta+c h却保持同一XT、整条Y/Z和端点分布。有限网格中间观察仍可留下无限维核。

因此“仅两个端点一般唯一恢复历史全参数”不能作为等待更多算力便可完成的命题。可继续解决的是固定reference、metric、编辑支持及行为约束后的代表构造；目前真实native与整数Cell实验属于这条路线。新证明的独立审阅会单独保存。

## 执行通道与新准备

[通道观察记录](../runtime_transport_incident_v1/STATUS_V1.json)保留H文件/进程/主机/能力查询内部错误，以及一度本地exec断线、随后metadata恢复。它不推断权限拒绝、源文件不存在或科学失败。原两个新Colab任务都没有新plan/execute调用；Physical4源staging结果仍unknown。

原[Physical4 Colab准备](../joint76_physical4_colab_v1/)和[retention64准备](../joint76_new_retention64_v1r1/)完整保留。由于本地恢复，独立[Physical4 local R1](../joint76_physical4_local_v1r1/)仅改三处Python版本门、固定解释器和四输入获取方式，原数学核心/预算/1prepare4generate1merge不变，normal_profile_applied=false。只执行一次，保存完整响应及失败，不把本地结果写成云完成。

## 新增：Physical4实际通过

[实际报告](../joint76_physical4_local_v1r1/actual_v1/ACTUAL_RESULTS_V1_ZH.md)记录唯一1prepare/4generate/1merge：四完整响应、228精确零残差、384候选与原见证相同，child exit0、完整wait4/双EOF、错误和清理错误均为空。Root另作完整token核对，未重复计算。

child CPU11.259702秒、wall11.851640517秒、RSS28064KiB。四reply3314404B、common590479B、packets81420B；四次共同消息单播加双向payload共5757740B，仅为序列化量，不是实测跨机流量。完整ZIP8080791B，科学原件交付清单会单独标明Git覆盖。本地R1没有执行原Colab任务，也不是4个独立运营商。

## 历史原件

此前完整阶段状态保存在Git历史：[运输派发时点124db4fe](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/124db4fe7873d9b8df413923a548a34c358cf250/research/pft_stable_transport_20261230_9712/current_research_v1/RESEARCH_STATE_ZH.md)。此前论文接线、Cell逆编译、HCSN事件桥、Schur、存储F32、Laplace、teacher、归约深度、HIA审阅与reserve证明均保留各自源码/原始结果/独立审阅，没有删除失败或改写UNKNOWN。

当前正文集中列最新状态，避免把已完成的native任务继续列为待执行。没有创建每小时续研任务；没有以一个长实验代替持续推导，也没有宣称全部系统blocker或连续二十小时工作已经完成。
