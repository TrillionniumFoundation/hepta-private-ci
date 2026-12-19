# Worker 数值入口与终态恢复：新增五份正文审计

## 结论与固定范围

本增量固定研究提交 c911cf56783ae461e2ec4093f47adedd97829958，root tree 586e42cf07337bc51c2e6673ab13a70e61a28ea2。新增完整读取五个精确 blob，共 3,231 个 LF 行、129,682 B，并读到其中 28 个既有测试定义；没有运行这些测试。当前 main、后续研究 head、部署环境和科学运行结果均不由此推定。
关键新证据是实际模块接线：model_worker.rs 在 963–973 行将 model_worker_batch.rs 与 model_worker_gated.rs 放在 cfg(test) 下。这两份实现有真实数值运算和校验，但本接线没有把它们编入通常的生产库；不能把它们的规模测试或类型定义当作四模态 learned backend 已上线。
同时，公开 neuron_microbatch 的 signed FinalUse / WAL 入口、native terminal Observer 的 Submit / Query 与原样响应持久化都已有真实实现。本报告把这些已接通部分和仍缺的 producer、成本、decoder 契约分开，不把已存在的 owner 通道说成完全空白。

## 一、新增完整覆盖与去重

| 当前路径（均在 codex-rs/hepta-infer-worker-host/src） | 精确 Git blob | LF 行 / 字节 | 本次阅读 | 既有测试定义 |
| --- | --- | ---: | --- | ---: |
| model_worker_batch.rs | a090a3ad6d0de49d66cdf42e5cb633f798e485d8 | 762 / 30,755 | 1–762 全文 | 11 |
| model_worker_gated.rs | 29b52848170191c3b4d1442471366a0e16eed085 | 1,344 / 56,927 | 1–1344 全文 | 12 |
| native_terminal_observer_wire.rs | fca0482148b41d9d6ed9d580578c7b12312b55d3 | 127 / 5,489 | 1–127 全文 | 0（本文件） |
| native_terminal_observer_transport.rs | df8ca60a751af7112044f2049ff8a23a9eb11884 | 227 / 8,608 | 1–227 全文 | 0（本文件） |
| runtime_codex_quarantine.rs | 24574fff9759680c3ea3a548c2a134131f3a3110 | 771 / 27,903 | 1–771 全文 | 5 |

去重依据为既有 21 账聚合 15e1086d926cf0dd3dff239d85c64ea5f09ea69f，以及其中各原 ledger。五个当前 blob 之前均只有 lexical 记录；gated 另有 main 历史版本 96d1f3fab8c900ec0f84efca03338ab0e62eb303 的全文账，它不等于当前 29b528。这里只新增当前版本覆盖，不据这次版本差异认定回归。
当前 codex-rs 完整目录树原件 7dc5a341aee16db90b8363794422984095c004d5 将这些路径、mode、blob、长度绑定到 tree f80b6f7f36effc689d53d54fce35648529cb561a；目录清点、Git tree 重构、字符串定位均不是语义全文审阅。
原 18 份目标链审计报告 eb097f3ae88bea98ab3576d918400b1de319955e、覆盖账 d69c844c1afa7299096798bd09a46b289d806ece 保留。本增量既不将两个账的范围相加冒称全仓，也不重记原来已全文读过的同 blob。

## 二、数值 batch 的真实入口和边界

实际入口证据：model_worker.rs ddbf4323e9854f54b23316ea242599d04d35ca79 的 953–995 行；lib.rs fcc7792a30203bf81758667513f74167345631d9 的 1–33 行。lib 公开 model_worker 与 neuron_microbatch，但前者的 batch、gated 子模块单独受 cfg(test) 限制；这是编译接线事实，不是从搜索零命中推断。
model_worker_batch 的 NeuronFeatureBatchDriver::run_neuron_features_batch 与 InferenceWorker::run_neuron_features_batch（41–47、74–270）在当前研究路径限制最多 32 项。它先核每项 request / lease / reservation、取消、模型与权重、encoder / 维度、payload 与唯一身份，再按全部已驻留模型、每项独立输入 Vec、双输出缓冲下界做内存准入。
181–201 行只调用一次 backend batch，随后无论成功或错误都释放本批 active slots；backend Err、数量/身份/内存/输出校验失败都会保持 worker fenced。277–296 行再用原 V1 receipt verifier 投影整个结果，不用多次单请求调用假装物理 batch。
这段仍有研究层观测限制：收到 Vec 后的验证错误会返回 Error 并丢弃本次原 Vec 或已构造的前缀观察。它没有 c911 public microbatch 新增的原返回观察槽。由于该入口当前是 cfg(test)，这里记为未来生产移植必须处理的差距，不把它写成当前公开微批修复漏掉的同一个生产分支。

gated 的 GatedHeadCpuDriverV2::compute_parts（182–215）、load_with_budget（224–248）、q24_round_checked / dense_q24（501–524）确实读取已登记的固定张量并执行 checked Q24 运算。gate 乘法和 dense 累加各经过 ties-to-even 舍入；结果越过 ±8 Q24 直接拒绝。它接受预计算 Q24 features，不执行 Transformer 或读取原始四模态媒体。
register_head / catalog_digest_for / load_with_budget 绑定实际 tensor 内容、cell identity、encoder 与 selected catalog；最多 512 维、262,144 参数/head、4,096 heads、512 MiB tensor bytes。这些是本实现的界，不是新 production grant、全 OS RSS 或当前训练模型的 lowering 证明。
V1 compute 传入 cell_id=None，而 shared V2 compute_parts 使用真实请求的 cell_id；不能把前者的 head digest 校验提升为完整 principal dispatch。现源码自己的 qualification 注释和 cfg(test) 接线与该范围一致。

## 三、成本与失败观察的三个不同口径

| 已读位置 | 实际含义 | 对 NDU / Group 成本消费的限制 |
| --- | --- | --- |
| gated 293–337、342–395 的 batch_calls | 整批成功完成后才递增 | 一项算完、后来一项失败时，完成次数仍可为 0；不能推出没发生工作 |
| gated 331–335、389–393 的 latency_micros | 同一整批 wall elapsed 复制给每行 | 不可把各行直接相加当作互不重叠的边际耗时 |
| gated 238–247 的 observed_memory_bytes | 自有参数 tensor 字节 | 不能作为 OS RSS；已有注释明确此限制 |
| public microbatch 303–308、537–549 | CPU/RSS/lock_wait 是外部 Option sample，WAL 数值搭配 measurements_mask | 缺测量的编码槽 0 必须与 mask 一起解释，不能对 NDU 填成真实零成本 |

c911 的 neuron_microbatch.rs 8732ee3eb951ed760876c1227c5eb9f0fcaf7925 已在 execute_admitted（473–572）先保 backend 原 Result，再对错值、backend Err、metrics append Err 留进程内失败观察；只有通过完整输出核及 append ACK 的成功值才返回 NeuronMicrobatchExecutionV1。观察仍非可用 numeric receipt / 权限，elapsed 转换失败保持 None。
该补丁不声称故障观察可跨重启恢复，没返回的 backend 调用、进程崩溃、未知 CPU 或货币成本也不能补零。既有原始错误和 unknown 成本应继续留在当前目标矩阵；新 whole worker-host 门 d1668bc637c0741956684d6a331b5a066343ddd2 仅为此源准备，实际结果尚未知。

## 四、已有生产 signed 微批切点，不需要另造空壳 API

公开且实际可调用的接口在 neuron_microbatch.rs：NeuronMicrobatchBackendV1::execute_batch（253–259）接冻结 snapshot 和完整 ordered heads；run_reference（372–380）只接受显式固定 ReferenceNeuronBatchBackendV1，后者在 270–299 行明示非 learned encoder/head。
run_authorized（384–428）要求独立签名 FinalUse、当前 NDU snapshot / authority epoch、真实时钟与 deadline、revocation fence；它先记录 durable dispatch intent，再进入 execute_admitted，原 WAL 对 unresolved / completed plan 拒绝重派。这个现成边界是以后接实际 learned backend 应复用的位置。
最小可实施的后续源增量需由已准入的不可变权重/数值 profile 构造该 trait 的真实实现，并让同一 frozen snapshot / 完整 head 顺序进入现有 run_authorized。必要输入是实际 producer 输出身份与 words、缺失位、投影/缩放/舍入 profile、选定 head 的完整参数身份，以及本轮目标/clock/budget/上下文。不能只用 caller digest 充当 producer 认证。
算术复用可以抽取 gated 现有 checked kernel，但不能仅删除 cfg(test) 或扩大 pub 来声称完成生产加载；当前两种 trait、身份字段、最大 batch、独立加载与计量接口并不相同。训练导出到该数值 profile 的一致性仍需另核，现成 Python 四臂实验或 16/20 维 head 不自动满足它。
应由真实 owner 的正常 fixture 验证：已准入权重与同 snapshot 只发生一次真实调用；换 head / mask / profile 在原准入处拒绝；后置 metrics 故障保留原返回且重开后不重派；只有完成原验证与 ACK 的数据才进入 Cell / Group。此处是后续实现验收要求，本轮没有新建或执行这些测试。

## 五、终态 Observer 已有真实持久通道

native_app_server.rs 9879a974af05c094450fe4fe3c02335035fd23b1 的 85–110 行实际接入并导出 Observer wire、Unix transport 和 durable learning；不是未用的孤立定义。wire::NativeObserverPayloadV1::binding（38–85）比对 schema、非零摘要、完整 capture payload、physical/boundary、thread/turn、provider、输出 token、原 output 字节摘要与 terminal_observed；Indeterminate physical status 拒绝。
transport::exchange（117–163）把 Submit 与 Query 分开：Query request_json=None；Pending 也包括未知/未找到，不赋予 resubmit。请求与返回绑定同 attempt / digest，原 JSON 字符串保留。Unix transport 另检查受保护路径、socket mode / uid、连接 peer 与 inode 前后，帧有现成上下界；它本身不持 signing key。
核对真实调用者 native_terminal_durable_learning.rs 2521fdb50903c012e2f81e8ea109ec03644fb184 的 331–412：begin_native_capture 成功在 submit 之前；签名响应原字 record_native_capture_response 成功在 CommitNativeTerminal 之前。传输失败保留 pending attempt，响应持久化不确定返回 JournalUnavailable，均不新发一次任务。
同文件 73–145、441–520 的 reconcile 路径只在缺原响应时 Query 原 attempt；已有响应按 exact payload / principal / relation 校验后向原 owner 查询 HistoricalOutcome。解码与本地绑定本身不是密码学授权，最终仍由 learning owner 判断。这里复核了原历史恢复修复的实际消费者，不把历史 ACK 变成当前新执行权。
这些 terminal 字段确实连接原 native output / signed outcome / learning ledger。但本轮已读 wire 承载 output 字符串与其摘要，没有定义四模态原 F32 encoder 输出或实际 image/audio/video decoder tensor 的载体；不能据该通道存在就认定 learned 四模态 decoder 已接入。其余 provider/decoder 需沿各自具体调用者继续核，不推全仓不存在。

## 六、quarantine 验证器与 durable host 的分工

runtime_codex_quarantine 的 QuarantinedEffectV1、SignedQuarantineResolutionV1 与 QuarantineResolutionVerifier::verify（361–412）确实核原 operation/request/dispatch/evidence、epoch、有效期、序列、nonce 与严格签名；成功后更新内存中的 used_nonces / resolution_sequence，frontier（415–434）给出其摘要。
本文件 1–7 行明确要求 host 在视为 committed 前持久化并外部 checkpoint frontier。new 接受由 host 恢复的 sequence/nonces，并没有替 host 读取/写入防回滚存储。本轮只确认该文件与所读调用范围，没有把 default-branch 搜索没找到调用者写成全仓不存在。
因此这份协议不是完整未知成本账，也不是自动恢复 daemon。TerminalObserved、AbandonWithoutReplay、AuthorizeNewOperation 保持各自条件；新 operation 的授权不等于旧 unknown 操作已不存在，更不能把未知历史成本抹成零。后续具体 host consumer 应绑定原 pending/完成事实并原子持久恢复 frontier，再交原 owner，不能用新包装吞掉原不确定性。

## 七、当前可发布结论与未读范围

新增 28 个测试定义覆盖局部 batch 身份/容量/错值、实际 Q24 head、catalog 与 cell 隔离、quarantine 签名/nonce/新 operation 约束。它们的存在不证明本轮执行、真实四模态输入、OS 成本测量、外部 checkpoint crash recovery 或 HIA native lowering；本轮没有修改产品源码或降低任何准入。
本增量未证实一个应立即修改这五份现生产源的独立新错误。可直接推进的是：按现成 public signed microbatch 切点准备实际 producer / 权重 owner 的实现契约，并明确区分 test-only 算术、进程内原返回观察、已落 WAL 的 terminal 响应和外部 quarantine frontier。
仍未在本增量全文审阅真实 provider 的全部图像/音频/视频 decoder、全仓所有 backend impl/callsite、外部 Observer 服务和 host frontier store；先前范围账保留，不能把五文件补读算成全仓逐行完成。默认分支搜索只用于定位，任何纳入结论的当前文件均由 c911 tree 与 exact blob 重新绑定。
随附 83 项纯数据检查核身份、固定路径、完整范围、去重、既有测试定义和实际连接片段；它们不是模型或 Rust 测试。文本函数索引曾有一次 reader 正则语法错误、在派发任何工具前终止，已原样记录后改用普通字符串选择；未影响任何 candidate 或 source。实际 H、AST、import、编译、测试、fmt、ref 均未调用。
