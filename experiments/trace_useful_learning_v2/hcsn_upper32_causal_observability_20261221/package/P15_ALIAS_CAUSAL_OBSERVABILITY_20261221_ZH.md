# P15 正混叠的真实位置、因果信息边界与下一种目标合同

## 结论与范围

四个 upper Cell 的正混叠都发生在 **32 个样本的第 0 步**。这不是由“2529=2560−31”猜出的：本次完整读了四份保存分组，共 10,116 组，逐项检查所有成员覆盖，并将四个正组的 128 行回指到原 collocation 字节与样本顺序。每个 Cell 只有一个非单例组，32 个成员为 `row=80*k, k=0..31`；其余 2528 组全部为单例。[原组与逐成员记录](evidence/POSITIVE_ALIAS_MEMBERS.json)

现有五维外部输入在那一刻已经由原生调用方取得，但旧 upper 控制器没有直接读取它。这个接线缺口是真实的；**只补这五维接线仍不足以实现全部保存目标**。32 个首步输入只有 29 种原字节元组，两个重复元组在四个 Cell 中都对应不同的目标 drive。相同初态和同一允许输入的确定性控制器，无法在这一时刻输出多个不同值。[当步输入原字节](evidence/CURRENT_INPUT_T0.json)

因此，下一步应先把监督目标投影到“当时确实可用的历史/上下文”等价类，再讨论有限参数拟合、消息扩展或新 Cell。这个结论针对保存的 drive 目标，不是对 PenDigits 最终分类、任务 CE、BP 或所有在线训练方法的不可能性结论。本稿没有执行新的 native forward、law、回归、目标生成或特征增广。

原 P15 结果保持：4/4 无约束增广候选达到严格 `U_new<L_old`，但四者的 gain 都不合法；4/4 受约束 ridge 在原固定 λ=1 的目标 J 上有改善，但 0/4 达到该严格 SSE 比较。恢复 run-2 复现同一数据，不是独立确认样本，也没有消除原先的负结果。完整科学包及 run-1/run-2 成本见原 recovery-v2 交付；本稿单独增加只读定位与理论。[镜像原始回执](P15_RECOVERY_MIRROR_RAW_RECEIPTS_V2.json)

## 1. 原行、目标与源码的固定绑定

原二进制行序是 `example → time → upper cell`，四个 Cell 为 4、5、6、7，每个样本 80 步，每行九个 little-endian binary64。前八列为

$$X=(1,\bar b_{upper},\bar b_0,\bar b_1,\bar b_2,\bar b_3,-Call,Risk),$$

第九列是完整目标 drive。源码没有预先从 drive 中扣掉 bias、self、lower 或 Call/Risk 项；它们全部属于八维线性控制器。[direct.rs](sources/direct.rs) [coordinates.rs](sources/coordinates.rs) [原行格式](evidence/EVIDENCE_ROWS.json)

| Cell | 正组成员 | 保存的精确组内 SSE 的十进制显示 |
| --- | --- | ---: |
| 4 | 全部 32 个 sample position，均 t=0 | 0.29929327688687674 |
| 5 | 同上 | 1.5311574095854321 |
| 6 | 同上 | 0.7678778287680557 |
| 7 | 同上 | 0.08785899186358698 |

表中数值来自原保存的有理数记录，本次没有重算这些 SSE。完整分子、分母、64 字节组键、128 个原目标的 binary64 字节及原文件偏移均随证据保留。样本编号只负责来源定位，不进入新增特征。原分组把 `+0` 与 `−0` 分开，是保守细分；从未将近似相等当作精确相等。

新增读取的 data.rs、reflected_ops.rs、direct_targets.rs 等，逐份与同一原执行 `INPUT_MANIFEST.json` 的字节数和 SHA256 比对。比较结果 archive 的 SHA 为 `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f`，其中实际 fit fixture 与原 encoder 保存输出逐字一致，SHA 为 `02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b`。[来源核对](evidence/ENCODER_PROVENANCE.json) [本次读入清单](evidence/READ_INPUT_MANIFEST.json)

## 2. 首步实际可用的五个字段

原数据是 PenDigits 的固定研究 fixture。原 normalize 源 blob 为 `3a1f600c34f4d514629b0dde6050b1e2bcf82396`，函数先把 16 个坐标转为 `float32` 并 reshape 为 8×2，执行 `/50−1`，再形成差分和位置字段。保存 encoder 的实际输入输出 receipt，与比较 archive 内的 fixture 全字节一致；本次只读源函数，没有重新编码或执行原 study。[原 normalize](sources/original_study_source.py) [原编码 receipt](sources/ENCODING_RECEIPT.json)

| 字段 | 原编码定义 | 首帧性质 | 当步是否可从原输入读取 |
| --- | --- | --- | --- |
| x | 当前点横坐标，f32 `/50−1` | 随样本变化 | 是 |
| y | 当前点纵坐标，f32 `/50−1` | 随样本变化 | 是 |
| delta_x | 相邻编码点的 f32 横坐标差 | 固定为 0 | 是 |
| delta_y | 相邻编码点的 f32 纵坐标差 | 固定为 0 | 是 |
| position | `linspace(-1,1,8,dtype=float32)` | 固定为 −1 | 是 |

文件保存每样本 8×5 个 f32。`Data::sample` 用 `time/10` 读取，每个编码点重复 10 次，构成 80 步 `[f64;5]`；f32→f64 是值的精确扩展。`Network::forward` 已取得整段 `&[[f64;5]]`，但 `step` 的声明输入仅是当前五维向量；下层四个 Cell 直接使用这五列，上层四个 Cell 只读取旧状态的边界和自身 Fields。整个输入 Vec 在实验调用方内存中存在，不等于一个 streaming Cell 已获准读取未来帧。[data.rs](sources/data.rs) [batch.rs](sources/batch.rs) [network.rs](sources/network.rs)

Fields 的 Call/Risk 是当前 active 与 age 人口分别对 phase 字段的内积，phase 又依赖当前 boundary。它们确实携带状态信息，不应被误称为常数；但所有样本首步的完整状态均由同一 initializer 产生，age/escape 也相同，所以再暴露同一旧人口的其他确定性函数不能在首步创造样本差异。[reflected_ops.rs](sources/reflected_ops.rs)

## 3. 当前五维接线仍有两组明确冲突

按原 fixture 的 20 字节 f32 当步载荷比较，以下元组相同。这里 position 指本批第几个样本，是审计索引，不是输入字段。

| 相同元组 | 本批 sample positions | 原 fixture 索引，仅作来源 |
| --- | --- | --- |
| `[1,1,0,0,-1]` | 4、6、14 | 165、239、535 |
| `[-1,0.6399999856948853,0,0,-1]` | 19、25 | 720、942 |

第二组的原目标如下；第一组的全部目标也保存在逐成员 JSON，四个 Cell 均有不同值。

| Cell | position 19 的 drive | position 25 的 drive |
| --- | ---: | ---: |
| 4 | −1.2966306531178602 | −1.3730914309780187 |
| 5 | 2.3180324610325247 | 2.1549233952998956 |
| 6 | −2.0132565679044254 | −2.2353335258838 |
| 7 | 0.5254387460514603 | 0.5117999881335771 |

这些值的原 binary64 字节不同，且都有限、非零；不是 signed-zero 差别或十进制格式误差。若共同可见信息下只能输出一个 c，则对该二元组有

$$
(y_a-c)^2+(y_b-c)^2
=\frac{(y_a-y_b)^2}{2}+2\left(c-\frac{y_a+y_b}{2}\right)^2
\ge\frac{(y_a-y_b)^2}{2}>0.
$$

故任何只接当前五维输入、同一旧状态及其确定性函数的网络，都不能零残差实现这些首步目标。这里没有计算一个新的数值 SSE；严格正性直接由保存的不同有限值和恒等式给出。同源 lower 当步输出、仅依赖该向量的条件初始化，也不能区分这两组。时间或 Cell ID 在同 Cell 同首步内更不能提供区别。

## 4. 真正的问题含有目标的因果可实现性

`Network::step` 明确所有 Cell 同时读取 old State，再一次性提交 reflected law 的 next State。原 upper 在 t=0 的 drive 不依赖任何外部帧；lower 当步读取的输入，到 upper 下一步才经新 lower boundary 变得可见。`generate` 只构造一次 initial，每个 `force_example` clone 该 initial。[network.rs](sources/network.rs) [direct.rs](sources/direct.rs)

目标侧不同：`Head::target` 使用完整 primal 的最终 logits、features、label 与 80 步 reachability；`Templates` 从完整目标位移生成每一步 displacement。`force_example` 再把这一目标覆盖为 upper velocity。因此不同样本的完整训练目标可以在 t=0 要求不同 drive，即使当时控制器没有区别它们所需的信息。[direct_targets.rs](sources/direct_targets.rs)

这在监督训练中并非“label 不能用于 loss”的问题。label 可以定义监督目标；问题是训练器不能将 label 特定的首步动作，当作同一可见上下文中的多个可同时实现动作。后续 forced 状态已经受各自目标位移影响，因而后续 X 变成单例，并不能证明部署时的自由状态已获得同样信息。不能把 teacher forcing 产生的未来信息差异，当成可用的 encoder 消息。

### 因果一致性的归纳命题

固定参数、初态、程序、有效域和外部调度，令状态更新和输出均为确定性函数。两个例子在某步之前有相同的允许输入历史，则它们的可用状态相同，下一输出与状态也相同。证明从相同初态开始；每一步的函数和输入相同，因此输出相同，归纳继续。

对原同步 upper，此命题的必要一致性域是 `u_0,…,u_{t−1}`；加入直接当前消息的新 profile 后是 `u_0,…,u_t`。本稿只在同一 t 内比较，不假定旧控制器已额外获得一个可训练的时间特征。读取 whole-input Vec 的 offline profile 则另有更大信息域，不能沿用 streaming 的名称与资格。

上述两个相同首帧的组，在原 fixture 中连续 10 步收到相同输入。因而新直接消息的确定性 causal controller 在前 10 个决策也不能依据尚未到达的第二帧分开它们；旧同步 upper 的消息又有一步延迟。这是源码时序导出的信息约束，没有进行新模型运行，也不声称所有后续原目标的冲突数已计算。

## 5. 先投影到合法上下文，再谈参数拟合

固定一个 Cell、一个时刻和输入合同。让 H 为该时刻真正允许的历史/上下文等价类，G 表示其中一组样本，保存目标为 y_i。均匀权重下定义

$$\mu_G=\frac1{n_G}\sum_{i\in G}y_i,\qquad (P_Hy)_i=\mu_G,\qquad B_H=\sum_G\sum_{i\in G}(y_i-\mu_G)^2.$$

任何合法确定性预测 g，在同组内必须具有相同值 g_G。由于组内残差和为零，展开平方即得

$$
\sum_i(y_i-g_i)^2
=B_H+\sum_G n_G(\mu_G-g_G)^2.
\tag{1}
$$

第一项是对**当前信息合同**的不可约冲突；第二项才是合法函数族的拟合误差。它仍可包含有限容量、优化和数据不足，不能一概称为保证能学会的误差。组均值在离线训练时允许使用监督 y；在线特征只能来自 H，不能把均值、label 或样本编号反过来作为输入。

若合法新消息 Z 把粗组 G 细分为 H 子组，则再次展开可得

$$
B_{old}=B_{new}+\sum_G\sum_{H\subseteq G}n_H(\mu_H-\mu_G)^2.
\tag{2}
$$

这量化了“消息增加信息”最多能消除哪一部分冲突。纯 `Z=h(X)` 不细分组，B 不变；当前五维消息确实细分原首步大组，但已经确认它不能细分所有冲突。细分不证明有限参数 readout 能实现每个子组均值，也不证明这些子组在未见数据上有稳定规律。[独立审阅](P15_ALIAS_OBSERVABILITY_INDEPENDENT_REVIEW_20261221_ZH.md)

### 与原固定正则的关系

在同一合法参数函数族、同一行权重、同一归一化 N、同一原始 anchor 和 λ 下，

$$
J_y(\theta)=\frac{B_H}{N}+\frac1N\sum_Gn_G(\mu_G-g_\theta(G))^2+\lambda R(\theta;\theta_0).
\tag{3}
$$

B_H 与参数无关。因此投影不是偷偷换 λ，也不是额外一轮正则；它把不可实现的监督冲突显式分离。对该合法函数族，优化原 y 或优化投影目标的最优参数集合相同。若采用了 forced 状态中额外的目标信息、换了 schema、改变 row 权重或初始化，这个“同一函数族”前提就不成立，不能混称同目标改善。

P15 的 anchor 是原 round-0 研究参数；它不是生产安装链中可凭此自授的 g1 权限。生产 fixed-anchor 继续训练必须保留自己的真实 anchor/统计/来源闭包。两类合同不能仅凭参数形状合并。

### 投影不自动保留物理轨迹和 CE 下降

drive 平均之后，sigmoid、velocity、人口 law 与后续 Fields 都会改变；原 forced 前缀一般已不是新驱动的自由前缀。原固定头目标位移、reachability 的 β、最终 feature 与 CE 预算不能直接继承。当前推导只给观察域中的正交投影。若未来生成因果一致的轨迹，必须在新协议中重新检查全轨迹可行性与实际 free-forward，保留原目标不相容的证据。

## 6. 可代码化的消息与结构选择

| 路线 | 允许的新增信息 | 数值载荷与依赖 | 本次结论 |
| --- | --- | --- | --- |
| 当前 encoder 直达 upper | 原当前 x、y、delta_x、delta_y、position | 5×f32=20 B 原载荷，或 cast 后 40 B；须在当前 upper 决策前到达 | 真实可得，但两组残余冲突已证存在 |
| lower→upper 分阶段 | 当前 lower 计算出的真实输出/新边界 | 4×f64=32 B；upper 必须等 lower 阶段完成 | 去掉一步消息延迟；相同输入下仍相同，不能解除两组信息冲突 |
| `initial=I(u_0)` | 合法首帧的确定性初始化 | 需初始化域、人口归一性与参数来源合同 | 相同 u_0 仍同初态；不是消除两组冲突的办法 |
| 完整序列 offline context | 模型启动时已提供且获准读取的 8×5 字段 | f32 160 B / f64 320 B 一次载荷；新 offline 输入合同 | 可能进一步细分；本次未计算效果，不适用于未到达的 streaming 帧 |
| 因果一致目标 | 对实际可见历史类采用式(1)的投影 | 不新增在线信息；监督侧另存投影与不可约项 | 下一项优先只读诊断，不承诺 CE 改善 |

对于最小五维直达方案，若每个 upper 增加五个独立线性系数，局部设计从 8 列变为 13 列，全网从 166 个研究数值参数变为 186 个。朴素实现每步增加 20 次乘法与 20 次累加，每样本 80 步为各 1600 次；这里是算法工作量，不是实测耗时。单一广播数值载荷为 40 B/步，四条独立边总载荷为 160 B/步，80 步分别为 3200 B 和 12800 B；均未包含 header、认证、排队、重传和拷贝。原帧重复 10 次，若缓存优化还必须绑定权重版本和事件时刻，不能直接扣掉未实现成本。

消息合同必须固定：字段顺序/数值编码、原始样本或用户事件的来源身份、允许可见的前缀、生产时刻与消费阶段、参数/schema 版本、超时/缺失语义、有效域、量化误差与接收权限。样本 ID 可作为审计外键或去重身份，不能作为数值 feature 来绕开信息限制。HIA 可以检查已声明的类型与依赖、禁止越时读取；它不能自行证明该消息有任务信息、来源授权真实有效或最终收益为正。

零新系数的 parity 也必须有实际路径：保留旧状态读取、旧求和顺序，并在禁用新增分支时走原路径。将原 upper/lower 耦合改读新 lower state，或更换初态，通常即使新系数为零也不与旧模型同轨迹。新 feature/schema 应进入新的 Cell/profile 与授权域；不能只扩 head 维数，复用原同-schema g4 来源与安装资格。

## 7. 下一步的有限工作与未完成项

下一协议只计算原同步历史域与拟议当前消息历史域的精确投影，不训练、不修改目标生成器、不运行模型。固定同一 round-0、32 样本、80 步、4 Cell，保留全部组和目标；不调 λ、不换 feature 搜索正结果。[冻结的下一协议](PROTOCOL_CAUSAL_TARGET_PROJECTION_V1.md)

该工作可以量化信息迟到/信息重复导致的不可约 drive 误差，并指导后续需要什么真实消息或目标时序；它不能独自验证新 Cell、实际自由轨迹、泛化或 BP 时间优势。完整预先可见序列是独立 offline 合同；任何该方向的实验必须先确认模型启动时的实际可见性，再另行冻结。

本次只读提取实际 wall 为 1.4141271649932605 秒、CPU 为 1.408749392 秒；模型 forward、law、solver、目标生成均为 0。此成本单列，不替代 P15 两轮总成本。[实际读取终态](evidence/READ_ONLY_RESULT.json) [工具原记录](READONLY_EXTRACTION_TOOL_RECEIPT.json)
