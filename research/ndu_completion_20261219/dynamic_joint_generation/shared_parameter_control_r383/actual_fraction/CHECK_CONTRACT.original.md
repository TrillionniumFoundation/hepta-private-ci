# 固定解析恒等检查合同

状态：SOURCE_ONLY / UNRUN。入口 check_shared_parameter_gap.py 与主证明一并冻结。本次没有 AST、import 或执行该入口，没有 H / risk / Torch / 模型 / provider 调用，不改任何普通 Git ref。

## 1. 真实检查对象

唯一固定菜单包含三个解析族，第一族内部含四个预声明半径。它们是原 F 参数化的数学构造，统一 beta=1/4、delta=1、H(u)=2u、gamma=1。H=2u 通过 rho=1、lambda=0 属于同一函数族；不是实际训练 source-coefficient 非线性 H 的数值替身。

| 族 | 完整有理来源 | 固定结论 |
| --- | --- | --- |
| P2 | 两终端负 MSE，经两次 H=2u；直接从两事件 payoff 多项式重建 mean/second moment/variance | 共享中心值 -1/16；逐节点权重放松为0；四 cell gap/error |
| P3 | 固定参数化费用与同一确定 continuation | 旧值 -1/8；新真值 -1/4；旧 continuation 预测0；误差1/4 |
| P6 | 两个固定动作负二次收益 | 精确交替块停在 -1/4；联合最优 -1/8；envelope 非凹 |

全部输入在脚本内显式固定，外部 argv 必须为空。FIXED_SPEC.json 是可读规格，不是运行时可替换输入。没有根据结果调整例子、期望或容差。

P2 的连续域结论依赖主证明的风险罚项非负和严格负平方；脚本检查完整多项式恒等式与中心零方差，不求平方根。P3/P6 的连续域最优依赖完整完成平方恒等式。有限检查不冒充枚举全部实数参数。

## 2. 独立性与输出

入口只导入 fractions、json、sys；不导入 repository 科学模块、selector、旧 reference、Torch、模型或 checkpoint。没有 sqrt/isqrt、风险求解器、H 求解器、随机数、网络、子进程或用户数据/科学输入文件。多项式计算直接从事件 payoffs 开始，不抄候选优化器输出。

输出为一行 JSON，包含三个 family 的完整 evidence、逐项实际/期待/是否相同、完成前缀与当前 family。所有 Fraction 输出为已约分的十进制分子、正分母字符串对。确定 law 方差0和 H=2u 的除2是解析恒等，不记为新风险/H solver 运行。

family 在开始前加入 caller-owned REPORT；谓词在判错前加入其 checks。异常保持已完成前缀和首错 type/message，不补造尚未到达的 family。若 stdout 编码、容量、exact write 或 flush 失败则入口失败，不声称完整 journal 已留存；如已有算术首错，向其 add_note 并保留异常链。外部 owner 必须完整保留 stdout/stderr，不能仅摘 PASS 标签。

## 3. 明确上限

- 固定3个 family、4个参数半径；事件数最多2，多项式存储长度最多9。
- 存储 Fraction 分子/分母各最多256 bits；bounded() 结果计数最多20,000。这是明确插桩的 Fraction 结果数，不是所有 Python CPU/整数操作的总数。
- 每次有理加减乘除输入都已限制256 bits，未约分两项乘积至多512 bits，加法另有一位 carry；不将该界扩称 Python allocator/RSS 精确上界。
- 谓词预算最多192，stdout 上限262,144 B。实际完成数和 bytes 必须由以后保存原件报告，当前没有实际值。
- 仅支持已审 Python 3.11+（使用 BaseException.add_note），推荐沿用既有已准入3.12解释器和 -I -S -B。
- 如 Root 决定执行，可复用既有只启动一次子进程的 owner，建议 CPU 5s soft/10s hard、AS256MiB、FSIZE1MiB、FD64、外墙15s，并保留固定解释器/源码 before-after 和两原流。建议不是已执行的资源观察，也不建立新的 owner。
- 无完整前置或资源不足则不运行；超预算/失败不降门、不删例子，不重放作首运行。

## 4. 解释与边界

成功仅表示本文件的固定有理恒等关系核通。它不产生真实模型的参数模量、joint-law 误差、actor 可实现误差、费用实测、原 profile 求根资格或一般训练的全局最优。

全参数域上下界必须由主证明 P4/P5 的全 W/全 state/action 条件和同一完整 witness 支持。新更新不能沿用旧 continuation/generation 或把独立节点 θ 选值冒充共享 checkpoint。尚缺真实数据的界保留 unknown，不把该脚本结果填成0误差。
