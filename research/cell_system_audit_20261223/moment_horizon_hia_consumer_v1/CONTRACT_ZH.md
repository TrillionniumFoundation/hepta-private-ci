# H12 公开 HIA slot 消费合同 V1：源修订 V2

本片把已资格的有限 h=0/1/2 核接到真实 `HIAAgentService` artifact → context → verify/emit/evaluate → adopt → lease。它是数值 consumer，不新增 Agentd provider/scorer、MEM commit、生产 admission 或 RSI。源码/协议在首次执行前冻结，结果另由真实回执报告。

## 身份

固定 `TrillionniumFoundation/Hepta@ef784f65c50bcc3c72ffffbb715caadcf0f96b44` 已安装的 task-owned editable venv、431 个 compiler/resource 文件及 Python 模块清单。新 service state/context/slot/artifacts 均在本片独占目录，不修改安装源、默认配置和旧科学源。实际接口是公开 Python service；此版本没有 slot CLI/MCP 投影。默认 scalar profile 明确拒绝。非空 `HEPTA_HIA_*` selection 导致停止，不清除或替换。

Core `e4b9fbbba58b89fceced37c6e5f7cf77b3e6699d8af2ce828399d0aeef66226d`；两次公开 emit 必须同时得到原 object `0d875ee884dc93eb86294c812172cb7e42067b9df2785a10066da971da46721a` 和 ELF `4f87c0ba512389bb47a27e964fe6aa74e3e4227a854d6dfa78a81da2dcc4ff09`。不相等就失败，不能转移旧 1,531 案证据或自动重跑全量资格。compiler 是公开 Python direct emitter、self_hosted=false，与旧 H0 B3 分开；GNU ld 只链接，不声称全语言 refinement。

## ABI

`f0(readbuf,mutbuf,mutbuf)->u32`，快照上限 512，长度固定 432/96/0，输出初始 A5。底层 packed u64 高位由真实 public runner 检查；consumer 要求 returned 和 Core 96/0xffffffff，未截分高位不能通过。三个完整 artifact 逐一检查 argument/kind/长度/hash/bytes；readbuf 不变、workspace 空。Core 拒绝要求零写入并 action=None。

成功 12 个 u64 绑定输入 L/h/Q/R/G/p/v/总 mass；分母 `10 L² v (QR)^h`，分子小于 `2^60`，action 是首个最小值。零质量只有形式 HOLD 和零值，host action=None。不实现新的 Python 数值求解器；20 帧取自旧真实 FRAMES/TRACE，按旧序排列。代表文件中 new_native_calls=0 是原设计抽取记录，新计划由本 PROTOCOL 定义。

## 生命周期

consumer 绑定构造进程/线程。合法 worker 在自身线程构造；资格串行并 join，不宣称一般并发。每次 acquire 固定 generation；acquire/invoke/release 前封存 request，后保存原 response/异常。服务异常不能推断未派发。未知操作保留原 lease/状态，并阻止同一 consumer 的下一次调用；不自动重试、换 lease 或补造结果。

host monotonic deadline 在 acquire 前、invoke 前、完整结果交付前检查，只保证交付当前性，不缩短公开 runner 的硬 cap。返回后过期保留完整三缓冲，确认 release 后抛 HorizonExpired，不交付 action。固定注入 clock=[0,0,2]、deadline=1 单独标记，真实耗时仍用未替换时钟。

public lease 没有 TTL；context total budget 不等于 lease expiry；没有 keyed invoke/readback/cancel recovery。本片不人为中断 native 来声称已验证恢复。12 个 response fault 只改真实保存响应的诊断副本，0 service/native 调用，不能称新的 artifact/issuer 证据。关闭数据库不等于释放未知 lease。

## 固定验收与成本

baseline/candidate 是同一 Core，objective=artifact_bytes。独立研究 profile 允许 unchanged、不要求 net benefit，仍保留 admission、behavior identity、encoding 检查。结果只表明**零优化收益下的正确消费**，不改生产 profitability。外部成本未知字段保留 null/incomplete。

固定 native 1 GiB、60,000 ms，context 600,000 ms；VM 10,000,000 ticks、16 MiB heap、256 frames。外层 3,600 秒不放宽内部门槛。预算不足保留首次失败，不自动调参。

| 阶段 | 成功计划数 |
| --- | ---: |
| 两臂各 20 案，warmup=0、repetition=1 | 40 f0 + 40 Core VM |
| serial/cold/worker/两种 expiry | 13 f0 |
| 总原生 entry | 53 |
| public invoke 请求 | 18：13 派发 + 5 admission 拒绝 |
| acquire / confirmed release | 各 15 |
| host/API 拒绝 | 13 |
| 响应副本诊断 | 12，0 新执行 |

batch 返回实际完整 buffer hash，预期 bytes 保留在帧中；不声称 batch 发布逐案原始输出。lease 则确实发布三个 artifact，全部取回。每个 request/reply、emit/encoding/evaluation、lease 状态、partial accounting、安装和 source 前后身份都保留。失败未知总数保持 unknown，不能填计划 53。

## 发布与边界

主仓 adapter 仅依赖 stdlib 和既有 bounded artifact reader，无 research → production 反向依赖，不改 Agentd/worker-host 依赖图。研究 caller 实际使用公开 service。可拆「adapter」「固定协议/运行器」「真实证据」提交，执行前整体冻结。最终执行仓库 just fmt；若改字节则保留 qualified-to-published 差异，不将旧资格冒称重新运行于新字节。

更深 horizon、真实 MEM/action-dependent 模型、production scoring/commit、未知调用恢复仍需独立合同。这里的数值完整性检查不是独立生产执行器认证边界。

## 执行前 V2 修订

V1 在 release 之前检查当前性，finally 中同步 release 的延迟可能让已过期 action 返回。V2 保留 after_result 门，并在 release 确认、内存状态封存与清理之后再次检查 after_release；正常路径该检查后不再进行 service 调用或序列化，才返回。新增一案固定 clock=[0,0,0,2]、deadline=1，实际执行一轮 f0 和 release 后拒绝。总计划增加为 53 f0、40 VM；旧 V1 未执行并完整保留。

两类 HorizonExpired 的 completed_observation.action 均强制为 None，原输出 word、完整三缓冲和数值仍保留。adapter 自身只在内存保留 last_call_json/unresolved_state_json，并封存 source/function/arguments；真正 durable request/response 由本片 RecordedService 写入。它不承诺 adapter 在进程崩溃后自动恢复。
