# 实际 bias 停止事件与 U4 捕获方案：独立静态审查

结论：**未发现阻断该条件理论或 source-only 捕获设计的数学错误。** 本审不授权任何执行。下述全参数族结论只在声明的 RN64 缓存表达式、有限端点、固定终端/支持/来源合同下成立；当前父点捕获尚未执行，更没有完成真实 NumPy 全 bias 字域的等价证明。

本次完整读三份指定文件，并复读原 `joint_deploy.py`、`graph.py`、`scalar_decoder.py` 与数值环境合同；针对 `orchestrate.py` 核了实际七数组保存表达式。对 capture freeze 的全部 32 个成员核 SHA/长度，并确认根理论与 capture 包中的理论副本逐字相同。只读取源和既有元数据：0 NPZ/world/checkpoint payload、0 NumPy/Torch 导入、0 fixture/阈值/PMF/model/Core/native；未选 R、Tmax 或 M，未改任何被审原件。

## 1. 审阅身份

| 原件 | bytes | SHA256 |
|---|---:|---|
| `e6_monotone_stopping_bias_v1/MACHINE_MONOTONE_EVENTS.zh.md` | 8000 | `11e390ff5c14fb2e622ed43078dab66b4c2962d2008bc019fae27075993cf942` |
| `e6_monotone_bias_capture_design_v1/CAPTURE_AND_PREFIX_PLAN.zh.md` | 18833 | `37a08e925a16ad72f5d7ebd38600065a0d248e5bf546f89a8cdb30967ef489ca` |
| 同目录 `PROTOCOL_DESIGN.json` | 8220 | `937970bbbe81d8bb866572ae358bca72b75bffb255591d6b9990c8875df3f0d5` |
| 同目录 `FREEZE.json` | 5175 | `716256b6b9205e522cf8c769456f8c64eb9e61ff9c0267bec8f644df75e1b839` |

完整绝对路径、原源码身份和读取范围保存在 `SOURCE_IDENTITIES.json`。哈希其他来源文件不表示对全部 Runtime 实现作了逐段代码审计。

## 2. 参数字序、有限性与首次 terminal 事件

符号位为 0 的有限 binary64 字 k 从 +0 到 `0x7fefffffffffffff`，其无符号整数序与所代表非负实数 t_k 的序一致。排除 −0、负数和 NaN/Inf 后，所用整数二分域正确。将零候选直接绑定原参数/原文件字，避免仅有数值 0 的等价替代原件身份。

最近舍入、平分偶数的 RN 是数值单调映射；因此 k 增加时 `RN(b0−t_k)` 单调不增，固定 u 下 `RN(u+b(k))` 也单调不增。±0 的比较数值相同，不影响 argmax 的低索引规则；其字节身份仍须单独保留。前提要求 bias 与各 q 在两个端点有限，且缓存 u 本身合格。端点之间的值被夹住，因此不会在中途溢出后又恢复有限。这个结论没有把原 GEMV 的非有限或失败输出补成可用缓存。

固定合法 terminal 赢家 τ 是 terminal 子集的最低索引 argmax。若 τ=0，terminal 赢当且仅当全部合法 continuation q≤T；若 τ=4/5，需全部 q<T，因为 continuation 的索引更小。没有合法 continuation 的状态谓词恒真。条件成立时具体 terminal 仍是同一个 τ，不能借 bias 下降改变两个 SUBMIT 或 STOP 的相对排序。

上述 terminal 谓词是真正的单调布尔量，所以“首次 true 字” κ 定义和搜索合法。已经 terminal 的父状态在原点身份及 terminal 字绑定后有 κ=0。始终 false 则用无事件标记，不应将它当成一个真实有限参数字。

对 lo=false、hi=true 的夹区，整数中点更新保持夹区，宽度满足 `w_next≤ceil(w/2)`。初始宽度小于 2^63，故最多 63 次中点查询后宽度≤1。此数不含端点查询、不含支持绑定、不含某次查询里的多次 RN 运算，也不是实际成本测量。宽度为0/1、两端均true或均false应由端点分支处理，不进入错误的不变式。后续实现应保持无符号/精确整数字语义，不能把参数字转成近似 JSON/浮点索引。

## 3. 前缀门不单调，策略区间上界限于投影族

三个 continuation 分数各自下降，不保证它们的相对排序固定。原 continuation 可能先保持、后换成另一 continuation、再降到 terminal。因此“实际动作仅为父动作或固定 τ”的前缀可行性，没有可用于二分的单调性。根已保存的舍入反例针对的正是这个区别；本审未重跑该例。

投影策略在未停止处强制使用父动作，并在 terminal 谓词第一次 true 后使用 τ。因此它只截短原路径；以同一转移随机性耦合时，停止集随 k 嵌套、inclusive calls 逐路径不增。全旧正支持上的实际前缀门通过，才允许把真实候选等同于投影策略。不能先用“不会新到达”来删掉尚未验证的前缀门。

若允许字域中有 m 个不同的正 finite κ，投影策略有至多 m+1 个非空离散区间；κ=0 是初始状态，不增加正断点。若把 κ=0 也算进 m，`m+1` 仍是宽松上界，但不能声称是精确区间数。κ 已编码严格/弱 tie 的端点归属，所以不再需要实数 gap 方案中的额外等号 singleton。

这个区间界不是未加前缀门的整个真实三 bias 策略族的界；真实 continuation 之间仍可能多次换序。同一投影区间的一次真实重放失败，不能排除区间内其余字；整个区间也可能无实际实现。方案已正确保留这些单向包含关系。

## 4. 精确距离与质量上下界

令 `d_i(k)=F(b_i(k))−F(b_i0)`。它非正且随 k 不增，故 `d_i(k)^2` 单调不减，三项之和 D(k) 也单调不减。实际半径门 D(k)≤R² 的可行字集合是前缀，可由独立精确比较搜索。必须用两个实际保存字的精确实差；对差再作一次 F64 舍入、使用 `3t²`、或将单字 δ 的 norm159 合同套在非零父参数差上，都不成立。量化平台允许非零 t 仍有 D=0；不要把零半径自动缩成只有 k=0。

在已由距离门限定、且算术合同成立的域内，所有通过完整前缀门的真实候选都映射到某个投影策略。因此逐个投影区间计算**完整实际质量指标**后，投影可行集合的最大 J 是该真实可行子族的上界。已完整重放、满足实际字距离、前缀和同一质量约束的真实候选才给下界。

保留两个实施限制：

- 这个上界必须覆盖所声明真实可行集合。若真实风险门是实际 CVaR cap，不能先用“固定 η hinge 不增加”这个仅充分条件删除一些投影策略，再声称得到全部实际 CVaR 可行候选的上界；除非研究域本身明确要求同一更强 hinge 门。根文现有的 exact mean/risk/calls 表述与末段充分门限定相容。
- mean 与 CVaR 不单调；不能只评价最大 k，不能相加旧单 tick 增益。投影集为空时应明确无可行项；通常弱基线预算使原点可行，但不能无条件把空集最大值写成0。这个问题留待具体冻结质量合同定义，不在本审选择预算。

根文 J 公式中的回报变量与前文半径都使用字母 R，文字意图可判别，后续实现/摘要建议将回报写成 X、半径写成 R_bias，避免将 `CVaR(-R)` 误读为半径。该命名问题不改变本次理论结论。

## 5. 原四行 head 捕获的充分性边界

原 `predict` 确实执行完整 `W2[4,48] @ tanh(...) + b2[4]`；原 `graph.py` 重新构造 hidden 和四输出，并将前三个 Q 与第四个 logit 的完整四字与 Actor 返回逐字比较。原 NPZ 保存 hidden49、parent4、e6_actions 等七成员，没有 pre-bias u4。capture 文及 protocol 对这个缺口的描述正确。

新捕获必须保留完整4行 GEMV，不能以三行 GEMV、逐行 dot、padded dot53 或另一归约算序替代。四元素 add 也需独立物化并保留 u，不应原地覆盖。原 hidden 的临时布局与 NPZ 49列切片的布局未必相同，因此 dtype/shape/strides/alignment、实际数值 profile 和全32B比较均必要。`parent4−b2` 不能恢复历史 u。

**父点全32B相等能证明什么：**在这个新的、明确捕获的有限输入/布局/后端程序里，保存的 u 加父 b 得到相同 parent4。它足以定义一个后续可精确讨论的冻结缓存表达式，并为下一步 RN64 wrapper/有限候选逐字门提供输入。

**它仍不能证明什么：**两个不同的 pre-bias u 可能在加父 b 后舍入为相同 parent4。所以父点匹配本身不能证明新 u 等于旧 Actor 历史执行中未保存的 u，也不能保证它在另一个 bias 下与整个 Actor 相同。固定库SHA/线程数/父点比较还没有绑定所有 floating-point control 状态或整个 bias 域的 NumPy add refinement。设计 §§3、6 已明确要求有限候选的实际 NumPy/完整 Actor 重放，并把全字域上界继续限定为有可信机器合同的 RN64 族；应在实施和报告中保持这一边界。

只修改 b2 前三字时，上游实数计算图独立于候选；这不能替代实际 backend 的来源/确定性/字节门。候选全 Actor 门须比较四输出、六分数及动作，保护第四 bias、完整 W2/W1/b1/core/tables 等值，使用原 state 的 F64 charges，不把 exact fee 回填 Actor。固定 terminal 字可作为缓存表达式的常量；复用它不等于证明另一次未观察的 `exp/clip/sigmoid` 执行逐字相同。

## 6. 支持、计数、资源及权限

捕获域是全部原正支持的1386个不同物理行，不是377个改动目标。仍需保存完整 `(world,physical,exact_fee)` 到实际物理输入/mask/action 的映射。相同物理输入可复用 head，但 exact fee 继续参与各自收益传播。前缀性质成立前，不允许删掉旧正支持或用旧零占用来推断未知新路径。

预定1386次完整四输出 GEMV +1386次四元素add，u4+parent4纯数值载荷88704 B，计数与布局相符。它们是新增 partial-head 计算，不能记为0模型计算；0 full Actor/W1/tanh/PMF/threshold 只适用于这个父捕获切片。后续候选 M 的3M bias构造、4KM输出add、KM argmax只是上限表达式，不是已选菜单/已实测调用数。

设计资源30/35 CPU、45 alarm、50 outer、单CPU512 MiB、32 MiB输出均只是拟议门，尚无源入口或执行授权。本审没有选择 R_bias、Tmax、M，也没有将1386点输出资格扩为全 TRAIN 状态、所有未来数据或通用BLAS等价。

RN64 原语与现有 ACT2/Runtime owned事务各自的既有资格可引用，但没有自动生成 E6 新 quality role。当前 gzip JSON checkpoint 不能直接按 safetensors offset 编辑；候选逻辑树/所有非编辑数值字以及原完整压缩字节恢复必须另立合同。未知/缺失证据不能变成质量 REJECT 或采纳授权。protocol 中所有 authority=false、decision=null 与方案阶段边界一致。

## 7. 审查结论和下一门

可以继续准备父 U4 捕获的独立实现与精确入口，再交根审查；本审不是该入口的批准。下一门应只完成全域父 head 捕获与原字验收，不附带阈值、半径、候选、PMF 或 quality 执行。后续停止事件搜索、投影上界、真实候选下界各有自己的来源与成本，不能用先前一项资格代替其余门。

所有被审原件保持不变；本文件和回执是新增独立审查。multi-tick 原冻结也未改。
