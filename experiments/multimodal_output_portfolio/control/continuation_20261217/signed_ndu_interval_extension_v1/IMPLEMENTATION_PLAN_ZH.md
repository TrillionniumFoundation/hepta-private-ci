# Signed 扩展的实现分界与兼容计划

## 1. 本次交付的边界

本目录仅冻结数学证明、精确整数规范及后继实现准入。实际模型、候选和旧源码均未运行或修改；没有新 scientific INPUT、PROCESS 或启动授权。ROOT 仍是后续模型、测试、HIA、H 作业和 Git ref 的唯一 dispatcher。

已冻结 full-theta 实验使用其自己的 [0,1] 实际域合同。本扩展不把该实验的域失败、质量失败、未选择候选或旧原始分数改写为成功。后继若对保存原件作 signed 重评，须用新命名空间、完整相同候选/分组/三 law/三 profile 菜单，保留原结果并明确新的值域合同；不得用 heldout 结果回选训练步长。

## 2. 本次实际只读依据

| 依据 | 冻结身份 | 本次用途 |
|---|---|---|
| recursive_ndu_adjoint.py | Git 12d44ff17840810bf24348e1d89343cb5563cf9f，8999 B | fixed profile、旧 [0,1] 域、raw weight 梯度、DAG 约束 |
| running_reward_bridge.py | Git 49ec2125edba831eaa923f46b477a40ae8b0c887，13569 B | 三输出 adjoint、实际 RHS 验收、有限值拒绝、不可达梯度 |
| interval_kernel.py | Git 23acc5a0836c30f120d49f42b137cc8a1a41783b，22994 B | 正值聚合、Q128、Q80 端点约定与精度门 |
| 本次同行消息 | 仅纸面核对 | p_i² 单调下界和 N 商余数分拆；未称全文/执行审阅 |

原 interval_kernel 的本地文本已正常全文读取；其相同内容正常 immutable create 返回上述已存在 blob，随后应全文 fetch 核对。前两源本次通过正常 Git fetch 全文读回。依赖的完整 metadata 与回读状态以 DELIVERY.json 为准，不能用本表代替执行证书。

## 3. 两条兼容边界

### 3.1 原 positive API 和原分数

不改旧 core、neural_ndu_bridge、running_reward_bridge、interval_kernel、Q16 原 Core 或已有 RESULT/ROOT_NORMAL。原 API、原 schema 和原合同在同输入下保持旧路径。旧 Q80 inverse 对精确格点仍保留一个严格右端点的包围约定；新 signed 紧包围不能覆盖旧历史端点。

后继如果提供一个统一 dispatcher，原 admissible positive request 应原样交给旧 implementation。它不重新排序浮点归约、不用新的 signed square/division 替换旧正值热循环，也不改变旧 ledger、profile 或文件布局。新 signed 请求显式标注 domain=[-1,1] 和实现版本。

数学上，在相同 a,b、alpha、相同 positive law 下 signed 算子等于原算子。这不自动证明不同浮点或区间实现逐字相等。正值兼容需分开报告“数学同值”和“旧路径逐字保留”。

### 3.2 本项目 profile 与旧 HIA profile

项目 implicit F=9y/8+y³/64；旧 HIA 原型 F_old=9y/8+y³/32。两个都可在各自系数下扩展到 signed 域，但输入域扩展不授权更改系数。将来若开发 native signed 核，应使用新的 module/function/export 身份，显式保存 a,b、scale 和 signed ABI。不能使旧函数名在 positive 输入上悄悄返回另一个 profile 的分数。

## 4. 最小独立 API

第一版只实现固定共同 [-1,1]，沿用现有三 profile 的数值上界，不把一般 I 的数学定理伪装成已实现任意域。

建议新增：

- evaluate_signed_with_reward_rates(spec, terminal_values, edge_weights, node_reward_rates)。
- contract_signed_shared_parameters_with_reward_rates(result, terminal_jacobian, edge_weight_jacobian, reward_rate_jacobian)。
- signed_aggregate_bounds 与 signed_inverse_bounds，使用精确 Fraction/Q128/Q80。
- 独立整数参考 signed_inverse_floor(rhs, precision_bits)，与两结果 native representation 分离。

spec、raw weight 顺序、rate 顺序、三 Jacobian 共用 theta 排列与旧接口一致。全部传入 terminal 都检查 [-1,1]；全部权重检查有限非负、每 branch 正有限总质量；全部 rate 检查有限，包括不可达占位。可达节点逐个检查实际 RHS∈[F(-1),F(1)]；不可达节点不伪造一个实际局部值或执行无关逆根。所有不可达 cotangent 为零。

在旧 GraphSpec.validate 之后增加 alpha≤1/4 的 signed 门；beta、cubic、dt 的原有限与 ≤10^6 门保持。新公式允许更一般数学域不表示第一版接口放宽了这些门。对 mean/MV/implicit 的 rate 域分别判定，不能用统一的 implicit rate 门代替真实节点 RHS。

本地二进制浮点参考应保持现有有限乘积、fsum、有限导数和有限收缩检查。逆根可用奇函数缩小到非负幅度，但输出符号、不可分辨下溢和 residual 必须明确；严格 lower/upper 由独立有理内核给出。不会把 binary64 numerical score 称为 exact-real certificate。

## 5. 区间内核的必要改动

按主文第 5 节实现六个独立可审 primitive：signed product、positive-denominator division、interval square、normalized first/second moments、variance enclosure、signed cubic inverse。每个 primitive 的输入域和向外舍入必须先于组合证明成立。

不改 exp/tanh/softmax 的原 head law 证明；不把负 utility 加到 modal quality 约束；质量 support、原 32 kappa、guards、policy ratio 与可实现性仍按原合同。signed aggregate 只扩展 utility 值及其方差递归。

仍使用原 Q128 和 Q80 数字精度作初始实现目标，但旧 positive 中间/根宽度上界不是已证明的 signed 上界。第一版在固定精度下真实保存宽度；不能证明既定门则输出 UNKNOWN_WIDTH，而不是自动提高精度或减少菜单。新的完整成本与次数需在源码形成后冻结，本文没有分配一个隐含的无限精度自适应过程。

相同 DAG 的 public partition 必须由外层真实可观察输出构造。改变 generator 可能改变 codec bytes 和公共分组；不能用旧 graph 的导数证明跨分组边界的精确梯度。signed 域解决失败值的数学定义，不解决这个拓扑语义边界。

## 6. 后继最小功能验收义务

以下是静态列出的必要义务，不是已执行或已授权扩大原菜单。ROOT 若决定实施，应将确切输入/预算/输出一次冻结后执行。

| 义务 | 必须区分的情形 |
|---|---|
| 共同域/alpha | [-1,1] alpha=1/4 接受；主文 alpha=1/2 的两点反例作为拒绝/必要性诊断 |
| 常数及混合 | -1、0、1；半概率 ±1 的 variance=1、CE=-1/4 |
| rate | 上下均匀合法端点 r=±9/8；实际 RHS 超界拒绝；超均匀 rate 但实际 RHS 合法的例子 |
| interval square | 跨零、纯负、纯正支持以及 mean²，不只测单个 payoff² |
| signed product/division | 主文两个 [-2,-1/2] 包围例子 |
| inverse rounding | 正格点、负格点、两侧非格点、0、±F(1)；负 floor 的 -ceil 反例 |
| Q16 overflow | p=Q/2、A=Q、B=-Q；N=2^64 但分拆全部中间可表示 |
| DAG/chain | 重复 child、跨父 alias、不可达零梯度、三 Jacobian 同一 theta、floor-mixture 真实 chain |
| compatibility | 原 positive API 输出与旧源逐字保留；不同 b 的 HIA profile 不混用 |
| invalid arithmetic | 非有限参数、权重和溢出、未决区间/下溢均真实拒绝，不能补填成功 |

两个相互独立的验证方向应保留：有理中心方差与直接多项式两侧判据核整数结果；有限差分只作浮点局部导数功能诊断，不作有理全域证明。有限样本本身也不证明 native compiler 对全部 signed 输入正确。

## 7. 后继重新评估如何保留科学问题

signed 重评可使用已保存的真实 leaf payoff、probability law、public grouping 和 checkpoint 身份；不需要为定义域升级偷偷再训练一次。先冻结输入全集及三 profile、三 law 菜单，再按同样的 train/heldout 分工验收。原训练选择由原训练结果决定；新域的结果不能反写过去选择。

若要用 signed 目标训练新的模型，它必须是显式的新目标实验。两训练臂保留同初始化、同参数容量、同预算和公平 mean 基线，保存真实三 Jacobian/同 theta 路径。保留负失败、fee 与实际 RHS；不能把旧指数 terminal surrogate 或 soft fixed graph 当作实际 codec 递归目标的精确梯度。

signed 只解除负值定义域这个理论/实现限制。它不保证质量约束可行、单步更新有效、训练改进可泛化，或 hard deployment score 上升。当前 full-theta 原实验如因 32 质量门失败而未选择候选，这个结论不由 signed 扩展改变。

## 8. 证明层级与交付状态

- 已完成：本文和两份附属数学规范；原依赖静态读阅；核心 p_i² / 分拆收到窄范围纸面意见。
- 尚未发生：新 signed 源码实现、AST/import/compile、科学运行、Q16/Q32 oracle、HIA/native、实际候选重新评估。
- 保持不变：原正值分数、原 hard objective、原 checkpoint/模型来源、原质量阈值、旧成功和失败回执、固定 catalog 已证上下界。
- 没有声称：signed Jensen/切线 LP 已有效、共享参数全局最优、连续时间收敛、native 全域 refinement 或全模态训练闭合。

正常 immutable Git blob 和全文回读只证明这份静态交付的字节身份，不把它变成执行完成证据。
