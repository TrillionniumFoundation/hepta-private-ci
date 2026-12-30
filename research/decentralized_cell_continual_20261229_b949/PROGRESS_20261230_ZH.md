# 持续推进记录与原目标距离（2026-12-30）

时间截点：2026-12-30 17:20 America/New_York。本文按实际源码、原始执行和独立复核更新；前一阶段审计继续保留在本目录。当前研究目标仍是授权轨迹进入可持续更新的 Cell、形成有实际净收益的 Circuit，并最终检验基础模型路线。

## 本轮已经发生的推进

| 事项 | 实际证据 | 当前结论 |
| --- | --- | --- |
| 有限 child 支持的 NDU 极值 | 冻结源 d9288f9；独立 110 位 Decimal/Fraction 参考，1246/1246 检查通过 | 25 个可行直接案例中 14 个区间严格变窄；保留 11 个不相容案例及全部拒绝记录 |
| T02 策略改进 | 同一固定树、真实有限概率律；策略值 −1.474669466431192712 → −1.080866107376658990 | 受控值提高约 0.393803359054533722；旧遗憾界仍约 0.4191338926233410，促成下一轮直接值界推导 |
| 直接值界后继 | 候选 c871f48，独立参考 d59d4a8，域条件澄清 df7708，完整源清单 a73e4f8 | 源码已冻结、全文读回；Actions run 52851541509 在本截点 queued，尚无实验结果 |
| 原生依赖锁门禁 | e468c3 源上实际 Bazel lock-update 18.198 秒、lock-check 2.461 秒，均 exit 0；33 项原始材料已合入 51baedc | 关闭该源的锁更新/检查阻塞；不代替当前 Rust 测试或全仓资格 |
| 当前 head 语义消费 | 独立 selection、CURRENT/full V2、实际三部件 bundle、current head/prior、action 顺序与规范 units；修复已合入 b84a86 | 实现和独立源码审查已完成；最新 20 项新增回归仍待原生执行 |
| Native Replay 到 Cell 观察 | 分支 cabd9a2 已接原 opaque Replay、实际 durable record 和 SharedEncoder；主审查发现待补的 record 字段交叉核对已交实现代理 | 仍在完成实际 writable owner→CellUpdatePort 组合；尚未合入统一分支，未执行 Rust |
| Chain 五类数据分区 | 原分区修复 04a8c60 已沿指定通道发布；后继固定于 PR1120 的 8ec1f0e | 后继本地 20 方法中 17 通过、3 个真实原生用例跳过；发布和原生验证仍阻塞 |

### 有限支持实验的完整交付

[结果、源码和原始包](diagnostics/finite_child_extrema_20261230/RESULTS_ZH.md)在提交 [4cd732ef56ac0368232644aa1c06623000c1f193](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4cd732ef56ac0368232644aa1c06623000c1f193) 内。两个候选进程和独立参考分别实际耗时约 2.3701、2.5895、22.8472 秒；没有据此宣称有限支持版本更快。

原始包保留 193 个文件、966341 字节未压缩证据；ZIP 为 234793 字节，SHA-256 为 `9e78da111423dbe8098ffa739c5e6afdd82c7f1649a3e00cd6ada7a833aa6fb9`。全部原始成员与独立清单核对。这里模型前向、训练、原生 HIA 调用均为 0。

### 为什么继续做直接价值界

原算法在 critic 两侧把残差截成非负数，能保持误差界，却会在真实策略已经最优时留下不必要的区间宽度。新代码保留原非负误差传播和动作选择，使用已计算但尚未截断的 residual 恢复实际价值界，再与旧界取交集。

在共同有效值域、同一实际行动转移律与合法费用下，风险算子坐标单调、sup 范数 1-Lipschitz，逆算子常数为
`1152921504606846976/1170215327175949681`。因此直接上下界合法，交集不会比旧界宽。终端最优值与策略值使用同一 payoff，故终端遗憾为零；非退化 payoff 区间仍保留。

[完整前瞻推导和验收](diagnostics/direct_value_bounds_20261230/PROTOCOL_AND_THEOREM_ZH.md)在执行前冻结。独立参考不导入候选，检查七棵树、14/20 次完整调用、固定单位舍入、全部旧算术计数相同以及未知输入、旧 critic、不相容未选动作、真实逆算子后晚到、持久过期和工作量上限拒绝。新增工作仅为每节点一次值界交集，分类上限和 5877→6004，总上限仍 8192。实际通过与否以 [Actions run 52851541509](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52851541509) 的原始输出为准。

## 原生集成的明确状态

原生 e468c3 六阶段 Mac 请求键为 `b949-round6-e468-native-six-stage-queue-20261230`。提交与同一请求键查询均超时，没有取得 job ID；随后 HeptaRuntime tunnel 不连接。状态是 **dispatch unknown**，不写成运行中、未启动或已经失败，也不重投该未知作业。

b05 原生批次的真实失败继续保留：artifact 256 压力例超时，Agentd 两项失败，Neuron Q24 测试编译歧义。后继已修复相关源；当前 std::assert_eq! 修正避免给 Agentd 添加缺失的 pretty_assertions 依赖。源码修复不是测试通过。Ubuntu 后继将使用同源 CLI、完整 Neuron/artifact/Agentd 和 worker capture 分阶段资格，且仅在全部测试成功后执行 scoped fix 和 fmt。

当前语义 resolver 能消费真实 publication owner、准确 action 顺序、规范 trajectory target units 与当前 prior；实际 backend/artifact 到 encoder、以及本次 request/input 到 feature batch 的绑定，必须由真实宿主组合完成。正在实现的 Native Replay 观察入口使用完整原始 TurnStartParams 字节的显式 Q24 profile，不截断、不把终端标签作为特征。这个有界数值输入 profile 没有完成自然语言 tokenizer 或生产模型 backend 的装配。

## 与 BP、Neural Circuit 和基础模型目标的距离

固定 encoder、固定标签语义、固定归一化和 prior 的二次头目标可以直接求解；合并兼容参与者的未正则化统计再加入一次 prior，具有明确的代数含义。已经重复优化同一个目标或重复采集同一个事件，不能算新独立信息。

原自然文本四种子结果仍显示：固定表示 ridge 的测试 Brier 约 0.815745、准确率 32.314%，BP Brier 对照约 0.782557、36.296%。原矩诊断说明同一仿射平方目标的可优化余量仅约 10⁻¹¹；当前主要障碍在表示、目标与路由的可读出能力。有限树的 NDU 推导改善不能改写这些自然文本结果。

原四 seed 二次 lift 诊断已从“缺原件未准入”推进到固定源 `1cc334c71f2557b39644bdf414c53b14d0921904` 的一次提交。最后可见记录为 RECONCILIATION_REQUIRED，outcome unknown，submit_attempts=1，artifacts 为空、metrics 为 null。请求键 `b949-quadratic-frozen-four-seed-20261230-v1` 保留，未另起替代训练。

Cell 数增长需要带来可独立验证的新表示或组合能力。固定接口的共享编码、稀疏路由、局部聚合和 colocated 执行可以降低重复前向与通信；新连边仍需净收益、负迁移、路由 margin 与循环稳定条件。共同域和共同加权收缩条件已明确，任意拓扑、自发组织或规模增长后的通用泛化仍无证明。

HIA 已有受限执行研究，可承载固定单位、代际、ABI 与资源合同。其编译执行优势需要同语义实测；HIA 语言本身不补足缺失的训练信息或统计覆盖。外部模型权重编辑的成功案例提供局部修复路线，尚不能推出 Hepta 全模型、全任务或全成本的 BP 优势。

## 接下来按可闭合证据推进

| 未闭合对象 | 必须得到的实证或实现 |
| --- | --- |
| 当前 Rust 集成 | 同一精确源码、同源 CLI、非零实际测试计数、全部失败原始日志；通过后 fix/fmt 的独立身份 |
| Replay→实际更新 | 完成 actual current-head/writable CellStateOwner/原 ridge port 组合，来源撤回与失败成本回归；不把候选等同接纳 |
| 生产 encoder | 真实选择的模型 artifact、输入 profile、固定语义到 SharedEncoder 的装配与实际前向 |
| 模型新收益 | 恢复原四 seed 作业终态；明确新来源、教师离线学生 rollout、保留与下一次使用，全部搜索和执行成本 |
| Chain 五分区后继 | 恢复指定 HeptaRuntime/ProfHepta 通道并完成 preflight、真实 ELF 和 cold review；不绕仓库 guard |
| 自组织电路与基础模型 | 固定能力、数据可见性和成本预算后的跨任务、多来源、多模态与规模曲线，计入所有新错误 |

当前本地工作环境由平台切换为 offline。源码通过仍可用的 Hepta GitHub 通道防丢，并把可在 Actions 执行的资格任务提交到真实队列。Chain 保持仓库指定发布通道。没有新建小时续研计划，没有把未知作业改写为成功，没有宣称所有长期研究 blocker 已闭合。
