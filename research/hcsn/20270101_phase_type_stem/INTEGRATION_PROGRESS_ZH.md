# HCSN Phase 基座：统一执行进展与接入边界

本更新汇总本轮已冻结、已执行或已修复的具体组件，按各自源码与验收合同记账。
当前最有依据的研发选择是**可检验的组合候选**：连续动力／年龄、概率 belief、事实程序、角色读出与生产 owner 分工。
它已经有直接赋权、真实数值执行和 typed journal 接入，但尚不是通用 foundation model，也没有完成自主 RSI。
本页不把模拟任务、有限数学检查、crate 回归、后端调用和器官业务成功相加为同一种进度。

## 1. 已知生成律：25 个 F32 与两批不同任务轨迹

四相按 `0→1→2→3→0` 跳转，0／1 为正、2／3 为负；符号停留时间严格为 Erlang-2。
三传感器准确率规格为 0.62、0.78、0.93；实存 1 个 rate 与 `3×2×4` 个发射值，共 25 个 F32。
模型实际读取这些参数并以四个 F64 保存后验；隐藏标签只进入模拟器与评价器。
按已知平均停留 2 秒将故意错设的父版 rate=0.5 直接改为 1，是规格驱动编辑，不是从测试分数选参。

| 证据批次 | 实际范围 | 计数边界 |
| --- | --- | --- |
| 初始 Python 面板 | 三组各 2,000，共 6,000 episodes | 每条一个终端目标 |
| 初始 HIA 标量路径 | 重放同一批 6,000 输入／目标 | 不新增独立 episodes |
| 修复后确认面板 | 预先声明新种子的另 6,000 episodes | 与初始输入哈希交集为零 |
| 合计不同任务轨迹 | **12,000 episodes** | 不加入后续 HIA 或 Gamma 检查次数 |

新确认三组 log-loss 为 0.547918、0.598341、0.653741，与独立精确四相 Bayes 一致。
匹配平均停留的二态 Bayes 分别为 0.563759、0.604459、0.665397；此结果只属于声明的生成律。
四相状态对延迟预测有因果作用；它不证明通用语义能力，也不是与 Transformer 的开放任务对比。
旧 HIA 路径只执行观测更新的标量加、乘、正除法；转移装配和最终 forecast 仍在 Python／NumPy。
新确认中的该路径实际调用 3,021,018 次，最大基准差约 `3.44e-15`；不能据此称整模型已 HIA 化。
边界修复限定互补发射域、先检查正 evidence，并拒绝不能使 F64 绝对时钟增加的正 elapsed。
源码：[model.py](../../../tools/hcsn/phase_type_stem_20270101/model.py)、[理论](../../../tools/hcsn/phase_type_stem_20270101/THEORY_ZH.md)。
证据：[实存参数](evidence/authored_weights.json)、[初始结果](evidence/python_v1_results.json)、[确认结果](evidence/confirmation_v2_results.json)、[旧 HIA 结果](evidence/hia_v1_results.json)。

## 2. Rust 生产接口切片：17 个 F32，503 → 506 → 507 → 508

两传感器、rate=1.25、预测窗口 300,000 微秒的独立 profile 使用 17 个 F32，不继承上述 25 F32 的任务成绩。
sealed PhaseBelief 复用 Prediction／Predictor／InferenceOnly、原 typed journal 与 witness。
checkpoint 保留完整四相 F64 bits；首事件只锚定时间，后续先做 u64 差再转 F64，forecast 不写回后验。
固定 `80601ec0` 加补丁执行 `just test -p codex-hepta-neuron`：503 通过、0 失败、1 默认忽略、8 binaries。
六个新增测试覆盖独立 SciPy 序列、相位年龄、整数时钟、身份拒绝、文件恢复和已提交操作去重。
普通 CJ03 保存事件、回执和 checkpoint 摘要，经相同后端重放重建完整 p4，并非直接保存四概率数组。

后继固定 `e367716b` 的影子克隆从活父 owner 的当前 witnessed checkpoint 建立两个子代。
两个子代保持完整 p4／观测时刻／模型 sequence，严格同模型与时钟合同，重绑 scope、body、config 和 generation+1。
新增 genesis 首帧保存完整 p4 与来源；随后普通 CJ03 格式不变，两子代分别推进、恢复和去重。
定向测试 3/3；完整 crate **506/506 通过、1 默认忽略、8 binaries**，含 27 项原 Temporal 回归。
两轮唯一默认忽略项均为旧 E64 私有 ZIP fixture 测试，不属于新 Phase 测试。
上述506项历史面板仅验证同进程 drop/reopen；后续 Phase 自己的新进程资格见下节，旧 Temporal 结果不转记。
父代仍可写，这里完成同模型 shadow clone，尚未实现权重分化、父代 fencing 或路由切换。

clone 的 `just fix -p codex-hepta-neuron` 与 `just fmt` 均 exit 0；fix 仅删除测试中多余的 `genesis.clone()`。
实际测试的 `tested_v2` 与格式后的 `final_source` 分别保留身份；生产文件仅格式整理，按仓库要求没有随后重复测试。
早先503基线formatter的终态仍未知，未盲目重跑。HeptaRuntime恢复后，原幂等材料化请求已在ROG成功准备固定d10工作树；四个原自有只读诊断作业均已读回终态（两项exit0、两项exit1），不再属于悬挂作业。旧取消动作本身未被追认为成功；ROG材料化没有执行新Rust gate。
源码：[Phase kernel](../../../codex-rs/hepta-neuron/src/phase_belief_cell.rs)、[clone](../../../codex-rs/hepta-neuron/src/phase_belief_clone.rs)、[journal 入口](../../../codex-rs/hepta-neuron/src/cell_journal_phase_clone.rs)。
证据：[503 接入结果](RUST_INTEGRATION_RESULT_ZH.md)、[506 完整原件归档](evidence/rust_phase_clone_v1/README_ZH.md)，后者已发布于 `178ba767`。

## 2.1 父与两个子代：实际新 OS 进程恢复

固定d10生产基线加冻结V2的GitHub CPU运行53121079421已完成：定向1项通过，完整crate **507通过、1跳过、8 binaries**，含27项原Temporal回归。同一新增case在两命令中各执行一次，不计为508不同案例。
producer创建父历史与两个shadow子代后，父和两子继续推进；producer退出后，新consumer从原journal/witness及可信定义/谱系恢复三路完整状态。
四个旧操作重放得到原receipt，且无encoder/model调用和写盘；父已离开clone点后，旧receipt再prepare返回CommitConflict。三路随后各提交一次，终态sequence均为4，其余状态隔离保持。
两轮worker PID分别10797/10799、11013/11021；正常退出、同binary/platform，未做OS重启、断电或跨平台恢复。

后续just fix/fmt均exit0。被测process为308行，格式后539行；身份与变化分别保留，未在格式后重复测试。并发6407ddd7另有双child与不中断control恢复测试，本轮以不同文件名互补整合于de845c21，没有覆盖它；两套507不相加；该原CI本身未测试整合main。
原42成员ZIP与22成员外层回执已逐件核对并发布于0e924bb7。JUnit XML、ELF本体及journal/witness二进制的缺失明确列出；完整日志、worker IO、state/receipt、源码和摘要保留。前三次workflow配置失败为0job/0科学，失败和修复同样留档。
源码：[父与子新进程测试](../../../codex-rs/hepta-neuron/src/cell_phase_belief_parent_process_tests.rs)；[实际结果与原件](evidence/rust_phase_parent_process_ci_v2/README_ZH.md)。该范围关闭正常退出后跨进程恢复，不关闭不同参数分化、父fence/cutover、daemon admission或RSI。

## 2.2 后继组合门：两套process测试共存

另一并发分支在固定1280afc的相关源码组合上执行一次包命令，实际508通过／1跳过／8 binaries。原记录保留完整77,248字节日志及三份源码精确身份；本轮独立解析508个唯一PASS及两套process case各一次，核验日志SHA256与最终539行parent、449行child/control、467行注册helper字节。
该新门未改源码、未运行fix/fmt；它补上两套测试共存的有限资格，不改写各自旧507门与格式前后记录，也不代表整个仓库CI或HIA/daemon/设备任务通过。[固定组合原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0d124aa722ed42b3678c1d46f5dd47cf0648c465/research/cell_system_review_20261231/audit_20270101/COMBINED_PHASE_GATE.json)、[范围与独立核对](LATEST_FINITE_INCREMENT_REVIEW_ZH.md)。

## 3. 完整 HIA 数值步骤：179 + 33 = 212

后续独立 17 F32 profile 已将完整已知 rate 数值递推编成单次 borrowed-buffer `phase_full_step` 调用。
HIA 执行整数时间转换、Poisson 残基与循环平方、四相传播、两路发射、evidence、归一化和终端 forecast。
固定编译器 `809f3523` 与软件 binary64 算术；宿主承担身份、位模式及 I/O 编排，没有借宿主浮点替代候选模型。
输入 200 字节、输出 72 字节；非法值、时间超域和输入输出重叠在写出前拒绝，指针来源仍由调用方保证。

| 最终冻结验收 | 实际结果 |
| --- | ---: |
| 不同数值样例 | 179：序列 7、边界 127、prior／observation 27、极值 18 |
| ABI／输入域调用 | 33：拒绝 32，合法不相交 1 |
| 实际入口调用 | 212：成功 180，拒绝 32 |
| posterior／evidence／forecast 最大误差 | `6.77e-15`／`5.66e-15`／`2.00e-15`，门槛 `2e-11` |
| 显式左结合宿主转写对照 | 1,611 个输出零位差 |

两轮资格共 **424 次物理调用**，仍是同一候选与 179 个不同数值样例，不是新任务样本。
第二轮纠正宿主求和次序与跨输入边界的 alias 检查；候选、ELF 和数值门槛未变，首次未执行构建也保留。
19 个极大时距 oracle 使用带解析界的均匀极限，其余使用独立 SciPy；宿主转写不等于实际 Rust binary 对照。
完整 HIA 尚未接入 Rust owner，也未证明跨平台逐位一致、手机后端或性能优势。
源码：[完整数值 profile](../../../tools/hcsn/phase_type_stem_20270101/NATIVE_FULL_ZH.md)；证据：[完整 HIA 归档](evidence/native_full_v1/README.md)。

## 4. 未知连续 rate：Gamma 后验组件

段内 rate 固定但未知时，以 `Gamma(2,2秒)` 先验保存总跳数与四相的联合后验，不将参数不确定性压成一个均值。
M=256 对应 1,028 个非负系数，用两份 F64 数组外包，并分别保留首次越界量与当前遗漏证据。
原冻结数值面板采用初相位与rate独立、外生观察时刻及条件独立且不显含rate的发射；先验族外问题另行处理。
一次冻结执行为六条预定轨迹、每条 12 次观测、每条末尾两个 forecast，九个检查门全部通过。
三条轨迹在 M=4、12、24 的小截断域共 **6,708/6,708** 次 Fraction 系数检查通过；M=256 六条主轨迹另有 **12/12** 个独立 Gamma 积分预测落入区间。
最大完整区间宽度 `8.326672684688674e-14`；约 `2.50e-39` 的遗漏预算不是机器预测精度。
6,708 是系数核对次数，12 是预测项；积分误差为估计，不能写成严格积分外包或新独立任务轨迹。
该组件尚未接 owner、HIA 或设备；截断状态不得重新归一化后冒充完整后验。
源码与证据：[Gamma README](../../../tools/hcsn/gamma_phase_belief_20270101/README_ZH.md)、[理论](../../../tools/hcsn/gamma_phase_belief_20270101/THEORY_ZH.md)、[原始结果](../../../tools/hcsn/gamma_phase_belief_20270101/results_v1.json)。

新增[自适应采样证明](gamma_adaptive_sampling_v1/PROOF_ZH.md)允许策略只按完整已建模历史和独立随机化选择下一间隔、传感器或停止：固定已实现历史后，共同策略因子约分，Gamma／跳数后验递推保持。核心evidence是去策略因子的测量质量；隐藏率驱动到达、相位相关漏报或物理控制需另写likelihood。该证明没有新增策略实验，原六轨迹资格范围不变。
[观察API边界](gamma_adaptive_sampling_v1/API_BOUNDARY_ZH.md)区分请求与实际测量、同刻独立新噪声与重复读数。并发[有限NDU控制推导](../../ndu_portfolio_continuation_20261229/gamma_adaptive_control_v1/GAMMA_ADAPTIVE_FINITE_CONTROL_V3_ZH.md)补充同目标风险及全历史误差条件，也未执行有限自适应树资格。
严格launcher另做一次原六轨迹兼容重放：208行records、12个NPY成员逐字一致，除environment/elapsed外完整RESULT一致；新增随机轨迹0。本次全文核对公开报告与摘要，没有重复模型或核完其全部私密环境闭包，见[固定增量审阅](LATEST_FINITE_INCREMENT_REVIEW_ZH.md)。

## 5. PFT：三项已复现错误与有限修复

最终四文件修复源码发布于 `446cf38e42832e297932ec53d3266ace4badc2ee`，原审计基线为 `e9f798dd`。
第一，旧完整梯度界实际只界中心化约束的切向梯度：反例返回零，但真实完整梯度范数为 √2。
第二，公共平方范数把约 `1e-360` 的正能量舍零；现以缩放计算，只接受精确零或 normal 正 F64 能量，明确拒绝正 subnormal、下溢为零和溢出。
第三，均值容差内的非居中 field 被接受，却得到零距离／目标差界；现显式计入法向偏移范数 v。
原字段界为 `hypot(g_t/μ,v)` 与 `g_t²/(2μ)+g_f v`，同时保留投影域界和实际 gauge 偏移诊断。
V2 **41/41**，V3 **23/23**；其中 19 个方法重复，不能写成 64 项不同测试。
V3 新增四项方法，其中一项包含预先固定种子的 24 个有限漂移面板；未重跑旧声称的 107＋34 套件。
修复是声明线性坐标关系、centered-output 约束与有限 F64 域下的诊断，不是全输入舍入包围证明。
它支持可检查的线性读出编辑／搬运，不自动迁移 HCSN 动力、Gamma 后验或 owner 权限。
源码：[metric transport](../../../tools/parameter_field/metric_transport.py)、[方法说明](../../../tools/parameter_field/METRIC_TRANSPORT_ZH.md)。
证据：[PFT V2／V3 原件归档](evidence/pft_metric_domains_v3/README_ZH.md)，已发布于 `41c783c2`。

## 6. Gaussian：源码、算术界与实际 forward 分开

固定 `e4b0a90fe020a11c50a956b187c18189f4ea4692` 已有 Python consumer 与两份有理舍入界结果。
联合状态为 sign×33×33，共 2,178 个 F64 槽；hazard 是观察间离散概率，不能直接作为连续物理 rate。
两份 checker 分别记录 2,453／2,459 项输出前检查与各 65 行 horizon 表，并明示 candidate forward=0、runtime qualification=false。
pairwise 版本还明示 filter 未实现、HIA／native 调用为零；条件误差表不是预测轨迹或模型测速。
`math.fsum` 的全输入条件、固定树实现、Gaussian 完整 HIA 图与 owner 接入仍分别开放，T64 后不能清零 cursor 冒充延续后验。
源码：[Gaussian consumer](../../../tools/hcsn/gaussian_node_filter_20261231/gaussian_node_filter.py)；证据与边界：[独立原件审阅](GAUSSIAN_PROFILE_REVIEW_ZH.md)、[源码清单](GAUSSIAN_PROFILE_SOURCE_MANIFEST.json)。

固定ddf18b的后继Gaussian pairwise R1官方编译门实际停在assembly：第518行无输出buffer.store缺少`_ =`前缀，outer exit1、未超时。assembly进入1次、成功返回0，verify/emit/link/VM/native/model/adopt均0。后验源检查与成功归档未到达；此前静态审阅不等于编译通过。本页仅核其公开失败摘要与独审，见[固定增量审阅](LATEST_FINITE_INCREMENT_REVIEW_ZH.md)。

固定 `759ceeb6` 的非退化耦合 FBSDE 反例证明：给定系数后有唯一解，不等于端点或有限网格观测能识别任意历史参数场。
PFT 应在指定行为、编辑空间、保护约束与度量下选择有效代表；选出最小改动代表不等于恢复历史真值，也不否定受限规格的直接赋权。
这是证明与来源核对，不是新模型实验：[固定证明和整合审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/759ceeb6eccbc48d07fcca843f4df304f6e1cd0c/research/pft_stable_transport_20261230_9712/nondegenerate_fbsde_identifiability_v1)。

## 7. R19：物理时钟与 entropy 共享核心的退出边界

原 `h=1, age=2^-54, T=1` 有严格正活动窗口 `2^-54`，先舍入 `h−age` 却会误产生活动 reset 原子。
相应原缺陷均已实际复现并留档；后继修复用已存 F64 数的 Fraction 精确差判定 before／equal／after，
只有真实相等才给 reset 原子，释放后若 F64 算术吞掉正窗口则拒绝。普通 `h=T=1, age=.1` 等可表示正窗口保留。

| 已发布修复 | 本次本地 CPU 范围 | 实际结果 |
| --- | --- | --- |
| [ScheduledLaw，568c2bc9][R19S] | 17 新例、94 个仅构造兼容窗口 | **299/299** 检查；17 新例中 6 项预期拒绝、11 项正常返回 |
| [共享 TransientLaw 及原 entropy 消费者，c163eab3][R19C] | 21 新案各走两个入口，另有旧 34 案仅构造兼容；18 个 Fraction 与 5 个解析参考 | **341/341** 检查；99 entered = 85 returned + 14 预期拒绝 |

Scheduled 的 21 个解析标量比较最大 scaled 差为 `6.07e-17`；共享核心的 185 个数值比较最大为 `1.72e-15`，各自冻结门均为 `3e-12`。
共享核心的 99 次入口含 76 次候选与 23 次参考；两个消费者共用核心，不是两批独立物理轨迹，构造兼容也不是旧控制／求积面板重跑。
两项修复保留原 CDF／密度及其他 F64 时间近似，entropy 算术未改。
尤其共享核心 resolved-tiny 案的真实窗口为 `5×2^-54`，保留值为 `4×2^-54`，相差 **20%**；该案只验非原子结构，不能写成有效时间精度保证。

旧核心 v4、旧 scheduled-clock 的 3300 项、旧 entropy 的 34 案／3265 项与两个后继 gate 分属各自冻结源，资格不自动继承或相加。
冻结 `FixedQuadrature` 参考未修改，其已披露边界仍保留。固定 7026 的[熵控制审阅](R19_ENTROPY_DELTA_REVIEW_ZH.md)是历史审阅，本节链接的后继提交记录新修复。
entropy 原资格来自本地 CPU，限定匹配二次漂移费用、共同常数终值和逐事件费用；不自动取得 HIA／实际外部任务能力。
业务费用、采用与执行边界另见 [NDU／时钟／renderer 增量审阅](NDU_DELTA_REVIEW_ZH.md)。

## 8. 组合架构的下一层准入条件

连续核表达明确动力，必要时保留真实年龄；有限 Erlang phases 不能无条件替代确定不应期。
已知律用精确 belief，未知参数用声明先验与误差合同；事实／程序保留来源与撤销，角色读出承担具体能力。
PFT 管理可证明的坐标编辑，theta 保留物理时间与成本；生产 owner 管理代际、采用和回退。
同源子代不等于独立证据；融合须保存共同历史与观察时刻，参见 [融合合同](FUSION_CONTRACT_ZH.md)。
后继[组织合流审阅](CONFLUENCE_IMPLEMENTATION_REVIEW_ZH.md)核对固定来源并集、原时刻重放及有界缺失因子TV预算。只读生产视图还需真实origin、已消费来源覆盖、过滤身份、依赖和选择机制；现有toy结果不授权组织采用。
新增[时钟与分化合同](CLOCK_AND_DIFFERENTIATION_CONTRACT_ZH.md)区分计算服务、环境物理率、输出敞口与观察动作，属于静态设计而非新增运行。
跨参数分化分别判断追溯历史重放／已证迁移与未来分段模型初始化；修改belief模型不表示物理环境已切换。[原forecast/readout接口审阅](FORECAST_READOUT_EXISTING_API_REVIEW_ZH.md)所述strict clone继续拒绝更改horizon；后继独立forecast genesis已实现同过滤律、不同预测目标的接线，见第9节。异过滤权重的追溯迁移、父代fencing和业务准入仍分别验收。

| 未闭合项 | 必须得到的实际证据 |
| --- | --- |
| 真实准入与参数 loader | 认证 runtime／时钟、实际 artifact 消费、CAS／代际绑定与真实业务端口 |
| 跨进程后的部署连接 | 正常退出后父与两子恢复已过；继续验证实际daemon/artifact消费、目标设备和业务故障恢复 |
| 分化与切换 | 追溯改模的历史重放／已证迁移，或声明未来采用的合法初始状态；跨 cell 参数采用、父代 fencing 与路由切换分别取证 |
| HIA 生产消费 | Rust owner 实际调用完整 HIA、目标设备后端、总成本与失败恢复 |
| 语义 Encoder／Decoder | 原始文本／像素／音频到可校准语义，以及真实可解码的多模态输出 |
| 器官与自主采用 | 新鲜观察、实际动作与外部终态；系统自产候选，经独立未来评价后采用或拒绝 |
| 多轮 RSI | 冻结候选预算、父版／无变化对照、跨任务净收益和可验证回退 |

固定状态、显式物理时间和局部可解释编辑是此组合的可测优势候选；尚无通用质量或设备性能超越 Transformer 的结果。
本轮候选由外部助手直接编写并验收；持续运行时长、参数规模和通过数量都不能替代以上完成条件。

[R19S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/568c2bc90ec6acc2283d3c89fbeff34e8fc19c8f/tools/hcsn/stateful_linear_operator_20261231_r19/scheduled_clock_20270101/release_boundary_20270101/README_ZH.md
[R19C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c163eab353dd98356bfe4a7c7d5dd99355f91943/tools/hcsn/stateful_linear_operator_20261231_r19/core_release_boundary_20270101/README_ZH.md

## 9. 同过滤律、不同预测目标的实际分化

新增独立forecast genesis复用原typed owner、bootstrap、锁、witness及CJ03事件。原strict clone validator逐字保持；内部兼容性投影只消去读出差异，真实checkpoint/header/receipt重新绑定实际target、horizon、canonical objective及外层谱系。投影定义不参与open、infer或commit。

源采用分为[生产480行变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bbb9e0baf08b65643442136f7ff8ae73a958d51d)及[测试611行新增](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e5390d23fde8261f67c2dddbd7ead86122358da)。实际资格来自固定475bae8f＋冻结V2组合，不是分别执行两个发布阶段。

| 实际读出 | H=0子代 | H=1.6秒子代 |
| --- | ---: | ---: |
| 同一posterior/time/sequence | 逐bit相同 | 逐bit相同 |
| positive Q24 | 16037362 | 7957834 |
| complementary negative Q24 | 739854 | 8819382 |
| 原prepare→infer→decide→commit选择 | a | b |

Q24总量均为2^24；原时钟9223372036854775826按Python整数核对。日志Q24来自同tick一次额外只读数值复算，其checkpoint与原proposal相同；没有记为零额外数值调用。17 F32参数不变，新行为来自实际预测目标变化。同H、不同label对照的Q24、潜态和选择相同。

V1编译期出现34处同一assert宏歧义，0测试执行；V2仅增加明确import，定向4通过/509过滤，完整包512通过/1默认跳过、8 binaries、0 retry。4个新增case各执行两遍，不合称8项独立设计。包回归含两套既有Phase fresh-process测试；新forecast恢复case自身是同进程drop/reopen。

just fix和just fmt均exit0；fix未改13份源，fmt改4文件的排版、导入顺序和一个单表达式closure外块。保留tested/final各自SHA，按仓库指令没有fmt后测试；格式归一不是编译证明。实际JUnit保留4和512 testcase，默认ignore仅在console计1 skip。根审阅独立核对连续唯一PASS、JUnit、13源和u64 trace；其两次日志解析假设修正与脚本保留，未调用模型。[完整原件](evidence/rust_phase_forecast_v1/README_ZH.md)

拒绝测试覆盖rate、发射、generation、clock、非canonical objective、错误source request、保留H/identity及绝对horizon溢出；旧操作Replay不新增编码/transport或文件变化。父代继续可写，不转移业务权限。filter_digest不含完整历史／原观测来源，不能充当组织融合或独立证据的key。新H沿用原校准材料，仅完成该功能资格；风险、净收益与部署采用仍需新目标真实评价。

## 10. R19 精确有效时间与逐层余时

[9a87f663源码、合同与完整原件][R19E]修复此前20%时间误差及第二层正余时丢失：保存精确E=T−h+age（活动初态E=T），每次精确计算E−n·h−z后仅舍入一次，entropy余时消费者同步。完整层数／预算按精确E/h，原特殊函数、年龄域与范围保护保持。

首次冻结16配置，34顶层入口=30正常返回+4预定拒绝，820项通过：526数值、74舍入、14守恒、6指定字段bit兼容、4参考卷积收敛、196结构等。最大规定尺度误差1.0648336980567202e-15，门限3e-12。原像11入口复现5反例并保存6兼容读出，85数值比较中69项越门；原像PASS只表示反例流程符合预期。

T=2,h=1,age=2^-53的真实E=1+2^-53，公开F64时间仍为1；保留余时后第二尾从0修正为0.31731050786291415，活动质量从4.203539960556668e-9修正为0.2997645737925996。完整传播、年龄及熵控制都独立对照，未用事后归一化补质量。

120位参考及80/120位固定正卷积未导入候选；候选首次执行一次，12冻结输入不变。独立重算820新检查及35原像流程检查一致；原始工具完成退出均0，47成员归档逐件核验。独立参考至多两层、输入scale均1；没有任意参数／层数统一误差界。历史341/299/726/3265、Scheduled、FixedQuadrature和业务owner不继承此次资格。

[R19E]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a87f663968c4e137cf6de5ce6df21fd2d4408c2/tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/README_ZH.md
