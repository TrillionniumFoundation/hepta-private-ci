# 固定 action-CE 严格区间层及七组资格：独立源码审阅

## 结论

已全文读取冻结的四个 Python 源、理论、七组协议、SOURCE_MANIFEST 与 SOURCE_ONLY_STATUS。原数学源没有执行；本审只做静读及文件身份核对。

在固定 η=4、最多五个支持动作、各 log-sum-exp 跨度不超过 64、输入为精确 Fraction 的声明域内，未发现 exp/log 尾项、区间方向、归一化/支持或 CE 包络的确定数学阻断。七组固定请求与先保全再断言的主调用顺序相符。根可以按原冻结矩阵进行这一次本地资格；这不是资格已经通过，也不表示输入动作误差对真实物理系统已有覆盖。

资源口径须按实际源解释：55 秒墙钟、40/45 秒 CPU、512 MiB 地址空间限制均施于 `experiment.py` 子进程。外层源码读回、ZIP 写入/逐成员验证在子进程之后；不能称整个外层进程已有 55 秒硬墙钟限制。原始子进程非零退出或超时会保留状态、两流和已落盘前缀；主机写入/启动本身的异常不受该代码的无条件归档保证。本次静审不预测资源实耗。

## 1. exp：阶数与每次舍入

`_exp_nonnegative` 对 x∈[0,64] 精确折半至 y≤1/2，最多七次后续平方。循环 k=1,…,64 加到 T64；循环结束 term 为 y^64/64!。代码的首个省略项 `term*y/65` 因而是 t65。

从 t65 到 t66 及之后的相邻项比例均不超过 y/66，所以

\[
0\le e^y-T_{64}(y)
\le\frac{t_{65}}{1-y/66}.
\]

正项和给下界；上述尾给上界。区间端点保持正，每次平方使用 [lo²,hi²] 并再次向外取整，方向正确。负输入取 [1/hi,1/lo]，且再次向外取整。x=0 精确返回 1。公共入口拒绝 |x|>64；不是在截断域外继续宣称包围。

`_outward` 下端用整数 floor，负数同样向负无穷取整；上端用 `-((-n)//d)` 实现 ceil，包含负端点。没有用 toward-zero 整数截断，也没有用 F64 exp/log 作为 oracle。

## 2. log：尾指标、负 k 和正分母

对 x>0，位长差和精确比较得到 x=2^k y，1≤y<2。`_log_unit` 的循环 j=0,…,63 使用 z^1,…,z^127；循环后的 power 是 z^129。因此尾为

\[
0\le \log y-2\sum_{j=0}^{63}\frac{z^{2j+1}}{2j+1}
\le\frac{2z^{129}}{129(1-z^2)},\qquad
z=(y-1)/(y+1)\in[0,1/3].
\]

log 2 在闭端 y=2 使用同一界，合法。恢复 log x=log y+k log2 时 `_scale` 对 k<0 反转端点，正确覆盖负尺度。代码不假设 log 的结果非负。

每个 log-sum-exp 先减精确最大项；至少一项 exp(0)=1。因此移位正和的下端至少为 1，整个和的 log 和 posterior 分母不会因罕见支持项而变成零。区间 log 取 log(lo) 的下端与 log(hi) 的上端。单支持直接返回原 log-sum-exp 项，避免把精确恒等不必要地宽化。

公用 `log_point` 对任意正有理数没有统一输入位数/时间上界；本次资格只覆盖冻结的有限请求。192-bit 舍入也不意味着对所有允许输入都有 2^-120 的输出宽度，协议已将后者限定为本七组。

## 3. 支持、归一化和四个 LSE

`None` 唯一表示排除质量；其余支持项必须为 exact Fraction。支持非空且包含于 allowed；Stop 必须可行，但不强制 policy 支持 Stop。values/errors 均要求显式五元 tuple，误差非负；禁用项也保留并验证类型。它们不会自动进入 CE 支持，却可以进入 allowed 最优比较。

令 L、A、A−、A+ 分别为 log masses、中心、lower-box、upper-box 的 log-sum-exp。代码分别计算并完整返回四组移位项、逐项指数区间、正和区间、log 区间以及最终值。每个实际表达式都使用同一 log_masses；比较过程中没有重新推断策略。

四式给出

\[
C_{raw}=-A/4,\quad C_\pi=(L-A)/4,\quad b=L/4,
\quad\gamma=\max_{allowed}q-C_\pi,
\quad M=(A_- - A)/4.
\]

代码的减法方向正确。raw=normalized−b；b 可以为负，raw 值也可以超过支持值的最大值。gamma 必须来自归一化 CE，而不是直接用 raw CE 构造非负缺口。

posterior 是中心移位指数除以中心正和；端点用分子 lo/分母 hi 和分子 hi/分母 lo，正确保守。各 posterior 区间不必恰和为 1，也不把保存 policy 数组等同于规范化后的 exp(log words)。实际概率向量才归一化。

## 4. 与已证范围相交

以下截取分别有独立数学依据，不是根据预期测试值裁剪：

- normalized CE 位于支持值的 min/max；
- gamma 位于 [0,max_allowed q−min_support q]；
- posterior 误差包络位于支持误差的 min/max；
- lower/upper-box CE 分别位于相应 q∓e 的支持 min/max。

这是正归一权的指数平均及 log 单调性的直接结论；lower/upper-box 的中心值也满足相同原则。相交为空时 `Interval` 构造器拒绝，没有静默改为某个预期值。

共享中间量的相关性在区间减法里可能重复计入不确定性，但只会变宽，不破坏包围。特别是相同 q 或相同 e 的精确输出部分依赖这些独立范围，不应把该单元测试误称独立验证了所有底层 transcendental 误差。

## 5. 七组固定矩阵的静态核对

| 组 | 本审核对的重点 |
|---|---|
| C01 | singleton 支持与 singleton 菜单同时成立；CE、γ、M 的精确值及 `node_envelope` 的同 Stop regret=0 合法。 |
| C02 | 五个 0 log 词的 raw mass 为 5；常值 normalized CE 和等误差 M 精确，raw 偏移仍保留。 |
| C03 | 供应的理想 log 词是 4q，中心指数项精确相消为 0，因此 posterior 均匀；γ>0、γ<log5/4、非均匀误差的严格 Jensen 差与固定词平移都成立。它不伪装成实际 B2 F64 softmax 返回。 |
| C04 | 支持仅 Stop，allowed 仍含 continuation；γ=1，最优侧 1/5 保留而 policy 只取 Stop 的 1/100，direct=121/100。symmetric−direct=2·7+2·3/100=703/50。 |
| C05 | 单支持 log=-2，规范化 CE=1/5，b=-1/2，raw=7/10；不是策略收益。 |
| C06 | 两支持 log=(-60,0)，q=0，罕见项 e=1；upper-box 的跨度恰为 64，正支持不被人为裁为零，M 仍严格正。 |
| C07 | binary64 1/2、负零、最小 subnormal 的 exact ratio；log 负尺度与 exp 倒数；NaN/Inf/float/越界/非法支持的严格异常类型。 |

源码静态展开预计 **25 次具名 API 尝试 = 17 次返回 + 8 次预期拒绝**，75 个布尔检查；成功前缀预计 CALLS.jsonl 为 50 个 intent/return-or-exception 事件加 75 个 check 事件。它们是同一次资格的调用及断言，不是独立科学实验。该数量不统计内部 helper、projection 和 Interval 构造器为新的外部 API 请求，也不是已发生次数。

七个 action-CE 结果（含 C03 平移版本）各检查七个主要区间宽度，共 49 个宽度门，另有 26 个语义门。本审没有运行这些门或计算新数值结果。

## 6. 保全顺序与失败门

主 `call` 在实际函数执行前写完整 tagged intent 并 flush/fsync；正常返回或实际异常也先写/fsync，随后才由调用者断言。预期拒绝要求异常类型恰相同，不用宽泛异常充当通过。拒绝的 float 保存 binary64 原位串。tuple/Fraction/Interval 的显式 tagged 投影避免 JSON 自动把 tuple 混作 list。

固定前缀出现非预期异常或失败检查时，子进程非零退出，已有 CALLS 前缀保留；外层收原始两流/退出、源前后字节、全 ZIP 成员原字与 CRC。`actual_v1` 和 ZIP 均 create-only，因此正常重复入口不会覆盖原运行。

这里的“完整返回”指具名 API 成功返回图和异常信息；一个失败 API 内尚未返回的任意中间局部变量不因此自动保全。投影函数和 Interval 构造器也不是上述 25 个逐调用记录对象。原固定输入下未发现这一区分造成确定执行阻断。

## 7. 本次允许得出的结果

若实际资格通过，只能说固定七组的数学接口、精确输入语义与有限保全路径通过。它不证明真实 B2 ε、共同状态/动作域、C0 单调性、真实 hard quality、NN 训练最优或生产 F64 全图误差；也不把缺失的真实 pre-target Qhat 从已评分结果补造出来。

本层可给原 Fraction node 接口传 `policy_gap.hi`；精细证明可使用 `posterior_error_envelope.hi`，而现有保守实现仍取 max-support。真实 raw mass 及根 context 的偏移须按层另加，不能通过“一次归一化”跨 C0 消除。

本审未修改任何冻结源，不要求追加输入、改变容差、扩大矩阵或重跑历史资格。
