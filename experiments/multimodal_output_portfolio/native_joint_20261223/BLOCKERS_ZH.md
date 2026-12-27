# 面向原始全模态目标的阻塞项

状态更新：2026-12-27。[SCOPE.json](SCOPE.json) 保留 12/23 的历史基线与执行结果；本轮基线为 main `4da5a690c24b92d3ff7d073cd14516bea6ac1036`。首次接缝 port 来自已发布研究提交 `6e802aa9b714ecb400f4489b619693816728859d`，新增有限时域 planner 的首个源码候选为 `a9bf6194d5a67be7b83416626e12a821c8b2c992`；下述 C1b 跨 crate 轨迹测试是在其后新增的源码。候选尚不能视为已合并 main。

这里按可验证出口记录进展。**候选 `cef464c359e62e6c2ca8cd261a208b352bc2a317` 的本轮定向 Rust 验证已完成：265 项通过、0 项跳过。开发文档门禁、fix、fmt、Bazel lock-update/check 也已实际通过，见 [REMOTE_VALIDATION_20261227.json](REMOTE_VALIDATION_20261227.json)。** 下表历史 J1–J4 的通过记录只归属于 SCOPE 固定提交，不作本轮回归结果。

| 编号 | 阻塞项 | 当前状态 | 关闭出口 |
|---|---|---|---|
| J1 | 保留 outcome/successor 联合配对的经验模型 | 原语已有；当前基线已包含源码 | 历史 `5b8a332f…`：不可变联合模型、去重、精确计数和工作限制；历史回归记录见 SCOPE |
| J2 | 直接消费联合律的固定风险递归 backup | 限定固定正 eta profile 已有原生源码 | 历史 `fdf5fe17…`：冻结 continuation、稳定 F64、缺值/下溢拒绝、共享 successor 梯度；不等于一般 NDU solver |
| J3 | 联合 fit 复用 frozen dataset ingress | 已有 membership admission 源码 | verified wrapper 绑定 evidence membership；原始 outcome、状态含义和采样适用性仍需数据 owner 保证 |
| J4 | 逐动作 control 不自动累计整轮候选预算 | 完整候选表已实现；本轮新增全计划累计预检 | 历史 `868c6503…` 的整表原语已被 MP1 接缝复用；新 planner 对全部层/状态/动作预检 `3 × Σatoms`。这是结构单位，不是实际 CPU/latency，也不自动累计独立 MP1 session 调用 |
| J5 | 中间 continuation 全由调用者外填，缺原生多步求解 | 有限时域 planner 已实现，10 项新测试实际通过 | `solve_joint_finite_horizon_controlled_v1` 在完整声明经验模型内倒序冻结下一层最优值，完整扫描每层合法动作；10 项测试含独立全路径穷举、随机 continuation、全计划预算及失败无 partial |
| M1 | Merton 权重和计算份额混为一谈 | 定义和条件已明确 | [THEORY_ZH.md](THEORY_ZH.md) 区分物理混合、计算时钟和随机动作；不套用通用逆协方差公式 |
| M2 | 将平均条件效用误作全局初始效用 | 公式已明确；实验按两者分别报告 | root exponential moment 必须按初始 context 分布聚合 |
| M3 | 学得 continuation 与本层样本的数据依赖 | 限定有限模型的推导已补全 | 独立阶段采样、条件集中、全动作事件与两条 1-Lipschitz 归纳；不自动覆盖共享参数或自然连续状态 |
| E1 | 没有真实四模态 encoder bank | 已有研究线关闭特定 E64 范围 | `7d005e380…` 的聚合回执记录 16 上下文、64 forward、16×4×768 bank；本轮未重新核验私有原包 |
| E2 | encoder bank 到可训练 Hepta 初值的自然任务桥接 | 未闭合 | 使用 E64 等真实特征完成可训练 adapter、明确缺失模态与状态充分性，并保存独立输入上的实际输出 |
| G1 | 自然文字、声音、图片、视频共同生成的 decoder 与损失 | 未闭合 | 实际四种可交付输出、语义一致性和缺失/退化输入的质量证据；类别读出不能替代该出口 |
| C1 | native backup 到生成控制器的状态/动作/预算接线 | exact-state MP1 研究接缝源码已接通；自然任务闭环未闭合 | `choose` / `choose_joint_emit`、命名模态、当前 snapshot 与目标/合同绑定、完整合法动作估值、decoder reserve、实际 forward 后的 ack 合成轨迹已有源码；当前候选的合成接缝已执行通过，真实媒体与自然状态泛化未覆盖 |
| C1b | 新 planner 的最优 continuation 接入 MP1 实际 forward/ack | 有限合成 profile 的跨 crate 接线已补；实际轨迹测试通过 | 新轨迹仅用 planner 下一层值构造 target，经 `choose_joint_emit` 执行 selected forward/ack；保留独立全树 reference，核验16条实际噪声路径指数矩、显式吸收和净成本单次计入。仅在严格最佳 gap 下要求动作一致；未增加生产自动安装路径 |
| C2 | 正风险经验律的总体校准与稀有事件覆盖 | 未闭合 | 独立 episode/model-version 拆分下的联合律校准、尾部敏感度和多步误差；经验 support 本身不是总体保证 |
| L1 | 全部规划与实际生成的延迟/资源约束 | 未闭合 | 计入 encoder、联合律估值、预测复制、hash、传输、实际 refinement、四路 decoder、取消前已耗时间及 reserve；MAC、3×atom 结构 work 和 wall latency 分开计量 |
| T1 | 全模型 NDU 训练和动态生成反馈 | 未闭合 | 梯度覆盖 encoder、动力学和 decoder；记录 law-changing 项、停止/reset 处理及冻结运行版本；真实训练/验证分离 |
| T2 | 相对强基线的总质量与成本优势 | 部分小任务证据，目标未闭合 | 等实际预算下对最强固定 schedule、risk-neutral、普通训练和同类联合生成器比较；保留负结果与控制器/decoder 成本 |
| H1 | HIA 全模型数值与训练后端 | 未闭合 | 目标 profile 的浮点/定点数值规格、tensor/device 能力、实际 kernel 和整体延迟；当前整数 direct profile 只能支持合适的窄控制内核 |
| P1 | 普通 Agentd 的 invocation provider、evaluation trust 与神经状态 owner 装配 | 旧审计未闭合；本轮无新增生产装配证据 | 在普通入口实际装配并测试对应 provider/trust/state owner；不能以空 evaluator 或 synthetic receipt 替代 |
| P2 | canonical ProductRunner 评价 provenance 接入 Agentd | 旧审计未闭合；本轮无新增生产装配证据 | 生产合同所列 qualification receipt 消费路径与独立 cohort 统计组合完成 |
| P3 | 长期独立评价、选择、canary、回滚和发布 | 未闭合 | 真实 owner、未来观察窗口与目标主机验收；状态机类型和单元测试不能替代这些执行证据 |
| R1 | 仓库 strict registry 有未映射 package | `hepta-compiled-use` 仍未闭合 | 本轮工作树已按既有 owner 补 `hepta-intuition/fuzz → intuition.policy`；compiled-use 仅有 proposal-only ABI/队列 scaffold，尚无明确 module/contract/caller 归属证据，保留 open，不为通过 gate 任意归类 |

## 这次源码推进关闭了哪一段

从固定 `6e802…` 移植的接缝保留已有 MP1 owner：完整估值先于一次 choose，随后由实际执行方提交 refinement/output acknowledgement。exact-state 编码包括 latent、剩余 MAC、refinement 次数、policy、objective 和调用者声明的 generation context，session/version 则在执行 snapshot 单独核对。随机 Emit 入口要求专用终端和零 continuation；不能用预测终端替代四路 decoder 的实际确认。详见 [INTEGRATION_ZH.md](INTEGRATION_ZH.md)。

新增有限时域 planner 把给定有限经验 law 的中间值求解放进原生 Rust：范围为 1–64 层、每层/terminal 至多 1024 状态、每状态至多 64 动作；H=0 拒绝，停止按显式吸收状态处理。它不认证状态充分性、合法集合完整性或阶段采样独立性，数值/总体 error bounds 保持 `None`。因此 J5 的源码实现不能作为 C2、E2、G1 或 T1 已完成的证据。本轮实际测试验证了手算值及独立穷举比较，结论限于声明的有限模型和合成 profile。

C1b 新测试没有以 planner 计算再自证 planner：模型由实际 forward 枚举构建，中间 target 取自 planner，比较基准仍是独立 reference，并从实际执行的终端输出与逐步费用独立重建根指数矩。原外部 Emit/reference 轨迹测试继续保留。它只处理同一个固定 MP1/Q32 合成 profile；没有将该桥接描述为任意自然模型的生产适配器。

## 已有结果对下一步的约束

12/23 continuation 分支已经报告真实 joint-digit 的小幅效用提升，同时保留控制器耗时；初值/phase 三臂训练相对固定 phase 有正增益，相对 direct MLP 的均值仍较低。HIA action-choice 路径在已测 NumPy 实现上增加延迟。批量 phase forward 的加速是特定 CPU batch 的执行结果，并非训练质量或 HIA 全模型加速。

所以后续应优先复用真实 E64 bank、可训练 phase 及已测 continuation 基线，把自然联合生成与真实成本接起来。重新做一个没有输入语义的四个数值槽，或只延长运行时间，不会关闭 E2、G1、T1、T2。

## 12/23 历史外部执行边界

下述状态属于 SCOPE 固定的 12/23 事件，不代表 12/27 的实时 readiness。旧轮次实查 hepta-runtime 的 Colab/Kaggle 路由：Colab readiness 成功且允许申请 CPU；查询时未列出可复用活跃 runtime。Kaggle readiness 在认证刷新处返回 401。这是当次观察，不是平台永久不可用的结论。历史合成联合律实验的实际申请、执行和收取结果存放于 `cloud/`。

Colab 原任务的 IOPub 后续诊断直接发现 `public_resource_contract_mismatch`：
private CPU600 合同配 `private_inputs=null`，在科学子进程启动前被 public 合同校验拒绝。
科学结果来自完整本地 fallback。取消已请求，但 ledger 仍为 unknown；规范 release
因 `RELEASE_BLOCKED_BY_ACTIVE_OR_UNKNOWN_JOB` 被拒绝，停止/释放未确认。
未改写 ledger、allowlist 或 release map。需要运行时维护者提供覆盖“已派发但前置校验失败”
的 canonical recovery；没有该原事件的后续确认，不能将其资源回收 blocker 标记关闭。
原错误与脱敏诊断见 [parent_reconciliation.json](cloud/parent_reconciliation.json)。

没有创建按小时重复的续研任务。未把启动一个长作业解释为完成持续主动研究，也未宣称全部阻塞项关闭。
