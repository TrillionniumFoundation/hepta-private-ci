# 两步 harmonic 原资格任务：4/5 完成结果的发布清单

## 当前结论

原五项同 profile 资格任务中，components、hepta-17-32、ordinary-17-32、
ordinary-29-32 已成功完成，并通过实际完整科学树、archive、资源及 export 字节
准入。**hepta-29-32 的原派发仍是历史 UNKNOWN，未来原派发已被官方 fence；
整体五项资格没有通过，也没有调用完整 cohort collector。**

这次不变更已发布的科学源码或协议。源码原 commit 为
`f45553c50ad5368c8cc9b12b667867812aecd58d`；source manifest 为
`2a6ef01925d759ecb65250459d256c12406555449c4a17c2e575f38e7de46f2d`，
protocol 为 `ed1d7397af34013ffeca208f7d15ae418f358d6f9fabb4018e66c3b6f783a4e0`。

## 原任务与已核对的人口

| 原 part | 原 job | 已核 prefix | 实际 leaves | core transitions | 实际四媒体文件 |
|---|---|---:|---:|---:|---:|
| components | `1a256a12329-e37d-1d3eb` | 0 | 0 | 0 | 0 |
| hepta-17-32 | `1a256a25d14-e37d-1d3f9` | 17 | 48 | 65 | 192 |
| ordinary-17-32 | `1a256a59867-e37d-1d427` | 17 | 36 | 53 | 144 |
| ordinary-29-32 | `1a256bdb2d2-e37d-1d578` | 17 | 31 | 48 | 124 |
| hepta-29-32 | `1a256a6aa71-e37d-1d438` | UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

已完成子集共 51 prefix、115 leaves、166 transitions、460 个实际媒体文件。
这些数值**不包括也不估算 UNKNOWN 的历史影响**，不能叫整个五项任务的实际总量。
每个已完成 ancestor 含 D4、独立 normalizer12、target-only replay1；components
验证 104 个有限树 outcome 和六个多项式边界。已完成结果均不包含 optimizer 更新。

科学意义限定为已冻结的正即时流两步生成梯度接口与有限 cap/finite multiplier。
schedule 是固定 shared/shared，没有动态 controller 训练或质量收益结论；有限
梯度数值通过也不证明整个 native law 的无偏性、二阶矩或精确无限递归 NDU。

## 最小原件清单

机器可读完整路径、每文件 SHA-256 和字节数在
`RECURSIVE_PARTIAL_PUBLICATION_PLAN.json`。它列出 27 个结果原件，总计 223,552
字节，分成以下组；建议按此结构机械收录，不重写原 JSON：

1. `PARTIAL_RETENTION_SUMMARY.json`：明确 4/5 与缺项范围。
2. `originals/retention/ACTUAL_EXPORT_ADMISSION_V1.json` 及四个
   `{part}_EXPORT_MANIFEST.json`：完整已执行树与实际 export 门。
3. 四个 `originals/tasks/{part}/TASK.json`、`ENVIRONMENT.json`、对应
   `COMPONENTS/RESULT.json` 或 `RECURSIVE/RESULT.json`：原科学任务、环境和资格结论。
4. `recursive_ai395_provider_receipt_packet_v1.json`：四项原 REQUEST/START/终态
   STATUS/完整 LOG 字节，以及 UNKNOWN 和已保留的读取失败；内含内容已逐项复核
   原字节长度和 SHA。
5. hepta-29-32 的八个单列原件：REQUEST、START、STATUS_1、EXACT_RECONCILE、FENCE、
   POST_FENCE_UNIT_START、POST_FENCE_UNIT_STATUS、POST_FENCE_UNIT_LOG。它们也以原
   字节包含在 provider packet 内；单列便于独立审阅未知状态没有被替换。

配套的八个 operational 原件在同一清单的独立字段：实际 task envelope、
external admission、input preparation 三个脚本，零神经资源 probe，及完整
external admission 原 REQUEST/START/终态 STATUS_2/LOG。这些不是新科学源码，
用于复查实际资源和全量留存的实现边界；不要把旧的读错误当作终态。

## 完整留存与实际 caps

所有已完成原科学树共 209,830,351 字节；四份完整原 archive 共 117,422,385
字节。原树及 archive 每个成员的 bytes/hash/exact set 已在 ai395 上完整验证。
四份 archive 仍持久保存在清单所列 task-owned 绝对路径，本地只保留可审阅的
小原件与身份，**未声称全部 binary archive 已复制到本地或 Git**。

| part | 实际完整 export 字节 | 实际 export 文件数 |
|---|---:|---:|
| components | 52,082 | 16 |
| hepta-17-32 | 40,612,193 | 17 |
| ordinary-17-32 | 38,945,771 | 17 |
| ordinary-29-32 | 38,230,462 | 17 |

实际 export 已计入 tar、必要的 CLAIM/DISPATCH/退出/标准输出/标准错误/VERIFIED、
原 host receipts、科学小原件和 manifest 自身。1 MiB metadata reserve 未冒充
实际测量；上表是最终实际总量，均满足每 logical task 128 MiB/32 文件的封存门。
2 GiB raw/archive/copy 上限是完整运行后的准入检查，不是运行中 disk quota。

## UNKNOWN 原身份的解释

hepta-29-32 的一次官方 exact-same REQUEST/key reconcile 返回原 job/digest，
`reused=true`，没有新的 dispatch，状态仍 UNKNOWN。官方
`retire_unobserved` 仅封住未来原派发，保留 `historical_execution_outcome=unknown`。
原 named unit 的后续只读检查未见活跃进程，但这不能证明此前没有任何效果。

没有替代 key、没有重抽样、没有把缺项删除后调用全 cohort collector；其它独立
未派发 part 经原授权完成。机器清单把 UNKNOWN 的历史算力成本和神经影响设为
`null`，而不是 0。发布标题应写“部分实际资格与缺项原证据”，不能写“整体通过”。
