# HCSN blocker 统一台账

[机器台账](BLOCKER_REGISTRY_20270101.json)保存精确来源、计数和历史对象；[README](README_ZH.md)提供能力导航。本次四入口原像固定在 `f77277696007462888bb1880ec41c938d67c3683`。此前 **35 个有限闭合工作包**的对象字节全部保留，本次新增连续单 Cell V4、森林当前本地面板 V5、causal belief 和 F2 共 **4 个有限子范围**，合计 39；原 12 个 blocker 的身份不变。科学检查、原生调用、实际任务和采用不能相互抵消。

## 本轮有限闭合与失败

| 工作包 | 实际结果 | 尚未关闭 |
| --- | --- | --- |
| 有界单事件 upwind V3 | 独立 CI 163/163，103 次求解入口＝95 完成＋8 预期拒绝；实际 CPU 限额 (240,240)。原 V2 的 (240,245) 配置偏差及 162 项结果保留 | 一般连续域误差、多 cell/多命中、真实 owner、HIA、设备与采用 |
| 中心中点与根 dual 灵敏度 | 本地与 CI 各 282/282；每运行 144 入口＝131 完成＋13 预期拒绝，含 2 次旧 upwind 基线。CI 53253391173；同粗网格 Newton 每族 6 次，二分 21/22 次 | 同协议重放不是新样本；历史连续 V2 的 [.1671,.4751] 宽界保留，后继连续 V4 已通过固定 .35 风险门；同风险微小费用增益仍未验证 |
| 77 维双字实际消费者 | 49,985 次原生产者调用；旧 639 条严格约束通过，637→643 且原正确终点零损失 | 全事件 RMSE 严重失败，原版未采用；双字核不是全模型 FP32、单字 checkpoint 或 HIA/设备资格 |
| 终端查询投影的旧面板 | 新身份 `b044214f`、CI 53254910938 共 62,465 步，其中旧面板 49,985、新 192 面板 12,480。旧 637→643、零回退，other767 RMSE=.0006092221075543238，COLD/目标非终端均 0 | **同一运行的新 192 面板失败：150→148，static 索引 10/50 回退；总体 RMSE=.0003993189588266476 通过不抵消分类失败。此版本禁止 adopt** |
| 连续单 Cell 包络 V4 | 固定原反馈、2,584 单元／34 时间层、11,511 C1 检查；独立保存原件复核 8,285 项。风险上界 .3243182328966097≤.35，原 J 区间 [.1235466828488127,.1626834128934927] | 同风险 Newton 微小增益、多 Cell／多 reset／部分观测、完整费用和真实 owner；此连续 V4 与森林面板无资格继承 |
| 森林共享整数预算／本地 V5 | 32 小案例、16/64/128 Cell 三路径、16 拒绝、3 根拟合、5 计时对；2,110 断言通过，最大 scaled 误差 4.740999259844614e-15 | 旧 run 53278052494 绑定 173981a，曾排队超过 10 分钟且无产物；独立 pocket4 同面板 2,110 项及 102 项原件读回已通过；GitHub 新 run 的单次观测仍为 queued。V4 的 1,977 项原通过与后续极小 dual 下溢缺口均保留，连续多 Cell／owner／HIA／完整费用仍开放 |
| causal belief 有限确认 | 原 GitHub run 53262601137：旧 637→643、新 153→156、零观察回退；独立保存数组 4,602 检查，192 轨迹＝96 镜像 seed 对 | 已暴露输入不能作下一版未见确认；同信息纯 Bayes 事后 172/192 与其 markov 50→48 回退须按原合同比较；全模型 FP32、HIA、设备及采用未闭合 |
| F2 独立 V2 研究链 | 三 producer 阶段、18 原件绑定、三个冷进程、ResearchStore 采用/重试/回滚；758 保存字节检查，旧 72,000 概率标量差为 0 | 复用原 12,000 已暴露历史，新增独立样本/训练/HIA-native 为 0；独立 profile 不覆盖 F1，非生产/CellJournal 采用 |

控制的源码、协议及原件见[有界控制规范入口](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/README_ZH.md)；读出分别见[原双字失败](../../tools/hcsn/quadratic_readout_fp32_20270101/RUN_ZH.md)和[后继终端结果](../../tools/hcsn/terminal_projected_readout_20270101/RUN_ZH.md)。此前四项保持原身份；本次新增四项的规范路径和精确计数见机器台账及 [公共源审计说明](CURRENT_AUDIT_20270102_ZH.md)，只关闭各自子范围，不能把整个运行或父 blocker 标为通过。新 192 输入在首次评估前冻结，如今已暴露；后续修复必须另取隔离确认输入。96 个镜像 seed 对不能算 192 个独立随机样本。

固定 dual 下更低的风险可伴随更高原费用；小网格拟合余量不是连续物理风险保证。原单事件合同仍要求 active 初态、D>0、λ>0、0<T≤确定不应期。同样的动作、信息、费用和终点必须保留，不能通过改目标、时钟或价格制造收益。

## 当前 blocker 与退出条件

| ID | 已有范围 | 剩余差距与完成条件 |
| --- | --- | --- |
| B1 多观察通道 | 有界整数赔率、H/M 与费用区域各有有限资格 | 接真实观察律、费用、绝对截止与原 owner；同信息、同任务、同物理成本比较强基线及保持 |
| B2 完整状态分布 | 原时钟、释放、精确余时、固定反馈及三面板完整核科学结果保留 | 原件回收/资源终态、参数切换、未覆盖域及层数误差；每个消费者依赖独立验收 |
| B3 有限观察 owner | 原控制与持久状态合同存在；有限 Workflow 后继不能替代真实观察接纳 | operation/attempt/decoder/head/state 与费用、pending、绝对 D 同链；收费失败、UNKNOWN、丢 ACK、重开和不补额度 rebase |
| B4 原生计数消费 | 固定 24 案 VM/native 帧及原 HIA owner 生命周期已过 | 实际 PRED/Agentd 消费 Beta 积分和归一化后验，核待定、撤销、费用与恢复 |
| B5 PRED 任务与保持 | 连续先验长结构流已完成 | 原任务确认/采用门仍未过；冻结候选与未暴露保持集，保留相关性、完整费用和原门 |
| B6 原生组合门 | 原 57 源、五库实际 797 测试：779 通过、18 失败 | 独立修复原 18 失败；验收完整五库、54 必需项、两个 capture 目标与 fix/fmt，不以另一包门替代 |
| B7 共同预算／时钟／NDU | 固定反馈、连续单 Cell V4 及森林预算当前本地面板 V5 各有有限资格 | 同风险微小 J 收益、多 Cell 连续风险与真实联合状态/WAIT、共同费用、有符号 J/V 与 NDU Q32、持久 owner/pending/receipt 和采用 |
| B8 profile 准入 | 多通道 profile 的三个冷进程读取已通过 | 各 profile 独立核 wire、来源、外部观察、物理费用和 owner 恢复 |
| B9 历史云副作用 | **UNKNOWN 原样保留**：旧 arbitrary-prior V3 allocate/执行/释放未核实 | 恢复原 journal 和资源归属，再核同一任务原件与终态；新请求不关闭旧 UNKNOWN |
| B10 R19 V4 云端 | **固定范围闭合**：原 Colab 726 项、核源、回取和原自有资源释放已确认 | 全参数与真实任务仍属 B2/B11；不继承到 B9 |
| B11 实际应用／foundation | 原双字及终端旧面板、后继 causal belief 153→156 有各自有限资格；原终端新 192 的 150→148 失败保留 | 新隔离确认、encoder 校准、同信息 Bayes 强基线按原目标/保持/位移合同比较、全成本、回滚与真实采用；不以其他版本通过抵消失败 |
| B12 Phase／HIA owner | 已知律、Rust/journal、shadow clone、新进程、同滤波器 forecast 及保存的 V5 5/559/14 门有各自资格 | 异 rate/emission 后验迁移、正式 daemon/artifact/clock/calibration、父 cutover 和真实设备任务；格式后源/main 不自动继承 |

连续包络 V2 的 374 单元、2,127 接口与原有理区间见[原结果](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/RUN_ZH.md)。这是原 V2 历史结果：工作流计算成功与风险通过分别记录，原运行 0 次新 PDE solve。后继 [连续 V4 原审阅](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/bounded_actuator_20270101/continuous_enclosure_20270102/v4_b691c3bc/runs/github_v4/RESULT_REVIEW_ZH.md)已验证上述固定单 Cell 风险可行，不重写 V2 为通过。

B7 当前 Cell/global NDU binder 仍为 advisory/DENY_ALL，身份 digest 不是终值 law 或费用评分；真实消费见[接口审计](../ndu_portfolio_continuation_20261229/cell_global_ndu_interface_20270101/AUDIT_ZH.md)。B11 的扰动控制通过不构成分类保持或通用能力保证。

## 必须继续保留的历史边界

- **完整物理核**：原三面板为 44,273 检查、14,735 候选成功；云产物 **11/15** 已核回收（9 件公开科学产物＋2 件私有 attestation），stdout/stderr 两件另计。三份云源副本及主 npz 未取回；原 runtime 为 `FIXED_RUNTIME_NOT_FOUND`，本任务无 release 回执；本地历史 V1/V2 原件也未恢复。[原目录](../../tools/hcsn/stateful_linear_operator_20261231_r19/fixed_budget_feedback_20270101/full_state_kernel_20270101/README_ZH.md)保留每个身份，不能将 NOT_FOUND 解释为释放完成。
- **Phase V5**：此前已解析原 JUnit/stderr，定向 5、完整 hepta-neuron 559、默认 Phase 14 通过；完整包另跳过 1，实际重试 0。跨门 578 个执行 testcase 含重叠，179 个 fixture 重放也不增加独立样本。1,083,210 字节原包目前未恢复，仅审阅与成员摘要保留；原 safe3 recorder 失败继续保留。见[恢复状态](audit_fbsde_20270101_ee51/PHASE_V5_RECOVERY_STATUS.json)及机器台账。
- **旧 B6**：779/18 与必需项 40/14、capture 未启动属于原五库冻结门；V5 的 559 不关闭它。测试源、格式后发布源与合并 main 的身份分开。
- **旧 UNKNOWN**：arbitrary-prior V3、PRED512 原终态/原件、entropy 云前置恢复超时及自动恢复暂停均原样保留。新 CI/新申请不填补这些历史事实。
- **并发 HIA 接受谓词**：fa087980 的 295 条保存比较重放同一 workload，baseline/candidate 为同一 ELF，improvement=0、adopted=false、外部费用 unknown；本次未重取原 measurement/ELF。[限定审阅](audit_fbsde_20270101_ee51/CONCURRENT_HIA_INCREMENT_ZH.md)不关闭 B6/B7/B11/B12。

## 覆盖与去重规则

[70 提交补审](audit_fbsde_20270101_ee51/continuation_20270101/delta_1ed086/AUDIT_DELTA_ZH.md)的固定 head、完整树差分及全文/选段/元数据范围见 README 和机器台账。该历史 head 的执行前包装与组合 store 证据位置缺口按原身份保留。后补 main 的 [F2 实际 V2 资格](../cell_system_review_20261231/composite_real_v2_binding_r0/F2_REAL_V2_QUALIFICATION_ZH.md)已独立闭合上述本地研究链；它不回填旧源资格，也不关闭生产 owner/费用。之后的新 main 不继承该历史审阅范围。

当前固定分区的 217 模块、205 所选旧源 blob 连续性及 1,308 目录身份核对见 [本次审计](CURRENT_AUDIT_20270102_ZH.md)。原 41 仓索引、207 模块分层补审、57 研究线和旧 185/199/201/273 清点均由 README 链接至各自时点；仓库数、refs 数和路径覆盖不相加为“全仓全部证明通过”。不同协议/后端重放、12,000 条已有轨迹和旧检查不重复计为本轮新能力。

人读入口只保留当前决定、差距与规范链接；机器台账保留全部历史对象和精确证据。证明、冻结源、原始失败、独立参考、wire/schema 与作者归属不删除。全 HCSN FBSDE 替代和真实采用仍需各自资格；当前 `all_project_blockers_closed`、`all_proofs_semantically_audited`、`twenty_hours_completed_claimed` 均为 `false`。

新增十模块的固定补审见 [56 源审阅](audit_increment_20270102/HCSN_New_Module_Semantic_Review_20270102_ZH.md)。ACT R3、retention native 与 F2 的有限成功保留；真实 forecast→保持→ACT→owner/effect、概率域与费用统一、新隔离确认仍逐项验收。森林独立 pocket4 执行和读回已经闭合，不再作为待执行事项；原 GitHub 排队和旧云 UNKNOWN 各自保留。
