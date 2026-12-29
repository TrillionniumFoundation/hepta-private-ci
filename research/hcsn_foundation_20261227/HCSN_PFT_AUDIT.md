# HCSN／Parameter Field Theory 架构审计与干细胞基座选择

日期：2026-12-27。HCSN 主线审阅固定于 `beab161a409ec0c621d016065c632a7af905cae3`。本文区分本次直接源码审阅、继承的已保存实验与本次新运行。范围为 HCSN、PFT 及 Neuron／Cell 接口；其他 GitHub 项目不因一次名称检索而被计作已完成语义审计。

## 1. 架构决策

**分支补审修订：** 后续在 `research/hcsn-rsi-stem-20261227-49878@143a05e75e0c2bc3bb2b7d23196316dff5968eb0` 找到更完整的事件 / 潜变量 HCSNStem、三档实际工件及共享运行接口。完整干细胞骨干的选择据此更新；本节固定上壁移动隐式核的推荐限定为可直接控制、可独立验证的数值组件。该分支的输入条件化两状态 renewal 与本节 x/v/b 方程不同，已有数据驱动训练也不同于用户要求的纯直接赋权。详见本目录最新分支补审与 ARCHITECTURE 第0节。

**直接可控数值组件采用固定物理上壁、移动边界的三状态隐式 HCSN；三个稠密大模型规模则采用补审发现的原有两状态 HCSNStem，并重新进行纯解析赋权。** 两者是不同模型，分别保留方程和证据。前者适合可逆目标控制与原生 HIA 数值研究；后者已经具备完整输入投影、逐层四个稠密矩阵、关联扫描与多头消费者。仓库没有覆盖全部候选、参数规模和真实任务的比较，因而没有依据宣称全局最优架构。[S6,S18]

选择保留真实状态 `x/v/b`、Call／Risk 双场、边界松弛和隐式相位更新。大参数容量应主要位于可分块读取的知识／技能参数中；逐次激活的 HCSN 状态和求解规模另行设限。若每个参数都成为需要特殊函数和求根的活动神经元，训练节省的成本会转移到推理。

干细胞的输出应是有类型的状态、动作建议、价值、风险、记忆写入及角色接口。自然语言可以是另一读出任务，不必把所有 Cell 计算变成下一 token 预测。直接写入明确知识、规则、数值函数和技能电路是可执行路线；填满 1 亿、5 亿或 10 亿个数值位置本身不证明形成语言理解、视觉表征或迁移能力。后者须由与写入样本分离的任务检验。[S1–S7]

## 2. 候选架构与已验证范围

| 候选 | 已有实物和记录 | 基座价值 | 条件及缺口 |
|---|---|---|---|
| HCSNQ001 概率律 QVI | Rust CPU 推理；8 cells、40 active bins、8 refractory-age bins、166 参数；冻结 1,495 例开发预测 | 完整概率流、首次到达质量与不应期参照 | 单元状态和网格成本高；正式模块声明 research-only inference。[S2] |
| HCSNPD01 Pen phase | 24 cells、8 原始坐标点、双表通道、10 分类；解析击中及 reset 后余时推进 | 小型真实输入与原生消费接口 | 绑定 PenDigits；不同于 QVI 及下列平滑场的状态律。[S3] |
| HX/debt wire | 保存的不同 HX／债损失算子；16+16 cells、1,786 参数；Rust／C++ 反向、Adam、多模态研究 | 原生整网和真实任务对照先例 | 动力学不同，正负结果混合，质量数字不能迁移到 QVI。[S4] |
| 固定 H 的 RK4 phase | Call／Risk、恢复变量、移动 b、离散 VJP、接触导数、静态容量构造 | 连续自由边界语义和明确数值控制 | 稳定性依赖实际步长与配置；一个自治标量不能持续振荡。[S5] |
| **移动边界隐式 phase** | 三状态 endpoint implicit Euler；充分唯一根条件；margin／Risk 可逆坐标；目标控制反解 | **解析目标控制组件：目标状态能转为实际 drive／logit，状态规模小** | 目标必须物理可达，共享权重必须可实现全部控制；通用表征与长期质量未完成。[S6] |
| **输入条件化 HCSNStem** | 原有事件／潜变量输入；四个 D×D 矩阵／层；两状态 renewal；精确仿射顺序／并行 scan；原有 Torch 消费者 | **本次三档稠密骨干：完整参数布局，解析正交赋权，角色数值头及可证明的输入盒状态界** | 输入条件化限制不同于三状态核；直接写入的关联矩阵不是独立学得知识；角色坐标探针不等于语义能力。[S18] |
| 顺序保留编辑器 | null(K) 中的正则最小二乘、版本检查、真实自由回放、进程内原子接受 | 局部参数块增加技能并保留已检验行为 | K 满列秩没有严格非零编辑方向；特征变化和未见轨迹另测。[S7] |

已保存的 20261227 全仓清单是旧基线 `c56c787...` 的 21,103 路径、20,106 不同 blob、5,914 heads、五类后缀 11,648 个全文扫描文件、580 个 HCSN 命中。20261221 分支审计比较 261 个选中 tip 的完整树，并对 15 个 tip 作具体语义审阅。这些是继承清单，不能表述为本次逐行审阅所有分支。它们已经发现多个先于主线的实现，本次继续核实原有成果和最新接口。[S1,S4]

### 已有有效进展与反例

当前报告保留 9 项顺序编辑测试、12 项单步外部目标测试、30 项因果时序测试，覆盖容量耗尽、不可达目标与真实回放失败。六参数、四个可编辑方向的 64 步共享控制实验把 SSE `4.115007701` 降到 `0.629692798`，但 Risk 误差由 `0.27376` 升至 `0.51670`。总误差改善不能替代全局 NDU 或每通道改善。[S1,S7,S9]

后续共同曲率与双通道真实验收，在同一任务上把 margin SSE `3.894749886` 降到 `3.442388019`、Risk SSE `0.040424373` 降到 `0.030166789`；八步均通过，混合系数却都位于 Risk 端点。它证明该固定构造的共同改善，尚未证明通用 Pareto 最优或同质量速度优势。真实冻结表征的 ridge／RLS 结果还出现开发正确数 `1135/1495 → 1019/1495`；平方损失下降没有保证分类改善。[S1,S10]

稳定性也有准确适用范围。严格收缩配置适合编码器，同时导致初态记忆衰减并排除自治非平凡周期轨道。强耦合有限级联虽能在加权范数收缩，保存例子的原坐标瞬态仍放大约 `18,654.77` 倍。报告收缩因子时必须保留坐标转换条件数。[S1,S9]

## 3. 实际方程与直接填写权重的入口

原实现以真实端点边界评价双场：

\[
b'=q b+(1-q)t,\quad q=e^{-\lambda_bh},
\]
\[
x'=x+h[u-\kappa x'-Ac(x';b')-BP(x';b')-v'],\qquad
v'=\frac{v+h\epsilon x'}{1+h\epsilon\gamma}.
\]

`c` 是归一化 Call，风险场为

\[
P(x;b)=\frac{1-e^{-r\tau}}{1-e^{-r\tau}+e^{-r\tau}[1-h_b(R)]^2}
h_b(x)[2-h_b(x)].
\]

其中 `h_b` 是固定物理上壁 H 的反射首达变换，R 是重置点，τ 是不应期延迟。当前相位实现不会在每次穿越边界时把 x 跳回 R；重置影响已进入 Risk 解析场。需要离散 spike 或首次到达质量时，要另接有明确事件律的模块，不能把连续场解释为已经生成硬事件。[S5,S6]

读出保留 `margin=x-b` 与 Risk；只有饱和 Call 会丢失可编辑的状态信息。给定已设计的下一 `x_*` 与 `b_*`，直接计算

\[
t_*=(b_*-qb)/(1-q),\quad
\ell_* =\log\frac{t_*-b_-}{b_+-t_*},
\]
\[
v_*=(v+h\epsilon x_*)/(1+h\epsilon\gamma),\quad
u_*=(x_*-x)/h+\kappa x_*+Ac(x_*;b_*)+BP(x_*;b_*)+v_*.
\]

要求 `b_- < t_* < b_+`；v_* 由动态决定，不能独立任意指定。CPU 可以直接计算该反解，不需要反向传播或神经元前向迭代；候选随后须真实回放，核对有限精度行为。[S6]

共享仿射控制需要 `XΘ=D`。保留设计为 K，Q 为其零空间正交基时，已有构造是

\[
\Delta\Theta=Q\arg\min_Z\{\|XQZ-(D-X\Theta_0)\|_F^2+\lambda\|Z\|_F^2\}.
\]

目标残差必须处于相应可实现子空间；正则化产生偏差，近零空间会泄漏。实现用增广最小二乘而非显式矩阵逆，再做实际自由回放。对十亿参数模型应分解成局部技能／角色块，避免构造全参数稠密协方差。[S7]

## 4. 已有无 BP 构造与信息来源

仓库已经给出有限锚点的显式构造：将不同输入投影并排序，利用真实连续 Risk 场的饱和尾部形成 n−1 个响应，直接写入

\[
F(p)=y_1+\sum_{j=1}^{n-1}(y_{j+1}-y_j)q_j(p).
\]

已有八锚点、七单元、三输出实验的初始误差 `2.22e-16`；修改两组目标后为 `1.25e-16`，其他六组保留到 `2.22e-16`。这确实是直接填写权重，应作为既有基础继续发展。代价是宽度随锚点数线性增加、投影间隔小可能产生大权重、投影会损失未见输入的几何。全部目标信息由编程者或数据提供，锚点插值没有给出通用泛化。[S8]

针对 0.1B／0.5B／1B，分别记录实际持久化系数、结构固定系数、直接语义系数、局部求解系数、尚未赋予知识的容量；另记录每次推理真正读取的参数、活动状态、已注入技能数和未见组合测试。这使参数规模有可核验含义，避免把复制常数或空白槽误算成知识量。

## 5. PFT：最新来源与工程用途

### 论文指针变化

本段最初记录 2026-12-27 核查时的指针：`ICLR-2027:paper-llm-theory` 的 `bc337449869e3df1a66ff9571cfdccde24dac126` 已转向 `hepta-papers:journal/jmlr`，本次当时读取的 JMLR head 为 `da4625531ec6f317aaf05e4e8b8f50040b47a3b4`。[S11–S13]

**2026-12-29 指针校正。** 在 `hepta-private-ci` 的 `26b5b860643ba82f8ce475b364257d4a92e355b2`，`docs/learning/NDU_FBSDE_SPEC.md` 已采用上述 JMLR 正式源，并将旧 `6bece495...` 保留为历史工程参考。该规范还同时记录 R17 构造的拟合／原生读出通过，以及独立 64 篇文章测试未通过 mean-NLL 和 upper-quarter-CVaR 门槛。当前源指针、构造数值资格和任务质量分别按该规范及其原始记录验收。

当前论文对象是参数、optimizer memory、数据 context 的前向学习状态及未来训练后果的后向价值；包含全耦合有限时域理论、sharp limit、递归 HJB、投影／价值转移、有限优化器 onset 和控制成本。它不是“知道一个输入和答案就唯一恢复未知网络全部权重”的定理。冻结 GPT-2／Pythia 特征与适配器实验不能计为新 HCSN 从零训练。[S12,S13]

实施中分开推理时间 t 与编辑／学习时间 s。参数场应保留必要记忆、路由、角色和坐标版本；结构变动需要运输或重置坐标。对低秩分解比较有效算子与行为，不比较任意因子范数。外部目标固定，不能靠改写内部效用估计获得表面收益。[S11]

### 可执行条件解

本次读取 `research/pft-dual-risk-20261221-95e8`，当前 tip `9c6a95edc220021af828db888ba555263b9cc29f`。其 `research/pft_boundary_solver_20261214` 包含原生求解与连续研究，不能只搜索 main 就判断没有 PFT 实现。[S14–S16]

| 工具 | 已有作用 | 本次采用方式 |
|---|---|---|
| Q24 head_ridge | 精确 Gram／RHS 合并、一次共同先验、浮点提议与整数残差验收 | 局部角色／动作读出，绑定特征和 generation |
| 输入盒输出分析 | 对真实 head 行检查部署特征域上的输出范围 | 数值验收，并另测任务效果 |
| 线性增广状态边界控制 | z 包含参数与记忆，检验终点值域及最小能量路径 | 显式可控块与终点条件 |
| 参数分片／候选发布 | 绑定字节、布局、来源、完整参与者与求解结果 | 大参数候选容器，字节一致不等于能力 |

原生 ridge 声明域是 feature≤64、action≤16、sample≤65,536，适合作为局部模块，不是十亿维稠密求解。已知线性控制的硬终点问题有

\[
u_*=R^{-1}K^T(KR^{-1}K^T)^\dagger b,
\]

前提 `b∈range(K)`。唯一性来自指定的最小能量准则，并没有识别历史未知权重。软终点用 `(KR^{-1}K^T+Σ)^{-1}` 并保留不可达残差。全非线性网络中 K 依赖实际参数和轨迹，构造它需要解析关系、求导或其他有成本的估计。[S15,S16]

推荐把 PFT 用作目标、可达性、先验与编辑成本的统一约束；在设计好的解析局部块直接构造参数，在外层用真实轨迹检验参数场的有效性。它不替代数据、表示、可识别性和独立测试。

## 6. HIA 接入边界

本次适配器复用六个原始 Python 文件，Git blob 已与当前主线逐一核对一致。它是 CPU reference。20261227 既有 HCSN 报告验证整数 native backend 与 Q30 boundary kernel，并明确当时未建立完整浮点 Call／Risk、矩阵和训练执行。并发运行时若已补齐，应以具体符号、数值格式、机器代码、跨实现对照和真实全网运行更新，而不能从整数控制核外推。[S1,S17]

HIA 的作用是固定数值 ABI、权重块读写、状态推进、Typed Cell I/O、确定性控制流和候选版本控制。定点或查表近似须另声明参数域、接触处理与误差预算。下面适配器的通过记录不能替另一个数值 profile 背书。

本次已编写并实际编译、执行 Q24 HIA 插值子算子，HIA assembly 与 Core JSON 导入得到相同 canonical Core；13,712 字节的原生共享库完成冻结 workload 与本地 189 个有效输入的整数精确比对。另有显式选择的 `HIAFieldTable`，在真实 Call/reset-corrected Risk 表格上每次查询调用 6 次原生插值。最终 1,000 点测试的最大 Call/Risk 误差分别为 `1.11456e-4` / `2.45516e-5`。详细源文件、原生记录、能力边界及 4 项通过测试见 [HIA 子算子说明](hia/README.md)。该子算子没有改变原隐式求解器，也不代表完整 foundation model 已原生执行。

后续已推进到独立的原生 Q24 移动隐式完整单步：真实 Call/Risk 表读取、边界松弛、32 次求根迭代、恢复变量与 typed 输出都在原生核执行，Python 数值 oracle 不进入其路径。7×256 条完整轨迹对独立浮点参考的最大 x/v/b 误差为 `8.98233e-4 / 2.90014e-4 / 2.32737e-7`，真实浮点方程最大残差为 `4.96589e-5`；四项测试通过。该配置明确限定 B=A=1、步长 0.1、输入和状态域及 129×15 表格；HIA 服务执行及固定字节证据见 [原生 phase 说明](hia_phase/README.md)。这仍然不是两状态 HCSNStem 稠密矩阵骨干的完整 HIA 实现。

## 7. 新增实现与真实运行

新增 `tools/hcsn/foundation_20261227/hcsn_adapter.py` 提供 `HCSNCell`、有类型状态／输出、直接目标控制与 `AnalyticHCSNBank`；`test_hcsn_adapter.py` 以独立标量 oracle 检查真实方程、接触点、非法输入、不可达边界和无隐式硬 reset。

| 本次运行 | 实际观测 |
|---|---:|
| 15 个解析目标最大误差 | 8.881784197001252e-16 |
| 104 个字段点与标量 oracle 最大误差 | 1.1102230246251565e-16 |
| 31 cells × 9 steps 最大状态误差 | 3.1086244689504383e-15 |
| 批量隐式方程最大残差 | 4.440892098500626e-16 |
| 非法／不可达输入拒绝 | 7 类 |
| 原源码 Risk 系数下的实际方程残差 | 8.348356728138384e-18 |

当前六项测试全部通过，见 `ADAPTER_QUALIFICATION_FINAL.json`。初次单项失败保留在 `ADAPTER_QUALIFICATION.json`：原标量源码在 H−1e-12 附近两个点也返回 Call=1+2.220446049250313e-16。修正仅将资格断言改成明确舍入预算并记录该数值，没有裁剪场或删去失败。批量路径保留指数场与 contact Taylor 分支，采用 64 次二分及实际残差检查。默认新配置 B=1，另验证原源码 B=6.2594850859985565；不把 RK4 收缩结论转称隐式方法的全局收缩证明。该运行没有真实数据，证明的是实现与控制构造。

## 8. 原目标的剩余验收出口

| 缺口 | 完成条件 |
|---|---|
| 已知知识变成有效权重 | 保存知识／技能输入、编译规则、真实改动和未见组合、反事实测试 |
| 三个规模的实际可执行模型 | 完整分片与可重复构造，精确参数分类，三个尺度均真实前向 |
| 七类 Cell 共同干细胞 | 符合现有角色契约并实际调用、恢复持久状态，超过角色标签分类 |
| 长记忆和稳定计算 | 持久可寻址记忆与短时收缩状态分工，长时域、干扰和切换检验 |
| 持续编辑 | 真实自由回放、容量耗尽处理、路由稳定、版本恢复 |
| 多模态 foundation 能力 | 未参与写入／选择的文本、图像、声音、动作任务，匹配信息和资源基线 |
| HIA 全网 | 数值核、状态／矩阵 ABI、权重读取、真实机器前向和跨实现一致性 |
| NDU／RSI 收益 | 固定外部目标、独立后续反馈、完整控制轨迹与资源成本比较 |

## 固定来源

- **S1** [20261227 HCSN 结果总入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/hcsn_audit_20261227/README.md)，并读取 RESEARCH_ZH.md、BLOCKERS.json。
- **S2** [QVI 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/src/hcsn_qvi.rs)及[冻结预测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md)。
- **S3** [Pen phase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.md)。
- **S4** [分支审计与固定源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/hcsn_audit_20261221/HCSN_Branch_Audit_20261221_ZH.md)。
- **S5** [固定 H 解析场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py)及[移动相位](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/fixed_upper_moving_phase_20261222/moving.py)。
- **S6** [隐式步与编辑理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/fixed_upper_moving_implicit_edit_20261222/THEORY.md)，并读取 implicit.py、edit.py、bounds.py、README.md。
- **S7** [顺序保留编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/sequential_preserved_edit_20261227/README.md)。
- **S8** [有限锚点构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/fixed_upper_capacity_20261222/CONSTRUCTIVE.md)及[结果和复杂度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/fixed_upper_capacity_20261222/README.md)。
- **S9** [收缩、共享控制与双目标记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/hcsn_audit_20261227/RESEARCH_ZH.md)。
- **S10** [真实编辑和开发集结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/research/hcsn_audit_20261227/WEIGHT_EDITING_RESEARCH_ZH.md)。外部论文由本次独立文献报告核对。
- **S11** [NDU／FBSDE 参数场规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/docs/learning/NDU_FBSDE_SPEC.md)。
- **S12** [更新后的 PFT 正式源指针](https://github.com/TrillionniumFoundation/ICLR-2027/blob/bc337449869e3df1a66ff9571cfdccde24dac126/LATEST_LLM_THEORY_REVISION.md)。
- **S13** [当前 PFT 稿件入口](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/source/main.tex)、[理论审阅](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/review/THEORY_AUDIT.txt)、[复现说明](https://github.com/TrillionniumFoundation/hepta-papers/blob/da4625531ec6f317aaf05e4e8b8f50040b47a3b4/papers/LLM_theory/REPRODUCE.md)。
- **S14** [PFT 工程分支](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/README.md)。
- **S15** [原生 Q24 求解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/NATIVE_SOLVER.zh-CN.md)。
- **S16** [边界可达性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/CONTROL_REACHABILITY.zh-CN.md)。
- **S17** [PFT 候选接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs)及[参数分片](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs)。
- **S18** [补审的 HCSNStem 完整骨干](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py)及[精确配置](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/config.py)。本次纯直接赋权的来源、证明、数值接口与模型差异见 [设计与来源](direct_stem/DESIGN_AND_PROVENANCE.md)，本次构造测试见 `direct_stem/CONSTRUCTION_QUALIFICATION.json`。原分支已有的数据驱动训练记录不能转称纯解析赋权成果。
