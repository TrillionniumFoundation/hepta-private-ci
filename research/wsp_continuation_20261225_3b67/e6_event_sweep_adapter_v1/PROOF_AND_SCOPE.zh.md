# 保存 TRAIN 上完整事件曲线的适配合同

## 1. 本切片的目的和完成状态

本目录只准备一个纯 Python 标准库适配器：把已保存的原 E6 图、动作、精确费用闭包、原占用量和未来完成的机器阈值记录连接起来，然后调用已经资格通过的事件算法。当前尚未执行本目录任何 fixture、真实图恢复、事件传播或曲线扫描；仅复制原源码、核既有文件 SHA、解析新源码 AST。

适配器的实际科学入口是 `adapter.run(inputs, binding_raw, origins_raw, counts, state)`，没有 CLI、文件路径参数、网络接口、模型导入或自动执行逻辑。外层运行器由独立流程准备并审阅。本目录不代写另一个实际 Colab 扫描运行器。

输入绑定不是调用者自签的执行授权。运行前必须另行冻结全部输入身份、源闭包、任务资源、原终态与收集回执，经过根审后才可执行。纯模块不把 JSON 中的 `passed` 当作外部作业可信终态；输出明确保留 `trusted_terminals_authenticated_by_component=false` 和外层门要求。

## 2. 继承的实现和身份

五份原源码逐字复制，不作算法修改：

- `source_graph.py`：原 F64 概率词到 Fraction 的转换、按精确行和归一、全部合法 Q 的结构费用闭包。
- `antichain_exact.py`：原精确终端收益、全局调用数、PMF 类型与分数界。
- `composite.py`：完整 DAG、合法动作、概率和费用单调闭包检查。
- `events.py`：按最小祖先阈值分组生成有符号 PMF 事件、同一参数字的等权世界池化、精确 Fenwick 尾积分。
- `saved.py`：只调用其 `baseline` 读取器；不调用后缀、选择或旧计划读取器。

完整 pins 见 `INHERITED_SOURCES.json`。原 384 个 TRAIN 文件身份及 129 个已保存 baseline/pooled 文件身份保存在 `KNOWN_ORIGINS.private.json`，该文件自身 SHA 写入新读取器。准备时对129个保存 baseline 文件仅读原字并核原清单 SHA；384个 TRAIN 原件仅继承已核原 index 中的身份，没有打开 world/action payload。没有解码或计算真实 PMF。

原输入包将提供 256 个原 world/fee 文件的原字副本和 128 个原 NPZ 中 `e6_actions.npy` 的精确成员提取。适配器核原完整 NPZ 的来源 pin 和提取映射，但不重新打开 NPZ、读取 hidden/parent 数组或运行 Actor。NPY 仍由原 `actions_npy` 按 NumPy v1 `|u1` 的固定合同解析。

## 3. 完整输入和读取边界

实际输入快照恰有 644 个名字：

- 128 个 `worlds/NNNN.json.gz`、128 个 `worlds/NNNN.fees.json`；
- 128 个 `actions/NNNN.e6_actions.npy`；
- 128 个 `baseline/NNNN.json`；
- 128 个 `thresholds/NNNN.jsonl.gz`；
- 原 `POOLED_BASELINE.json`；
- 三个来源元数据：`EVENT_PACKAGE_MANIFEST.json`、`THRESHOLD_ROWS_MANIFEST.json`、`THRESHOLD_RESULT.json`。

世界编号固定为 0000 至 0127，不能附加 TEST、checkpoint、其他 law 或其他数组。每个输入先按冻结 pin 校验，科学部分只使用这同一份 immutable bytes 快照；成功前再次逐份核同一 bytes。外层仍必须核真实文件版本、源码与全部文件的 before/after，不能把模块内不可变字节检查冒充磁盘检查。

新阈值 Fraction wire 为十进制 numerator/denominator 字符串对象；原 baseline 和费用使用原 canonical Fraction 字符串。两种格式分别严格读取，不经过 float。阈值 gzip 的压缩字节、展开字节、行数都核保存清单。解压、单文件、总输入、行宽、分子分母 bit 数均有有限上限。

未来输入清单尚未完成时，`INPUT_BINDING_TEMPLATE.json` 中缺项为 null；运行读取器会拒绝 null，不能降级为仅验证现有部分。

## 4. 物理状态与精确收益费用轴

原物理 state 保留原 F64 charges 和全部原公共特征。缓存动作按原物理 state 的完整 wire 索引解释。适配器不会用 exact fee 覆盖 state.charges，也不据 exact fee 重新调用模型。

精确费用轴只用于原 NDU 终端收益及路径闭包。对每个合法继续动作，原 F64 cost 词精确转为 Fraction，沿原图累加。包括零概率边在内的全部合法结构费用键都必须与原保存的有序费用表完全相同。归一后的转移概率是原 F64 概率词除以该行精确总和，而不是转写十进制的理想概率。

因此两条同时成立：动作来源是原 F64 物理状态；收益 `X` 中扣除的是已声明的精确累计 fee。二者不能合并成一个被改写的状态。

## 5. 阈值记录和旧正支持的逐项连接

原占用量记作 μ₀(k)，k=(physical,fee)。每个世界的阈值记录必须恰好覆盖所有至少含一个 μ₀>0 费用别名的物理节点，严格按 physical 排序。每行核：

1. world、physical、tick 与图完全一致；
2. 完整六个 bool 的 legal mask 与原图完全一致，legal_q 是其严格投影；
3. parent_action 等于原缓存动作，且合法；
4. 所有正占用费用别名的 augmented id、精确 fee、μ₀ 均逐项完全一致，无遗漏、重复、额外别名或零占用冒充；
5. 固定 terminal_action 合法，原 terminal score word 在已声明范围；STOP 必须为 +0；
6. 阈值 integer word 与十六进制相同，state 阈值等于各合法 Q 阈值最大值；
7. 原继续动作必须有 0<κ≤Tmax；原终止动作必须 κ=0 且固定终止赢家等于原动作。

完整当前来源计数另核：128 世界、1386 个正支持物理节点、1386 个正支持费用键、七 tick 计数和各原动作计数。generic join 的手算例允许同 physical 多个正 fee；本次实际来源的总数门仍保持原捕获合同。

`canonical_u4_record` 是上游明确保存的派生 canonical 记录摘要，不冒充历史原文件 SHA。hidden49 仅核其已保存身份字段，不读取 hidden 数组。

## 6. 投影策略与机器排序证明的作用域

对原正占用且原动作是 Q 的节点，定义投影策略：word<κ 时保持原动作，word≥κ 时选择保存的固定终止动作。原终止节点保持原动作；其余完整图节点默认原缓存动作。

这一投影策略本身总是合法的抽象策略。它在终止前只执行原动作，因此固定 law 下不能到达原 μ₀=0 的节点：若存在首个这样的正概率新到达节点，其前驱路径在停止前全部执行原动作，便给该节点构成原策略的正概率路径，矛盾。

若上游完整旧正支持的 continuation rank 均有证明，且实际程序满足已声明的两次独立 RN64 合同，则该程序的旧继续赢家在整个域不变。阈值 κ 的严格/弱 tie 合同保证终止前赢家是该旧 Q，达到 κ 后固定终止赢家压过所有合法 Q。因此完整指定两 RN 策略与上述投影逐路径相同。

这里继承的是被 pin 的阈值和 rank 运行来源。适配器只检查保存证书的字段、作用域、比较方向及合成标志一致性，不重新计算 u/b、阈值或 RN。仅凭保存的 center margin 不能独立证明它确实来自 u/b；这一点由冻结的上游输入、源码、完整成功结果和外部可信终态链承担。

若任意 rank 未获证，仍可计算投影策略的完整曲线，但必须标记 `PROJECTED_ONLY`。未获证不是反例或质量 REJECT。不允许把这种曲线解释成实际三偏置族，亦不产生可执行权重。

即使 rank 全获证，也只标记 `SPECIFIED_TWO_RN_FAMILY`。捕获父四字相同不证明新捕获 u 等于未保存的历史 u，更不证明所有候选在实际 NumPy/BLAS/full Actor 下逐字等价。这些门仍属于后续独立工作。

## 7. 最小祖先阈值事件与完整性

一条原路径来到节点 k 时，设此前所有继续节点阈值的最小值为 a；无祖先时 a=Tmax_word+1。该路径只在 word<a 仍存活。

若 k 是原终止节点，其原终止收益在 [0,a) 生效。若 k 是继续节点，其固定新终止收益在 [min(κ_k,a),a) 生效，原继续后继携带新的最小值 min(κ_k,a)。全部事件都由左端加入、右端减去相同精确概率质量表示。

原终端调用数始终 N=tick+1，已经包含之前全部决定和当前终止调用。STOP 收益为 −fee；CALL/PUT 为 ±1−fee，正负概率严格采用原 law 的 posterior 及动作方向。不得在转移或终止处再次增加 fee/call。

原事件算法对每个节点独立恢复全部分组质量和，要求等于 μ₀；word0 的事件 PMF 必须等于该世界保存的原根 PMF。每个内点事件总质量为0，0点为+1，顶端哨兵为−1。此项不是另跑候选 root forward，而是事件构造自带的完整路径质量门。

## 8. 池化、CVaR 和全曲线

128 世界等权，每个世界权重 1/128。必须按同一个 binary64 参数 word 池化事件，不能按每个世界的“第几个区间”配对。池化之前，原 128 根 PMF 的精确等权和要与原 POOLED_BASELINE 完全相等。

对全部全局事件 word，先应用该 word 的完整净事件批次，再计算当前 PMF 的 M、N、CVaR₀.₉₅ 和 J=M−CVaR/4−N/100。CVaR 用 loss=−X 的精确最坏 1/20 质量尾积分，包含分位原子的部分质量；不是 128 个单世界 CVaR 的均值，也不是固定旧 η 的 hinge 上界。

每个 [word_start,word_end_exclusive) 都保存四项完整 Fraction 指标。包括零净变化的阈值边界；不抽样、不合并删格、不仅保留正收益点。最后 end=Tmax_word+1，使 Tmax 本身包含在最后区间内。哨兵后不评价策略。

1386 个捕获行给全局至多1386个继续阈值，因此曲线至多1387格。字序在非负有限 binary64 域上等于数值序。word0 指标须与原保存 pooled M/risk/calls/J 完全一致。

## 9. 唯一固定研究选择与权限

在完整曲线上选 J 最大的格；并列时选最小参数 word。算法按连续递增格遍历，仅当 J 严格变大才替换当前选择，因此实现指定 tie 规则。格内策略相同，左端即该格最小参数。

这是保存 TRAIN 上的研究选择，不是新 holdout，也没有半径、mean、risk、calls、部署或生产门承诺。包含原 t=0，只保证菜单最大 J 不低于保存基线；不能据此说已经找到允许采用的模型修改。没有用充分 hinge 门删掉实际 CVaR 可能可行的区间。

所有分支均输出 `decision=null`、`executable_candidate=null`、`parameter_bytes=null`，不授 patch/quality/rollback/production 权限。后续半径筛选与真实候选机器核验是独立合同，本目录不读取或改写它们。

## 10. 计数、边界和失败处理

预计完整实际调用菜单：128 次三源图恢复、128 次 baseline 读取、128 次阈值连接、128 次事件构造、1 次等权事件池化、1 次完整 Fenwick 扫描、1 次固定研究选择。实际尾查询次数等于实际曲线格数，逐边、分组、事件、树节点、来源读取、成功前缀计数全部保存。

本次 0 新模型/full Actor/hidden、0 RN/阈值搜索、0 fit、0 Core/native、0 TEST、0独立候选 root forward、0后缀DP。事件传播和每格 PMF 指标是新的精确计算，不能说成“0 PMF 工作”。

存储和算术的固定拒绝界见协议。预计耗时不伪造；超时、内存、分数位宽、输出体积或任一来源/图/质量恒等式失败都保存原前缀并令完整结果无效，不自动改预算、删例、重派或拿部分曲线选参。未证明 rank 本身是合法的 PROJECTED_ONLY 结果，而非运行故障。

## 11. 独立固定微型菜单

新 `test_tiny.py` 准备14方法、64个顶层 API 请求：17返回、47预期拒绝；另4次独立手算 DAG 根前向用于比较事件路径，不属于真实 TRAIN。所有预期来自手算常数，0实际源导入或测试执行已发生。

两世界例的原根收益分别恒为+1和−1、N=2；等权 pooled M=0、risk=1、J=−27/100。共用阈值后两世界均 STOP，M=risk=0、N=1、J=−1/100。该例明确区分 pooled CVaR 与单世界风险平均，并核两个事件格与选择。

其余门覆盖原三源解析、Fraction对象/字符串的不同严格编码、完整费用别名、零占用别名不冒作必要支持、六动作 mask、字/hex/端点、rank方向和缺证分类、全曲线无缺格、J恒等式、并列取最小字、缺来源或额外 TEST 名字、保存 baseline 的 canonical 指标。纯组件资格不替代实际128世界输入资格。

