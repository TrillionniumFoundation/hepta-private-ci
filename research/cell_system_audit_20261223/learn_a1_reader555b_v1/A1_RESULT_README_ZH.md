# A1 Reader555b：实际原生资格结果与原始证据

## 结果范围

本次独立冻结的 Reader555b 方案已完成一次 Reader 构建和一次固定人工资格：**106 / 106 次原生返回、52 / 52 次实际 Reader 前向**；随后原件检查器通过，新增 native / Reader 调用均为 0。106 次原生调用包含 38 个合法接纳、68 个拒绝且输出区零写入的案例；无未知调用。另有 6 项宿主绑定拒绝。共享 Cargo target 已正式释放，本目录中的独立二进制和全部证据保留。

本次证明的是指定 Q24 / ABI / 舍入 / 有界输入及真实 Reader 数值链的功能正确性。正式 UCI 记录读取、训练、R1 CURRENT 采用均为 **0**；没有任务学习、泛化收益或 RSI 结论。原有 106 / 52 案例名单没有改变。

## 真正经过 Reader → eligibility → update → Reader 的案例

`ARTIFICIAL_PARAMETER_EFFECTS.json` 中仅 `actual_chain` 的 provenance 是 `ACTUAL_READER_AND_NATIVE_ELIGIBILITY`。它从实际 Reader 输出和实际 eligibility 构造 update 的人工输入，并把更新后的参数再交给实际 Reader。25 个可改参数中，本例**只改变 bias**，从 8388608 改为 12582912；其余 24 项逐字相同。

| 数量 | 更新前 | 更新后 |
|---|---:|---:|
| 实际 Reader Q24 score | 8388609 | 12582913 |
| label = 1 的 Brier 分子 | 70368727400449 | 17592177655809 |
| label = 0 的 Brier 分子 | 70368760954881 | 158329699565569 |

两项 Brier 的共同分母为 281474976710656，即 (2^{48})。前一标签的损失下降，后一标签的损失上升。这个同输入人工结果不能支持“对任意标签改进”或真实任务收益。

另 14 组 update 效果的 provenance 是 `ABI_SYNTHETIC_RECORDS`：它们核对人工 ABI 梯度记录、截断、正则和舍入边界，不是 14 次真实任务梯度学习。`regularizer_ties` 改变了 12 个参数而 Reader score 保持相同，也说明参数变化本身不是效用改进证据。

## 唯一实际执行

| 阶段 | 原始作业 | 结果 |
|---|---|---|
| Reader 构建 | `1a2a50ce4c4-d253-16508` | authoritative exit 0；一次 Cargo 命令；本阶段 Reader / f0 = 0 |
| 人工资格及独立原件检查 | `1a2a514d37e-d253-165bc` | authoritative exit 0；106 f0、52 Reader；checker 新调用 = 0 |
| 原 HIA 构建，来自旧 V2 | `1a2a485e936-d253-157d6` | 2 个实际 B3 编译入口成功；本次未重建 |

本次实际 Reader 是 Linux x86_64 上的公开提交 `555b6055d7ff17abf1e503821dd95f9839213511`，tree `ca426884ddc476d3f5e091b69c0751b9f1121537`。原 7082 B 人工数值 example 的 SHA256 仍为 `dda95c9787cea86aaa0e7388c4e0cde19e38ae87579c0f4962b02117af43e7c7`。12 个指定依赖中 11 个与旧 797 版本相同，worker-host lib 因 R1 公开导出改变；整个 Rust 依赖树不声称完全相同。

构建采用实际 Rust 1.96.0、单 Cargo job、debug = 0、incremental = 0 的明确新合同，使用已有 target 的正常缓存。实际 Cargo example 消息 `fresh = false`，不能据“暖缓存”说整张依赖图没有重新编译。

## 成本

| 范围 | wall | inclusive child CPU | 最大单个子进程 RSS |
|---|---:|---:|---:|
| 新 Reader 外层构建 | 389.416442462 s | 383.069247 s | 2837884928 B |
| 人工资格外层，含原件 checker 和 guard | 9.673525458 s | 5.761510 s | 83185664 B |

最大单个子进程 RSS 不是并发进程 RSS 总和。外层与内层 inclusive 成本相互嵌套，不能相加。内层原 Cargo wall 为 386.695201502 s；原人工资格 wall 为 7.835245102 s。106 次 f0 的 ctypes 边界计时合计 wall 12646572 ns、CPU 4673217 ns，不能拿它替代整个资格或训练成本。实际 CPU quota 是 100%，不是把进程 affinity 限制到单个核心。

原两次被取消的 797 Reader 构建分别花费 647678 ms 和 740712 ms 壁钟，总计 1388390 ms，必须保留在整个开发成本谱系中；该和不是 CPU 时间。本次成功不抹去它们。

## 冻结与原始结果索引

本交付根目录为：

`/home/alex/work/cell-fcf2-a1-reader555b-20261223-v1`

- 24 份可直接发布的实际源：`source/`；原 23 份源：`prior-source/`。
- 当前源清单：`freeze-v1/SOURCE_MANIFEST_V1.json`，5256 B，SHA256 `60acde03922a243c2de2e20f374fc217e99c49b955f9609709bcf7a986beaad4`。
- 完整旧 → 新差异：`freeze-v1/OLD_V2_TO_READER555B.diff`，43283 B，SHA256 `87d5e6e2b23fb5e47eed3ea60f294162170cfa36e59bb66d2a39f562c8ed183c`。
- 谱系清单：`freeze-v1/LINEAGE_MANIFEST_V1.json`，SHA256 `3f2bb0f921bd6562c1896e074a7b2247ca75e38fab24cdee4fb60da2c350aac5`。
- 22 份附属冻结：`ANCILLARY_MANIFEST_V1.json`，SHA256 `e81a5f9fcfd9c83948b3f91345006296d4125d0916108ec96a5cf45a2827ddcd`。
- 实际 GO：`ROOT_EXECUTION_GO_V1.json`，SHA256 `8cd0a7192009afafb3e17d39d6ffbdc3dec32e4aeee284ae94707d91ea3d6850`；根在构建成功后明确确认资格启动，原消息另存 `execution-receipts-v1/PARENT_QUALIFICATION_CONFIRMATION.json`。
- 构建原回执：`build-attempt-v1/driver/READER_BUILD_RESULT.json`，4020 B，SHA256 `9bd130ed036bc2e49e5550fad55056b2d54412f286f85c9d066589d5b5ce79ab`。
- **完整资格原回执**：`qualification-attempt-v1/artifacts/QUALIFICATION_RESULT.json`，57828 B，SHA256 `63dcc5ab7e8265f742f7fad1bdbae794353fd2f3bbd2219b37e78c3af72ca6b9`。
- 独立原件检查：`qualification-attempt-v1/independent-check/CHECK.json`，21262 B，SHA256 `b0e9b8c05712c7f755da43c02ae626612519ffaccce72e50cf97c74f33c1fddb`。
- **资格后 guard**：`qualification-attempt-v1/GUARD_AFTER.json`，4522 B，SHA256 `083c823b233f87d7eb60318003edd7ac81130fec45316139aa0ef68a0b6c02c9`。
- 正式释放：`TARGET_RELEASE_V1.json`，1833 B，SHA256 `c9c6467c994b3ab7de6c4576ddc65f085b2c64e9043236dd4b3ff8b6c43e127c`。

读取 57828 B 的资格文件需设置完整文件上限 65536 B；MCP 默认 16384 B 会拒绝整个批次。此类读取拒绝是工具取证操作错误，不是科学运行失败。

## 两条构建谱系均原样绑定

资格使用的原 HIA 库：

- eligibility：62248 B，SHA256 `be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8`。
- update：45864 B，SHA256 `c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300`。
- 原 HIA BUILD_RESULT：8126 B，SHA256 `eaa110ec546ba160f834c830e1133d4312ee0c9a2f8560386698b597ff83b172`。

实际新 Reader 二进制：

`build-attempt-v1/stable-reader/learn_a1_reader_numeric`，58565368 B，SHA256 `a8a58852db3db2deac6c7ef76d54faa52ba0c900234196756fd29d949a559589`，Git blob `96fabd67344ed7fae3fc8e5795f1363ea2327c8d`。这是单独保留的拷贝；共享 target 后续使用不会改变本原件。

## 历史失败保持历史身份

`prior-failure-lineage-v1/` 是先前归档的 ledger、说明与 archive check 的原字节副本，不更新其中当时“尚未资格”的事实。它们引用的完整历史包为：

`/home/qian-qi/hepta-cell-fcf2-learn-a1-20261223-v2/publication-evidence-v1/A1_ORIGINAL_EVIDENCE_V1.tar.gz`

11078954 B，626 成员，SHA256 `21a3d158fb87c1f4c88e0164711c52e2be25343466bcc5afec84d02ca53285a6`；原 manifest SHA256 `060e6bf3e179a6fd605390de54a9b7aa7ae9de1b4e39136009101135bbc7d0c2`。

- V1 Colab：非法 store 结果个数导致 Core 入场失败，0 B3 / f0；provider failed，release unknown 保留。
- V2 Colab：原 child 的 RLIMIT_FSIZE 16 MiB 与云端 4 MiB 限制冲突，1 次 child 尝试、读取 image / 进入 B3 前失败；release confirmed。
- 两次旧 Reader：`1a2a48aa925-d253-1586a` 与 `1a2a4a61ff2-d253-15b98`，均 cancelled / −15、timed_out = false，无最终可执行文件；没有 actor 依据，不归因 OOM、超时或某个人。
- 收档 unknown 作业 `1a2a4984b59-d253-15a16` 经官方 fence 防止未来原请求启动；其历史执行状态仍 unknown，不改为 0。

本次是经独立审查的新 host / tree / profile / source admission 方案，不伪装成旧 797 同输入成功重试。

## 封存方式

收档器只读取原件并进行 SHA256 / Git blob、解压流及实际展开后的逐成员字节核对；不导入资格源码，不调用 oracle、编译器、Reader 或 native。全部原始返回帧、红区、stderr/stdout、两次 Reader stdin/stdout、实际工具、guard、原命令及权威 MCP 终态进入 raw 包。独立 Reader 二进制以单独 gzip 包保存并流式往返核对，两包均按 480000 B 切片；发布清单将它们绑定为同一完整交付。

checkout 由实际公开 tree、10702 个 materialized 文件清单和原 Git 输出绑定，不重复复制整仓。历史 626 成员包独立保留并按上述精确身份引用。此收档验证不声称跨整个目录树的断电原子快照，也不把宿主信任假设升级为任意恶意文件修改防护。
