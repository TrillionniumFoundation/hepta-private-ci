# Backend、usage、reset 审计

# Backend client：状态、响应体错误与费用事实

固定 85f 全文 1–1188 行（含本文件测试定义），当前适用性另绑定 250f66a536c56451760de32e0323c76afc2dc960；两份原字完全相同。没有调用任何 endpoint、发送邮件或运行测试。

## 真实职责

Client 由既有 HttpClientFactory 取得 Backend API 路由池，保留路由级 Cloudflare cookie 支持、auth provider、User-Agent、account id 和 FedRAMP 头。Debug 对 auth 使用脱敏表示。base URL 的路径样式分支决定 backend-api 与普通 API 的 endpoint 形状；当前审阅没有把 URL 文本或 auth 类型等同于真实认证成功。

usage、任务、credits/reset 等公开方法最终进入 exec_request 或 exec_request_detailed。RequestError 的真实枚举只有 Other（保留 anyhow cause）与 UnexpectedStatus（HTTP 状态与响应体）。JSON 解码失败是 decode_json 生成的 anyhow 错误消息，内容包含 URL/content-type/body；不存在 Decode 枚举变体。get_rate_limits 的第一个快照来自转换器无条件先加入的 codex 项；在这个实际来源下没有证据把 snapshots[0] 记作空向量缺陷。

## 具体 P1：响应体读取失败被吞掉

第 266、287 行都是 res.text().await.unwrap_or_default()。HTTP response 已取得后若 body read 失败，真实错误被替换为空 String，两个 helper 仍继续状态或 JSON 逻辑。成功 HTTP 状态的 JSON 方法因此可以报告空内容 Decode 而丢失 body transport 原因；send_add_credits_nudge_email（346–357 行）不消费响应体内容，故 2xx + body read error 的源码路径会返回 Ok。非 2xx 仍保留状态，但 body read 原因同样丢失。这是固定代码可达行为，不是已运行网络故障或已发生邮件效果的证据。

最小闭合方向是保留实际 body error，同时保留状态区分的调用合同；必须先审 RequestError 的全部匹配 caller，不能以一处 map_err 悄悄改变现有 status-based 重试。回归应通过本地受控 HTTP 响应故意截断 Content-Length，调用真正公开 Client 方法并证明旧版误接受或丢原因、后继保留错误。当前未写入候选，也未运行该回归。

## 成本与限制

usage 返回的是 backend 声明的 token、credits、USD 或估计字段。Client 不核实际计算时钟、不预扣统一工作账户、不组装联合输出 law，也不把费用放进 NDU backup。helper 中未声明独立 body byte cap 或 timeout；不能据此推断路由池和每个上游 caller 都没有限制。rate-limit 转换保留缺值、计划未知值与分钟换算；附加限额不被当作 credits 的同义项。

本文件 include/外置测试文件、生成 OpenAPI models 没有由本次读取自动获得全文信用。


# Rate-limit reset HTTP client

固定 85f 全文 1–115 行。query usage、reset details 与 consume reset 通过 Client 的真实路径样式构造 endpoint。consume POST 保留传入的 redeem_request_id 和可选 credit_id，没有内部生成新键或循环重新提交。

这是可能改变 backend credit 状态的真实 API 入口，不是只读 UI 模型；本次仅审源，0 请求。网络 timeout / 取消不证明服务端没有完成消费。上游固定 key 的重试语义必须保持，不能把未知结果自动变成可换键重试。

当前文件没有自身 timeout，app-server 的调用者分别提供 5 秒 details、10 秒 consume 范围；底层 exec_request_detailed 的 body error 吞掉问题另见 notes/01.md。该文件只是费用查询/消费接口，不提供物理 NDU 成本标定。外置 rate_limit_resets_tests.rs 未在本次全文读取。


# Backend-client 公共导出层

固定 85f 全文 1–36 行。lib.rs 公开 Client、RequestError、thread/turn usage、rate-limit/reset 与任务类型，模块边界说明 TUI 和 app-server 使用同一 backend client，而非各自计算金额。

这里只做导出，没有 controller、条件 law、NDU 风险、账户预收费或计算时钟。导出一个生成类型不表示其生成文件已被全文审阅；本次新信用仅限该 36 行文件。


# Backend-client 手写类型与反序列化

固定 85f 全文 1–634 行（含本文件测试定义）。生成 OpenAPI types 的 re-export 与手写适配层区分保留。

AccountsCheckResponse 支持 list/map 两种来源；map 按 account_ordering 提取条目，条目仍需内层 account id，未列入排序的项不会自动被当作有序已验证账户。TaskDetails 的 optional turns、null siblings 到空集合、diff 优先级及 text 内容类型过滤是显示/协议转换，不是自然媒体字节解码。

TokenUsageProfile 和每日桶表示汇总 token、峰值、streak、最长 turn 秒数等 backend 统计；它们不是某个候选控制动作的逐调用物理成本。reset code/status 枚举保留未知值分支；缺少 settings bool 的默认值是协议约定，不是费用已被核准。

测试内 include_str fixtures 与外部生成模型未在本次读取，不能把测试定义或 re-export 计作 fixture 全文/实际测试通过。


# TUI thread usage 渲染

固定 85f 全文 1–336 行。ThreadUsageEstimate 通过共享锁进入渲染，标签空间用原子标志协调。当前职责是呈现异步 backend 估计，不是事务账本。

按模型/推理强度/速度分组，负 credit 组被跳过，合计使用饱和运算；百分比用 i128 中间值四舍五入。token 组任一缺失会经 try_fold 使总值缺失，没有把未知字段静默补成零。credits 的负值被显示为零，负 USD 隐藏；microusd 根据量级选择精度并带近似标识。这些 UI 规则不能替代完整原始金额或 NDU 真实成本。

共享锁 expect 的 panic 语义保留，但本次没有具体 poison 来源证明；不把理论上可 panic 自动报告为新生产事故。外置 tests 未读取/运行。


# TUI token usage 的计数口径

固定 85f 全文 1–89 行。区分输入、缓存输入、输出和 reasoning tokens；blended total 及 context remaining 是显示计算，不是美元账单或 NDU clock。固定 context baseline 12,000 属于该显示约定。

存在原始 i64 减法/加法后再 max 的计算；仅凭类型可构造极端溢出并不足以证明真实上游正常域可达。本次没有完整核实 token 源的数值域，也没有核当前 main 该文件，因此将其列为需 caller-domain 证据的范围限制，不新增已确认 P1。

百分比的 f64 换算与 clamp 不能当实数包围或物理预算证书。0 测试执行。


# App-server reset caller：认证、timeout 与同键边界

固定 85f 全文 1–171 行。入口要求非空请求键及可选 credit id，并先检查 auth.uses_codex_backend。details 请求有 5 秒 timeout，失败/超时/不认识字段可走原 usage fallback；consume 默认 10 秒，debug 测试环境变量只影响既有测试超时路径。

传入 idempotency key 原字传给 backend，没有因 timeout 换键。未知 reset type/status 映射 Unknown；RFC3339 无效时间会使该 details 解析失败，而不是伪造日期。TUI 前批已审 retry 复用同一个 pending key，两层边界相接。

timeout 只表示本地等待结束，不证明 backend 消费没有发生。HTTP body error 被底层 helper 替换为空的影响另见 notes/01.md；本层不会恢复已丢失的错误对象。该入口处理购买/额度 API，不产生 NDU actor 的联合 law 或完整费用/时间约束。0 实际 API 调用。


# Turn-cost worker：完整保存源复核（0 新 canonical 信用）

原路径 codex-rs/app-server/src/turn_cost_worker.rs，Git 08c9b82bf0f5229de1b487d83d2982132e32a329，17494 B / SHA256 3931f22cdc9af3c665bb43349161e0ccdbdc2707b00a6f1cc4104c94c3285b2c。本次全文 1–498 行；先前末段输出截断已在冻结前改回 partial，并分 331–415、416–498 重新实际阅读。该路径不在父 remaining2293 内，复读不计新增。

## 实际来源与生命周期

仅符合 OTLP HTTP/GRPC exporter、provider 和 auth 前件时创建 worker。OpenAI API key 路线取当前 auth 和 provider headers；自定义 provider 使用其真实 base URL/auth 构造 analytics/codex/turn-costs。它依赖 backend 返回金额，不是从 token 数推造实际费率。

观察 channel 容量 16384；tracked turns 上限 4096；单次查询最多100项；15秒 request timeout；150秒 polling interval；连续5次未成功后 warn 并删除。observe_turn 的 try_send 结果被忽略，跟踪到顶的新 Started 也不纳入；这些是明确 loss/best-effort 边界。Running entries 不进入已完成成本查询；RawResponseCompleted 累加 expected response count，完成/中断改变状态。

只有 Priced、存在 total_usd 与 response/event count、数量不少于已观察 response count 时才 record_turn_cost；移除条目发生在 telemetry 调用前。模型字段可更新 telemetry model，Interrupted 单独传入。缺项/Pending/请求错误/timeout 都进入有限 retry，不能称每个 turn 都有最终费用。

关闭通过 cancellation token；worker 的 Drop 不代表 await/join 已完成。初始 probe 与内部 poll request 被 await，主 select 的 shutdown 不会自动中断所有内层等待。auth change 会清空记录并排空观察队列后重新 probe。401/403、429、其它4xx 的启用/重试/禁用分支分开保留。

## 对统一 NDU 的可复用范围

可以复用真实 provider/auth、turn id、response-count、Priced/USD 与 interrupted 元数据路径；若要以此支持全局 NDU 费用，需要另有完整记录/丢失处理、物理时间和逐动作收费合同。当前源码并不提供这种保证。0 endpoint、0模型、0 Rust 测试。
