# D=2 枚举控制器固定测试计划 V1

状态：源码预注册；没有运行 fixture、candidate、参考、AST、formatter、compiler 或 test。只授权源码审阅，Runtime 后续决定具体单次资格命令与资源绑定。

## 1. 限定入口与调用账本

仅运行新模块 research_calibrated_history::tests 的 12 个 named tests，不跑整个 crate 或旧 UNKNOWN 测试。共有 16 次新 public controller 调用：10 成功预期、6 拒绝预期。所有成功输入均为源码内显式合成有限任务，不冒充校准数据或实际 encoder 输出。

| 测试后缀 | public 调用 | 成功 / 拒绝 | 成功策略数 | 数学备份 |
|---|---:|---:|---:|---:|
| exact_linear_values_select_one_complete_visible_policy | 1 | 1 / 0 | 2 | 4 |
| root_bound_beats_the_local_scalar_lcb_counterexample | 1 | 1 / 0 | 2 | 4 |
| global_upper_retains_the_policy_discarded_by_a_lower_frontier | 1 | 1 / 0 | 2 | 4 |
| zero_mass_histories_remain_complete_and_unknown_is_not_relabelled | 2 | 2 / 0 | 4 + 4 | 8 + 8 |
| initial_law_error_is_charged_once_not_again_as_occupancy_error | 1 | 1 / 0 | 1 | 2 |
| uncapped_errors_and_unknown_extra_error_remain_explicit | 2 | 2 / 0 | 1 + 1 | 2 + 2 |
| exact_loss_domain_checks_reject_even_an_unreachable_history | 2 | 0 / 2 | 0 | 0 |
| visible_projection_and_radius_padding_cannot_change_the_common_law | 2 | 0 / 2 | 0 | 0 |
| the_shared_operation_budget_reserves_before_each_public_subcall | 1 | 0 / 1 | 0 | 0 |
| cancellation_returns_no_partial_policy_table | 1 | 0 / 1 | 0 | 0 |
| all_1024_behaviors_keep_1088_mathematical_backups_separate_from_endpoints | 1 | 1 / 0 | 1024 | 1088 |
| conditional_risk_changes_the_order_from_terminal_mean | 1 | 1 / 0 | 2 | 4 |

全部成功路径合计 1043 个完整行为、1126 数学备份、2252 point、2252 enclosure、1043 成功 occupancy evaluate。每个成功策略一个 public bind，code0 的预绑定复用，不多做一个。拒绝组另有 visible-law mismatch 的一次 bind 尝试，以及累计预算案例的一次已完成 bind，故 public bind 合计 1045 started / 1044 completed。上述均是纸面预期，不是实测工作。

occupancy evaluate 内部再次 bind；已包含在原评估上界内。scope public bind 计数不包含这些内部 bind。成功/失败的 actual 序列、elapsed 和原诊断必须从运行原件取得，不能用预期表替代。

## 2. 手算锚与判别目的

### P1 线性二步
M=Delta=rho=1，beta=lambda=R=0；两步 root=terminal/4。-1/2、-1/4 的 root 分别 -1/8、-1/16。区间必须包含锚，选第二动作。预期返回 DENY_ALL、物理校准 None、完整 host 费用 None。

### P2 局部 scalar LCB 会错选
两子动作 terminal -1/5、-6/25，第二行误差分别 1/256、0，初值/第一行误差为0。共同 2L2=7/2。
直接对子值做 scalar LCB 会比较 -1/10-7/512 与 -3/25，从而取第一项。
完整 root 的 LCB 为 -1/20-7/512 和 -3/50；第二项严格更大。新控制器须取第二动作，不通过剪枝或复用局部赢家绕过它。

### P3 只保 lower frontier 会丢 global upper
根两动作的 model root 为 -255/1024、-1/4；第一行误差分别 0、1/32。第一动作是最优 LCB，第二动作 upper 却更大。
参考论文给出的真实替代值 -31/128 比第一动作高 7/1024。测试检查 global upper 覆盖该值，regret 不被误报成0。它不声称对合成值执行了真实物理过程。

### P4 零质量完整历史
第一可见 count=(1,0)，两个观察各两动作，必须保留 4 张完整行为表。第二观察 Unknown 与 Known(256) 两次输入的 Gamma 相同为0，而 unknown_mask / 共同输入身份不同；不能将未访问解释为已知误差0。

### P5 初值误差不重复
Q=4，R=256，d=32，其他误差0，Z=512，D0=4096，pure_e=0。Gamma=1/8，2L2*Gamma=7/16。返回向上误差至少7/16但小于1/2，排除把初值差再加一次的错误。

### P6 原始未截断值与 Unknown E0
初值、第一、第二实际行全部 Unknown 时 Z=3D0、pure_e=2D0、Gamma=1，完整条件区间[-1,0]。另一独立输入只有 E0 Unknown，仍给完整盒，同时 E0 状态保留 Unknown，Gamma仍0。

### P7 非线性条件风险
beta=1，其余同线性锚。根第一动作的第二阶段 terminal law=(-1,0)等概率，第二动作 terminal=-3/5确定。
第一 root=1/8-sqrt(5)/8，第二 root=-3/20。用固定分隔 -0.152 严格区分两区间，选第二动作，尽管第一动作 terminal mean=-1/2更好。这里只用宽松严格分隔，不把容差当向外证明。

## 3. 六个真实首拒与输出范围

- 零质量观察中 terminal_loss=(5e9+1)/1e10 超过 M=1/2：先保留原 task 合法结构，再由新增 exact tick 域门拒绝，0 point/enclosure/eval。
- R=0 却 first fee=1 tick：同 exact 域门拒绝，0 point/enclosure/eval。
- joint 可见质量(3/4,1/4)与 task(1,0)不符：真实 binder 的 VisibleLawMismatch；不是 caller Boolean 拒绝。
- inactive second radius=Unknown：新增 canonical padding 门拒绝。
- 700 总操作预算：第一 canonical bind 完成，第二 bind 前预留失败；同一个 WorkControl 不会给每次 bind 免费重置预算。预计保留累计531，scope 1/1、数学/eval0。
- 入口前取消：原 WorkControlError::Cancelled，0完整子调用/默认工作表，不返回部分 policy。

不注入 timing race、不故障伪造 late deadline，本轮 cancellation 不代表覆盖执行中异步取消。实际监督及宿主失败由外层原件记录。

## 4. 固定上界与执行后门

每次成功测试调用使用同一 absolute control，30,000ms / 2,100,000 semantic operations；预算反例用700，取消反例先置不可逆 cancellation。不声称每个宿主必在时间内成功。

最大成功案例必须返回1024 policies、1088数学备份、2176 point、2176 enclosure、1024 scope/eval。各实际行携带自己 scope / input identity / raw Z；检查稳定 ordinal、完整零历史表和原核返回值。

不要求两种不同工作单位相等：占用算术135/70只属于 Z contraction；bind/eval的观察计数、保守预留、point/enclosure实际计数分开。

测试不载媒体/权重、无 decoder/NN、无 native ELF、无其他 reference。analytic 锚只用正常 Rust 比较与整数常量；候选的结果并未被作者预求值。

Runtime 应保留确切 crate revision、已应用 occupancy overlay、6新Rust原件、fmt/fix差分、限定 test 名及其单次原 stdout/stderr/退出/资源记录。失败不得通过改样本/阈值/预算重试改写；必要修订另版再审。本源码包没有擅自新增运输框架、provider 请求或生产 authority。
