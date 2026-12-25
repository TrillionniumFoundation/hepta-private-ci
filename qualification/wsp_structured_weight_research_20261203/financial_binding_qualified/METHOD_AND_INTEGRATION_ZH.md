# 独立价值预测评价与真实行为记录的结构绑定

本包是隔离的 Rust 结构检查源稿，尚未编译、测试或接入生产。它解决一个具体的接口误用：历史已实现奖励的汇总，可以作为数据描述，却不能替代一个真正读取候选头参数的独立预测质量评价。结构字段齐全仍不足以认证预测或策略收益，因此本库的全部返回值都保持 `CLAIMED_BINDINGS_ONLY_UNBOUND_NO_ACCEPTANCE_CAPABILITY`。

## 1. 实际源码中的问题与可以修复的边界

已绑定的原 `financial_value_train.py`（12,916 B，SHA `785958e293e0b522f4f3b1db98b3f18b382176d67fca1f76d6d9649bf286d74f`）中，`run` 先调用 `train_head(features,target)`，随后构造 `native.call({'op':'utility', ...})`。该 utility 请求的 event instant 是 `r['target_scaled']/len(rows)`，没有候选头参数、预测值或预测误差。固定原数据 D、顺序、profile 和 native 二进制时，请求字节 B(D,θ)=B(D)，因此该条调用的 U(D,θ) 对 θ 的有限差分为零。

这不表示整个系统的 NDU 都是常数，不表示实际行动没有作用，也不否认另一路 PRICE Brier 后处理会读取预测。完整独立证明已经另存 `financial_utility_weight_independence_v1/PROOF_ZH.md`，SHA `4f692d87a1234766f61978c2583ae6c15ed186e6d13cddf9b979613c999a1f8c`。

这份源稿将历史奖励汇总与独立头预测证据分成不同 Rust enum 分支。`RecordedRewardsOnly` 作为评价证据时，明确返回 `WrongEvidenceKind`。它没有修改原训练代码、改变原候选记录，或谎称已实现一个数值预测验收器。

## 2. 两个必须分开的评价目标

### 2.1 固定行为分布上的预测评分

若未来具备独立保留的特征 H、标签 Y、候选及基线完整头参数、固定数值 profile，以及预先冻结的评价集合 E，可定义

\[
S_E(\theta)=|E|^{-1}\sum_{i\in E}\operatorname{Huber}_{1}\bigl(f_{\theta,\mathrm{profile}}(H_i)-Y_i\bigr).
\]

独立验收器必须实际由完整头字节和特征字节计算两套输出，再从保留的输出字与标签字计算同一评分。仅把候选 SHA 加进一个仍只求奖励和的请求，不能实现这项修复；也不能让调用方自填 `theta_dependent=true`。

上述函数形式读取 θ，不意味着任意一次参数修改都改变分数。有限数据的零空间、Huber 的分段结构、相同输出，以及 F32 舍入平台，都可能使两个不同 θ 得到同值。正确的要求是计算路径和输入身份可验证，随后按已冻结的配对指标评价，不是强迫每次改权重都让分数变化。

本阶段的合成测试没有 H、Y、真实参数或预测值，故不计算此式，也不报告任何预测质量改善。未来的真实评分只认证所声明行为/输入分布上的预测表现。评价集不得包含训练或选模已经使用的 episode；完整训练/选模历史和标签独立性还需外部证据，不能由两份 ID 列表的表面不相交自动证明。

### 2.2 新行动策略的经济价值

要声称模型改变行动后提升经济价值，需要绑定候选行动规则、原行为规则、原输入、原行动、原 reward、事件时间、费用与 continuation/reset 定义，并提供可验证的环境 law，或者满足相应可识别性前提的行为记录。仅有奖励、模型名和概率字段，不足以证明因果识别、无混杂或 overlap。

原货币头是条件于既定行为/已选方向的价值预测器，不能从其预测误差的改善直接推出 ACT 策略收益。真实独立资金风险、交易费用、持有时间或策略改变导致的状态分布变化，没有被这个结构库评估。`PolicyValue` intent 会额外要求声明的 decision rule、action mapping、continuation/cost/reset 和 identification 参考；即使都填写，它仍留下三项独立数学/数值验证义务，永远不返回 `PolicyEffect`。

原记录中的外层 REPAIR、模型候选回滚、交易 flat-to-flat closeout、物理 renewal/reset，是不同语义，不能用同一个 reset 标签合并。

## 3. 本原型严格限定的实际 profile

原 `financial_value_data.py`（8,169 B，SHA `a04888a21dfb4340ae3113923eab08a0816d42536b4ac786f8d584ef8f454314`）的 PROFILE 是一个可静态解析的字面字典。按其已读 `integrity.canonical` 的规则序列化，526 B 的 PROFILE digest 为 `c94aa21ba0bac75570dda132bb06aea212b0090e24ce3448839e9447cbd0f5c2`。这次只做 AST 字面常量提取与哈希，没有导入或执行该模块。

结构检查要求：

| 项目 | 本原型固定含义 |
|---|---|
| instrument / currency | EUR.USD / USD |
| 请求基础数量 | 25,000 |
| 标签尺度 | net USD / 100；不是随意的分数或概率 |
| 标签经济口径 | 平仓现金收益扣已报告 execution commission；不冒称包括融资、税和其他未报告成本 |
| 时间/聚合 | undiscounted flat-to-flat outcome；明确评价输入窗口和标签截止时点 |
| representation | 冻结完整 Laya encoder 的 masked mean、F32 L2 normalize、768维 |
| head | 独立 F32 768→1 仿射头，含 bias |
| 预测指标 | scaled net USD 的等权 mean Huber，δ=1，越低越好 |

现有 `CenteredFinancialHead` 有 train-only center、RMS、baseline 及 clamp；它不是上述默认头的同一个数值函数。本原型显式拒绝该 family，后续需独立 profile 扩展。ACT 256维头、cce6 H49/Q147 和任何同名 monetary head 也不能借这里的类型获得资格。

原 default `run` 没有传 `readout_profile`，所以该有限范围对应所读实际函数调用，而不是按文档标题猜测。未来重新评价时需要声明完整 feature producer 与 arithmetic profile 的内容身份；结构匹配只核这些身份彼此一致，不证明某个任意 hash 所指的程序正确。

## 4. 真实读取发现如何映射为未绑定原因

唯一 pocket4 只读 observation 已完成：原 job `1a23b41a00e-e37d-3c52`，外层 succeeded / exit 0，完整 combined CPU 0.047989 s，wall 0.042991564027033746 s，读取 69,665 B / 8 文件。原 `RESULT.json` SHA `12af6b65bc50e55a25782e98503f9dba5be8211b5b4090504632dfd9a56d8e8e`。完整私有 evidence 已保留；本包没有再次访问 pocket4。

| 已保存观察 | 本接口的处理 |
|---|---|
| 当前5个闭合 episode 全是 BTC.USD | `episode.symbol / UnsupportedOriginalProfile`；不事后扩展 EUR scope |
| 其中3个缺原 open-command input binding | 对缺失 input / forecast / behavior /原件字段逐项 `Missing` |
| 2个有 producer 声明的 input、forecast、behavior 和 prefix witness | 可以承载这些声明，但还须原字节 lineage 验证；不升级为已验标签或 ACT40 join |
| 全部保存执行均没有 event time | `episode.event_times / Missing`；不以快照 at_ms 代填 |
| EUR 组件仍有未提交完整 fill/zero-fill 证据的命令 | 保留上游不完整范围，不能据当前BTC闭合记录替 EUR 生成标签 |
| 历史 confirmed counter 460 | 只保留 counter；不是本轮独立 COUNT、同策略样本数或反事实数据 |

因此这五行没有一行具备原 EUR 价值评价契约的基本资格。本结论不是“当前系统没有任何有用收益记录”，而是当前观察不支持把这些记录偷接进这个已限定的评价接口。这里没有重新拟合、筛选最盈利 episode、重建缺失时间或发出交易。

`CURRENT_DECLARED_REFERENCES.private.json` 只从本轮已存原 `reader.stdout` 抽取原有 source-prefix 声明和已有身份字段。其内容依旧是 producer claim；未打开这些 prefix，未补 forecast/feature 路径。本包中公开摘要不含私有金额、行为 ID 或完整 ledger。

## 5. Rust 实现做什么

`src/lib.rs` 是无外部依赖、无文件/网络/进程/模型访问的结构审计。输入最多64个 episode，训练/选模声明各最多4,096个 episode ID。超域返回明确容量错误；不会截断后宣称完整检查。Opaque request/model IDs 与 SHA-256 分开，不能把模型名误当内容摘要。

检查包括：

1. 原 profile、symbol、单位、数量、尺度、头类型、指标方向和成本口径。
2. 候选/基线的完整头、共同冻结 base、feature producer 和 arithmetic profile 声明。
3. 每条 episode/reward/input/forecast、原 request、行为 checkpoint / policy / producer、已选行动及事件时间参考。
4. 事件顺序 `input≤decision≤first_open≤final_close≤label_available`；只有明确 source-bound event time 才进入该门，snapshot/readout 时间一律不是 event time。
5. 预注册评价窗口、study seal 与未来输入的顺序，声明的训练/选模 episode overlap，以及 episode/reward/row 的重复身份。
6. 所有预测 batch 的候选/基线头身份、完整行序、输入顺序和 F32LE 数组长度。数组内容此阶段完全不读。
7. policy intent 的单独 law / logged-policy参考及 decision / continuation / cost / reset 参考。

`HeadClaim.sealed_at_ms` 指本次研究把已存在或新创建的头固定为不可变评价对象的 **study seal**，不是最初模型训练完成时间。协议先注册，随后记录固定候选/基线，最后才开放未来评价输入。已存在的基线可以在研究中重新封定相同字节，不需重新训练。该时间关系本身仍须外部可信原件验证。

本结构库只有 `Unbound` 和 `CompleteClaimSchemaStillUnverified` 两种状态。后者仍强制带7项待验证义务；policy intent 带10项。不存在可由调用方构造的“已验证”布尔字段，不接受调用方把 receipt 名字或 digest 当作数值验证。即使 candidate 与 baseline 相同，结构可以完整，但没有任何改善声明。

## 6. 真实源码接入点：建议，不是已部署修改

| 原源码位置 | 现状 | 后续最小接入 |
|---|---|---|
| `financial_value_data.to_row` | 原 reward经济重算、原REQUEST/input/behavior核对；生成 row | 完成该原验证后，可建立明确的 producer-claimed row 输入；事件时间/完整model缺失仍不能补齐 |
| `financial_value_train.features_from_laya` | 计算冻结768特征，只保存 token counts / tensor hash等receipt | 独立评价需保留实际ordered feature字节、完整producer/numeric profile与输入顺序；hash本身不能恢复张量 |
| `financial_value_train.train_head` | 默认16步SGD/Huber、769参数；仅训练内diagnostic | 训练完成不产生 heldout/策略通过标签，原训练记录继续保留 |
| `financial_value_train.run` 的 utility 请求 | 只汇总原 target rewards，与 θ 无关 | 将其继续称数据描述；额外外部evaluation请求必须提供实际候选和基线预测证据，不能复用该receipt作质量门 |
| `load_value_head` / `prediction_usd` | 默认/centered profile分开加载和推理 | 数值评价器应复用或独立认证明确profile；不能用默认线性实现覆盖centered clamp语义 |
| 已集成 NDU Q32 pathcrate | 仍为 Unbound / owner-supplied identities，验证数学对象 | 只在行为law、单位、时间、舍入与完整模型绑定经独立验证后才能升级；本结构库没有升级方法 |

原 candidate 记录已经写 `UNVALIDATED_FINANCIAL_VALUE_CANDIDATE`、`future_validation_observed=false`、`canonical_agentd_owner_accepted=false`。本方案保留这些真实边界，不把本来清楚标为训练工程检查的旧记录改写为“系统已经自动误采纳”。要修复的是后续评价接口能否错误消费一个不依赖 θ 的汇总量，而非制造不存在的生产事故。

## 7. 后续数值验证器的必要工作

若有合格新数据，下一阶段才可构造实际 `VerifiedPredictionBatch`，其构造入口必须私有并由独立核验器生成：读取完整 candidate / baseline / features / labels，核SHA和源身份，执行已冻结头算术，保留全部输出字，重算指标及预先定义的改善门。它不能由本库的 `BindingReport` 隐式转换得到。

模型/数据 lineage、prospective seal、完整选择历史，以及标签来源必须有独立证据。评分相同不是错误；不确定/失败不能靠删行改成通过。小样本指标只能支持相应的描述范围，不自动支持总体或策略因果效果。为 policy-value 建立另一条验收路径时，必须额外核 law 或识别假设与 overlap，而不是把预测评分改名为 NDU。

真实 decimal cash/fees、保存F64 target、训练F32 target、NDU Q32 是不同数值对象。若未来接入 Q32，转换和累计误差必须单独有界，不能把金额小数直接当作已资格 Q32 事件。本阶段没有进行任何金额→Q32转换。

## 8. 预声明的合成合同验证

`src/tests.rs` 有24个固定测试函数。它们只使用带 `synthetic-` 名称的人工 metadata 和伪内容摘要，没有真实/虚构收益数值、权重、特征、模型输出或counterfactual。覆盖完整结构仍未验证、SHA编码、旧reward-only拒绝、关键缺项、BTC/EUR错配、单位/数量/尺度、objective口径、不同head family、base/数值profile、完全相同候选、缺原始输入/行为、缺时间/快照伪时间、时序/窗口、训练选模overlap、重复行、混行为、batch绑定/长度、假receipt不升级、policy-law仍未验证和容量门。

当前 0 cargo / rustc / 测试调用。下一次若批准，仅在新的隔离 target 运行该无依赖crate的24个 metadata测试，不运行NDU旧25调用、不进行任何真实模型/数值策略验证。拟定预算为10 combined CPU /30 wall /384MiB、单线程、离线、不安装。执行owner和最终source/protocol须另经审查和持久后才能启动；此源稿不是执行授权。
