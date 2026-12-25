# Hepta 细胞系统：架构判断、七谱系增量与 HIA 开发出口

2026-12-25。本轮固定 main 为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`，
七细胞研究基座为 `68d5180bbc9602e38489528eb76b3cc565b6a800`。
本轮新增实现、运行结果见 [README](README.md)；本文件讨论整体架构与研究出口。

## 一、结论与覆盖

Hepta 具备建立可恢复、有状态、可分化细胞系统的工程基础。建议保持
**一套共同执行规范、四类内核、七个职责谱系、按收益变化的实例数量**。
需要重构实际状态消费、调度和学习接线；已有 owner、journal、版本绑定及效果提交机制应继续复用。
当前记录支持有限机制和有限任务的自修改，不支持“通用强 RSI 已实现”或“全面超过所有 agent”。

本轮重新枚举 main 全部 18,326 个跟踪路径和当时的 5,920 个远端 heads。
由路径推导 2,468 个目录、23 个顶级目录；`codex-rs` 10,423、`research` 4,943、
`tools` 1,193、`qualification` 683、`docs` 244 个路径。
main 的 13 个 `.hia` 文件全部位于 research，未见 `.hepta` 后缀。
这里的 main 统计不代表其他 HIA 分支没有实现。
目录及引用清单完整枚举与关键调用链语义审阅是不同覆盖层级；本轮没有声称逐行复审所有分支。
上轮较广的树与语言扫描及其边界保存在[基座 README](../README.md#二仓库覆盖及版本边界)。
本轮未恢复 main 已撤回的敏感原件，也未读取旧研究的封存正式 E。

### 与现有整体方向的关系

本报告从属于现有[全局开发规范 v8](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/DEVELOPMENT.md)，不建立另一份全局执行权威。
该规范的目标已是有状态、向量化的 DecisionCell，组成类型明确的 Neural Circuit，再由稳定端口封装为 organ/CNS。
共享 base、organ adapter、cell adapter/head，事件驱动的稀疏激活、快执行与慢学习两循环，均已有明确设计。
TaskFlow 的持久 run/step/outbox/reconciliation 是 Circuit 的执行基础；应沿现有模块演进。
当前问题主要是这些目标与实际单标量 Reader、分支组合、参数消费和长期效用证据之间的差距。

该规范将 Laya 作为初始可训练实现候选，同时明确后端中立及未因此激活产品。
所以先测实际可部署的共享 encoder/小头，再比较 Laya 或其他候选的质量、驻留内存和全费用，
不能仅凭名称确定最终 stem，也不需要每个实例复制完整模型。
NDU 主体仍只有 System/Domain/Agent/Episode；DecisionCell 是所属主体的局部计算与适应单元。
细胞或 organ 的组合不等于另建 NDU 主体，也不要求每个细胞同步调用中央求解器。

[静态 STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/STATUS.md)
列出40模块、205合同、67持久域、91工作包，并明确动态事实另查真实候选。
这些清单和旧 baseline 标签不是当前分支运行完成率；下文将实际新增代码与运行结果单独核对。

### 已有增量应复用

- [主线角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-types/src/cell_role.rs)
  是 11 个语义枚举值；运行时 `CellDefinitionV1` 没有按七谱系通用分派。
  HNMF 的七类记忆群体是另一套分类。
- [typed-owner 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f42e3301166abb982cf98653c71f2cee1fd436d9)
  已有 sealed `CellKernelV1`、泛型 checkpoint、第二种 Temporal 内核和冷恢复兼容。
  保存的历史 gate 为 330 passed；本轮未重跑该 Rust gate。
  production provider、异构 microbatch、分裂和迁移仍需接上泛型路径。
- [MEM next-use 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/77db76adc3fde321d5b21cd4d3daac2f619e5225)
  已有 append→sync→witness CAS、原锁内 currentness 检查、原 clock/owner 绑定及普通 reader 消费真实 head。
  保存的历史 gate 为 593 passed、10 skipped；这不是本轮执行结果，也不是断电或新任务泛化证据。
- 七谱系基座已经记录 43 个 HIA 数值核、50 个新进程恢复核对和真实迟到反馈。
  研究宿主与默认产品仍是两条路径。角色名、内核数量和单测数不能换算成完成率。
- 元数据增量核对补入此前遗漏的 [robust-credit 候选 `546cc151`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/README.md)。
  其 [CJ06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/CJ06.md)
  已将 Temporal 与 MEM 放在同一 journal/witness，验证双未决次序及截断恢复；两项提交仍分开，未证明业务原子发布。
  [可选普通 Agentd 学习入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/AGENTD.md)
  已接来源、拟合、选择、下一任务及两代冷读，采用/保持场景使用受控模型与评分键，默认命令行不自动启用。
  [21 库/25 导出候选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/CANDIDATE.md)
  包含 20 个标量库和一个借用缓冲区寄存器；其历史三包 gate 为 959 passed、8 skipped，后续不同切片不可累加。
  已核对 [candidate_image.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/candidate_image.py)：唯一 buffer 导出是固定寄存器 `f0`，不是批量矩阵头。
  因此本轮定位为针对 SITE 范围限制的明确向量 profile 与新域实验，不宣称全仓首次使用 buffer 或批量计算。
- [native-gate 最新 `3c3ceed`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c3ceeda60689fb16cc51c16f2416ef72471b6ed/research/cell_system_audit_20261225/selected_next_use_v1/README_ZH.md)
  已完成原 ArtifactOwner 选中头的一次普通 Reader 再消费，Q24 得分同为 8,235,710，外层 durable exit 0。
  它新建消费者参数 owner，不等于恢复旧 CellParameterOwner；该已预测窗口不增加独立泛化样本，physical I/O 成本仍未完整。
  上述均为新增核读的上游记录，不是本轮重新执行的 Rust gate 或实验。
- 新 NDU 分支的[自然四模态接口审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93e79359785803ff055f9bd7e1b972f1cf2ba1dd/experiments/multimodal_output_portfolio/natural_four_modality_audit_20261225/README_ZH.md)
  定位了旧 16 个 context 的 64 次真实 encoder forward、四路 768 维冻结表征及 head8 anchor。
  旧一次 stateful 更新的 proxy 增益与实际 codec 退化方向相反；`93e7935` 快照侧重恢复接口/原件身份，未新增自然训练。
  因而不能称全仓没有真实多模态前向；默认产品接线、新 profile 迁移与未见数据的品质仍需分别验证。
  后续只定点核到 `2da76ba2706f226b9183ca3a16e3c7d138e5cf9d`：[1,024 例原生复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/hepta_all_boundary_control_20261225/native_validation_replay_v1/RESULTS_ZH.md)
  真实覆盖旧 validation 的 59 条 depth-2 路径、128 次 refinement，原生与 NumPy 最大绝对差约 `1.15e-14`；不增加独立 holdout。
  [策略准入及采样修复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/INPUT_CONTRACT_REPAIR_ZH.md)
  统一冻结 NPZ 元数据/child identity 检查，修复精确 CDF 及零概率尾隙；保存的 Rust gate 为 352 passed，本轮未重跑。
  [真实 Colab 验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/control_qualification_20261225_418/README_ZH.md)
  复验有限可见反馈及指数矩校准；另有[一般递归偏好参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/recursive_observable_feedback_20261225/THEORY_ZH.md)
  的本地 162 配置/2,484 完整策略对照。这些已超出单纯接口恢复，但仍不是新增自然训练或普遍收敛证明。
  [最新旧结果核账](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da76ba2706f226b9183ca3a16e3c7d138e5cf9d/experiments/multimodal_output_portfolio/audit_20261225_418/LATEST_RESULTS_REVIEW.json)
  中两 seed 的 all8 仍选静态路线，continuous 所选路线均零 allocator 调用，独立 confirmation 为 0；不能把校验通过当动态分配优于直接基线。

**分支边界：上述实现不是一个累积产品版本。** 定点树核对确认 `546cc151` 不含 `77db76ad`
的 parameter Reader、next-use、ordinary SequenceCell stage 与 canonical V3 文件；它有自己的普通学习入口和 CJ06。
所以两边成功记录不能相加为一条已闭合运行链。须先在同一组合 commit 验证，具体符号、调用次序和
数值范围约束见 [INTEGRATION_GAP_ZH.md](INTEGRATION_GAP_ZH.md)。

## 二、如何选择“干细胞”

基本单位定义为带谱系、版本、状态和受限端口的计算单元：

`Cell = (identity, lineage, role, kernel ABI, parameters, fast state, eligibility,
         time constants, typed ports, budget, generation)`。

共同 stem 包含共同执行契约与可共享的不可变 encoder。每个实例保留私有小头、状态、
资格迹及更新规则；按任务条件分化，而不是给每个实例复制完整大模型和工具进程。
同一 encoder 的缓存键至少包括输入内容、可用时点、缺失掩码、用途及 encoder/preprocess 版本。
不能仅凭文本相同复用跨时间或跨权限的观察。
现有[仿生规范中的 Laya 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)
还指出其输入联合编码 question、options 与 state。不同问题或动作选项不能只按 state 命中旧 embedding；
共享权重不自动节省这次前向。若采用独立的公共感知编码与私有决策头，必须检验拆分后的信息充分性和任务质量。

四类初始内核是：小型数值头、显式时间的动态核、持久读写核、确定性服务核。
它们共享宿主生命周期，不要求拥有相同 checkpoint 字节布局。
具体 encoder 先采用当前实际可部署版本作为冻结基线，比较独立编码、共享编码、共享加私有适配器。
选择指标为任务质量、负迁移、冷启动、驻留内存、总延迟和训练成本；不能仅按参数量选择。
语音和图像前端可不同，时间/缺失/来源接口一致即可。

七是目前合适的职责划分，不是生物学或最优化定理。谱系内允许时间常数、容量、
私有秩、回放率连续变化；只有冲突长期状态或净收益值得时才产生新实例。
仓内 7..128 实例及默认最多两个可塑实例是研究配置，不能当成最优数量。
先比较一个通用单元加七端口、固定七实例、连续表型七谱系、再加分裂合并四组。

## 三、七类的实际进度与具体下一步

下表基于[已有逐角色源码映射](../ARCHITECTURE_ZH.md#3-七个职责的实际进度和下一次实验)
和上述各个未合并增量。表内同一行可以包含不同 commit 的成果，不表示它们已共同运行；
七个 head 也不等于七个已绑定 owner。每一行均须在同一组合版本沿普通任务起点追踪到下一任务消费。

| 谱系 | 已有研究/工程实现 | 主要剩余缺口 | 下一项 HIA/集成工作与验收 |
|---|---|---|---|
| PERC 感知 | Q24 小头、掩码、共享编码研究、vote_encoder；旧自然四模态实验有真实冻结 encoder 前向，部分序列配置仍仅标量投影 | 默认产品多模态 stem 接线、完整特征/时间身份及未见数据品质 | 批量 feature-window ABI；同输入共享/独立编码逐位核对，再测任务质量和负迁移；本轮 matrix readout 解决共享向量消费的一部分 |
| MEM 记忆 | MemPair/CJ04、版本信用、parameter journal/next-use；新候选 CJ06 共享 Temporal/MEM 恢复点及实际写入追溯 | 参数记忆尚无同路由 exact reader 优势；跨故障与跨服务业务原子发布未全部验收 | 复用 CJ06，检索/写入分别计费；回放/撤销/迟到/断电注入；对比精确键、同成本检索、均匀回放 |
| PRED 预测 | GRU/BPTT、SSM、Temporal、gain_predict；新 moment-ridge 在固定 V2 的真实 Reader 有正改进 | 原头范围/表示限制仍依任务而异；跨域和不规则时间的质量未证 | 本轮向量头与旧盒内 moment-ridge 分开比较；再加多时域概率输出、显式 dt、校准；对比持久值、岭回归、GRU、SSM |
| CTRL 调控 | NDU 有限决策、WRITE/HOLD/RESET、view_gate；季度购买门槛有预设净分正结果 | 正结果对尾部及价格敏感；计算、通信、等待成本未统一计入 | 从真实 MEM/PRED 后果构造继续/停止/询问价值；与同信息阈值、动态规划及等读取成本扩张比较 |
| ACT 执行 | 请求身份、未决恢复、计费读取；受控 Agentd 已完成 128 笔物理输出后的真实经济结算 | 受控回显服务不等于可信边界外的真实工具效果与生产发布 | 复用现有任务/结算入口，接可撤销外部任务；提交前后中断，核验重复效果、未决恢复与独立后果 |
| VERIFY 验证 | 来源、冷读、loss 检查；签名账本保留负效用且拒绝错误动作/结算；本轮全批预校验 | 同一操作者控制的测试密钥/服务不等于独立评价；相关错误仍待测 | 精确 checker 与训练评分员分开；正常边界+错误输入共同验收；锁定正式评价版本和信任边界 |
| LEARN 学习 | 局部训练/权重编辑；可选 Agentd 两代采用或保持与冷读；季度跨组规则继承 | 既往112次选择全保持，其他受控采用也未证明跨域改进器增强 | 接真实外部回执至下一轮训练；MEM/PRED 四种更新组合；固定底座交换改进器，计入搜索/验证全成本 |

Communication 是所有谱系共有的传输能力；CTRL 合并 Value、Decision、Planner、Router，
其余分别映射 Representation、MemoryRead、Predictor、ActionProposal、Evaluator、Plasticity。

## 四、必须保留的反证与设计含义

[memory-v6 历史报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/qualification/memory-cell-v6/RESULTS.md)
记录 known language 128/192、OOD false accept 13/96，未过门；参数 reader 对同路由 exact reader
没有准确率增益，延迟约 1.80 倍。完整搜索成本下 split 两预算均 0/5 净收益，
learned routing 工作量比强固定路由高约 39.3%。这些是历史记录，不冒称本轮复跑。

[两代迁移](../TRANSFER112_ZH.md)的 112 次选择全部保留父代；96 个实际更新在同一后续
350 个窗口均更差。这 96 对不是 96 个独立数据域。
[改进器交换](../DISCOVERY_ZH.md)第三代对初始程序 1 胜 5 平 2 负。
更新成功、程序可编辑和净能力增长应分别衡量。

[SITE 下界](../SITE_THEORY_ZH.md)给出旧49参数头在曝光C区段的平方损失下界约0.09040789，
而同六通道趋势岭回归诊断值0.036989。信息投影秩与读出范围限制先于优化器。
因此本轮优先扩大明确数值域并提供真正向量输入，随后用新域检验；曝光C只作开发复算。

### 新增上游候选中的正结果及边界

[moment-ridge 固定 V2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3c3ceeda60689fb16cc51c16f2416ef72471b6ed/research/cell_system_audit_20261225/moment_reader_validation_v1/REPORT_ZH.md)
在三个 subject、151 对窗口/302 次普通 Reader 中，六组等权 Brier 从 0.2500023108 降至 0.2471799660，
改善 0.0028223448，超过原门 1/512；平衡准确率从 0.49562458 升至 0.68170046。
这是旧表示与 box 内一次研究选择的正结果，不推翻另一个曝光 SITE C 区段的下界，也不等于多代收益。

[M4 Quarterly 全部 24,000 条](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER.md)
每方法各预测八个未来位置，共 192,000 次；主继承者误差 68,337,279、购买 142,380、净分 14,831,471。
它超过九个预设对照，相对初始固定规则 +138,039；相对最强主对照“只学相位强度” +58,862。
但逐条差值截到 ±512 后为 −52,119，针对性删除最有利 27 条也反向；23,930 种完整定点轨迹不等于独立任务域。
次要组合净分 16,020,768，相对 B 四选一 +49,438，少买 11,074 次但误差多 659,298；八组四胜四负，
去掉最有利一组为 −12,929。其固定路径优势要求读取单价 >59.54 点；计算、传输、验证尚未折入任务点数。
[留一周期修正](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER_OPTIMISM.md)
事后增加净分 766,973，不能当独立确认；[月频方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/MONTH_PLAN.md)
才预设新频率及两种等读取成本扩张对照，本次核读未见其结果。季度结果不能外推为跨域、全计算成本或 RSI 优势。

[真实 Agentd 结算切片](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/546cc15113cb397f4d9748a27e31d845997fd268/research/seven_cell_robust_credit/QUARTER_HOST.md)
将 128 笔输出后的经济效用签入账本，34 正/56 零/38 负，合计 +500；动作不符或拒绝结算时不追加。
历史 Agentd gate 343 passed、6 skipped；模型/评分仍在同一可信测试环境，未用这些回执再训练并独立验收下一代。

## 五、近期研究转为可检验干预

这些是软件实验假设，不把生物观察直接当成 Hepta 的性能证明。

| 原始研究 | 对 Hepta 的具体启发 | 必须保留的对照 |
|---|---|---|
| [Nature 2025：皮层细胞连续分化](https://www.nature.com/articles/s41586-025-09644-1) | 固定谱系中允许连续表型和阶段性分化 | 固定七类、连续配置、额外分裂同预算比较 |
| [Nature Communications 2026：GLE](https://www.nature.com/articles/s41467-025-66666-z) | PRED/LEARN 的局部时空信用、资格迹与在线动力学 | 同信息 BPTT/adjoint；局部学习不等于无需梯度或无需训练 |
| [Nature Communications 2026：iTDS](https://www.nature.com/articles/s41467-026-70920-3) | 慢输出统计调制可塑性，抑制更新震荡 | 同回放预算、普通衰减、固定学习率和 BP；慢调节不单独升格为新谱系 |
| [Nature Neuroscience 2026：星形胶质时序](https://www.nature.com/articles/s41593-026-02448-0) | MEM/CTRL 保存慢变量和跨事件状态 | 时间常数匹配的普通平滑器；相关观察不证明软件必须模拟胶质细胞 |
| [PNAS 2026-12-14：目标配置动作编码](https://knowledge.uchicago.edu/records/n4ydr-xzm14) | 固定观察改变目标/费用，测试CTRL动作是否按效用变化 | 目标打乱、普通条件策略、同信息最优阈值 |
| [Science Advances 2026-11-25：价值及不确定性](https://www.science.org/doi/10.1126/sciadv.aej2870) | 联合估计价值、置信与相关错误 | 单头校准、独立核验、同费用多头；相关头不能当独立投票 |
| [aNCA，NeurIPS 2026 作者实现](https://www.neural-cellular-automata.org/) | 输入依赖邻域与动态通信 | 固定图、普通图算法、长程连接，计入迭代和通信成本 |
| [HyperAgents，Meta 2026](https://ai.meta.com/research/publications/hyperagents/) 与 [ALMA，NeurIPS 2026](https://yimingxiong.me/alma) | 更新规则、搜索器和记忆布局也进入可编辑空间 | 同底座、同预算、固定档案与平面搜索；新名字不能替代跨代归因 |

## 六、可证明的局部性质与 RSI 的实验定义

**稳定性。** 若共同输入下某状态更新满足 Lipschitz 常数 rho<1，每步离散/量化误差不超过 eps，
则误差递推给出 `e_t <= rho^t e_0 + eps*(1-rho^t)/(1-rho)`。
这是有前提的稳定性保证。硬路由阈值、状态重置和分裂需要另证边界，不能直接套用。
对于多个相互反馈的细胞，rho 必须约束完整耦合更新，不能只检查每个细胞的自反馈系数。
[本轮耦合推导及原生实验](COUPLED_STABILITY_ZH.md)用两个固定2×2系统验证这一差异：
局部系数1/2的合法网络仍可在32步放大约1262倍；另一普通行和大于1的系统可按正权向量收缩。
64次HIA调用全部匹配精确参考和误差界；这不是实际七谱系业务网络的稳定性证明。

**表示下界。** 若 q(x1)=q(x2) 而所需输出不同，任何只读q的后继f在两点中的最大误差
至少为两目标距离的一半（由三角不等式）。调权无法恢复已丢失的信息；要先改变观察/表示。

**分化收益。** 对亚群z和有限动作a，允许按亚群选动作的收益上界可写为
`E_z[max_a Q(z,a)] - max_a E_z[Q(z,a)] - C_full`。
所有亚群共享同一个最优动作时，前两项相消，新增实例只有成本。
而允许读取z的普通条件路由也能取得第一项，所以这个信息收益本身不能归因于“更多细胞”。
独立状态、不同更新时间或更高效执行还需单独消融；状态存储、通信、搜索和恢复都进入成本。

**批量头。** Q=2^24、d<=64、输入[-Q,Q]、权重与bias[-8Q,8Q]，
每一累加中间值绝对值<=8(d+1)Q²<=520Q²<2^58。
clip 为1-Lipschitz。输入、参数各一次最近舍入，加最终一次舍入，d维预测误差界为
`(9d+2)/(2Q)+d/(4Q²)`。已量化行再求特征时需重新累计误差，不能套单次舍入界。
这些只证明本数值域的性质，不证明通用编译器或全程序安全。

**采用保证的条件。** 对每轮在开发历史条件下重新独立采样的差值Delta∈[-1,1]，
可用 `mean(Delta)-sqrt(2*log(1/delta_t)/n_t)` 作保守下界，并令sum(delta_t)<=delta。
这是条件独立采样及预定预算下的Hoeffding/union-bound论证。
相关时间窗口、反复查看的holdout或事后挑选候选不自动满足前提；本轮时间序列不宣称该概率保证。

**RSI。** 将底座B与改进器I分开。固定原底座，比较I_old与I_new产生后代的未来质量与完整成本；
再在另一底座复核，交叉四组(B_old/B_new)×(I_old/I_new)。除任务得分，还测保持能力、
学习曲线、跨域迁移、候选/验证/路由/通信/恢复总费用。提高最终得分但搜索更久不自动是改进器变强。
用[NDU项目规范](../../../docs/learning/NDU_FBSDE_SPEC.md)统一单位；将计算、等待、记忆与保持损失
纳入效用时必须说明价格标度，不能任意拼成“全局最优”。

## 七、实现次序和退出条件

1. **本轮完成的数值切片：** 真正HIA向量多头、完整预校验、精确oracle、可复现构建、
   scalar/batch/NumPy成本。本轮结果以README中的实际运行记录为准。
2. **统一生产执行：** 先组合typed-owner、next-use及robust-credit各自已验证的接口，禁止把分支成果直接相加。
   新affine参数须建立真实CAS布局与runtime身份；signed的±520Q合法域不能直接进入旧±8Q receipt。
   再将显式role→kernel/state/model ABI/update objective映射接入默认安装与真实Worker；在同包同代验证
   外部任务、独立评价、实际下一次消费及跨服务恢复，不重复实现已有受控普通任务和冷读路径。
3. **多时间尺度：** 动态核明确dt单位、事件时与可用时；MEM保持依赖至迟到反馈结清；
   兼容原Temporal的宽整数中间值，不能静默缩窄时间范围。
4. **联合学习：** 保留/仅改MEM/仅改PRED/两者都改分别选择，一次发布完整版本集合。
   同时比较固定小头、精确记忆、梯度训练、直接编辑和便宜条件规则；收益计入完整费用。
5. **分化与RSI：** 先通过四种组织消融，再把改进器代码与记忆schema作为可回滚候选。
   用新的任务域和新未来段检验多代净收益，既存曝光数据留在开发侧。

当前开放项是默认生产与共享多模态stem接线、跨故障及跨服务业务恢复、稳定跨域学习净收益、
全成本分裂优势、改进器多代迁移。上述全部闭合之前，不把研究分支标记成生产完成。
