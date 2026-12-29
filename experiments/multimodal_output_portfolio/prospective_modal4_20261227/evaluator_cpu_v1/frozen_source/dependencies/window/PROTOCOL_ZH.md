# 七视频前瞻输入生产：独立 V2 源码合同

## 1. 当前状态与先后顺序

本目录是尚未执行的独立 producer。七个视频固定为 P17_01、P17_02、P17_03、P17_04、P37_101、P37_102、P37_103，不因下载、解码、文本长度或未来质量结果替换视频。当前没有这些视频的新窗口、公共 payload、encoder 结果或评估结果。

执行前须先完成已发布 development 的 B v2r2 实际验收和 `ndu_modal4_prospective_bridge_v2` checkpoint 导出。导出必须保留原 A 来源、失败 B、恢复 B2 的真实 normal、全部归档和冻结四臂。先冻结同一模型及四臂，再唯一选择窗口。该顺序由本入口在任何新 CSV、HEAD 或媒体请求之前验证实际 exporter normal、完整归档、每个展开成员、checkpoint 原词与 MODEL_FREEZE，而不是接受一个 `passed` 字段。

旧 V1 桥的归档返回漏判及其 HOLD 保留。新桥 V2 是独立依赖。此 producer 不调用该导出器、不启动下一个作业、不读取 B 的新结果来选窗口。

## 2. 四种正常阶段

`run_prospective_windows.py` 一次仅运行一个明确阶段。全部阶段使用固定 desktop 原 codec Python；窗口阶段另核完整既有环境库存和加载 native 文件。

| 阶段 | 固定工作 | 成功输出 | work / normal 上限 |
|---|---|---|---|
| select | 原 train、validation 两份 CSV 各完整读取一次；七视频按同一规则各选一个窗口 | private/public WINDOW_PLAN | 180 / 360 秒 |
| head | 七个确切 URL 各一次 HEAD；0 body read | 七源强 ETag、长度及原返回 | 180 / 360 秒 |
| window 0..6 | 每个正常作业仅提取指定一个视频的一秒窗口；固定8次原 codec decode | 4 observed、4 target、完整 typed 返回和前缀 | 1500 / 1680 秒 |
| collect | 对 select、head、七窗口的实际 normal、全归档和全返回独立只读；不调用原提取器或 codec | 28 observed 的公共导出及 GPU manifest | 600 / 780 秒 |

以上是硬上限，不是已测耗用。每进程限1 CPU、2 GiB AS、1200/1260 CPU 秒、单文件256 MiB。每窗口保存 raw/完整归档各至256 MiB；select 各32 MiB、head各8 MiB、collect各16 MiB。normal 包含独立保全余量。窗口前要求至少1 GiB可用空间，其余阶段至少128 MiB。已有环境库存读取和归档复核也占本阶段真实时间，不免费扣除。

head 不重试、不跳转。window 仅继承原 `ResumableRangeCache` 的已冻结有限 Range 传输协议：最多65次GET、64个1MiB块、每块最多4次、总reconnect最多6次、每次60秒。它不等于允许 normal 失败后重启。所有原请求、头、分段、异常、已返回前缀原样保存。原首次有过结果但失败的作业不能被覆盖或从七行中删掉；另一次恢复必须另行版本与实际授权。

## 3. 固定窗口与观察掩码

只使用现有确切两份完整 annotation CSV，校验原 bytes/SHA。未来 select 是 operator 私有准备，会处理整份 CSV；本目录当前只读取其已有来源元数据。

对于固定视频，在其 metadata 指定的 train/validation 分区中选择 start timestamp、narration_id 字典序最早的合法 action。合法条件是：action 至少6/5秒；原 narration UTF8 为1..63字节、无换行或NUL；以 action 中点为中心的一秒窗口在视频时长内，距离 action 两端至少1/10秒。没有合法窗口则失败，不更换视频。时间和边界用 Fraction，不按目标质量、模型 logits 或收益选择。

原 `extract_retained`、PTS、32×32缩放、音频重采样、四帧、序列化和掩码逐字复用。文本为原 narration 的固定奇数非空白字符掩码；图像中央16×16、音频中间8000采样点、视频中间两帧采用原规则。operator 必然见 narration，并从媒体生成目标；这不是整个项目的“target reads=0”。只有后续 generator 不获得私有 descriptor/target。原 codec 的8次返回与4 target、4 observed的完全字节绑定。

Range 是强 ETag/URL/精确206区间一致性合同；完整原视频 SHA 尚未知，publisher MD5 未对整视频验证。不得把部分Range成功称作整视频哈希认证。

## 4. 真实跨主机来源

checkpoint 导出实际位于 ROG，而旧 PyAV 环境和 annotation 原件位于 desktop。本进程不把 ROG 路径当 desktop 本地文件，也不使用 SSH 自动读取远端。

在 select 前，root须将 exporter 的完整原 ZIP、receipt、四份 normal、已核展开原件 create-only 运输到明确 desktop staged_root；原 RESULT/MODEL_FREEZE 内路径和身份不改。binding 分列 original root 与 staged root；实际 transport receipt 绑定两主机、两根、全ZIP原SHA、receipt与四原normal。准入再次核完整ZIP每成员及全部展开SHA；checkpoint用原 archive relative name读取本地主机副本，原冻结身份仍保留 ROG path。运输只是相同字节的控制准备，不生成新 checkpoint。

未完成这份实际运输、实际 B2/exporter 或发布绑定时，模板拒绝执行。未来 GPU 的公共输入运输也须单独记录 source/read/write/readback，不能假装不同主机共享同一路径。

## 5. 返回、失败与独立读回

原 Captures 保存 tuple/list/Fraction/F64 word/bytes 类型；不得以 JSON list 替代原 tuple后声称逐类型相同。collect 只用有界惰性无模型 reader重建原保存数据。它对全部捕获、八个实际 pack/decode 配对、原 video/audio 完整返回、全部8文件以及公共/私有承诺核对。JSON trace只作显式JSON投影比较，不冒称其容器类型仍是原typed对象。

每次归档返回完整保留，`preservation_passed`、空errors、全成员SHA/EOF/CRC均为必需成功门；helper内部返回失败不会被正常exit0吞掉。PROCESS、SOURCE_AFTER、完整normal两流及全ZIP是后续准入的一部分。单个 window RESULT 的 complete 字段不足以释放七行公共导出或任何评估目标。

collect 会完整读取已有私有归档/目标字节作一致性审计，因此明确属于 operator readback；它不重新读取原媒体/annotation源，不调用 decoder、模型、score或native。它只导出公共 observed，私有正文不交给 GPU/N7 generator。

## 6. GPU 与 N7 边界

公共 `GPU_INPUT_MANIFEST.json` 固定7×4 TIAV，逐文件真实绝对路径、bytes/SHA及 source/window/producer身份。`observation_source_identity` 是四份payload集合身份，不伪称原 Memory.packet.identity；后者必须在 N7 真正调用原 admit_packet 时产生。GPU只消费公共 descriptor，不接私有 target路径或正文。期望28个原raw768+unit768 little-F32 pair，每个6144字节；新GPU运行/模型资产/环境合同由独立 encoder profile提供，不能套用旧CPU锁。

N7须另验GPU实际 source/model/environment/normal/全部返回和28份F32，再按已冻结四臂生成。全部七视频、四臂硬输出完整封存及独立读回后才可受控释放7descriptor+28target给评分。不能在 test 上DP/LP/梯度/优化、重新选mask或选模型。本目录不宣称这一后续 runner已经执行或已经准入。

## 7. 暴露、统计与费用

P17四视频每行1/8，P37三视频每行1/6，分别合计1/2。它是“先等概率选择两个指定participant之一，再在该participant固定视频内均匀选择”的描述性分布，不是七个独立participant，也不是人群泛化证明。

whole annotation CSV历史已读；全项目更早目标使用及foundation预训练重叠未知。这里的前瞻性是：新B checkpoint、推理模式、选择规则在本轮新窗口/encoder/评分之前冻结，且禁止未来反馈更新。不得改写为“标签从未曝光”。旧P25/P30、P18/P31及所有负结果保留。

窗口、运输、encoder与全臂离线评价的实际计算/IO单列。N7继续原规范价格和同一四臂费用，不把operator准备消耗解释成已经硬件标定的单路径tariff；部署总成本也不能直接套离线枚举的理想单路径费用。
