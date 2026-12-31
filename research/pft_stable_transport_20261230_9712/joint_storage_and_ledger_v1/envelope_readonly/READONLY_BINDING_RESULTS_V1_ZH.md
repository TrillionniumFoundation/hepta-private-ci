# 固定 C/D 仿射包络只读适配器：合成资格与待执行冻结 V1

## 状态和结论

新适配器的一次有界合成资格已完成，17/17 项通过，唯一 child 退出码为 0。
本报告只确认源码、来源绑定和小矩阵执行流程具备进入主代理全文复核的资格。
实际 42×764 C/D 数组尚未打开，实际 read-only 实例尚未执行；不报告任何实际合并性能或实际系数结果。

本次准备保留原精确 ledger 核心和原定理字节。既有核心资格与本次适配器资格属于两次不同的已完成合成工作，成本不合并为一次。
本报告及交付清单在资格后追加，不改变执行源码、资格冻结、结果或 operator。

## 冻结身份

| 对象 | SHA-256 |
|---|---|
| 原 ledger 核心冻结 | `7941b146c07e7b3e1368bd20b0c5209f9eb84abea586833289508ce53b594b26` |
| 本次 26 文件资格冻结 | `2b11e85d7d4a09c30587a9d5469fb183ab880d6825d9e1c3c190000f9fe42a14` |
| 本次资格结果 | `571bd9efd7286aef7753138f62c959db5c9e4e268b3507c4c550bf9766ac3f8d` |
| 本次资格 operator | `996a532b3faab2490e88a108579e04c5524b9672892f6c30bb64383960b359f0` |
| 待执行 source/input/context 冻结 | `b393d473b2feaecf4c2fc836971a4aa3b911514010cd843cc538d4411663a6dc` |
| 实际输入绑定清单 | `85c0f6fee31999e06b5e558976c1ad31d1735ba9b80bbb8dfc96b6cd606eef55` |
| 实际 context 文件 | `10cce968608ca1507e18ea82f5a38a8ce8d643634c2eff5037e9156eb5911f72` |
| 实际 context 规范值 | `77576561209f36f253376443fc6c0a832013119c7ca3aa104db60080fa39073d` |

资格冻结绑定 12 份新文件及 14 份既有 ledger 依赖。operator 记录全部 26 份文件执行前后身份相同。
待执行冻结绑定 16 份新 source/profile/protocol/资格证据文件，并指向原 ledger 冻结。
实际输入清单有 100 个 binding key、97 个不同 pathname；别名不是额外文件或额外读取。
这两个数由既有 metadata 生成，不能等同于已经完成实际输入的字节核验。

## 唯一合成执行及成本

唯一入口为 `run_binding_qualification_v1.py`，已完成 session 75486，退出码 0。
没有重跑，也没有把失败模拟计为真实 CLI 进程。

| 计量 | 已记录值 |
|---|---:|
| 命名资格项 | 17 attempted / 17 passed |
| 预期异常 | 20 |
| 真实本地 CLI 子进程 | 3 |
| CLI 失败模拟控制 | 3 |
| 合成 NPZ 文件创建数 | 39 |
| 合成 archive decode | 8 attempted / 2 completed |
| whole child-tree wall | 3.856743190999623 秒 |
| whole child-tree CPU | 2.401306 秒 |
| waited-process peak RSS | 33,780 KiB |
| whole operator wall | 3.8792787849997694 秒 |
| actual NPZ opened | 0 |
| actual candidate constructions | 0 |
| model forwards | 0 |
| network distributed experiments | 0 |

资源封装限制为单 CPU、单线程、每进程 512 MiB address space、180 秒 CPU/进程组 wall、单输出文件 8 MiB。
RSS 是已等待进程记录的峰值，不是多个进程同时驻留内存的求和。
资格内部 self CPU、CLI 等待 CPU 和各阶段时间均留在原始 JSON；上表以外层 child-tree 记录为整体成本，不把内部部分值再次叠加。

## 17 项覆盖

| 项目 | 核验行为 |
|---|---|
| `synthetic_end_to_end` | 独立声明式 context oracle；6×3 小矩阵；6 个 batch summary；3 个真实 CLI；12 次操作；11 项精确比较；数组保持只读与原字节 |
| `file_digest_before_decode` | 文件 SHA 不符在任何数组 decode 前拒绝 |
| `metadata_input` | 输入来源链不符拒绝 |
| `metadata_parent` | 原十字段 parent identity 不符拒绝 |
| `metadata_basis` | 物理 head/basis 映射不符拒绝 |
| `metadata_rows` | 选择行身份不符拒绝 |
| `metadata_context` | metadata 导出的 context 与冻结 context 不符拒绝 |
| `array_decode_guards` | 六个子控制：shape、dtype、非有限 C、非有限 D、数组 SHA、额外 archive member；保留实际失败位置的部分计数 |
| `final_failure_collection` | 最终两个文件消失时收集全部错误，继续复核剩余绑定；实验阶段用 mock 隔离，decode 计数照实 |
| `alias_accounting` | 同 pathname 正确别名仅一次读取；相互矛盾的别名在读取前拒绝 |
| `CLI_launch_partial` | 启动异常不虚报 process started / terminal；保留时间与日志 |
| `CLI_exit_partial` | 非零退出记录终态、错误与实际计数 |
| `CLI_output_identity` | 子进程输出绑定了错误输入 SHA 时拒绝 |
| `exact_comparison_failure` | 已执行且不相等的比较记录 completed=true、equal=false |
| `no_output_overwrite` | 已有目录与哨兵字节保留 |
| `source_profile_bootstrap` | 错误 freeze 拒绝；synthetic role 不可冒充 actual role |
| `duplicate_JSON_keys` | 新 adapter 的 metadata/输出解析器拒绝重复 JSON object key |

所有合成 fixture 位于 `qualification_v1/`，其 NPZ 名称或 `.private` 后缀不代表真实模型数据。
该目录保留 169 个证据文件，包含故障 fixture、canonical CLI 请求与响应、日志及受控输出。

## 完整小矩阵流程的实测内容

完整成功 fixture 解码一个合成 archive 的 C 和 D，两个数组共 288 bytes。
18 条仿射线、36 个 F64 标量均以 `float.as_integer_ratio()` 精确转成 Fraction；6/6 次 batch preparation 完成。
三次 CLI 的操作分别为正序加入四批并重发一批、反序加入四批、从完整状态撤销一批再接收迟到旧 addition 并重复撤销。

11/11 个 exact comparison 同时检查：中央与正序的 visible envelope，重发状态字节，context，保留 tags，空 tombstones，反序与正序完整 state，撤销与独立中央参考，迟到 addition 不复活，重复 tombstone 幂等，撤销后仍保留所有 additions，以及精确 tombstone 集。

该 fixture 的 11 个不同绑定 pathname 前后共完成 22 次文件哈希读取，instrumented binding read bytes 为 13,868。
四份 distinct shard 消息共 6,997 bytes；三次 CLI canonical 输入共 27,000 bytes、输出共 85,868 bytes。
这些是小矩阵本地序列化字节；并非实际 42×764 的字节数，也不是网络带宽测量。
总逻辑 I/O 与物理 I/O 字节未完整测量，原记录明确为 null。

## 待复核的实际只读计划

实际来源是已存在的 captured F64 C/D，形状固定 42×764、物理选择行固定 4..767。
在精确域 [0,1] 上，各列使用 `max(0, max_i(6-C[i,j]-u*D[i,j]))`。
先将 C/D 所代表的精确 F64 实数转 Fraction，再做减法；不以新浮点减法替代 exact coefficient。

四个 logical shard 的约束行切分固定为 [0,11)、[11,22)、[22,32)、[32,42)。
计划 6 次 batch preparation、3 次真实本地 CLI、12 次消息操作、11 次精确比较；撤销固定第 1 批。
每个路径都保留 max(0,lines) 语义。
四个 logical shard 只是同一只读实验中的逻辑分片，不代表四个运营主体、远程节点或真实网络部署。

计划原始字节哈希三个既有 NPZ，来源包括原始 input、原始 analytic archive 与 fixed coefficients。
只有原始 analytic archive 被 decode 一次，并且只读取 C 与 D 两个数组。
缓存已验证的 analytic 文件字节后从 BytesIO 解码；不会为解码再次读取磁盘。
在来源、array record、parent、basis、gauge、row、threshold、storage、strict-audit 与域语义一致时才运行 ledger。
不会生成新候选、合并不同节点的最优 u、修改权重、重新算 basis/gauge、调用优化器或模型 forward。

既有预算不扩大。每列中央 42 条原约束加零线有至多 43 个正长度包络段；各 shard 的线数上界为 12、12、11、11（均含零线）。
这个有限规模估算不保证任意消息序列都能在 cap 内成功；所有实际 cap 检查保持失败关闭。
actual main 要求全新输出目录，私有目录权限 0700、文件权限 0600，超时/错误终止进程组且不自动重跑。

## 边界与安全陈述

域端点 u=0 在此只用于仿射包络比较；不声称包含 1/u 的 head pipeline 在该点有限。
本适配器接受已经暴露过的实际系数，不作 data-blind 声明。
原 ledger CLI 的 `json.loads` 仍是 Python 默认解析行为，不能声称它拒绝原始 wire 中的重复 object key。
新 adapter 自产 canonical JSON，且自己的 metadata/输出解析器拒绝重复 key；这不改变原 CLI，也不增加认证或授权能力。

本次合成资格未证明真实数据一定满足预算，也未给出真实分片速度、压缩率或网络效率。
实际执行必须在主代理完成来源、metadata、源码及此冻结的全文复核后独立进行，并单独报告成本与结果。
冻结内 `actual_started=false` 是准备阶段状态，后续实际运行不应反写此文件。

## 交付范围

交付 ZIP 保留 ledger 依赖与新 adapter 的相对目录，包含源码、定理、协议、metadata 身份清单、冻结、资格原始记录和全部合成证据。
它不含真实 NPZ；其输入路径仅在 metadata 中作为未来来源身份出现。
归档 manifest 为每个成员给出 SHA-256 与 byte count。
归档不把绝对路径冻结改写为新的可移植身份；其他环境恢复执行须明确处理路径和冻结语义。
