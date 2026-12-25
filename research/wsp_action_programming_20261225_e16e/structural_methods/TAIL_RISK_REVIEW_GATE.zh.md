# population_gate run2：独立数值核心审阅与接口边界

## 结论

冻结run2的区间算术、Q32整数累加、两word平方和、方差上界及有理数LCB，未发现数值方向或溢出错误。独立从保存的整数聚合重建全部 **12120** 个坐标LCB，24组 mean/risk/calls/J 与run2保存的精确有理数逐项一致；旧512 exposed pilot仍为 **0组通过**。

该结论是数值资格与代码审阅，不是旧512的95%总体结论，也不代表生产能力。当前run2在 `qualify.py` 外层绑定正确设计文件，输出明确标记 exposed-pilot-qualification、current_population_qualification=False。

另有两个真实API缺口已用内存内负例复现：构造器不独立执行设计文件的SHA绑定；prospective report将population状态返回为truthy字符串。它们不推翻本次已绑定的run2，但不能把v1类直接视为完成了prospective来源与状态封装。root拟另建 `bound_gate.py`；本报告不预先为尚未独立审阅的新wrapper背书，也不修改任何冻结源。

## 1. 有向binary64函数区间

`intervals.py` 第11行以Fraction原值与转换后的F64字精确比较，必要时取相邻字，随后显式核对包含关系。正、负、零及subnormal转换都保持包含性。

第34行依次构造loss与阈值的差区间、正部、与非负概率的乘积、逐项和、乘20及加回阈值。每个浮点操作后向外取相邻字；正部及下界截到0使用了hinge/乘积/和确实非负的先验，方向正确。精确概率和必须为1。第21行的策略差区间使用左下减右上、左上减右下。

证明针对正常IEEE binary64运算及渐进下溢环境；没有合并乘加改变这些显式操作。独立案例覆盖接近阈值的有理数、精确零质量、tiny质量、正负subnormal、乘积下溢及带负值的差。任何未来数值环境改变仍应保留相应小型资格检查，而不是只搬运本次结果。

## 2. Q32与整数累加不会溢出

`MomentBounds.update` 第86行先验证观测区间落在[-128,128]，且当前计数小于2^20。乘Q=2^32是该有限范围内精确的二进制缩放；floor/ceil后的整数绝对值至多2^39，能被F64和int64精确表示。于是每个真实观测X满足 `low_word/Q <= X <= high_word/Q`。

对n≤2^20：

| 量 | 最坏上界 | 保存类型 |
|---|---:|---|
| 单个Q32绝对字 | 2^39 | int64 |
| 一阶和绝对值 | 2^59 | int64 |
| 单次平方 | 2^78 | 两uint64 |
| 全部平方和 | 2^98 | 两uint64；高word≤2^34 |

平方上界选 `max(low_word², high_word²)`，对跨零区间同样有效。`square_words` 第59行将m拆成 `low32 + high32*2^32`：低word保存平方和交叉项的低64位，高word加交叉高位、high32平方及显式低word进位。其单函数允许m≤2^40，实际MomentBounds路径更严格地限制为2^39。两word累加第91行和merge第101行的carry比较正确。

merge的计数检查在写入前执行。上述界假设状态由合法构造、update和merge产生；外部恢复整数状态时，仍须验证计数、字范围及形状。重复shard不会导致算术溢出，却会破坏统计样本来源，不能由整数正确性推断shard不重叠。

## 3. 方差上界方向

以整数界表示观测，令S_low、S_high为一阶和界，T为平方和上界，则

```
sum(X_i²) <= T/Q²
Q*sum(X_i) in [S_low,S_high]
min_square = 0 if interval contains0 else min(S_low²,S_high²)

sample_variance
<= (n*T-min_square) / (n*(n-1)*Q²)
sample_mean >= S_low/(n*Q)
```

第112行对跨零区间取0、否则取端点平方最小值，保持正确的减法方向；分母是样本方差的n−1。该包络是逐数据数组的确定性不等式，不要求同分布；后续统计定理仍要求固定采样合同下不同世界独立。

`count`表示世界数。保存结果为pooled512、IID256、OOD256，不能用条件PMF的原子数替代。一个世界的完整条件PMF只用于计算该世界的一条函数观测。

## 4. 根号及最终LCB

第123行在整数域计算2^80尺度的向上平方根，零方差也正确。独立实现采用“先对缩放有理数向下整除、isqrt、再精确比较是否需加一”的不同路线，得到相同最小上覆有理数。

最终使用Fraction均值下界、方差上界、精确支持宽度和log上界：

```
LCB = mean_lower
      - sqrt_upper(2*variance_upper*log_upper/n)
      - 7*width*log_upper/(3*(n-1))
```

方差和根号都取上界、并从均值下界减去，LCB方向保守。`gate.py` 第95行内部传入的量确实都是Fraction/整数；通用低层helper若被其他代码直接调用，调用方仍须满足精确或保守输入合同。

第97行对父grid取最小LCB，再扣2^-38；第98行按mean+risk/4+calls/100组合J。三项非负且J严格正的条件与设计一致，J无需增加union family。M=12120、alpha=1/20与固定log上界保持此前v3证明。

## 5. 独立执行范围

`TAIL_RISK_REVIEW_gate.py` 一次成功，**0.828241661 CPU秒**，没有重新读取科学PMF或运行原资格主流水线。

| 检查 | 完成量 |
|---|---:|
| 精确函数值位于区间 | 80 |
| 精确策略差位于差区间 | 80 |
| 平方及word进位对照Python大整数 | 137 |
| 基础算术行/维度 | 16行、6维 |
| exact merge后的等效算术行数 | 2^20 |
| 上限拒绝且状态不变 | 2 |
| 独立最小上覆根号 | 5 |
| 从已存整数矩重建LCB | 12120 |
| 与保存精确mean/risk/calls/J一致 | 24组 |

2^20行只是有意重复合并的算术压力例，不是独立科学样本。作者的512个实际world函数区间检查和24个完整cohort真Fraction矩检查已读作资格记录，本次没有重跑这些PMF计算。报告的最大均值下界余量约1.87118e-10、最大方差上界余量约1.04361e-10来自作者资格记录，不冒充本次独立重新计算的真矩。

## 6. 已复现的API缺口

### 构造器的设计身份仅作结构检查

`gate.py` 第14行构造器读取三个设计文件，但第19、28、29行只核对schema/family、长度及两个常数，没有文件SHA或完整网格内容绑定。独立内存内负例保持各cohort的点数不变，将所有阈值替换为3；构造器仍接受。原文件没有被改动。

本次run2 `qualify.py` 第131、132、133行已经逐字pin协议、结果和grid，所以负例不影响该run。未来入口应一次读取这些字节、核验固定SHA并由同一份已验字节构造对象，避免把结构通过当作已绑定数学设计。候选/模型/PMF/shard来源亦应由外层冻结证据绑定。

### population状态为非空字符串

`gate.py` 第107行在prospective模式返回 `requires_external_fixed_sampling_and_identity_evidence`。独立复现该值类型为str、bool(value)=True；即便全部数值组均不通过，也仍然truthy。因此普通 `if result['current_population_qualification']` 会误读该字段。

exposed模式确实返回布尔False，本次旧512诊断没有95%或adoption声明。未来wrapper应保持population资格字段为明确布尔值，把缺少外部来源证据的状态放在另一个字段。还须检查固定N、独立采样、历史排除、完整采集、shard不重叠及不可结果驱动停止；本数值模块未验证它们。

## 7. 失败与修复谱系

run1保留为失败：4.835502649 CPU秒，在真Fraction矩身份的十进制序列化时触发默认4300位限制。run2成功：14.372981418 CPU秒；两次原资格测量合计19.208484067 CPU秒，不计作本审阅成本。

独立比较两份完整source snapshot：只有 `qualify.py` 改变，AST差异仅在 `exact_scalar` 定义。改为有符号、带长度、带域标识的二进制有理数身份并限制整数位数。`intervals.py`、`gate.py`、协议和设计文档逐字相同，没有调用或禁用全局整数转字符串限制，也没有更换PMF/统计分母。

## 绑定与发布范围

run2结果SHA `775b03ea47c2a4c3d564e0238884e46b810b8ca7d50cd1352f92cd034e292554`；整数矩SHA `a6782962a2a0b5621cc9e62138b354cc0208ffd0d375ce28ee4c4734f094784a`；诊断SHA `d8de5f77ada145a4f2479500e456aa6742c6930a26bed2cc92c833ad5b28275f`。core interval SHA `d5b672d6f8a55eea12d7c8ece7befe008658b8b3324b8885463c4d42cf784d45`；gate SHA `85cb054cbfa4699e708799ee2c644bf45c8e20c31b7e7f6387ef3f8be5c00b46`。

公共范围是独立数学/数值审阅、可复现验证源码、哈希及聚合记录，并显式携带上述接口缺口。原始科学world、PMF、checkpoint及私有输入路径不包含其中；无新科学运行或生产发布。
