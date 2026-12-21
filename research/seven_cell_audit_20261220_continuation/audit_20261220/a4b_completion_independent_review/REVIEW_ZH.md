# A4b Stage 2b-1：原 completion 冷数据编码的独立复核

日期：2026-12-20。**PASS_LIMITED_COMPLETION_CODEC。** 已固定源码、原执行记录与最终交付一致，未发现需要阻断该 completion codec 切片的剩余功能错误。本轮闭合四条实际结果的同进程数据往返，以及独立审阅发现的 deadline 字段一致性；它没有完成 typed journal、live authority 或跨进程冷恢复。

独立程序只读取保留数据：每轮 317 项输入、33 个最终交付文件、原 16 文件基线及其完整最终源码快照均已核对。312 项 Stage 2a 的既有 product/A2/A3/material 输入逐字未动；666 个读过的文件在核验结束时仍相同。未重跑 Rust 测试、credit、拟合或 native。

## 固定来源

| 对象 | 固定标识 |
| --- | --- |
| 本次发布 | `946da28489353c42f9a648b421bcff27042aa51d` |
| 作者 PROVENANCE SHA256 | `04ac13d7e2d5a219506807e71bf0c32b514d99ec341ff047f49afd949b1f1395` |
| 原轮次 source manifest SHA256 | `077185d06a967f91cff478d8f6a1dd0b1f66b8a72015cc43ed7673e58e0a4ed8` |
| 修订轮次 source manifest SHA256 | `200ca95bbd00de1538042c98cb0a3f0a535c27347ec5ea332fddb2e1428a6401` |
| 独立 REVIEW_RESULT SHA256 | `1fe751f01300648980d6206359d79eb38ff2ee4df76647cd1597bb56cec6388e` |
| 独立 CHECK.py SHA256 | `4cc9a8adb18a186ac712882fa2a50203d518b6d35d1cfb7a7888873f1c41f654` |

[已发布 PROVENANCE](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/946da28489353c42f9a648b421bcff27042aa51d/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/stage2b_completion/PROVENANCE.json)已直接读回，与 ROG 封存原字节一致。两轮各自的 stdout/stderr/result 也从固定 Git blob 独立读回，与 ROG 内容逐字相等。

## 保存了什么，验证了什么

ScalarCreditCompletionV1 保存实际原 ScalarCreditAttemptV1 与可选候选 payload。数据 schema 固定为 hepta.scalar-credit.completion.v1，限定 Routed、DENY_ALL、一个坐标及至多一次 credit。request 全等于被冻结材料；wire 的候选公共身份字段由同一 request 恢复，编码前后均核其关系。

完整 elapsed_nanos 用高/低两个 u64 保存，避免把 u128 压入浮点。错误使用固定版本的显式 tag 和原 typed 明细；实际原代码中的 named error 和 parameter limit 字段有对应编码。未知类型不能改写为成功。四条执行并未覆盖全部错误变体，原型中任意手工构造的 enum 值也不被当作已资格化输入。

| 记录类型 | codec 关系 |
| --- | --- |
| Candidate | 一次 credit、有原收据、无 credit/head error；实际 payload 严格解码，并对应下一代和指定参数变化 |
| NoUpdate | 一次 credit、有零 delta 收据、无错误及候选 payload |
| credit error | 一次 credit、无收据、保留原信用错误；没有候选 payload |
| head adapter error | 一次 credit、保留原信用收据和原头错误；没有候选 payload |
| DeadlineExceeded | 保留原调用数/收据/错误状态，并验证超时与纳秒计时关系；真实超时路径未在本轮四项中执行 |

候选校验逐项对照 proposal、bundle、dataset、profile、mask、generation、changed parameters、steps 与原 working-bytes 计数；头的 cell/encoder/dimensions/bias/threshold 不变，只有目标权重等于 old+receipt.delta，其他权重完全不变。

对照真实 temporal 原代码可推出：本 A2 每行成对构造 action/feedback；成功 frozen credit 不含未来 feedback，故 unobserved=0、matched+expired=rows。这里只有一个 group，组内裁剪最多计 1 次，全局裁剪最多计 1 次，因此 projection_count≤2；delta 受原两个 trust bound 限制。codec 检查这些关系，不重新计算原 credit 或替它生成新 delta。

cold 路径只做 canonical JSON、已有材料的 pure inspection、严格 head 解码与字段检查；不调用 learner new、propose、credit 或候选构造器。严格解码会从已有 bytes 构造 typed CellHeadV1，这是读取历史 payload，不是重新生成候选。

## 独立审阅后的有限修正

原 A2 仅在观察到 elapsed.as_micros()>请求预算时产生 DeadlineExceeded；原 attempt 的 elapsed_nanos 在之后采样。在其正常单调时钟前提下，必有：

~~~math
floor(elapsed_nanos / 1000) > maximum_elapsed_micros.
~~~

初稿未核这项数据关系。作者新增 5 行纯字段检查，再在原候选测试记录的副本上新增 5 行不一致 deadline 的拒绝断言。修订没有新增 credit 实验路径；其他三个 completion 源文件与修订前最终字节一致。完整原 4/4、原格式化、原源码均保留在 review_baseline。

这一断言验证的是字段矛盾会被拒绝，不是制造或观测了一次真实运行超时。calls=0 的原 deadline attempt 在结构上被支持，但本轮也没有执行这一分支。原 A2 在 computed 之前的错误可能根本没有 attempt，不能被补造为这种 completion；后续 journal 仍须单独处理 AdmittedUnknown。

## 实际执行与成本

| 轮次 | 真实结果 | 实际 credit 调用 |
| --- | --- | --- |
| completion_round1 | 4 passed，0 failed，0 ignored，3 filtered out | 4 |
| completion_round2 | 4 passed，0 failed，0 ignored，3 filtered out | 4 |

两轮各自覆盖 Candidate、NoUpdate、FutureFeedback、头 ParameterRange 四条路径。后一条保留已计算的信用收据与 head adapter 错误；它不是第二种 TemporalCreditError。两轮合计 8 次实际 credit 调用，仍是相同四条有限资格路径，不能视为 8 个独立科学样本。

真实调用顺序为 A3 from_current 冻结来源→直接 new(material.borrowed_inputs())→propose→编码/冷解码。测试在 propose 时没有再次进入 A3 CURRENT，也未进入真实 row/model authority 或 typed journal。每条原记录的 credit_calls_attempted=1；数据往返只读取这条记录。

两轮均在缩减隔离 workspace 中，通过自定义 just recipe 调用 cargo test --offline --locked，并过滤 completion_tests。三项材料测试没有在本轮再次执行；通用 runner 列出的旧 raw fixture pins 也不代表重跑了 raw cold gate。这不是原 monorepo/nextest 或产品部署资格。

两次命令 wall time 约 9.131 s、9.344 s，包含各自编译/命令范围；独立 retained-data 核验约 0.058 s。它们不能用于比较 credit latency 或学习效率；原 attempt 的纳秒值通过完整 typed equality 在运行时保留。

## 最终字节与尚未闭合的能力

最终格式化后的五个变化文件与修订轮次实际测试源码逐字一致，最后 fmt 没有改变它们；fmt 后未另跑测试。四个新增文件及 lib 的 7 行注册共 635 行差分，单文件最大 170 行。原材料、A2 算法、A3 和产品 frame store 都保持其既有字节，依赖锁/workspace/recipe 也未改。

当前编码往返在同一进程内进行。测试通过原对象 Eq 和原 bytes 全等断言保留完整 request、nanos、receipt、error 与候选；这些原 canonical 编码未另外归档为二进制 fixture，artifact 临时目录随后清理。本报告依赖已固定源码、原执行断言和日志，不声称已独立重放每条原编码。

下一阶段仍须把数据 codec 接入真实两帧 Store，保存实际 admitted/completed journal 与 witness；从成功 durable admission 发出一次 live permit，run 再次进入当前源和两类 authority，持久化实际原 attempt，在不确定状态与冷恢复时不恢复计算许可。AdmittedUnknown 不能推断历史调用数为 0。

REVIEW_RESULT.json 保存全部 pin、计数、修正范围和未覆盖项；CHECK.py 与 REFERENCE_INPUTS.json 保留可复核程序、直接 Git 父对象/原日志和独立读回 pins。没有依据将本 completion 切片扩大为真实用户来源授权、候选发布、selection/adoption、下一 run 消费或 RSI 已闭合。

## 文字勘误与原核验来源

本版仅更正 JSON limitations 及 CHECK 模板的一句文字：明确两条错误结果分别是 credit FutureFeedback 与 head ParameterRange。所有核验计数、结论、文件 pin、运行时间及原输入数据均未重新测量或改变；原 Rust/credit/fit/native 与独立 CHECK 都未重跑。更新后的 CHECK 只同步未来输出模板。

原核验 job 为 `1a296ae48ce-d253-213c`，其原 RESULT SHA256 为 `627d556f3886f61860cda1b1940e4ecb271c26bcb2d8eb1f78b8cd5eab586cd7`，原 CHECK SHA256 为 `944e582338ebb062167b1ec124dbd21bb891bb531646fef32ebe4d6edd038464`。EDITORIAL_CORRECTION.json 保存原 Git 对象、修改前后完整 pin 与数值字段完全不变的检查。原两个文件仍保留，此文字修订不冒称一次新的核验执行。
