# R380 来源映射与最小验证合同

状态：SOURCE_ONLY。本包四个成员为主证明、本文、一个固定纯算术脚本及 freeze。没有新的 owner、provider 入口、风险求解器或模型封装；没有导入、AST 检查或运行新脚本。

## 1. 已读来源及其实际用途

仓库：TrillionniumFoundation/hepta-private-ci。
动态原始固定 ref：fddd47805b0468ac3543df4124255d40fadf2242。
目录：research/ndu_portfolio_continuation_20261229/dynamic_joint_feedback_r377/。

以下来源已在此前独立原件审阅中全文读取；本轮再次从保留缓存核对 finite_joint_kernel.py 的真实 State/Atom/atoms/action_constants 字段。未导入它们。

| 原文件 | 字节 | SHA256 | 本稿接点 |
|---|---:|---|---|
| simplex_reference.py | 8690 | 0045a3b3df2e31ba2161b18caf85257308f825071db402f16f82e67ac876838a | 原 F 参数化；实现计算的单调扩展只有在共同权重域内才等于原 F |
| finite_joint_kernel.py | 8457 | 408331a9832a32a9c5a64d8e95ce845cf8b0aec89554208aa2624f808f4a268e | 完整 state、同事件概率/费用/后继、硬预算和动作 TV/cost 模量 |
| finite_backup.py | 11670 | cf361d0c307f092fc5a9d9d3e3d5167c1e69faefd77340c1c628bdca567e5633 | finite DP、实际固定策略、残差和连续控制覆盖的接合点 |
| interval_h.py | 6722 | 3b767d7333657f512f3b541accfd180f9fb93545fa48a82e54d6d4aa04bd2ae6 | 原动态 Fraction H 逆包围；与训练中未证明的 floating H 逆分开 |
| finite_fixture.py | 3033 | 7d8aa68f87e4783ec1b1295b49dfe6ed0798152da39f84d97ce69c3a5f6c456b | 原冻结有限模型与 profile；不改其科学菜单 |

原始动态 ZIP 身份：
3,195,335 B / SHA256 31dd75122aa7452fab40ad2434846f158f960f71d6c17e2bbb1d8efd7a70f3b0。

已封的独立原语审阅：
blob 8043c4dc0141d8a85b48229113cdd5bd2c1d20da，
20,739 B / ea22a0e423d6b877b29301dd187349aeef7a2e6a96a77f385685ffb224c53b0a。
其中明确核对原动态共同盒 D=283/256、β=1/4，使原风险权重在全 continuation/动作域非负；不能把这个数复制给一般 learned decoder。

旧精确策略理论与原保存表：
packet blob 0ab418a1f2869238d5239141efdf7413626b3be2，
108,392 B / d9374cf19770fcc467490ba99c36a52d10b0eac777b9e11661cf3e8e1974880b；
主证明 blob 942d222471ba7be7c51dab93651bb3a4a1ce709d，
4,802 B / 0edc16d0127c517d3415b39f25aacb3dd7196d92abdf2f21ad18d586cc198a81。
R380 不重算旧 192 状态或 15,759 项 Bernstein 数据，也不重新声称其原件来自本轮。

完整联合 law 梯度主证明：
blob fc7b016a9e30b468d4c2ae5228c22842721d9a65，
13,659 B / a54f3e3803239bd6f55437c9cec73cdb0b0be928b6f446a0f6deefffb95fb5b7；
已由 Root 发布 b8a19b6b38224f6092e456575af13cb1c7ac4ac0。
九参数参考 complete blob f48ea959efa8f0af638bdba16266db461c77f95c，
59,853 B / b7f820e73a127c5c96e834e852b5f4e67e3551fc4a98111b0ca9eaa0577e59f6。
Root 后续已在 5fb73efe64a0bf19b258776358431cc956ac9731 发布固定验证实际结果；本包不重跑它，也不把有限接线验证转换成真实总体 decoder 误差。

## 2. 原字段到新增误差接口

| 原字段/函数 | 保留语义 | 后继必须额外给出的输入 |
|---|---|---|
| State(context, progress, budget, remaining) | 完整声明的有限协议状态 | 实际 encoder e 对真实状态的映射、状态别名误差；真实 reset/age/belief 若需要则扩充状态 |
| Atom.event=(h,bits), probability | fresh latent 下同事件全部输出共同生成 | 完整 joint law TV 或可证明的耦合；只存最终边际不够 |
| Atom.next_state | 原事件触发的真实有限后继 | 真 next label 与模型 next label 的统一 mismatch 或距离界 |
| utility_cost | 原同事件效用费用，随 allocation 仿射 | 同事件费用差；不改为均值费用 |
| physical_charge / can_continue | 整数预算与强制 STOP | 新真实动作也必须合法；value regret 不能替代硬预算合规 |
| Kernel.atoms(state, allocation) | 联合概率依 allocation，后继取决于 bits | 真实 trained decoder 的额外 law/transition 结构偏差，不把 frozen reference 当拟合完成 |
| action_constants | 原 kernel 的 TV-l1、fee-l1、fee-max | 新 kernel 全动作域上的新常数；旧值不能在参数改变后默认有效 |
| H / STOP | 原费用/风险/H 次序、STOP 不经 H | m、H 系数/求值/求逆误差、STOP 误差分别输入 |

这个 mapping 不实现一个新的神经 encoder，也不声称现有条件误差已被观测到。

## 3. 可直接落入现有 backup 结果的误差记录

每层建议保存：
- profile β、δ、γ；值盒 B_t/B_next、payoff 宽 D_t、H 斜率下界 m_t；
- 真实/模型状态与动作集合的固定身份，iota 及可行性/覆盖前件；
- eps_p、eps_state、eps_C、eps_b、eps_H 的量纲、来源和覆盖域；
- 统计误差若存在，记录共同事件概率与采样冻结条件；未测量不默认0；
- risk/H 数值 interval 的身份，nu 或 exact-operator 残差方式二选一，避免重复计费；
- 相同 What_next 下的 eta、g、a；
- 实际部署控制与保存控制是否相同，舍入后仍合法的检查；
- 最终按主文 (E22) 保存 A_t/P_t 的倒序上界，不将该上界冒作实测 regret。

使用旧精确策略时，可采用 (E25)，但需完整连续动作的双向覆盖和全动作模型误差。旧顶点菜单在新模型上的覆盖误差不能自动设为0。

若只在一个实际值表上建立误差，必须明确它确实是同一 What，而不是使用已过期 derivative、同批训练残差或一个不相关的 critic。主稿采用全盒条件以避免这个接点被隐藏。

## 4. 唯一新增固定算术检查源码

check_joint_error_counterexample.py 是一个固定四原子模型的纯 Fraction 源码。允许 Root 审阅后以既有有界执行机制运行：
python -I -S -B check_joint_error_counterexample.py

没有自定义 import、文件读写、网络、模型、sqrt/isqrt、F 求值或 H 反演。结果只写 stdout；不另造运行封装。完整 stdout 和进程退出状态由既有外部机制保存。

预声明恰好 40 个谓词：
4 个 law/正支持系数关系；
8 个 true/nominal 边际系数；
9 个均值、二阶矩、variance 及 nominal variance 系数；
3 个 variance 方向/β/δ 正性；
2 个 H profile；
1 个 joint TV；
3 个共同单调域/权重界；
6 个有理 radical 端点平方关系；
4 个 regret 端点及正序关系。

所有 affine 概率的全区间正性来自 t=0,1 的端点和 affine 定义，不是有限随机抽点外推。连续最优性依主证明中 variance 单调及原 F/H 严格排序；脚本不将几个 action 采样点称为全域优化运行。

预期若成功：40/40、marginal error=0、joint TV(t=0)=1/2、regret 严格位于 (9/1280,3/400)。这是预声明数学期望，不是已经运行的结果。

失败时 stdout 包含已完成谓词及 first_error；exit 必须非0。仅有代码内 passed 字段而没有完整退出/流接合，不是成功回执。脚本不负责 hard kill/机器断电时的保存，既有 owner 负责进程级终态和流原件。

## 5. 本轮实际范围与同行意见

本轮新科学执行计数为0。没有 import/AST、风险/H 求根、HIA 或 provider 执行。制作源码、文本与校验和以及 immutable blob 全文回读只用于保存。

conditional_owner_r376 对主文两个 F 常数、两条比较误差之和、反例矩与 regret 做了纯纸面窄核，未发现所给公式缺项；他没有因此声称全文/代码已资格。全部量纲、值域、动作覆盖及未知总体误差仍按主文明确条件保留。
