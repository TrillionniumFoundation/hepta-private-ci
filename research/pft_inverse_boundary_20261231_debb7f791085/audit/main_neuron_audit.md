# main Hepta Neuron / Cell 与 PFT / WSP 接口专项审计

审计日期：2026-12-31（America/New_York）。取件固定版本：`hepta-private-ci@d321a7b47afde4d6a5f220e1c0631d5949fdc642`。本项为只读文档与证据导航审计；远端修改 0，新科学实验 0。

当前main四份实现的后续直接源码核查另见[current_main_interface_addendum_ZH.md](current_main_interface_addendum_ZH.md)。本文件与其源清单保留这一次文档审阅的覆盖口径。

## 1. 结论

当前 main 保存的研究进度明显超过概念设计：有实际两状态稠密 HCSNStem 构造、GPU 数值资格、头权重补丁与撤回，同机 CPU 跨进程续算，typed/role/mixed Cell 的持久化与恢复，以及多个范围明确的 HIA 原生算子。主线文档同时保留了控制任务负结果、同质量速度不足和生产接线缺口。不能把这些成果说成“只有枚举／没有实现”，也不能把它们合并成完整 foundation model 或普通宿主的自主学习闭环。[S1], [S3], [S4], [S9]

最新取到的 R2 blocker ledger 仍将一般参数场识别、一般流式状态闭合、多模态 foundation、完整原生网络、同质量训练优势和去中心化合并的有用收益标为开放；其 `all_original_goals_closed` 明确为 false。[S7]

对本轮 PFT 七观察工作最直接的补充是：主线已有完整九参数金融特征的时间规范不可辨识性证明。因此七参数局部逆的价值在于**明确固定规格后，构造满足所选观察的参数**；不能升级成恢复全部自由参数或任意 LLM 历史权重。我们本轮的七参数图固定了 m 和 C，该合同排除了文中同时缩放 m、C 的规范方向，但仍不解决全部神经参数的观测问题。[S8]；本地 `hcsn_structural_inverse_reduction.md`。

## 2. 覆盖和版本边界

完整读取四个指定目录的根 tree，以及下面 10 个关键文件，共 1,338 行、114,638 字节。每个本地原文的 Git blob identity 均与 GitHub 返回值精确一致。来源和完整摘要在 `main_neuron_source_manifest.json`，原文在 `main_neuron_sources/`。

| ID | 目录 / 关键文件 | 此次用途 |
|---|---|---|
| S1 | cell_system_review_20261229 / BLOCKERS.md | 工程、科学、HIA 和部署开放项 |
| S2 | cell_system_review_20261229 / INTEGRATION_PATH.md | provider、实际执行、独立 Outcome 的具体断点 |
| S3 | hcsn_foundation_20261227 / README.md | dense stem 当前索引及模型身份 |
| S4 | hcsn_foundation_20261227 / RESULTS.md | 三状态数值场的构造、编辑、计时与负结果 |
| S5 | hcsn_foundation_20261227 / HCSN_PFT_AUDIT.md | PFT 求解与参数工件接口、HCSN 架构差异 |
| S6 | hcsn_foundation_20261227 / WEIGHT_PROGRAMMING_RESEARCH.md | 直接写入协议与受保护局部端口 |
| S7 | hcsn_free_boundary_audit_20261230 / R2_BLOCKER_LEDGER.json | 较新有限逆、reset、伴随及开放目标 |
| S8 | hcsn_free_boundary_audit_20261230 / MODEL_AUDIT_ZH.md | 自由边界、时间规范、renewal 数学身份 |
| S9 | ndu_portfolio_continuation_20261229 / MAIN_IMPLEMENTATION_AUDIT_489409ae_ZH.md | Cell owner、持久化、NDU/HCSN 实际接线 |
| S10 | ndu_portfolio_continuation_20261229 / CONTROL_ARCHITECTURE_V2_ZH.md | 当前 NDU 数学问题与过程接口 |

**固定 main 取件不等于重验所有当前代码。** S2 内部审计的是 main `b46b15eb...`、robust `f564ad39...` 和 RSI `4c70ce17...`；S9 审计 `489409ae...`，HCSN pin 为 `1466940f...`；S8 主线审计固定 `6d341283...`；S7 inventory 固定 `63013c41...`。这些报告在本次 d321a7b 上可取得，但其中代码结论仍绑定各自版本。本项未逐个重读当前 Rust/Python 实现、原始数值数组或远端模型，也未复跑其历史测试；“报告已验证”与“本项重新执行”分别记账。[S2], [S7], [S8], [S9]

S6 中外部论文条目的近期出版身份未在本子任务重新浏览核验；本报告只使用其仓内构造协议和可直接检查的线性代数，不把其文献索引当作本次新的外部事实核查。

## 3. 已有可执行能力：模型身份必须分别保留

### 3.1 两状态稠密事件 HCSNStem

S3 报告三档直接构造：100,824,092、503,687,196、996,692,508 个实际参数，各档冻结功能检查 18/18，并实际安装及撤回 CPU 构造的头补丁。GPU 资格在 AMD Radeon 890M 上执行；三档历史 GPU 结果仍绑定 reporting v1，之后的可靠性 v2 没有追溯改标为同一批新结果。[S3]

其 session_replay_v1_2 在三个独立 CPU 进程中完成 3+4 事件续算，hidden、七个 heads、终端 b/ready 字节一致，并记录十项身份拒绝、16 项测试。它支持同机 CPU continuation，尚不能证明跨设备、去中心化并发写入或生产 owner 已采用。七个事件头仍是明确的坐标探针，不能从头数量推导七类语义能力。[S3]

### 3.2 三状态数值参数场是另一实验族

S4 的 99,550,567 / 498,550,119 / 998,191,653 参数属于四坐标数值场及三状态 HCSN 组件，不是 S3 的两状态 dense stem。同一声明规则下，1,438 参数 compact 实现字段中位耗时 11.950 μs、step 中位 241.065 μs；大格点模型字段中位 587–671 μs、step 中位 854–913 μs。这个固定任务支持紧凑核选择，不支持参数扩张自动产生知识或更快推理。[S4]

三档实际 `LEARN W[0,6] += 0.0625` 编辑改变了 drive 和状态轨迹，保护残差 0，并通过冷重载、冲突和撤回。这是“真实权重进入执行”的证据；当时尚未由外部任务收益决定生产采用。[S4]

保留的重要负结果：16 场景 × 64 步独立控制任务中，零动作成本 0.171136 低于原解析 drive 0.201206 及各档格点 drive。增加格点精度趋近同一个较差策略，没有解决策略本身。S9 另引用历史 HAR：HCSN full 87.6485% / 112.96 s，GRU 87.7616% / 39.611 s，固定 HCSN+ridge 84.3909% / 6.6309 s。三者支持运行与质量—成本权衡；不能据此声称普遍同质量更快。[S4], [S9]

### 3.3 Cell 的 typed 运行和生产学习不是同一闭合项

S9 所审版本已有七个 family、十一种 role 的 17 个允许配对，绑定进入 owner、journal、population，包含冷恢复不重复执行及跨角色身份拒绝。typed checkpoint/history 也已实现。S1 将 typed/mixed 核心整合 INT-01、Temporal V2 数值与持久化 NUM-01 记为已闭合。[S1], [S9]

但 S9 所审 `CellMixedKernelV1` 仅含 Sparse、Temporal V1、Temporal V2，HCSNStem 尚非这一持久化 kernel；`decide_cell` 仍为合法 activation 的 argmax，`ndu_snapshot_digest` 绑定身份，没有直接执行完整方差 NDU 全局分配。需要在最新代码进一步确认这些断点是否变化，不能单凭其他研究目录里的独立数值成功关闭它们。[S9]

S2 精确列出完整普通请求闭环所缺的交接材料：

1. provider 需要原始 objective envelope、NDU/profile、checkpoint、portfolio/context 和独立评价材料；编译后 RunStart bytes 或摘要不足以重建原始材料。
2. 已有 native App Server driver、durable reservation 和终态恢复；普通 ObjectiveStart 仍需把实际选中内容、context 请求及原始 Decision 完整交到该执行入口。
3. 独立 Observer 的部署、授权与评价材料要真实存在；模型输出、token usage 或物理 Completed 不能自己充当独立 Outcome。
4. 最终验收要贯穿 Credit、候选评价、采用／保持、下一次消费和跨进程冷恢复。[S2]

## 4. PFT / WSP 的直接接口及本轮可复用边界

### 4.1 PFT 已有工程入口

S5 记录 PFT 分支已有 Q24 head_ridge 的 Gram/RHS 合并、一次共同先验、整数残差验收，输入盒输出分析，含参数与记忆的增广状态边界控制，以及候选和参数分片容器。原生 ridge 声明 feature ≤ 64、action ≤ 16、sample ≤ 65,536；这适合局部角色端口，不能按接口名字外推到十亿维稠密逆解。[S5]

已定位的实际接口文件为 `codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs` 与 `pft_parameter_shards.rs`；本项通过 S5 的固定引用定位，未在 d321a7b 重新审其实现。S5 亦明确 PFT 论文前向变量包含参数、优化器记忆和数据上下文，后向量是未来后果价值。其现存有限时域理论不等于 prompt / answer 唯一确定全权重。[S5]

线性控制端点的最小能量解需要 b 属于 range(K)。指定能量或先验选择解的代表，与从观测识别历史参数是两件事。非线性网络的 K 还依赖实际参数和轨迹，须计入解析、求导或估计成本。[S5]

### 4.2 HCSN 的直接可控端口

S5 的三状态隐式步允许从合法下一状态反算 drive / boundary logit，但下一恢复状态由动态确定，边界目标须落在可达区间。共享权重另需满足 `XΘ = D`；保留设计矩阵的零空间、正则偏差、条件数和真实自由回放是实际准入条件。它闭合的是声明核内的目标控制构造。[S5]

S6 对显式读出 y=Wx 给出严格保护／写入条件：

\[
\Delta A=0,\quad (W+\Delta)K=V,\qquad
P=\operatorname{proj}_{\operatorname{span}(A)^\perp},\quad X=PK,\quad R=V-WK.
\]

可取 \(\Delta=RX^\dagger P\)，精确写入要求 \(R=RX^\dagger X\)。保护空间耗尽时没有非零编辑自由度；量化后还须复验。此局部端口正适合接 PFT 的端点残差和候选身份，也适合 WSP 的可重跑构造程序，但不提供未知语义表示的来源。[S6]

“无 BP”必须按完整流程记账：显式规则编译、精确约束求解、带标签 ridge/RLS、目标隐状态梯度优化是不同协议。S9/S10 明确手工 adjoint 仍是反向传播。本轮原严格图的局部逆无需训练 BP，是特定观察算子的构造性质，不能为仓内其他训练族自动改标签。[S6], [S9], [S10]

### 4.3 九参数时间规范与七坐标局部逆的关系

S8 给出固定资产 V 下的变换

\[
(r,\delta,\sigma,\ell,m,C,P,\alpha,\pi)
\mapsto
(sr,s\delta,\sqrt{s}\sigma,s\ell,m/s,sC,P,\alpha,\pi).
\]

在同一合法、等变的停止分支上，b、E、F、G 和归一化 Call 不变。其证明同时变换过程时钟、债券期限与现金流，而不是用数值近似猜测零方向。更准确的全局陈述是自洽边界解集合保持；选择单一边界还需唯一性或等变分支规则。[S8]

因此，若观察只读这些不变金融特征，完整九参数有不可辨识方向。必须固定物理时间标尺或加入打破该对称性的外部观察。我们当前七参数问题固定 m、C，使用有限七观察和盒内收缩准入，恰属于明确限制后的局部问题；不存在从这个成功自动跨越到任意大模型的逻辑桥梁。[S8]；本地既有数学 note。

## 5. First-passage、reset、NDU 和 HIA 的最新边界

### 5.1 Reset 和流式闭合有实质推进，也保留未闭合对象

S7 已将 canonical inverse、严格目标逆、fast inverse terminal gate、first-passage reset、初始 reset/refractory、完整周期导数、受保护 phase-response 编辑、有限时域 adjoint 等列为 scoped_complete。fixed_task_budget_24 / 25 被证明不可行，这是有效的不可行性结论；不能再把它们列成“等一次更长运行就会通过”。[S7]

固定系数全测度状态流已有有界范围内的证明：活动距离测度与不应期年龄测度、正 killed kernel、reset 返回、质量守恒、Markov 组合和同核 TV 非扩张。该项没有自动给出有限维流式近似，变化边界和在线耦合反馈仍开放。[S7]

两层冻结窗口、20 参数导数和一次编辑通过 14/14 数值检查，但四个暴露任务损失上升。窗口 BP 导数正确与任务收益关闭必须分开。对本轮普通商 ClosedHX 静态七观察图，也不能用这些 reset 成果替它补写未执行的神经事件轨迹。[S7], [S8]

### 5.2 NDU 是完整状态和真实执行的控制层

S10 的状态合同包含各模态真实隐藏状态、已生成历史、预算、时间、belief、owner/model 代次和随机状态。encoder 初值不是自动充分统计量；不同原始输入若压缩为同一状态而需要不同动作，控制器无法恢复丢失的信息。[S10]

已有有限 NDU 用完整条件均值与方差；在声明有界域、\(\rho>\lambda\ge0\)、\(\beta M\le1\) 等条件下，Bellman 有收缩和唯一最优值。这个结论固定转移/偏好模型，不能变成 encoder、HCSN、decoder 和偏好参数的联合全局最优训练定理。当前 opt-in 四过程研究桥值得复用，但普通 Cell 的资源数量、动作概率和输出融合权重必须分字段。[S9], [S10]

当前文本可逐字节推进、视频候选四步自由运行，图片和声音分支为一次解码。必须分别定义 legal_actions/advance/terminal，不能重复解码同一结果虚报“额外生成”。不同数据源共享预算调度也不等于同一输入的语义一致多模态生成。[S10]

### 5.3 HIA 的价值已有具体机器证据

以下为不同固定算子，不应合并成一个“全网 HIA 已通过”计数：

| 固定对象 | 仓内报告证据 | 未覆盖范围 |
|---|---|---|
| 两状态 Q24 仿射递推 | 268 服务案例、6,144 步整数轨迹对照；Float64 最大状态误差约 1.34e−6 | 完整矩阵、RMS、门控、输出头的 HCSNStem |
| Q24 插值／真实场表 | 原生整数一致及 Call/Risk 有限域误差 | 原隐式求解器及完整 stem |
| 移动隐式 phase 单步 | 场表、边界松弛、32 次求根、恢复变量均在原生核；7×256 轨迹对照 | 两状态稠密骨干及任意参数域 |
| 四数量预算守卫 | 固定 Core、编码、语义比较、283 原生案例 | HCSN、log cosh、风险平方根、NDU 求根等全部算子 |
| S1 HIA-01 对应完整 V2 limb Core | admission / emit / encoding 已过；lowering_refinement borrowed-entry 缺支持；512 向量准备、0 native case | 该特定学习图的正常 claim/evaluate 资格 |

来源：[S1], [S3], [S5], [S9]。HIA 能固定数值 ABI、状态/参数身份、资源守卫、可重放机器执行；统计可辨识性、可达性和外部任务收益仍需独立证据。[S5], [S10]

## 6. 对原目标应继续推进的具体 blocker

| Blocker | 本次核对的状态 | 关闭所需最小证据 |
|---|---|---|
| 任意参数场由端点唯一恢复 | 一般目标不可由现有定理保证；九参数已有规范反例 | 改为固定 gauge、参数块、完整观察合同的构造问题；若要识别则证明相应满秩/全局辨识条件 |
| 一般神经事件流的有限状态闭合 | 固定系数全测度流已有证明，有限维/动边界/反馈仍 open | 明确保留状态、近似误差、事件顺序和真实轨迹验收 |
| HCSN 接普通 typed Cell owner | 历史代码审计定位具体 kernel / NDU 断点 | 当前源码接线核验；真实模型状态持久化、代次更新、恢复及下一次消费 |
| 独立学习闭环 | INT-02 仍列开放 | 真 provider 材料 → 真实执行 → 独立 Outcome → Credit → 候选评价 → 采用/保持 → 后继消费/冷恢复 |
| 七族与多模态语义能力 | 坐标头、构造数值资格已有；广泛任务未闭合 | 未参与写入/选择的自然任务；匹配信息/资源强基线；保留全部失败 |
| 去中心化编辑的真实净收益 | ledger 明列 open | 分片冲突/延迟/缺失参与者/撤销恢复；同目标、同容限、同观察与通信成本的同步强对照；独立后续任务收益 |
| 完整 HIA 网络与学习图 | 原生子算子已过；profile 特定缺口仍在 | 全状态/权重/算子同一执行身份；独立数值和事件语义；机器成本与恢复 |
| 同质量效率和 RSI | 历史负结果及不利计时保留 | 固定外部效用、完整研究/构造/观察/执行账目、独立未来 episode 的后代收益 |

这些是跨层合同与证据缺口；更多运行时长本身不能把它们改成“通过”。本子任务没有新建任何定时续研，也没有重跑旧长实验。[S1], [S7], [S9], [S10]

## 7. 与本轮新实验的衔接建议

保留我们已完成的原始二进制全盒 q、结构化七观察逆和 matched synchronous baseline 作为独立证据包。其验证对象是固定 ClosedHX 图、同一 target/box/grid/tolerance。主线新的 reset/finite-law/全测度成果可以给下一协议提供模型和状态合同，但须显式选择一个新的、可观测的接口后再验证，不能把两个模型的通过记录相加称完整神经训练。

同步对照已显示本轮 clean_d2 结构候选虽然减少严格观察次数，总 CPU 未胜过两步全向量更新。这正好避免把异步 29 次观察的调度成本误作所有求解方法必须支付的下限；主线同质量训练优势仍为开放与此一致。相关原始数据见本地 `local_method_comparison.md/.json`，本报告不重复计作 main 的历史实验。

下一步最有信息量的是固定一个实际 HCSN 可编辑端口和自然任务，使用真实数据/目标、保护集合、owner 身份与完整观察成本；先完成当前代码接线与可达性，再比较同步局部求解、结构化直接编程和异步分片。是否取得收益由该固定协议的结果决定。

## 固定来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/cell_system_review_20261229/BLOCKERS.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/cell_system_review_20261229/INTEGRATION_PATH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_foundation_20261227/README.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_foundation_20261227/RESULTS.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_foundation_20261227/WEIGHT_PROGRAMMING_RESEARCH.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_free_boundary_audit_20261230/R2_BLOCKER_LEDGER.json
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/hcsn_free_boundary_audit_20261230/MODEL_AUDIT_ZH.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/ndu_portfolio_continuation_20261229/MAIN_IMPLEMENTATION_AUDIT_489409ae_ZH.md
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d321a7b47afde4d6a5f220e1c0631d5949fdc642/research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md

