# Cell 系统审计与修复增量：2026-12-23

本目录接续固定 c7828c2 研究发布线。结构审计基线为 e5514004；先前main17568f4仅新增HCSN研究；后续main8ff7254新增的联合预测/风险控制已按24个相关文件另行审阅，记录见main_delta_8ff_v1，未改变本轮Agentd/neuron/worker-host路径。完整结构清单覆盖主线18,174个路径；这表示全仓结构盘点与关键执行链深入审阅，不表示逐行审阅全部历史分支。原始关系保留在 SOURCE_PUBLICATION.json，持续综合报告见 AUDIT_ZH.md。

## 结论与执行方向

采用共同执行 stem、四种计算内核家族、七个功能谱系和可调整实例数。共同 stem 统一类型端口、状态、参数身份、完整转移校验、预算、因果读集及 owner 生命周期；语义头、时序状态、持久记忆、确定性服务可以有不同计算体。PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 是功能责任，既不等于11值 CellRole 枚举，也不要求七个独立大模型。

优先保留现有 owner、journal、readback、预算及既有产品组合边界，逐步接入真实消费和第二种持久状态。严格局部通信的传播轮数、实际异步事件依赖、共享编码器与参数发布读集已在 CELL_STEM_AND_LOCALITY_ZH.md 明确；生物学命名不能代替这些工程约束。

## 已执行并保留的结果

| 路径 | 实际结果 | 范围与限制 |
|---|---|---|
| canary/ | 旧六项回归全部失败；修复86项通过，fix/fmt成功 | 累计回归与迟到分类统计；不是七谱系产品资格 |
| persistent_frame_validation/ | 旧16故障子例；修复7测试；实际新构建、173原生调用、四进程owner恢复 | 完整成功帧校验，未知原请求保持；旧HIA/ABI不变 |
| colab_transport/ | 实际Colab CPU：22原生调用及3组功能检查；完整回收产物并释放runtime | 未在云端编译或运行完整owner |
| journal_transition/ | 原版8故障失败；修复后330测试通过 | live/cold共用完整转移，原CJ03含义不变 |
| asynchronous_stability/ | 条件性异步增益与扰动界，381条轨迹/46,479检查 | 生产调度前提及任务收益须另证 |
| asynchronous_stability/switched_extension/ | 共同度量/扰动/驻留条件，432条轨迹/69,879检查，695次真实HIA调用 | 各模式分别稳定不足以保证任意切换稳定 |
| bounded_uniform_v1/ | Colab：12×512事件、12臂；独立重放73,728动作、144分数 | Uniform获知声明生成参数，信息与状态成本不同；保留作早期开发结果 |
| matched_training_v1/ | 同一1536训练样本估计；新D的Gaussian margin 0.019081，Uniform margin 0.048258 | 早期优势在同信息下反转；完整负结果保留 |
| scale_mixture_v1/ | 先冻结1/2/4尺度混合再开新D；Uniform/Gaussian mixture margin为0.007871/0.008629 | 两者状态均10,872 bytes；观察器CPU不同；目标只含MEM损失与投影调用成本 |
| scale_mixture_v1/diagnosis/ | 既有轨迹中，mixture risk的损失持续由first错误扩大；完整分解保留 | 没有把只读轨迹分解称为单动作随机因果干预 |
| finite_future_v1/ | 27根动作成本与2,529可见历史策略树精确一致；10拒绝 | 隐路径先按可见分支合并再取最小值；有限后验参考，无新D/native |
| moment_future_v1/ | 22 case、66根动作成本与完整后验精确一致；14拒绝 | 每标签七矩，限声明被动核/可见信息/可分损失；不是全局七矩或通用后验压缩 |
| unnormalized_moment_v1/ | 94 case、282动作值与原参考精确相等，18拒绝；无分支条件矩归一化 | 质量按原始权重递推，10,332为逻辑归一化位置；无native/新D/加速结论 |
| moment_h0_native_v1/ | 2,549真实HIA调用，2,492合法/57零写拒绝；14,682 Fraction标量精确一致 | 120-byte输入/64-byte输出，声明h=0有界整数矩；无未来搜索、MEM或owner调用 |
| bounded_action_v1/ | Colab 882规划调用、2,646包含检查、21拒绝；精确提前停止1,087→832展开 | 380未决明确无动作；保留宽松epsilon非最优例；无wall加速、模型适配或owner结论 |
| model_error_bounds_v1/ | Colab 4,320网格、72,900阶段检查，有限/无限折扣与2B动作界全部通过 | 全策略可见历史核的统一误差是假设，尚未从实际任务估计；保留反例及γ=1拒绝 |
| discounted_tail_v1/ | Colab 2,641合法调用、7,815包含检查；558精确、87 epsilon、1,960未决、36形式零 | γ=.9/.99各648正质量case均未决；正确的尾界仍过宽，无高折扣可用性或加速结论 |
| hold_policy_tail_v1/ | Colab一次执行3,261记录；2,748正常adapter为1,191精确/51 epsilon/1,362未决/144形式零 | 固定HOLD上界收紧5,988项；B=256旧4组返回未决而新4组预算拒绝，不能宣称同预算支配 |
| moment_h0_hia_consumer_v1/ | 公开artifact/lease/slot消费：成功轮5,108真实f0，五slot最终inflight0 | 首轮外层timeout保留至少1,024调用及未知追加量；无默认部署、owner或自举结论 |
| provider_preflight_v1/ | runner/provider入口配对；5定向、343全Agentd PASS、6默认跳过 | 保留cancelled首轮和范围guard失败；未安装默认provider/scorer |
| main_delta_8ff_v1/ | 24文件201,872字节；联合经验预测与熵风险控制实际源码/实验审阅 | 固定规律、有限覆盖、合成样本条件；历史同hash fallback不计新重复 |
| format_round5_v1/ | 实际just fmt通过；49输入中48不变、消费者只改格式且AST相同 | 原始V2资格字节保留，发布格式差分明确；无fmt后重测 |
| moment_horizon_dyadic_v1/ | Colab一次1,531真实f0，1,416合法/112 Core拒绝/3 ABI拒绝，12,096 Fraction成本比较一致 | 两tag/两可见分支、dyadic概率、h≤2；非通用规划或生产slot资格 |
| hold_residual_budget_v1/ | 本地HeptaRuntime一次20行；B256四组保留原212工作后的未决，B512一组351工作精确HOLD | 仅按剩余逻辑预算准入完整细化；真实云不可用后fallback；不声称物理成本支配 |
| learning_credit/lattice_edit_v1/ | 固定20 episode/40策略，完整13/20、对角12/20；修订324真实native | 首轮云309调用后日志失败保留；累计633；限定两参数八邻居，无BP训练加速结论 |
| validation/mem_agentd/ | Neuron363/363、Agentd353/353（7跳过），另18真实HIA调用改变实际选择 | 25最终源分8提交；原外围失败/格式差分保留；非默认生产scorer |
| validation/scale_matrix_v1/ | 旧68子失败/5类型错误，修复11/11；严格数值域 | 校验器资格，不是六规模实验已执行 |
| validation/ci_development_checkout_v1/ | development冻结source checkout修复，六分支检查与六Git图案例通过 | 92cb实际合同CI通过；base漂移和BuildBuddy失败另保留，未全绿 |
| format_round6_v1/ | 实际just fmt成功，60文本全不变；68交付文件分26提交 | 原生/测试没有在最终fmt后重跑 |
| learning_credit/ | 完整/对角eligibility递推与独立二次损失核对9,916项通过 | 384例近似梯度为零而真实梯度非零；逻辑trace布局不等于实测RAM |
| learning_credit/native_q24/ | 1,306次真实B3调用：1,264合法整帧精确一致、42拒绝零写出 | 128-byte输入/64-byte输出；声明整数递推，不是整数程序的普通精确梯度 |
| learning_credit/finite_edit_v1/ | 163原生调用、60候选、61有限编辑界；完整5/10、对角4/10机制case选中下降 | 固定案例不是统计效果估计；保留完整trace为零但存在改善1-LSB邻居的负例 |
| learning_credit/memoized_edit_v1/ | 原71评价/20选择精确保持，核心163→88 native，另14边界调用 | 完整资格102调用；缓存纯冻结回放，不复用授权/效果；未证wall加速 |
| validation/mixed_owner_cj04/ | 共同Sparse/MEM owner；真实native22/0/1/0四进程；19最终源 | V2 348/349、单fixture修复1/1；未知结果pending；不是七谱系产品闭环 |
| validation/sequence_agentd/ | 真实Reader→owner→Agentd评分；4/4 Reader、17/17定向、529/529两crate通过 | 明确issuer/scorer fixture；旧CLI身份保留；同进程冷重开；未配置默认provider或HIA MEM stage |
| validation/mem_result_readback/ | 358/358通过；八进程native5/0/0/0/0/0/5/0，完整原结果冷提交 | 外层回执同名碰撞exit1保留；只读重核0新增native；原生完成至材料同步的丢失窗口仍pending |

混合模型的预测改进并未普遍改善控制：同一新D上，Uniform/Gaussian mixture risk目标为0.018803/0.014904，均劣于其margin策略。以上结果按实际版本分别保留，没有用较优D覆盖较差D；未来评价E未打开。CPU、状态、调用与反馈成本不能省略后称作全局NDU改善。

## 产品代码发布

修复分支 fix/cell-canary-and-biomimetic-contract-fcf2（PR #8792）已发布：

- 57a3fc0：canary累计统计；b0d63e3：现有canonical规范；4ff2b138：journal转移一致性。
- b6113f5：真实产品消费规范；f0a6bed：格式分类；4a61877：受限历史拼写清单与检查。
- e45205c/0916768/c560a21：配置化真实Cell owner、提交后checkpoint评分、普通调用者消费，以及相应测试支持/测试。
- 0dda316：Matrix SDK 0.20.1四文件升级；134 SDK/daemon测试通过，实际锁文件生成、依赖检查与scoped fix/fmt完成。
- 81f3876：实际选中candidate/context的后置评估及保守deadline，337 Agentd测试通过、6默认跳过。
- cc6a67b：共同stem/四内核与有限信用/矩条件写入原规范，development/algorithm/fmt通过。
- 8e2af71：19源分6提交，实现CJ04共同Sparse与真实HIA MEM owner，旧CJ03保持；完整四进程证据保留。
- 17d4b6a：27实际变化路径分8提交，真实SequenceReader接入Agentd canonical消费者；529项完整资格及原失败保留。
- c2ca640：九源分4提交，完整MEM原生结果材料及冷回读；同时包含Sequence源码，但两个切片的实际资格基线分别记录。
- 34d1d920：三源299行差分，runner/provider不完整组合在owner/任务/socket之前拒绝；343项Agentd完整资格及原失败保留。
- 290969e4：规模矩阵两QA文件的严格数值域修复，11/11检查及实际fmt通过。
- b7bc7b01：25源分8提交，真实HIA MEM原提交到Agentd选择与独立后选择评估；363/353两crate与18次native资格保留。
- 92cb1daf：development合同固定PR事件source；GitHub实际合同检查通过，architecture双资格条件保持。

P1两包联合运行661项：Agentd为328通过、3项缺少CLI fixture失败，neuron为330通过，另6默认跳过；合计658通过。构建实际CLI后，仅复核原三项，全部通过。分段验证与CLI来源完整保留，没有写成一次全套零失败。真实SequenceReader stage与Agentd组合现已完成后续独立资格；真实HIA MEM到Agentd消费已完成后续独立功能资格；默认provider与合格真实scorer继续推进。Matrix没有真实Synapse E2E、Bazel编译或生产数据库迁移证明。

P2的16定向检查属于337全crate通过项的子集；CLI来自前片真实P1构建，当前Agentd使用Matrix0.20.1锁，不声称新CLI重建。CJ04完整测试保留348/349原失败与单项修复1/1，没有重跑348；真实native资格使用固定HIA库，Sparse模型明确为fixture。详细原证据分别在 validation/owner_p2、canonical_spec_v2、matrix_sdk_0201、mixed_owner_cj04；provider_static 保存只读接线审阅。

## 当前研究发布

最新增量包括模型误差条件界4932d2a、无限折扣尾项703efcb、Sequence原始证据3c3892b和MEM完整结果回读证据0544182。有限h=0/1/2、固定小型机制参考与数值包含检查均保持声明范围；高折扣大量未决和完整原始失败可从相应目录直接复核。HIA公开三borrow消费器和启动前runner/provider配对检查已完成上述独立资格；当前研究证据已推至772fbfa4。MEM→Agentd、dyadic h=0/1/2 HIA、剩余预算HOLD细化和八位置有限编辑均已完成上述实际资格；新组合读集、公开H12消费者和真实代际split按各自阶段记录，不能借用旧统计。

确定性缓存源码/证据已到43d7b92，未归一化矩的新精确资格及原始验证记录到445e6a1，HIA h=0当前动作值核的21个源码/证据文件已分四片推至07c87f7。有限编辑与每标签矩闭包源码/证据已分别到428c08d、b9daa71；共同stem、独立审阅与27文本实际格式检查回执到5f011b7。原生eligibility到a6987f7，较早同信息负结果和尺度混合结果到5ba8741/e0195c7。完整原始证据阶段包另保留于 checkpoints/；它的时点与后续提交分开，不假称包含尚未完成的结果。

现有canonical开发规范继续承载下一步工作，不另建全局计划。实际出口顺序为真实owner消费及第二状态→因果读集与局部信用→同信息和总预算的未来任务收益→四种分化组织对照→同一target上改进器本身的多代配对比较。标准再训练、冻结初始改进器与强archive/search是必要对照；多个target共享一条改进谱系不构成独立meta-runs。上述功能与数值资格尚未证明完整RSI。
