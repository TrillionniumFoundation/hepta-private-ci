# NDU 多模态输出组合：当前状态

本文沿用既有文件名，记录已发生的研究、源码、实验与工程结果。此次核定的研究分支为 `research/ndu-controlled-generation-20261213`；本页更新前最新结果提交为 [b6dee01](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b6dee01ba9c837feaafe34188bbdbe123df1806c)。[上一版完整状态](continuation_20261217/status_archive/CURRENT_STATUS_BEFORE_MARGIN_STRATIFICATION_ZH.md)保留原时点的排队、失败、未知与收件进度，不能替代下面的新结果。日期出自原件时保留原时钟元数据。

## 研究判断与目标

encoder 形成共同信息状态，再以递归 NDU 动态控制多个实际生成过程，是可实现的训练和推理研究方向。Merton 类比能帮助定义共同计算预算、联合风险与跨输出资源分配。生成动作的随机选择、各模态内部生成参数、多个生成器同时获得多少资源，是不同控制量，必须在状态转移和费用中明确。

目标应写成给定任务与公共信息下，最大化全局递归效用，同时满足固定的各模态质量底线、计算预算和合法输出约束。每个时刻的最优动作取决于剩余预算、已经生成的内容、观测反馈与条件风险。仅一个 encoder 向量、一个加权 reward 或一个数值最优子问题，不能自行证明这些信息充分。

[质量底线理论](continuation_20261217/modality_floor_theory_v1/)已给出有限公共历史的动态规划、质量承诺状态、条件 Brownian HJB/FBSDE、标量拉格朗日化可能有严格对偶间隙的反例，以及误差/可行域收紧的影响。共享神经权重产生的策略类不一定对条件拼接封闭；公共历史策略最优不能直接称为共享参数全局最优。当前工程原 CE∧B 要求四个固定 μ 质量均严格提高；新质量底线问题独立实现，保留旧实验定义。

## 最新实际结果

| 工作 | 实际证据 | 仍未建立的结论 |
| --- | --- | --- |
| 全仓覆盖 | 固定 main45f4 的12,595个blob路径、research3f02的20,368个blob路径已完整盘点，4,353个目录SHA匹配；逐件全文/局部阅读账明确分开 | 完整索引不等于每一份源码都已语义审计。后续主干和研究增量按精确文件另审 |
| 真正的四模态编码 | E v11 正常完成64 forwards、16 packets。冻结EmbeddingGemma2实际native图像/音频路径、视频四有序帧及文本路径均有调用证据；4×768 typed向量经独立小头形成16维状态 | 视频没有独立时间戳/3D时序塔；冻结encoder没有端到端训练。实际参数744,371,488与API744,371,512差24未解释 |
| 输出与数据 | 实际UTF8、PNG、WAV、AVI容器；16个一秒场景、8 train/8 eval。小模型827,123参数，用损坏输入进行条件修复 | 没有预训练语言decoder、vocoder或长视频生成器；编辑距离/像素和采样MSE不等于自然语义质量；八个eval已参与研发观察 |
| 原完成约束 A+B | 正常 succeeded/0；224树、16提案，12个gated提案全部HOLD、16次文字μ增益0；ungated四次COMMIT且末轮音频下降 | 完成合法性不保证内容改善，原结果和门槛保留 |
| 根文字margin真实训练 | [实际结果](continuation_20261217/root_text_margin_v1/actual/ROOT_RECEPTION_ZH.md)：job1a28d962c9f-774e-7fed正常succeeded/0，16次头修正applied、400次小等式求解、224树。三个gated臂各首轮COMMIT、后三轮HOLD；ungated四轮COMMIT | 根目标正确不保证反馈状态正确；仍使用BP soft step加直接头修正，不是全量替代BP |
| 根修正收益与费用 | 首轮训练文字μ由0升至4356731/6263400。worker wall472.791543秒、CPU242.243631秒、RSS528,105,472B。16次repair计时子段合wall10.012302秒/CPU4.880036秒，已经包含在总量内 | 无逐臂完整物理费用和可比较吞吐优势；墙钟差不能都归因于lstsq |
| 精确反馈退化 | [完整分层](continuation_20261217/root_text_margin_v1/stratified_actual/STRATIFIED_ANALYSIS_ZH.md)：joint/static仅P16_02两条audio±1→text+1路径，index39/48，文字5/21→4/21，各贡献−1/12264、合−1/6132。factorized152个文字输出槽SHA/size均不变 | 已存feedback/state/head共同变化不是干预式因果证明；static忽略feedback。未保存的全部payload/logits不能从hash还原 |
| 评估的已知重复与七样本层 | P07_18与train P14_03的文字输入/目标/文字embedding完整重复。分离后其余七个context的文字均值为1857511427/7930466544≈0.2342247353，七项均正增；重复项为98523/332150≈0.2966220081；四臂逐context文字均值相同 | 仅排除了这一项完整重复；不证明其他项IID、无部分重合或预训练污染。个别image/audio/video仍下降，factorized原八项audio平均也微降 |
| 三根视图后继 | [反馈覆盖推导](continuation_20261217/feedback_text_margin_theory_v1/FEEDBACK_STATE_TEXT_MARGIN_FOLLOWUP_ZH.md)证明：实际三个根视图均输出目标时，73条路径至少57条文字正确；完整条件一致反馈最多19视图/context可覆盖全部路径。新24视图不等式候选在本次eval分层前已独立冻结 | 新算法尚无科学执行结果；三根视图不直接覆盖上面的两条second-refinement状态。rank≤17只否定旧满行秩等式方案，不证明不等式不可行 |
| 固定质量底线有限求解器 | 已完成公共历史共享策略、同一law下质量/partition、有界完整枚举及资源不足返回unknown的独立实现准备；优先准备Colab小任务 | 尚未派发。多公共组策略数乘法增长；没有声称能在当前容量完整求解真实8-context树或共享神经网络 |
| 工程修复 | SharedFeature V2防止晚到producer重插撤销epoch/回退generation，04fd2c6已应用。vertical有效单轴fixture权重改ONE并加ZERO/half精确拒绝回归，8bb7cbb已应用；生产完整标量化门不变 | SharedFeature新增public Fenced对仓外穷尽匹配有兼容风险。新源通过须看本次实际回归 |
| 旧四crate完整实际失败 | [原件](continuation_20261217/native_history_group_four_crate_actions_v1/actual/ACTUAL_FAILURE_REVIEW_ZH.md)：run50466428852，CLI成功，JUnit687=685成功+2失败、XML skip0；nextest另7skip、确切名字未知。两失败均旧vertical夹具权重不完整；fix/fmt未启，最终patch为空 | 旧失败保留。不能借其他源的成功改写该事件 |
| 新四crate回归 | [正常新事件](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50474887641)，event b16de362、job155743962938，固定产品source8bb7/treeababcc；whole四crate、327针、39必需叶、原CLI→test→fix→fmt，最近正常观察queued、尚无runner/steps | 不把排队写成功；原预算和测试范围不变；fix/fmt后内容仍需单独审阅，postprocessed_content_tested=false |
| Route A与共同profile | fb486b6真实checkpoint→Prepared→同请求scalar/native→owner共同帧已由run50461949445实际320/320通过，0skip，完整归档和8,357数据核验收 | 测试绑定原fb486；后处理5文件补丁未复测。typed16→共同profile、真实critic、完整费用及默认Agentd生产调用仍开放 |
| 全部科学原件保全 | [980原件](continuation_20261217/originals_980_preservation_v1/)已Git+Library保存；新margin的[490原件](continuation_20261217/root_text_margin_v1/originals_preservation/)12,110,766B ZIP完整保存，268成员/265对象/8 XOR、490路径76,191,937B全部核同；分层器332,447检查、ROOT算术34检查 | 保存字段分析未重运行模型、decoder、quality或区间。归档不代表远端目录全集原子快照 |
| HIA | 已验证有限整数/Q24控制核、所有权与预算合同的作用；当前已审安装profile仍为标量整数/布尔/借用/缓冲/调用等能力 | 尚无合格的全模态浮点张量、梯度和GPU后端证据；语言优势需对具体热路径的语义、真实成本和基准分别验证 |

## 下一步闭合顺序

1. 完成三根视图候选的worker/parent闭包、调用与工作预算、独立复核，再经正常受限执行取得真实结果。该提案不因当前eval分层改变γ、半径、锚、迭代或接受门。
2. 在Colab运行已审的标准库质量底线求解器，验证公共历史混同、固定初值/混合初值、质量与风险共用同一law、STOP、资源未知等解析例。其作用是为新目标提供可信有限基准。
3. 将真实encoder/生成器、continuation、NDU效用、费用和返回原件接到同一生产调用链；禁止把Reference后端或caller提供的tick误称真实多模态producer。当前继续以具体文件和调用者核对。
4. 收取source8bb7完整四crate CI、检查新两处修复及全部原件；只应用经审的实际后处理差分。不同源码的旧成功分开。
5. 固定新的独立评估设计后，再讨论语义质量和自然泛化；当前八个eval是开发资料。联合生成、多模态一致性、时序质量与真实算力费用都须有相应指标和基线。
6. HIA先落实可证明的状态、所有权、缓存、计算预算与固定数值核；扩展浮点/张量/GPU能力时逐项核实际安装后端与程序，不把控制语法当成已实现全模态训练。

## 云资源与未覆盖范围

新的正常 `hepta-compute evaluate --provider colab --account qiqian --accelerator cpu --timeout 60`，job1a28dce2b42-774e-82ef实际成功；692B完整stdout报告authorized/ready/eligible、active_runtime_count0、profile_binding_ready，blockers为空。首次status读SSH deadline错误保留，随后同job正常status确认succeeded/0、完整持久日志。它是资源观察，尚不是任务分配或科学成功。

旧Colab环境的32MiB是单文件增长硬限制；完整1.49GB encoder权重因此未能准入，小型标准库oracle不能沿用该失败理由。新小模型候选能否满足同义1GiB/600秒预算仍按完整资源闭包判断。旧Kaggleqiqian HTTP401尚无新成功证据，没有轮换账号或修改凭据。

原HIA请求未知、旧云任务数据未收回、旧runtime消失与不完整成本的事实继续保留在上一版和原件中，后续成功不改写。全模态基础模型训练、自然总体质量优势、共享参数全局最优、完全替代BP，以及全部全仓语义审计仍没有完成证据。持续推进以具体证明、源码、真实执行和可复核原件为单位，没有创建周期续研任务，也没有把计算等待或工作时长当作完成标准。
