# 真实 checkpoint、输入冻结、历史曝光与采集源阻塞续审

日期：2026-12-31，America/New_York。此文是本轮新只读证据的公开白名单摘要；私有主机路径、账户/订单标识、模型权重值和封存标签不在此文中。当前实际模型前向由其他实验工单负责，本分支没有运行 Torch、模型推理或训练。

## 1. 实际推进

本轮将母快照从“仅头部已核对”推进为 **五个 manifest 文件的完整字节 SHA-256 全部匹配**，并取得真实 `scorer.3` 的权重、bias 以及 `scorer.1` 必要的小切片。两个真实 adapter 与其 manifest 一并复制到独立私有研究工件，未改生产文件。

本轮从真实最新 job 冻结了 32 个构造样本，并从该 job 的 512 样本池中选出 16 个保护输入。两组输入均可交给独立 CPU 实验形成完整 `scorer.3` pre-hook 特征。已发现的既有缓存不是可直接替代该端口特征的持久工件。

独立评价没有被“关闭”。近期固定八个完整采集段实际都没有有效报价。旧数据中，严格排除本次构造/保护时间区间后曾剩下一个可选样本；进一步覆盖全部 116 个 retained job 后，它与另一 job 的真实已应用训练区间重叠。故该样本只能作为本次编辑未直接使用的开发样本，**合格的全历史区间不重叠 holdout 数量为 0**。

## 2. 完整母快照身份

母 manifest canonical identity 为 `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7`。本次按 manifest 对每个普通文件进行分块全读，并比较读取前后的 fd/path 身份；分块为 1 MiB，不将整个母模型载入 RAM。

| 文件 | 实际读取字节 | 本轮重算 SHA-256 |
|---|---:|---|
| model.safetensors | 643,835,514 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| tokenizer/tokenizer.json | 34,363,188 | `609d8f4c067cd3950f88594c5a802616cea245823836ef5848ee4fc40aab5b6f` |
| encoder/config.json | 1,938 | `83f6916d13ef0f556ac461f28308dc2bffa7ebeadee8ec9e2db5812020ea5bb4` |
| rl_agent_config.json | 472 | `25061739243b617ad88d1219ba6f8a9c86c5881ca28df024fa2d9b3b2fcc30c6` |
| tokenizer/tokenizer_config.json | 502 | `424b69444bf7b5809dc2cd2e36d0bd71b8055124dd24274d6db3c655d38205e7` |

总计 678,201,614 B；五项均匹配原 manifest。进程明确成功退出，CPU 0.485475 秒、wall 0.899264 秒、峰值 RSS 23,400 KiB。这是磁盘快照身份核验，不是已执行模型 forward 或取得模型收益。

小切片包括原 F16 `scorer.3.weight:[1,768]`、`scorer.3.bias:[1]`、`scorer.1.bias:[768]` 和 `scorer.1.weight` 的前四行。重封装的小 safetensors 为 9,538 B，SHA-256 为 `f2cd29df142bed007ab088fb449c7ac7dd90d1bbb3d5f4f1bc815310d398f738`。它只供研究读取，不能当作完整模型加载工件。

## 3. 实际输入与特征合同

构造父候选仍是 `76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`；最新 retained 候选仍是 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`。完整小 adapter 的 SHA 分别为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` 和 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

两者实际 PRICE 输入 profile 均为 `LEGACY_RAW_CAUSAL_QUOTES_V1`。原 `encode_rows` 从有顺序的原始 causal quote state 和七个区间选项构造 token；要求七个 marker、七个不同选项，并拒绝任何 silent truncation。完整模型使用既有 FP32 CPU 路径时，仍须执行原完整快照及固定上游 Laya 版本/code blob 检查。每个基线分别形成隐藏特征，不能因为输入文本相同而把不同 `scorer.1` adapter 的端口特征混用。

目标 hook 是 `cell.model.scorer[3]` 的 pre-hook；单样本正常形状为 `[1,7,768]`。仅保存 encoder/scorer 整体之前的特征，不能直接当作该端口的输入。现有训练源码的 PRICE feature cache 在单 job 内存 dict 中，hook 位于 scorer 整体之前；已知 parent-action-cache 仅保存 ACT logits，且当前控制目录不存在该持久 cache。最新候选目录只见 adapter 与 candidate 两项工件，没有新的端口 hidden export。

逐基线切换时，应先恢复完整初始 adapter 状态再装载该父候选；scorer-only 父候选不得继承前一基线的 action adapter。保存原模型 logits、action logits、七个隐藏向量、tokenization 的字节身份、dtype、eval/no-grad 状态及全部成本。改变 scorer 会通过概率/置信度特征影响 action 读出，即使 action 权重被冻结，仍应记录完整 action forward。

冻结输入身份如下：

| 用途 | 数量 | 文件 SHA-256 |
|---|---:|---|
| 最新 job 明确的构造行 | 32 | `4fbb42cb01cfe474eaf3e1858ccb59ab5125bf3490326bd72e865613adc5ca62` |
| 保护输入 | 16 | `e27fb274c18065858f77e4e4bed5f2ee25c9dc76983d3c309b4d80ca325e7ffc` |
| 编辑未直接使用的开发输入 | 1 | `d1373a8319e422cb7626ff15ff428d54a77e77cc58bc9552d3559683ae1c2953` |

32 个构造行严格等于最新 job 的 training row IDs，不是另从结果中挑选；时间为 2026-11-03 17:15:59.683–23:54:12.663 纽约时间。保护集合在排除所有 retained job 声明 row ID 的匹配及同 anchor 后，按时间等距规则选择，未按标签值筛选。

## 4. 从 row ID 不同推进到完整时间区间核对

最初盘点给出 116 个 job 的 4,830 个不同声明/预留训练 row ID。**这个数字不等于本轮已证明执行了梯度更新的独立样本数。** 本轮读取的 114 个 candidate 中，77 个有明确 row-accounting，37 个为没有该字段的旧格式；另两个 job 没有 candidate。明确 accounting 中可确认的不同 attempted/applied/measured row ID 均为 2,451。其余声明行仍保守纳入曝光排除集合，不能因旧记录字段缺失而改称未训练。

最新 512 主 horizon 样本中，有 480 行的 row ID 未匹配该 4,830 集合；选出 16 个保护输入后剩 464 行。接着排除本次 32 个构造和 16 个保护的完整输入至结果区间后，仅有两行；两行相互重叠，冻结规则只选一个。

为检查它是否还与其他历史 job 重叠，本轮进一步读取全部 116 个实际 dataset 并核对文件 hash，映射每个声明训练 row 的输入开始、anchor、结果观察及可得时间。4,830 个 row 全部映射，0 缺失。该操作读取 699,137,292 B，CPU 16.557771 秒、wall 19.860093 秒，明确成功退出；没有运行模型。

结果发现另一个 candidate 的已应用、已测量训练行覆盖了上述两个剩余 anchor。该训练 interval 为 `[1793764869236,1793765265510]` 毫秒；两剩余 anchor 为 `1793764985959` 与 `1793765050056`。任何 causal input-outcome interval 都包含自己的 anchor，因此两个候选都必然与这个已应用训练 interval 重叠。原选中开发样本与该训练样本的输入开始甚至完全相同，anchor 仅相差 21.604 秒。

由此，**当前冻结协议和该最新数据池下，全历史时间不重叠评价样本为 0**。这不是根据标签或模型表现进行的事后剔除，而是修正“row ID 不同”不足以表达时间隔离的检查范围。该开发样本的标签继续单独封存；不能凭单个样本或当前零 holdout 声称泛化优势、收益改善或 prospective trial 成功。

全区间证据文件摘要为 `30714342cae9ed8a8e0701ed6bad54a8623e2ca70045184b88338f44ae1b4e33`，排序后的 interval 集合摘要为 `9952fdbfcaa985e2d84f0db5330c77eacd1f9ee29c466d2382bf03281d73d573`。覆盖范围是当前 116 个 retained job，不是其他归档或上游预训练语料的穷尽证明。

## 5. 新鲜评价数据为什么没有产生

预先按名字固定最近一个已完成段及之前七段，使用部署原版 `shadow_source` parser 核验原始链与 END，没有从收益值中挑选片段。八段有效 quote 均为 0。进程第一版在“必须晚于训练截止的有效报价”条件上明确失败退出；第二版保留空结果和原因，产出材料包而没有制造评价样本。

进一步读取真实采集 receipt，最近完整段为 362 次 FAILURE、0 次 QUOTE，原因全部为 `SOCKET_CONNECT_FAILED`。按数字 segment 时间顺序回查 2,711 份 retained receipt，最后一个有正 quote 计数的段记录 76 条 QUOTE、348 条 FAILURE；最后 quote 的 observed time 为 **2026-11-03 23:59:12.990 纽约时间**。该段的失败包括 `AUTHORITATIVE_QUOTE_STALE` 和 `EXECUTION_EVENT_RESPONSE_READ_FAILED`。这是这一路 retained source 的观察范围，不代表所有渠道或 broker 的全局历史。

当前链条已有具体证据：

- collector 通过既有 operator CLI 向 tools Unix socket 请求只读 `market.get_quote`。
- tools socket 文件不存在，`lstat` errno 为 2；本轮没有主动连接该 socket。
- gateway 的瞬时 active/running 实为启动等待阶段。连续日志是 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`，随后 exit 7。
- execution 服务反复启动后 exit 6；具体 reason 为 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。

因此，重启 collector 或把进程存活当成 ready 均不能补出真实报价。问题已到达 execution 的恢复证据检查，而不是缺少编辑公式。

## 6. 已有修复成果与当前未闭合事实

仓库已有 `research/pocket4_catchup_telemetry_20261225`，无需重写同一诊断补丁。其 12 月 25 日报告通过固定安装源码与完整持久化输入定位到当时的 E5：一条 PAPER accepted/PreSubmitted 生命周期缺少可绑定的完整 execution 或严格零成交取消。随后同日已执行一次独立只读 API 探针：实际 handshake 成功，三个返回组到 End，但没有返回能闭合旧目标生命周期的 callback；空返回不证明旧订单未成交或已取消。

现有源码补丁只在六个原拒绝点增加常量诊断，保持原 guard、reason、返回和 baseline 更新；其修正版已有差分与出口失败测试，仍不是已部署修复，也不能制造经济终态。

本轮新的日志只重新确认顶层 EXECUTION_INVALID 及其下游 socket/quote 阻塞。它没有重新读取本次所有 E5 输入，所以不把 12 月 25 日分支结论冒充本次重新证明的同一分支。最小修复路径仍是找到与原账户、订单、correlation 和 owner 身份绑定的真实终态证据，经过已有 reconciliation，再验证 execution/events/tools/source 的实际消费。不能删账本、合成取消、用空持仓推断无成交、改变风险门或跳过恢复条件。

## 7. 资源与执行边界

在本轮 head 核验时，原 `owner-advisory` 资源函数给出 MemAvailable 7,329,193,984 B，低于既有 8,589,934,592 B，且 full memory PSI 超限，因此资源资格仍拒绝。GPU device 文件可读写仅是设备元数据，不证明模型工作已准入。本轮没有取生产 heavy-worker lease，没有降低门槛或冒充 trainer。

源码、输入、小 adapter 和头片段已经形成独立私有包，支持其他已正常准入的研究主机运行完整前向。私有包 `PFT_Protected_Scorer_Source_Data_20261231.private.zip` 为 931,697 B，SHA-256 `04e3295f59a7c740e761a08f2bc0d183ebb0a8dbcddc94b42b786db85970b41d`；150 个 manifest 条目已逐一核对。完整模型不得塞进 8 MiB 私有云输入合同，公共模型执行合同也不得夹带私有 adapter。

所有本分支新远端进程均取得明确终态与完整日志，包括空源失败。一个早期 receipt 排序把 legacy recovery 名称排在数字时间段之前；它的“最近正报价”字段已明确被数字 segment 专用复查替代，原操作回执保留。未下单，未读凭据文件，未改生产模型、服务、账本或 gate，未重放旧 unknown 作业。
