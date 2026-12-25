# 固定政策 API 源冻结（SOURCE ONLY）

本批实现三件独立 Python 模块，保留原 finite reference 六源原字节。没有 import/执行新模块、原 solver、模型、LP、Native 或旧 Rust tests。有限回归与独立运行入口另批准备，当前包没有可自动派发请求。

## 实际旧调用点

已完整读取旧 SOURCE_MANIFEST 及其六个 Python 源中的相关调用，结论是原 API 合法：
- run_reference.main：evaluate(... optimal_trace) 求 V*；
- frozen_bridge.assess_frozen_packet：evaluate(... fixed_values=points) 求 T*hatV；
- run_reference.main：evaluate(... old_frozen_trace, fixed_values=old_continuation_words) 求旧冻结续值的 T* 回代。
- 旧 evaluate 始终遍历完整合法动作菜单取最大区间；fixed_values 只更换后继表。这里没有指认旧求解器计算错误。
新 API 不改这些调用，也不把现有 frozen residual 改名成旧政策 residual。

## 实际新增接口

fixed_policy.evaluate_fixed_policy(graph, policy, budget, trace, fixed_values=None)：
- 内部调用原 validate_graph；policy 必须绑定完整 graph hash，覆盖每个状态及其全部合法动作，整数权重非负、总和 1..16384。
- 无 fixed_values 时按实际政策后向求 Vπ；有时回代 TπhatV。新 quantity 分别 fixed_policy_value / fixed_policy_backup，没有菜单 max。
- 随机政策先混合完整 (reward,next_state) 联合律，再交原 backup；绝不平均动作 CE。各动作分母 N_a 以 LCM 通分：整数权重 w_a、W=Σw_a，联合 count=w_a*n_ao*(LCM/N_a)，总数 W*LCM。合并仅供效用；物理成本仍需原动作标记/独立 P。
- fixed_values 包含全部非终端和终端；允许终端 critic 非零并由 D 覆盖。真实图终端仍为原合同 0。

policy_bounds.old_policy_critic_bound：
- 必须显式提供完整非负 operator_error_upper（单位 2^-160），None/缺项拒绝。
- reference_graph 表示目标就是冻结 graph 的 entropic 算子，τ 必须全 0；数值误差已由包含区间承载。
- external_entropic_L1_bounds_assumed 仅作条件性算术：真实算子仍须是固定 law/固定 η 的单调、1-Lipschitz entropic 家族，外给 τ 与共同域须有效；实现没有验证这些 backend 前提。一般含 Z driver 不能套用本常数。
- D_terminal=|hatV_terminal|_upper+τ_terminal；D_s=residual_upper+τ_s+max_selected_child D。没有把 T* residual 当 Tπ residual。

policy_alignment.align_policy_graphs：
- 两侧分别核原图/完整政策；显式比较除 config.policy 之外的全部 config、context、η、终端及完整 snapshot。
- 保留两侧原 native ID/policy frame；语义 payload 的 canonical bytes 也逐对相等，不只比较 key。
- 要求完整非空双射、根对应及 rank 相同。不同物理/目标/body-generation/输入契约，或缺失的新可达旧政策状态均拒绝；不会补造旧政策。
- 只支持“同物理状态、不同 policy frame”这个明确充分条件，不声称任意 encoder/生成器 latent 已对齐。

policy_bounds.check_policy_improvement：
- 同一旧 critic 映射到新 native IDs，分别计算实际固定政策的 TπhatV；
- 计算 b=lo(new)-hi(old)-τnew-τold-max_new D-max_old D，完整保留每状态负项；
- 终端负差上界及 ε/E 后向传播不省略；另给 root b-max_new E 的下界；
- 仅输出成对政策的充分门，不实现或声明近似贪心式(13)、H轮最优或共享 θ 实现；
- 实际五门、mean MAC 非增、质量/pixel、真实 backend、一般 driver、全目标闭合均保持未核字段。

## 资源与错误边界

复用原 Budget/interval_math；新增 fixed_policy_steps 必须显式设定，最高 2000000，累计具名的准入、权重、混合 atom、回代、语义、误差传播步骤。它不是所有 CPU/整数运算计数。原 interval ticks、backup atom visits、wall/RSS 仍独立累计。外部/返回 bound 整数≤512 bits；该上限不是对原 interval_math 内部 Taylor 中间整数作新保证。

原图仍限定 registered MP1 path budget；这不是实际 backend 成本或五门的 mean-MAC 条件。输入不完整/作用域错误/数值区间域或资源门失败保留 unresolved_error，不能当作拒绝了一个完整真实候选。

下一批回归将使用原 fixture/backup 工具构造新的固定合成图，映射既有11例的适用边界：特别核 T* 与 Tπ、坏后继、off-policy critic、终端误差、native ID/policy frame、节点顺序和真正联合混合。一般 driver 与未知实际成本的未实现范围会以明确拒绝/未核断言保留，不拿 CE 回归冒充一般 NDU。
