# HIA 预算与全后续动作区间判定：候选合同

## 1. 当前状态和固定输入

此文件给出一个 unsigned scalar acyclic Core 候选及预声明工作负载。
当前只进行了合同阅读、源码构造和精确整数预期值计算；没有执行 HIA candidate admission、
verify、emit、evaluate，也没有 adopt、共享 slot 修改、Torch、训练、MUNI 或其他科学运行。
本次不能引用先前 126 cases / 252 calls 作为通过结果。

- Core：69956ca8e2aaa30c5acadc5a95624edf33f84bed，budget_partition_gate.core.json。
- 工作负载：76a20e0958fe3a4139ae298ff5ee83a1ed170882，workload.json。
- 工作负载为 40 个唯一输入，warmup=0，repetitions=1，所有预期为 returned 单个状态码。
- 一个函数，六个 u64 参数，一个 u64 返回值，10 个无环 block、18 个 operation；没有内存、循环、外部调用或原地状态修改。
- JSON 中的 u64 最大值按精确十进制整数写入；未用 binary64 Number 表示这些端点。

实际发现的 catalog 为
61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。
manifest 原件绑定 Git blob 087ced3fdba43c4892b746b7494fd1154354547d。
已读 Core 规范的 scalar/wire/branch 部分、backend profile、validation profile 和完整 workload schema。
Core 规范使用 hepta.hia.program.v1；backend 接受该版本。

这里实现的是预算算术和输入区间的确定性判定。它不会计算 encoder、reset law、critic、
partition、全局 NDU 或多模态质量，也不会从一个整数 flag 推导这些外部对象已经正确。

## 2. 六个参数

函数顺序为

budget_partition_gate(remaining, reserve, min_refine_cost,
                      stop_upper, continuation_lower, valid) -> u64。

所有输入先由 caller/API 按整数类型检查，范围为 0 到 2^64-1。
负数、浮点、NaN、无穷大、超范围整数不能通过 C cast、取模或截断伪装成 u64。

| 参数 | 必须满足的外部含义 |
| --- | --- |
| remaining | 本 gate 的计算和调用工作已付费之后，尚未消耗的总预算；其中包含 reserve |
| reserve | 完成当前合法 emission 的全部剩余必需工作，不能遗漏 decoder、必要复制或提交工作 |
| min_refine_cost | 所有当前结构上合法 refinement 首步额外必需工作的最小值；包括需要的 policy 调用/状态更新等，不是单个较贵候选的成本 |
| stop_upper | 同一正 partition 目标下 STOP 上界经公共量化步长向上舍入后的整数 |
| continuation_lower | 所有合法完整 continuation 的共同 partition 下界，经相同步长向下舍入后的整数 |
| valid | 只能为 0 或 1。1 表示 caller 已按第 4 节合同绑定并验证所需外部事实；0 表示暂不可使用这些区间 |

min_refine_cost=0 是显式空集合标记：没有任何结构上合法的 refinement。
所有真实 refinement 必需工作必须严格正；若存在零成本动作，此 ABI 不适用，不能把它误报为空集合。
非空时该值必须是完整动作集合的真正最小成本。

reserve=0 仅在 caller 确认没有剩余 emission 工作时合法，例如相关工作已经付费完成；
不能据此漏计真实 decoder 成本。费用、预算单位及状态版本在本次调用期间固定。
返回值不会替 caller 进行实际扣费、锁定预算或调用 decoder。

## 3. 返回值和判定优先级

| code | 含义 |
| ---: | --- |
| 0 | INVALID_BOUND_OR_FLAG：非规范 valid，或需要区间时区间不可用/STOP 上界不可能合法 |
| 1 | INSUFFICIENT_EMISSION_BUDGET：连完整 emission reserve 都不足 |
| 2 | ONLY_STOP_FEASIBLE：可保留 emission，但没有 refinement，或最便宜的 refinement 也放不下 |
| 3 | STOP_WEAKLY_DOMINATES_ALL_CONTINUATIONS：已提供的 sound bounds 足以证明 STOP 不差于任何覆盖的 continuation |
| 4 | REFINEMENT_NOT_EXCLUDED：预算允许至少一种 refinement，但当前区间不能证明 STOP 支配 |

精确顺序：

1. valid>1 直接返回 0；该非规范 flag 不因预算分支而被接受。
2. remaining<reserve 返回 1。
3. 只有通过第二步，才执行 checked subtraction：available=remaining-reserve。
4. min_refine_cost=0 或 available<min_refine_cost 返回 2。
5. 此时确有预算可行 refinement。若 valid=0 或 stop_upper=0，返回 0。
6. stop_upper<=continuation_lower 返回 3；否则返回 4。

预算分支不需要质量区间。因此 valid=0 时仍可能返回 1 或 2；
这些返回值仅依据预算，不声称任何质量/价值界已经成立。
同样，未使用的上界占位值不会被解释为质量证明。
对需要区间的分支，严格正 partition 和向上舍入要求 stop_upper>=1；
continuation_lower=0 可以是合法但无信息的保守下界。

代码中的 checked subtraction 只能在 remaining>=reserve 的分支到达，
因而不会下溢。没有计算 reserve+min_refine_cost，因此也不存在该加法溢出。
min_refine_cost=available 恰好可行；使用了无符号比较，2^63 两侧不改变顺序。
声明 trap effect 是为 checked operation 满足 Core 合同，不是计划在合法 u64 输入上发生 abort。

输出 4 不说明 refinement 更好，更不是允许执行任意昂贵动作。
后续 selector 仍须使用每个具体动作的预算 mask 和原费用账本。
输出 3 是 weak dominance；相等不能被表述为严格提高质量。

## 4. partition 与向外量化合同

固定一个当前 root/state、合法观察信息、模型/参数版本、输出评分、完整未来控制类、
预算与费用时点，以及 eta>0 的风险日程。对该目标最小化正 partition Z，
等价于最大化相同 root 条件下的 entropic CE。

caller 提供实数上/下界，使

Z_STOP <= U_STOP，
L_CONT <= inf{Z_pi : pi 从当前状态首先 refinement，之后按声明合同作任意合法完整 continuation}。

第二个式子覆盖所有可行首动作和全部 suffix 策略，包含 STOP、强制终止、
相关随机奖励及以后剩余预算。单个 action、一个旧 rollout policy、一个局部 critic、
某几条已观察轨迹的下界都不能自动替代它。

选公共 Delta>0，向外量化为

stop_upper = ceil(U_STOP / Delta)，
continuation_lower = floor(L_CONT / Delta)。

真实输入需包括统计/模型/数值误差后仍保持该方向；两个整数必须落在 u64 范围。
上溢、无穷、缺失误差预算不能经饱和、取模、截断或静默丢样本处理。
若无法构造有效整数上界，valid=0，不得以一个貌似有限的数代替。

若 stop_upper<=continuation_lower，则

Z_STOP <= Delta*stop_upper
       <= Delta*continuation_lower
       <= Z_pi，

对所覆盖的每个 continuation 都成立，因而可返回 3。
共同正尺度和同一 objective 是必需条件；不能混合不同 eta、中心、prompt、
不同成本合同或不同 critic/model/state 版本。

STOP 上界与 continuation 下界属于两个不同对象。
continuation_lower>stop_upper 恰好可能证明 STOP dominance，不是“同一区间反转”错误。
每个外部对象自身的区间若 lower>upper、非有限或覆盖失效，由 caller 标 invalid；
只传这两个整数的 Core 不可能独立重建或证明那些外部区间。

valid=1 是数据合同中的外部事实声明，不是权限、数学证明或机器校验器的结论。
host 仍必须保存 objective/model/state/version、公共 Delta、完整 continuation 覆盖范围、
每个对象区间的来源及误差/置信前提。状态或模型变化后不得复用旧 flag/区间。
若没有同时覆盖所需动作及历史的有效统计事件，不能只因选中的 action 在某批样本上好就置 1。

eta=0 的 partition 恒为 1；本 ABI 不替代风险中性收益比较。
若将 gate 接入训练并使硬停止/支持随可学习参数变化，原固定-support 梯度合同并不自动沿用。
本候选首先用于固定合同下的确定性部署判定，没有声称可微或全局可训练。

## 5. 预声明工作负载

workload.json 保留完整数值及 expected code，配套 case-notes 保存逐项语义标签。
主要覆盖：

- remaining=0、reserve=0、恰好 reserve、比 reserve 少 1；
- 2^63-1、2^63、2^64-1 的 unsigned 预算与 partition 顺序；
- 最大 u64 成本在 reserve=0 时恰好可行、reserve=1 时不可行；
- guarded subtraction 的边界和不执行会溢出的成本加法；
- 正常空 refinement 集合与缺失 bounds 的独立预算决定；
- valid=0、2、2^64-1，含非规范 flag 在预算不足/空集合之前拒绝；
- STOP upper=0 拒绝、continuation floor=0 合法；
- (upper,lower)=(7,9) 允许支配，(9,7) 不排除 refinement，相等只得 weak dominance；
- caller 将一个外部反转区间标为 valid=0，不能利用两数表面有利关系通过。

40 个预期 code 数量：0 有 8、1 有 6、2 有 10、3 有 10、4 有 6。
这些是事前工作负载定义，不是运行 pass 数量。有限测试不能覆盖全部 u64 输入空间。

## 6. 后续受限验证与保留边界

已发现 native refinement profile
hia.agent.safe-core.scalar-supplied-elf.x86_64.v1：
单个 unsigned scalar acyclic function、最多六个 ABI argument words、16 blocks、64 operations，
shared 输出，独立检查所保留的 Core/object/final ELF；不能用重新生成的 bytes 替代待验产物。

本候选的形状在这些已读限制以内，但实际 admission、编码检查和 native refinement
必须以相应工具针对最终保留 bytes 的真实返回为准。当前没有任何该项成功回执。
发射使用已发现 direct backend/canonical lowering；不能用 LLVM 或外部 assembler 偷换。

root 审阅后，才进行一次具有明确时间/内存上限的 retain/context/import/verify/emit/evaluate 流程；
遇到 unknown 只观察原请求，失败和较慢结果都保留，不自动重试、改预算或换工作负载。
若 evaluate 的 baseline/candidate 使用相同冻结函数，只能报告一致性和实际资源，
不能声称优化加速或净收益。精确 evaluation 接法须先对照已发现的 objective/cost/target 合同。

最终 native all-input refinement 即使成立，也只证明该有限整数 Core 与其机器码的条件语义对应，
不证明预算输入真实、critic bound 有效、NDU 全局最优、多模态质量提升或任何 adopt 授权。
