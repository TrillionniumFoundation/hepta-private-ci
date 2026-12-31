# F64 residual V2：固定 32 案实际资格与只读修复历史

本目录保存 V2 单次科学运行及原始公开证据。ROOT 最终接受范围为固定的 32 个合成 supplied-word 案例：10 个正常返回、22 个预定拒绝。科学任务的权威退出码为 0；其后两次只读收取校验退出 1，第三版外部只读校验退出 0。四个状态分别保留，原结果未改写。

最终独立接受见 `reviews/ROOT_ACTUAL_ACCEPTANCE_V2.json`。ROOT 直接核过四个原 H 终态和耐久输出，以及最终报告与原科学记录的身份、计数和容量关系。

## 本次实际结果

| 观察项 | 原始记录 |
|---|---:|
| 候选调用 | 32 |
| 正常返回 / 预定拒绝 | 10 / 22 |
| 候选工作计数 | 8,078 |
| 独立科学 reader 工作计数 / 检查数 | 8,202 / 3,326 |
| 科学原件 | 153 |
| worker 全部归档原件 | 247，2,622,201 字节 |
| 四份原 ZIP 合计 | 2,660,149 字节 |
| V2 科学实际执行 / 自动重试 | 1 / 0 |
| 神经网络调用 / native 调用 | 0 / 0 |

8,202 个 reader 工作步骤属于原资格程序的独立数值核验。后来修复的外部收取 reader 只核原件和归档关系，两者分别计量。

V2 使用已审的整数 Horner 修订，固定输入、每调用 5 秒、4096 位 wire 合同和资源预算保持原冻结值。较早 V1 的 P08 deadline 失败仍在相邻 `f64_residual32_failed_actual_v1` 保留；本目录没有替换该次失败或预算记录。

P10 只提供冻结的粗符号/尺度锚点，不能称为高精度独立 oracle。当前资格不识别自然数据校准、模型误差、概率投影误差或物理全成本，也不证明一般组合策略最优。ROOT 没有重新执行候选或参考，没有重新反序列化二进制科学载荷。

## 两次只读失败与外部修订

原 writer 按路径组件顺序记录 worker inventory。原外部 reader 对两份 actual 层 seal 使用完整字符串排序，于 `SEALED_EXACT_NAMES` 失败。外部 V2 为这两处添加明确的 path-parts 模式，保留科学 seal 的 lexical 模式；随后又在归档分区的同类排序检查处于 `ARCHIVE_PARTITION` 失败。外部 V3 仅修正该第三处排序。

原 156/157 项 seal、247 项 inventory、每项字节/SHA256、四组归档成员及容量方程保持原字节和顺序。修订没有放宽重复名、集合、哈希或大小检查。旧 reader 源、精确补丁、失败报告、完整两流、修复准入和最终接受均随本目录保留。

| 阶段 | 权威结果 | 证据 |
|---|---|---|
| V2 科学原任务 | succeeded / 0 | `actual_originals/` |
| 原只读 V1 | failed / 1 | `reader_history/v1/` |
| 外部只读 V2 | failed / 1 | `external_reader_v2/`、`reader_history/v2/` |
| 外部只读 V3 | succeeded / 0 | `external_reader_v3/`、`reader_history/v3/` |

## 文件与来源

`actual_originals/` 是 247 个原 ZIP 成员的逐字公开副本，包含冻结科学/运输源码、RUN、结果、资源、监督和 seal。20 个 .mni/.mne 文件保持原二进制字节。四份原 ZIP 容器和含私有 H 控制字段的完整保留包已存 Library；私有控制字段不进入本目录。

`external_reader_v2/` 与 `external_reader_v3/` 保存另目录中的只读修复原件。`delivery/` 保存原 delivery 和 host 两流。`ORIGINAL_PUBLICATION_INDEX_V1.json` 记录 278 个初始公开来源映射；`PUBLICATION_MANIFEST_V1.json` 另绑定后置审阅和本说明。

原保留包 `F64_V2_ORIGINALS_AND_READBACK_HISTORY_V1.zip` 的 SHA256 为 `a817cf59e60da1069cd9d1f99973016a36518d3485bddc82e9100e59f6fa3aa5`。38 个成员共 3,638,924 字节，含 6,913 字节保留索引；旧摘要 3,632,011 字节不含该索引。原 ZIP 未变。

旧 handoff 中 ROOT_PENDING 等字段保留原时点状态，后置接受使用独立文件表达。冻结源码作为这次运行的隔离快照保存，没有以旧依赖覆盖当前 canonical 实现。发布和逐字读回均为元数据操作，没有新增科学执行。

