# Fresh64 五臂事件：独立方法与保存结果审查

日期：2026-12-21。审查者：/root/weight_space_literature。

## 结论与证据范围

fresh64 正式运行完整结束，但三种修改均未通过冻结的相对 E6 门槛：LP 在两律各出现 2 个负根、51 个负状态、0 正根；两个 BP 在 64 个 world 上保持 E6 原动作、0 正根。独立审查没有发现历史去重、真值输入、共享父输出或汇总错误能解释掉这些负例。

本审查只读源码与保存产物，没有重跑随机采样、Actor、门控模型、优化器或 DP 递推，没有修改冻结材料。36 个协议输入身份匹配，1,483 个输出共 17,910,641 字节全部大小/hash 匹配；审查耗时 7.45 秒 wall、7.41 秒 CPU。完整证据和审查脚本已在提交 5fad6655a29e6204fe75c998d69f29d959a72b92 发布。

最终文稿写入时原本地执行环境离线，因此此文通过 GitHub API 新增提交。离线发生在完整只读审查成功之后，不影响已保存、已发布的审查证据。本文件不声称已在离线工作区落盘。

重要归因边界：fresh64 内五臂使用当前同一 producer，残差共享当次真实 E6 输出；开发177采用历史缓存，没有历史 bitwise parity 保证。开发→fresh 的变化包含样本变化及未单独控制的 producer 变化。可以判定 fresh 流水线失败，不能将全部差异因果归为分布泛化。后续可在一个新冻结 epoch 内联合重放固定177与固定64，从而控制组间 producer 差别；这属于历史结果复核，不是新的 fresh 试验，也不声称复现原 host 字级结果。

## 身份

| 文件 | SHA-256 |
|---|---|
| fresh64 PROTOCOL.json | 0d228060401340775621bf157aaee5c6064a413a698f3ab0d977f74d174a6be1 |
| fresh64 run.py | aec5884fa2de6366c55dfcdb00d5ff70a69d70980eba87c387a3f14b7a2ac0b7 |
| fresh_interfaces.py | 0929b489f76f7673cc2990d58b91a4ca57082a13dbc46e44636fb390cb7a91c1 |
| 正式 RESULT.json | b6f5aa976550408e7a7dc6c45ba658f601f6c717a754405a3fca7cfefbaf2d0e |
| 独立证据 JSON | 04fb333c75c4f023f191805d08ce361651f031a97e9e12603631eb74ae479c2a |
| audit_saved_fresh64.py | 54c0866dd8fda53f04466cbe28daa7e4bf75cf7364cbb6c2232ee8ecb4294a2c |

独立证据文件名为 FRESH64_INDEPENDENT_REVIEW_EVIDENCE_20261221.json。原 bulk 是 /tmp/wsp0b80-neuron-bulk/root_aware_fresh64_v1/。工作区 RESULT、ALL_CASE_SUMMARIES、OUTPUT_MANIFEST、SAMPLING_RECEIPT、ALL64_GRAPHS_BEFORE_ANY_ACTOR 五个交付副本与 bulk 原件逐字一致。审查结束时36个协议输入再次核对未变。

## 历史排除与一次性随机性

load_history 对 JSONL 每行执行 json.loads，得到实际签名字符串后构造 frozenset，没有使用带外层引号和转义符的原始行。独立检查确认4,240个字符串全部唯一，解码后 UTF-8 SHA 拼接与二进制镜像一致。新旧签名同样删除 id、packets、packet_sha256，保留物理参数；仅改 ID 不能绕过去重。

64个接受签名均不在历史集合中。每层前32次提案全部被接受，历史拒绝数为0；本次没有执行拒绝分支，但源码成员判断与解码正确。不能把拒绝数零误写成未实施去重。

协议和参数身份先落盘，再保存 entropy intent，执行唯一一处 os.urandom(131072)，以 exclusive-create、flush、fsync 保存 tape，然后采样。各 domain 最多使用4,096个不重叠16字节块显式初始化 PCG64。每提案6次 choice 是五个长度6向量和一个 prior 标量；本次64提案、384次调用一致。没有按 Actor/DP 结果重抽的路径，tape 耗尽会失败，输出目录禁止静默覆盖。

hash 证明身份和记录一致性，不证明随机源的数学独立性，也不能排除进程外未记录事件。统计解释依赖既定 tape/PRNG 契约。

## 条件抽样与统计单位

固定历史H后，每层估计原提案分布条件于signature不属于H的分布。每层32个接受的world draw是统计单位；64个world是固定50/50分层混合，并非64个同分布Bernoulli试验。peer duplicate不加入拒绝集，有放回独立抽样允许重复，应保留原权重并另报独特覆盖数；事后去重改变估计对象。本次重复数0。状态数、两律和五臂都不是额外独立world样本。

新历史保留4,240旧签名并追加64新签名，得到4,304唯一签名且镜像正确。以后可以用这些结果开发，但不能调参后再称同一64个世界为未见测试。

## 全图先于Actor与真值隔离

先保存全部64个public及完整图，再保存ALL64_GRAPHS_BEFORE_ANY_ACTOR marker，最后进入evaluate_worlds。marker记录Actor调用0；manifest中全部INPUTS在其前，Actor forward产物在其后。构图阶段会实例化E6 NumpyPolicy供OwnTableLaw读取表，但不调用represent/predict；准确表述是全部图先于任何Actor前向。

Actor只接收public/state，读取冻结artifact、公开schedule和完成history，不读取raw_laws、Oracle posterior、teacher Q或DP值。未来drives/durations/reliabilities/费用/prior在任务定义中即为公开信息。独立检查全部28,416个state字段和观测时间，未见隐藏终点标签或未读内容。

全部x85前43维按声明public/state独立装配后逐bit一致；后42维与同一行真实E6 forward的33维mass、9维bank原字一致。这支持实际残差输入没有混入Oracle真值。属于固定源码的数据流审查，不是OS隔离证明；公开未来schedule的测试也不能直接外推真实交易的信息契约。

## 数值公平性及保存结果

E6/R3共执行56,832次完整Actor；三个残差共享同次E6输出，共85,248次gate。Python、NumPy/core binary、BLAS binary/version/architecture、单线程、byteorder与round-to-nearest被冻结并前后核对。独立核对142,080个保存Q/动作规则、残差非WAIT原字、WAIT非负增量和全部数组轴。两个BP的64个动作文件及两律价值文件逐字等于E6。

内部同epoch不保证历史producer字级一致。LP硬约束最小L∞与BP平方hinge+L2、实际预算差异仍在，不能将此比较改称纯优化器比较。

| 方法/层 | 改变动作 | 根负/正/零，两律相同 | 负状态，两律 | 有负状态world数 |
|---|---:|---:|---:|---:|
| LP IID32 | 28 | 2/0/30 | 51/51 | 3 |
| LP OOD32 | 1 | 0/0/32 | 0/0 | 0 |
| LP全部64 | 29 | 2/0/62 | 51/51 | 3 |
| BP ReLU全部64 | 0 | 0/0/64 | 0/0 | 0 |
| BP linear全部64 | 0 | 0/0/64 | 0/0 | 0 |

| IID world | independent根差 | learned根差 | 每律负状态 |
|---|---:|---:|---:|
| 14 | -0.4412423844 | -0.4318162345 | 10 |
| 19 | 0 | 0 | 1 |
| 25 | -0.4283088431 | -0.4336805612 | 40 |

world19说明无负根不能替代全状态非降。LP另有9个正状态但无正根，不能把局部改善当端到端收益。LP64世界平均根差为-0.01358673793/-0.01352338743；BP为0。

冻结门要求每律全状态非降且至少一个严格正根，源码正确编码，三臂均false。不能取消正根、只看OOD或改看均值来过门。R3独立底线仍失败：LP负根8/7、负状态315/307；BP（同E6）负根6/5、负状态279/271。

RESULT只显式列E6/R3，未单列protocol中primary LP对BP的比较；交付可补派生表。本次BP价值原字等E6，故LP−BP恰好等于LP−E6，无须新模型或回写原RESULT。正式事件86.83秒wall、86.60秒CPU，640个policy-law DP passes；此前扫描和拟合成本仍须单列。

## 精确DP与总体推断

正式运行把保存binary64概率/奖励转成Fraction，精确归一化后在DAG上求固定策略值。因此正负零针对规范化后的保存有限模型没有Monte Carlo回报噪声或负容差；这不等于连续数学过程的精确证明，也不消除Oracle模型/拟合误差。本独审核了768组保存精确值比较和所有汇总，没有运行第二套DP递推。

抽样不确定性仍来自抽到哪些world。五臂应按world配对，两律也是同一world条件。若研究任一law失败，可先定义每world联合事件，不能把两律当独立重复。固定一臂、一层，32次独立条件抽样观察0失败，单侧逐项95%二项上界仍为1−0.05^(1/32)=0.0893682。该示例不是预注册接受门，也不是所有臂/层/指标的同时95%保证；不能直接套同分布64次Binomial或用状态数缩窄区间。

本次已出现精确负例，硬门失败不依赖总体显著性；不能用样本小或区间含零把负状态改写为非下降。terminal rewards是posterior均值，只验证期望价值，不证明CVaR或市场尾部风险。

## NDU与后续事件

LP全部64根差≤0，BP根差全0，每world期望调用数>0。因此每次候选决策支付正额外gate单价时，三臂在全部64world均产生负增量净效用。LP平均每调用盈亏平衡阈值约-0.003171431/-0.003157008，不容许正成本。该代理尚非注册NDU，也不涵盖全部系统/拟合摊销；production_NDU_qualified=False符合证据。

保留完整失败、参数与4,304签名历史。新研究另立协议，不改本次protocol、挑选新主候选或重抽本次样本求通过。

另有不影响本次完整结果的状态机注意点：run.py在最后summaries/history保存前已置completed=True；若末尾写入失败，异常分支不会将其改回False。当前完整输出核对通过且无此异常；未来事件宜在必要产物落盘后置最终完成标志，并登记失败事件已暴露publics，不能回写本次冻结源码。
