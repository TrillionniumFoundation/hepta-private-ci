# Terminal-kernel V1 有限资格计划

当前只有源码与作者纸面审阅；没有执行任何 Rust 候选、测试、AST、formatter、编译器、数值参考或 provider。本计划由 Runtime 在 ROOT 审核冻结源后执行，不能把预期值写成通过结果。

## 1. 依赖与入口

先按完整身份安装 accepted occupancy 依赖和 D2 controller packet f65d3c2d550409ca2e0021c4f64c5a3762309226；本包 basis 保留该包逐字原文。不要仅按当前 branch 同名函数认为依赖相同。D2 逻辑与 source upper bound 变更需要重新审阅组合预算。

仅追加五个新 src 文件和 LIB_EXPORTS.fragment；本包 before/after lib 是显式的预期组合基线。若真实 lib 不同，必须核其并发变动并逐项追加，不能覆盖真实 lib 或修改已接受 D2。沿 AGENTS：Runtime 使用仓库 just fmt、项目限定 just test 等真实约束，不自行把本计划当成执行结果。

完整新入口：
solve_research_terminal_kernel_history_controlled_v1(task, calibration, second, control)。

资格主要调用这个真实入口，从而覆盖第二核检查、canonical binder、旧实际 D2 返回以及新私有结果连接。没有使用替代求解器或模拟旧结果。

## 2. 精确有限清单

| 测试源码名称 | 新入口次数 | 预期旧 D2 started/completed | 检查的实际性质 |
|---|---:|---:|---|
| actual_controller_result_and_full_identity_are_bound | 1 | 1/1 | 同一次旧结果 task/calibration 身份，新精确 M/A，DENY_ALL、None、显式预算和旧 counter |
| non_dyadic_conditional_count_law_is_exact | 1 | 1/1 | W 导出 M=[3,13]，y0 的 A=[2,4]，合法非 dyadic 条件 counts=[1,2] |
| normalized_incompatible_terminal_law_is_rejected_before_controller | 1 | 0/0 | 合法 S 但边际错配，返回具体 (a,y,b,z)，不进入 D2 |
| zero_mass_is_not_a_posterior_but_still_validates_rows | 2 | 1/1 | 一次合法零历史带 Unknown 半径，另一次零历史坏 S 仍拒绝 |
| full_label_contract_is_compared | 4 | 0/0 | 独立更改 count、loss、observation id、output contract 均拒绝 |
| padding_and_unreached_latent_rows_cannot_hide_bad_mass | 2 | 0/0 | inactive 可见槽非零和不可达 active j 行不归一化分别拒绝 |
| invalid_dimensions_and_first_law_are_rejected | 6 | 0/0 | q2=21、m=0、q1=0、n=0、坏 T、坏 B |
| a_different_declared_clock_is_rejected | 1 | 0/0 | 全 bindings 比较捕获 clock 差异，scope/D2 均未开始 |
| raw_hidden_joint_is_retained_when_visible_law_agrees | 2 | 2/2 | 相同终止边际、旧 plan/旧 calibration 一致，但完整隐藏联合核及新 input 身份不同 |
| maximum_width_products_use_u128 | 1 | 1/1 | q1=q2=20、count=10^9；M=2^40、A=2^60、交叉积大于 u64 且精确 |
| deterministic_q2_zero_is_admitted | 1 | 1/1 | Q2=1 合法确定性核，不无故扩大最小位宽 |
| global_reservation_failure_and_precancel_never_enter_controller | 2 | 0/0 | 10,000 总预算可完成本地检查却不足预留 D2；预取消零子调用 |
| controller_failure_preserves_global_reservation | 1 | 1/0 | 旧 D2 拒绝 NaN extra error，仍保留已预留预算和 started/failed counter |
| full_declared_shape_checks_every_terminal_atom | 1 | 1/1 | n=m=4、4*4*4 可见行、128 原子、1024 完整行为策略，全部 128 精确等式 |

合计 14 个测试函数、26 次新入口、9 次预期旧 D2 入场、8 次预期旧 D2 成功。17 次新入口在旧 D2 之前失败，一次在旧 D2 内失败。成功结果 8 件，失败结果 18 件。所有数字是有限资格计划，实际当前均为 0。

每次普通资格 control 设置 30,000 ms、2,100,000 semantic operations。两个控制边界使用源码中明确的 10,000 或预取消设置。预留不等于实际操作；不要将 26*2,013,022 当作已消耗 CPU 或实测费用。最大形状的一次旧 D2 仍受原 2,004,527 预留约束。

## 3. 手工锚点与证据解释

基本一结果例：Q1=4、B=T=4、Q2=2、S=2、C=1，故 M=16、A=32、A*C=C*Q2*M=32。

非 dyadic 条件例：B=[1,3]；T[0] 三个质量为 1、2、1，T[1] 在 (j0,y1) 质量 4。M0=3，M1=13。S 的 j0 全给 z0，j1 全给 z1。y0 counts=[1,2]，A=[2,4]；y1 counts=[1,0]，A=[26,0]。这是手算合同，不是已经运行过的数值参考。

最大形状例：B_i=1，T[i][j=y][y]=1，Q1=4。每个 y 的 M=4；S 每个 j 给 z0、z1 各 1，Q2=2，因此每个 A_z=4，count law=[1,1]。64 实际第二动作行和 128 终端原子全部正质量。

最大位宽例：M=2^40，A=2^60，C=10^9，交叉积 10^9*2^60<2^90。此项应以真实 u128 结果比较，不转成 f64。

## 4. 报告要求和停止条件

Runtime 报告应分开记录格式化版本、编译版本、实际 14 测试结果、实际入口与子调用证据，以及新结果的 authority/physical/full-cost 现有语义。格式化后源码身份变化必须另存，不能覆盖本冻结包冒称逐字相同。

如发现依赖身份不同、失败计数不符合前置预算边界、标签/零质量错误接受、整数溢出、source bound 不再成立或 wrapper 可被任意 caller 组装，应停止该资格入口并交回具体源码问题。不得用调整权限、重开计算作业或换 provider 来修复纯源码资格失败。

本资格不会证明自然数据的置信半径、encoder 充分性、真实时钟映射、完整物理成本或历史 UNKNOWN 的副作用。那些剩余项须使用各自的独立证据。
