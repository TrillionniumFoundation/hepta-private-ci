# 主线增量 HCSN 语义审阅：7ef551 → f260bb7

日期：2027-01-01（America/New_York）。本报告属于增量只读审阅，不认领被审工作的理论、实现或运行成果。

## 结论

新增工作补齐了四类具体环节：R19 常数时钟完整确定时刻传播的可执行参考；有限 phases 替代确定年龄的弱误差条件与反例；固定 H/M 多观测头的实际数值资格；连续先验计数的长度 64 结构流核验。Core v9 计数核另完成真实构建，但尚未执行数值工作负载。与此同时，一份新的 Rust 集成候选资格明确失败，不能把“已编译”记为生产链闭合。

**整体架构推荐保持：多尺度 HCSN + 非衰减 facts/program + belief 专化 + typed role 器官。** 增量证据要求进一步明确两条设计分支：确定性物理不应期保留年龄状态；未知参数在明确先验族内可以通过完整联合后验推断，但不能压成已知点参数或任意开放世界校准。

它们没有解决通用 Encoder/Decoder、全模态语义、实际电脑手机任务、自主候选生成与独立未来收益这些 foundation / RSI blocker。部分先前“只有理论”“尚未执行”的局部状态应更新为已实现或已在限定面板执行，而不是继续记为零进展。

## 1. 审阅范围及证据等级

- 固定仓库：`TrillionniumFoundation/hepta-private-ci`。
- 基准：`7ef551bb88742cd8bf49d4dc5d80469ddc4505ed`。
- 本次固定 head：`f260bb7b21e73ebe8f8fcdaccee36bab257ea010`。
- 输入清单：`main_since_audit_delta.json`。比较显示 12 commits、115 个变更路径；其中 26 个属于本轮 phase_type_stem，排除后为 89 个路径（83 新增、6 修改）。路径数不是 89 份独立研究。
- 本次读取 18 份固定版本文件，包括主要 README/RESULTS/THEORY、机器可读状态与结果、三份必要候选源码；对源码检查了模型合同、状态更新及拒绝边界。
- 没有下载大型 EVENTS、全策略 REFERENCE、压缩原始状态包、源码归档或二进制；没有重新执行被审模型、云端任务、HIA 或 Rust 测试。
- 以下运行数量和误差来自固定公开结果的审阅、对照与局部源码核查，不能写成本次独立复跑。未读取本轮 phase_type_stem 的任务成绩。

## 2. R19 transient：由理论核推进到可执行完整状态参考

### 新增内容

R19 的 `transient_reference.py` 现在实现常数物理时钟下的活动扩散、触界事件、确定性不应期和 reset，输出活动密度、年龄密度及离散原子。已有年龄只等待剩余的 `h-age`；恰好退出时使用 reset 后的活动原子；时间零触界事件不再计入未来观察窗口。[R1]、[R2]

源码中的 `max_terms` 是完整有限和的准入上限，超限拒绝；没有静默截断事件尾部后重新归一化。计算量随 `t/h` 增加，一般初始测度仍需积分。因此这项实现不能记为半分离 O(N) 网格扫描已经完成，也不能视为固定维有限 CTMC 的等价替代。[R1]、[R2]

固定结果记录 v3 的 724 项及 v4 的 726 项通过。面板包含高精度原式、独立原始时间卷积、质量与密度积分、有限终端读出的两段传播、R18 resolvent 对照和通量／reset 跳跃检查。v4 增加两条准入拒绝；独立定点复验另记录 20 项通过。[R1]、[R3]、[R4]

### 实际发现及修复范围

旧 v3 在极近退出年龄的浮点加法下可产生非法年龄原子，在 subnormal 扩散系数下可产生约 0.0916 的 CDF 误差。v4 分别拒绝不可表示的临界年龄推进和尚未支持的 subnormal `D/s`；相邻可表示年龄与最小 normal 附近仍另作对照。[R3]

这关闭了两个已知反例的处理缺口，并不证明所有合法 normal 系数都达到统一误差上限。`TRANSIENT_STATE.json` 明确保留 `strict_uniform_error_bound=false`、半分离扫描未闭合、native 运行时未采用和真实任务收益未展示。状态文件记录 v3 云端结果已取回并释放，而 v4 跨环境执行证据仍待收集；本审阅没有向云端重新确认这些过程。[R4]

### 对架构和 blocker 的影响

原“常数时钟确定时刻完整传播只有理论、缺少可执行参考”的局部缺口已关闭。原“所有物理时钟、参数切换、严格数值误差、HIA 与应用消费者均完成”的大目标仍未关闭。

固定负控显示，丢掉不应期年龄、用均值代替分布或遗漏物理 clock scale 都会改变终端读出。[R1] 这支持完整状态合同，而不是把所有动态信息压成一个激活值或最后回执。

## 3. refractory phase reference：不能把有限 phases 当作确定年龄的通用替代

### 数学结果及核对

新理论在有限活动状态、固定生成元、固定确定延迟 `h` 下，对满足生成元二阶域条件的读出给出：

\[
\|S_m(T)\Pi_m f-\Pi_mP_Tf\|_\infty
\leq \frac{hT}{2m}\|A^2f\|_\infty.
\]

非网格年龄采用正线性投影时，另有不超过 `h²||A²f||∞/(8m²)` 的项。证明使用年龄导数的单步差分余项、Markov 收缩及变分公式；活动行无缺陷。其成立范围依赖端点匹配、生成元域与未来读出的正则性，连续活动扩散推广另加 Dynkin/PDE 条件。[P1]

本审阅核对了证明结构和维度：它是平滑读出的弱误差界，不是全部有界读出或整个状态分布的统一误差界。

同一文件给出三类不可替代性：确定出口时间 `δ_h` 与任何有限 Erlang 出口律的总变差始终为 1；在 `T=h` 读取活动指示，误差下界趋于 1/2；非网格确定年龄原子与有限网格支持可保持总变差 1。关键是这些非平滑读出不满足前述域条件，故与弱收敛定理不矛盾。[P1]

另一个实际合同差异是硬事件数上限：确定不应期限制有限时域内事件数量，正率 Erlang 循环对任意有限事件数都有在正时间内完成的正概率。若任务有硬预算，须另设预算状态。[P1]

### 运行证据与决定

公开结果说明记录 540 个平滑查询、108 次全概率传播、12 个独立 Poisson 环对照、18 个释放反例等。m=256 的最大平滑误差仍约 0.02127，不能称作高精度。该资格没有 HIA、GPU、owner 或真实任务收益。[P2]

这项成果关闭了“有限 phases 在什么读出条件下近似确定年龄”的特定数学缺口，同时明确否定无条件替换。它不会否定本轮四相干细胞：本轮的生成律本来就是交替 Erlang-2，四相状态是该有限模型的精确表示，没有把确定性物理延迟近似成 Erlang。

**架构细化：保留 typed dynamics family。** 确定年龄模型走 R19 完整活动／年龄合同；本来就是 phase-type 的任务走有限相位合同；二者只有携带读出域、投影、时间尺度与误差账本时才能建立近似桥接。不能只凭同样均值、质量守恒或都叫 HCSN 而互换 checkpoint。

## 4. H/M fixed_profile_reference：固定多观测头已实际执行，通用编译器未完成

### 新增实际资格

固定 Source02 已在 managed V8 中执行。候选有 5 个内部状态、2 个观测通道、3 个固定目标；通过预填吸收矩阵 `H`、占用矩阵 `M` 与固定策略见证，用 `HG−Mc` 填写值，并检查完整 Bellman 最大值、动作和后继。[H1]、[H2]

机器结果记录 3 个新头、27 行、117 个 Q 标量、27 次成功 forward、18 次成功 observe、36 次终止行 observe 拒绝、14 项显式负例。独立参考为每个目标枚举 243 个策略，共 729 个精确稠密系统。候选策略求解次数为 0；729 次求解属于参考，不属于候选偷偷训练。[H2]

源码核查确认：重新构造固定观测律下的 P/B/C，校验 H/M 的非负、吸收行质量与两类残差；输入费用变化后重新检查包络与全行 Bellman 条件。`forward` 只读保存行；`observe` 检查头身份及选中通道后转至已保存后继。[H3]

### 不能继承的能力

该结果从“冻结而未执行”推进为“固定 profile 已执行”。历史 `FROZEN` 的 `not executed` 仍描述当时状态，应由新增终态和 RESULT 更新当前判断。[H1]

它不构造任意 prior、任意观测律、一般有限包络或新策略。费用编辑破坏原最优策略时会拒绝；包络扩张会拒绝；这不是自动求解新的策略。被拒绝费用编辑的 Bellman 差为 `1/12000`，原失败行保留。[H1]、[H3]

三个目标的费用／终止效用不同，不构成同一目标的学习收益。真实 natural samples、HIA、Core VM、native 和冷进程运行均为 0。候选与参考在策略系统和概率构造上独立，但仍共享有理算术及终止效用辅助函数，不能称为全栈独立实现。[H1]、[H2]

**架构影响：** 支持将固定 H/M 作为可复用的受限决策算子或角色头；后继必须继续绑定任务、观测律、包络与策略有效域。它部分补强“直接赋权后实际消费”的证据，不关闭通用多通道学习、共享预算或生产器官接入。

## 5. 连续先验长结构流：完整联合后验与数值稳定性取得具体进展

### 模型与实存算术

模型每条流抽取并固定未知 `p∈(1/2,1)`、`h∈(0,1/2)`，先验为指定截断 Beta 族，初始符号均匀且第一条观察前不发生 hazard。状态保留末符号、翻转数与匹配数的完整联合后验；它不是每一步重新抽参数。[C1]、[C2]

新实现从精确 Fraction 比率分别生成 `float(r)` 与 `float(1-r)`，减少先舍入 `r` 再相减导致的小互补量相对误差。源码保持不同 schema 和完整计数状态。状态尺寸在 t>0 为 `2t(t+1)`，时域上限 64；这不能当作无限流固定小状态的证据。[C2]

完整联合后验在明确先验模型内表达未知参数的不确定性，权重表和推断公式可以确定性构造。后验更新属于运行时推断，不等于通过梯度训练网络；也不意味着先验、观测语义与真实世界匹配已经解决。

### 新增实际结果

公开记录为原 Colab 路由的一次实际科学执行：5 组先验、常量／交替观察及两个极性，共 20 条结构流，全部推进到 64 步；140 个精确参考检查点、280 个实现检查点、2,560 次成功 step、452,440 项标量比较。[C1]

最大绝对误差两实现均为 `2.66496893996937e-16`；非零后验质量最大相对误差由约 `6.217e-15` 变为 `2.554e-15`，证据相对误差由约 `1.776e-15` 变为 `1.110e-15`。这是相同数学模型的数值对照，不是预测质量提升。20 条确定性结构流不是 20 个 IID 随机样本，也不覆盖所有先验和观察串。[C1]

独立公开读回报告核查了完整保存状态、280 个状态摘要与全部比较，并明确没有重跑模型。本次审阅读取该报告，没有取得或重验其 5.8 MB 压缩状态原件，故保留此证据层级。[C3]

### 条件误差理论与剩余接口

配套 R1 在有限 T64、形状 1…8、指定舍入及 `fsum` 条件下给出全允许流的误差包络。它加强正质量下界至大于 `2^-922`，利用每个计数槽最多两个前驱与公共归一化尺度控制误差。直接互补的后验相对包络约 `8.56e-14`；这依赖算术合同，不是对 CPython/HIA 后端正确性的机器证明。[C4]

局部缺口“长度 64 结构流缺少独立完整状态参考与实际收回记录”已关闭。连续系数 HIA 表示、原观察 owner、一次状态提交、真实任务质量和无限时域规模仍未关闭；记录中 HIA/native/owner 调用为 0。[C1]

**架构细化：** belief 层可保留“给定点参数”和“给定先验族的参数后验”两个分支。若要将该方法接入物理时间四相干细胞，必须重推联合状态、异步时间似然和计算预算，不能直接把离散观察序号 hazard 表套在连续时间 rate 上。

## 6. “count native”应区分构建、执行和生产集成

### Core v9 计数核

R1 已完成官方解析、Core 检查和发射，产生 38,720 字节 x86_64 ELF；结果状态明确为 `passed_compile_only`。Core VM、native、evaluate、adopt、slot owner 和模型查询均为 0。[N1]、[N2]

原 R0 在服务初始化阶段达到时间预算；R1 保持源码、编译器及预算，换用独立 tmpfs 完成构建并在关闭后持久保存。它不把 R0 改成成功，也不证明 tmpfs 的断电恢复能力。[N1]

组合计数 oracle 为后续完整返回帧测试提供独立参考，且有真实 t63→64 的预冻结正例；对应独审并没有运行候选 HIA。[N3] 因此目前关闭的是构建准入环节，计数更新的原生完整帧、拒绝不修改缓冲区、Beta 积分与业务 owner 都仍待验。

### 并行 Rust N2B57 集成候选

同批增量公开了独立 Rust 冻结候选的 R1 失败结果：57 个源码路径身份一致；codex 和 worker 构建成功；5 个库的 797 项测试中 779 通过、18 失败。54 项必选测试全部出现，其中 40 通过、14 失败；后续 capture 集成门与 fix/fmt 未启动。[N4]

公开失败解释包含 wire 反序列化验证、配置期额外 provider 调用导致的 fixture 计数／并发屏障问题，以及既有 CLI 规范路径和 Darwin socket 长度问题。它们不能一律称为模型推理失败，也不能因部分是 fixture 问题就算已通过。[N4]

此结果针对报告绑定的 57 路径候选，不等于本次审阅独立运行了整个 main CI，也不否定其他已通过的独立资格。它明确意味着该候选的完整生产集成门没有关闭，N2b.2 prepared-delivery 与物理消费者还未包括在这次门内。

## 7. 其他增量：任意先验停止交叉验收恢复

任意先验停止的规范入口仍复用 main 的 `arbitrary_solver.py` 与 `arbitrary_prior.py`。新增 2027-01-01 重跑原件恢复了此前工作区丢失的交叉执行证据：同一 17 输入面板、共同准入 16 案例／122 状态、366 个 Q 分量与 32 条独立隐藏态吸收链。[A1]

这是证据完整性与同域交叉核对的推进，不是新通用编译器或新任务能力。报告保留云端请求实际分配／回取／释放未确认的范围，并未由本次本地复验宣称云端资格完成。[A1]

## 8. 对当前 blocker 清单的更新建议

| 原问题 | 本次增量后状态 | 仍需完成 |
|---|---|---|
| R19 常数时钟完整确定时刻核仅有理论 | 有可执行参考及固定面板结果 | 非恒定时钟、切换年龄政策、严格全域误差、半分离扫描、HIA/consumer |
| phase 替代确定年龄缺少清晰范围 | 已有条件弱误差与明确反例 | 应用读出逐项核域、空间离散和控制策略误差 |
| 固定 H/M 多观测头尚未实际执行 | 该 5 状态／2 通道／3 目标 profile 已执行 | 一般 profile 构造、新策略、冷消费、HIA、真实任务 |
| 连续先验长流参考与保存状态核验 | 指定 T64 结构面板及读回报告完成 | 连续系数原生后端、owner、任意流运行范围及任务评价 |
| Core v9 计数核是否能构建 | 固定 R1 已构建 | 真正 native 完整帧与拒绝面板，业务观察状态集成 |
| Rust 生产链统一资格 | 新冻结候选明确失败，仍开放 | 18 项失败的修订及新完整门，capture 与后继消费者 |
| 通用语义与原始模态 Encoder/Decoder | 没有被这些增量关闭 | 新任务族、真实模态数据与独立质量评价 |
| 干细胞多角色真实分化 | 有更丰富候选专化，仍未整体关闭 | 具体角色端口、状态迁移、能力差异与真实共同消费 |
| 电脑／手机器官任务 | 没有被这些增量关闭 | 真实观测、执行与独立完成条件 |
| 无梯度持续 RSI | 有更多可编译算子，仍未关闭 | 部署提议器、多轮独立未来净收益、真实采纳与回退 |

优先后继工作应复用新增参考，避免重复同目标模块；同时保留各自模型合同。直接赋权的下一项收益应从真实下游任务和最强解析基线中识别，不能把更多资格测试条数加成统一能力百分比。

## 固定来源

以下 URL 全部指向本次固定 head；主线后续变化不自动进入本报告。

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/TRANSIENT_REFERENCE_ZH.md
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/transient_reference.py
[R3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/independent_review/fix_v4/REVIEW_ZH.md
[R4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/TRANSIENT_STATE.json
[P1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/refractory_phase_reference/THEORY_ZH.md
[P2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/stateful_linear_operator_20261231_r19/refractory_phase_reference/README_ZH.md
[H1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/hcsn_multi_observation_parameter_field_20261231/fixed_profile_reference/RESULTS_ZH.md
[H2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/hcsn_multi_observation_parameter_field_20261231/fixed_profile_reference/raw/RESULT.json
[H3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/hcsn_multi_observation_parameter_field_20261231/fixed_profile_reference/probe.js
[C1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_continuous_prior/long_pattern_r0/EXECUTION_RESULT_R0_ZH.md
[C2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/tools/hcsn/continuous_prior_reference_20261231/direct_complement_count.py
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_continuous_prior/long_pattern_r0/RAW_STATE_REVIEW_R0.json
[C4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_continuous_prior/DIRECT_COMPLEMENT_ROUNDOFF_THEORY_R1_ZH.md
[N1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_count_kernel/COUNT_BUILD_ONLY_RESULT_R1_ZH.md
[N2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_count_kernel/COUNT_BUILD_ONLY_RESULT_R1.json
[N3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/pred_count_kernel/COMBINATORIAL_INDEPENDENT_REVIEW_R0.md
[N4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/cell_system_review_20261231/canonical_rust_materialization/NATIVE_N2B57_GATE_R1_RESULT.json
[A1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f260bb7b21e73ebe8f8fcdaccee36bab257ea010/research/hcsn_arbitrary_prior_20261231/IMPLEMENTATION_AND_RESULTS_ZH.md
