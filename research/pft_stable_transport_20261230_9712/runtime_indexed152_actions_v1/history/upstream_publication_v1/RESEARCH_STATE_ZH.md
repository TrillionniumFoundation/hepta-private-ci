# PFT、Hepta Cell 与 HIA：当前研究状态

本文件以实际已保存证据更新状态。旧过程记录仍在各版本目录及Git历史中；此前累计的状态全文保存在[69484581快照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/69484581c57cac09b493b52e65925f0df83f0212/research/pft_stable_transport_20261230_9712/current_research_v1/RESEARCH_STATE_ZH.md)，不再把旧“准备中”段落排列为最新结论。

## 新完成的两条实际链

**Native176 同进程配对验证通过。** 一次精确rank-one构造和176次真实模型前向、2272个输入位置完成。12个teacher与12个递归步骤的margin均≥1，最小1065111/1048576；64个已曝光保护输入的完整50304维logits与配对父模型逐位相同；4条序列到达冻结EOS。88对hidden、未编辑50303坐标以及最终76参数恢复全部通过。Root保存字节算术审阅7472项通过，另一独立身份/成本审阅11631项通过，均无新模型重跑。[完整报告与原件索引](../rank_one_actions_matched176_v1_actual/PFT_Native176_Matched_Result_20261230_ZH.md)。

原状态仍为 `completed_matched_pass_historical_drift`：八个matched门通过，独立historical门失败，combined=false。当前同进程反事实效果与旧环境逐位重现分别记录。64例属于开发暴露数据，不能作为新鲜泛化样本。完整原始两ZIP、77件admitted源及所有审阅记录已保全Library；签名下载配置不发布。

**HIA Variable24 V2R1 真实机器资格完成。** 新链8个mutation、1个context、2次构建、48次VM、48次native；326项保存记录检查通过。17件服务工件2315682字节完整收取，包括object与ELF。有效N覆盖1、2、12；未执行140个模型hidden、N64或生产adopt。[完整实际报告](../hia_variable24_v2r1_actual_v1/ACTUAL_RESULTS_V2R1_ZH.md)。原注册UNKNOWN已按原request-key对账，旧context的E_HIA_NAME拒绝保留；R1仅修正module名称与已独立修复的响应解析路径，不修改195个源op、ABI或24个字面案例。

## 新完成的 geometry 与合成 wire 桥接控制

固定原 Native176 几何的唯一一次桥接小控制完成40/40（16返回、24预期拒绝），66对闭球严格分离；generation=2 的6272B body SHA256 为 `ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac`。完整请求、高位u64错误拒绝、原始日志、前后源身份及wait4费用均已保留。[报告与原件](../native176_variable_index_bridge_delivery_v1/ACTUAL_RESULTS_V1_ZH.md)。

本次实际runner/Core/VM/ELF/模型调用均为0；运输回执为明确标记的合成控制。child CPU0.115376s，launcher观察的owner及已wait后代CPU0.294802s，后者包含前者。**152 forward的真实HIA索引—Runtime—模型联合验证仍为SOURCE_ONLY**，不能由这里的geometry与合成wire通过推定真实联合已完成。

## 已冻结的 indexed12 Runtime 联合验证源

真实联合验证所需的 381 件源闭包已冻结，连同清单与说明共 388 件文件保全；其中包括固定 Hepta 提交的 339 个 Python 模块、25 个 Runtime 模块和明确的 owner/worker 入口。[源、协议与预算](../runtime_pythia_indexed12_provider_v1/README_V1_ZH.md)。计划为 152 次模型前向、2032 个输入位置及 88 次 HIA native 子调用。全部仍标记 SOURCE_ONLY；接口控制与实际模型验收分别设门，旧布尔路由协议不被静默替换。

本地首次接口资格尝试在进程所有权初始化时因 `/proc/self/task/5/children` 不存在而退出，owner 记录 `start_attempted=false`、`handle_returned=false`、`terminal_unknown=false`；没有启动接口 child、模型或 HIA。完整失败原件已保留，新 Actions 环境准备沿用此前 Native176 成功的真实 Linux runner，并在模型运行前先完成接口资格。本失败说明当前执行环境的进程视图不适配该 owner，不能当作接口或模型算法的负结果，也不通过放松所有权检查回避。

## 当前问题与证据对应

| 原目标 | 当前可支持结论 | 尚需完成的义务 |
|---|---|---|
| 从输入输出反推未知历史权重 | FBSDE解的唯一性不推出系数场可识别性；已有明确非唯一反例 | 额外观测、结构与选择原则须先固定，不能把缺失信息当待优化参数 |
| 求满足指定行为的参数场 | 固定父body、结构约束和有限状态下，已有闭式rank-one、共享key约束及有限自回归实现推导 | 跨分布与大模型规模、真正新鲜整轨迹验证 |
| 存储后的真实模型编辑 | Native176当前12Cell完整词表与递归效果通过 | 原生算术图的全域形式证明；历史逐位漂移保持失败 |
| HIA可用性 | indexed13与Variable24的有限VM/native资格通过，object/ELF完整保留 | 真实模型输入运输、生产调用、全输入机器语义与多平台资格 |
| 完整F32输出持久保存 | F32 raw sidecar V2原锁offline构建、12父控制和4个受控SIGKILL恢复通过 | 真正checkpoint/lease/驻留tensor生产闭环、断电情形 |
| Runtime接口 | Provider八组合成控制通过，1023项保存记录核验通过 | 实际模型后端与生产owner接入；合成控制不替代模型调用 |
| 去中心化权重编辑 | 本地四分块精确合并与共同见证相同 | 四个独立运营商的覆盖、传输、故障、成本和版本一致性实测 |
| 高效训练与净效用 | 已有具体构造/执行成本及私有NDU诊断、实际负结果 | 匹配任务的强基线比较、真实新候选效用与跨来源收益 |

## 已完成理论及其范围

[有限自回归Cell实现](../finite_autoregressive_cell_realization_v1/FINITE_AUTOREGRESSIVE_CELL_REALIZATION_V1_ZH.md)把逐前缀完整词表严格margin、固定body和停止合同连接到完整序列及EOS。相同量化key可以共享可行补丁；同一实际状态的相反严格目标，或共同margin系统不可行时，构造不能实现两者。

[保护预算和容量](../preservation_capacity_v1/PRESERVATION_AND_CAPACITY_V1R1_ZH.md)给出可达条件、最小能量和泄漏界。固定128保护hidden的实际实秩为128；要求理想完整logits精确不变且只改一个全局线性头时，ΔW必须为0。该结果不排除非零容差或条件参数场。[完整父轨迹first-hit推导](../autoregressive_first_hit_retention_v1/README_ACTUAL_V1_ZH.md)给出条件保留率界；独立新鲜整轨迹、系统失败概率与自适应版本预算不能由已曝光token计数代替。

[共享key参考构造](../shared_group_reduced_margin_reference_v1/README_ACTUAL_V1_ZH.md)在固定小规模有理数问题中完成32次API控制、266项断言和333项Root保存记录核验。它没有执行生产模型或网络。

## 保留的负结果和成本

原共享全局头在新64输入上的严格保护为0/64，argmax保持63/64；完整原始数据保留于[joint76_new_retention64_actual_v1](../joint76_new_retention64_actual_v1/ACTUAL_RESULTS_V1_ZH.md)。Native88 V5的三个单位margin不足、历史身份失败也保留于[原报告](../rank_one_actions_native88_v5_actual/ROOT_ACTUAL_V5_ZH.md)。Native176采用新的当前父anchor构造，不倒改这些结果。

Native176完整科学child CPU26.285940s、wall31.377400565s、RSS735764KiB。Actions science阶段已包含它；七个互不嵌套阶段CPU合计42.909743s，不能再加一次内层CPU。Variable24服务CPU/RSS未返回，保持null；95.253s是coordinator工具跨度，64.684s是context客户端窗口，不能称为CPU。详细包含关系见各实际报告。

本地Physical4原精确计算CPU11.259702s。common四次单播和双向payload合5757740B，相比1536B最终F32行补丁大得多；它不是四主机实验，也不支持去中心化通信加速结论。

AlphaEdit、StableEdit、MEMOIR已有[源码审阅和冻结比较设计](../baseline_execution_static_peer_v1/EXECUTION_PATH_REVIEW_V1_ZH.md)，尚未执行匹配基线，不报告SOTA或训练加速比。

## 私有NDU与当前开发路线

私有原始数据、动作/收益记录及相关Cell推导仅在[hepta-papers的研究分支](https://github.com/TrillionniumFoundation/hepta-papers/tree/journal/jmlr/research/ndu_net_utility_repair_971240_v1)保全，不复制到公开仓库。固定射线头的实际零增益、可观察单Cell诊断与后续完整Actor验收按独立版本记录，条件证明不代替实际新策略净效用。

当前继续推进真实body→可观察key→完整head→原pooled目标的完整验证，并将已通过的HIA索引接口与Runtime生产接口作明确接线。正常HeptaRuntime链已用于HIA资格；此前Colab提交前所有权拒绝、Kaggle未就绪以及未完成请求的UNKNOWN分别保留，未通过改所有权门或重放旧未知请求绕过。GitHub Actions仅承担已冻结的独立后备实验。

全仓路径清点不等于所有文件语义审查。先前覆盖记录是10个仓库、11个完整ref加PFT子树共568001路径，语义读取48份完整、3份局部。生产安全、跨运营商收益、全平台机器证明和完整大模型训练不能由这些有限资格统一标为“所有blocker闭合”。

