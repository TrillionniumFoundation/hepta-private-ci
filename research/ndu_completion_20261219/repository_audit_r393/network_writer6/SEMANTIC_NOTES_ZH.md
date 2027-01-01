# codex-rs/execpolicy/src/amend.rs

全文范围 1–337（包含文件内六个测试定义）。固定85f的 e25fd1bd91440fb349e3979151aba62eb5c16ed8 / 11119 B 与保存的 ef53 原文同字；本轮才进入 canonical 增量。

- 14–61 是原 typed AmendError：空前缀、非法网络字段，以及目录/open/lock/seek/read/write 分别保留 path 与 io::Error。PolicyMetadata 是当前枚举中的既有成员；本文件未调用它，不能把枚举存在当作 metadata 检查已执行。
- blocking_append_allow_prefix_rule（65–81）先拒空，再对每个 token 做 JSON 字符串编码，构造完整 prefix_rule 行。网络版本（85–125）通过原 normalize_network_rule_host，拒空 justification，明确 Allow/Prompt/Forbidden→allow/prompt/deny 后编码字段。
- append_rule_line（127–145）只创建直接父目录；AlreadyExists 转交后面的打开过程。append_locked_line（147–192）使用真实 create/read/append 文件、File::lock、从头读 String、完整行去重、必要的前置 LF 和新行追加。
- 文件锁覆盖读取与追加；它没有覆盖原 core caller 中的后续 policy.store，也没有 fsync。整个现有文件读入 String，没有此文件内的长度 cap；没有已核的最大历史合同，故不自行加限长或声称整个 policy storage 有界。
- 六个既有测试定义分别覆盖创建、已有行追加、缺 LF、网络 host 规范化、混合规则和 wildcard 拒绝。本轮不执行，不能作为 PASS。

最小已封闭合：core 的调用者取消可能留下文件更新但跳过内存发布，独立 SOURCE_ONLY packet 3e505f6576953afde34d59667d91b746ddfdd58f 将原 owned permit、原 append 与内存 store 放入同一 worker。本 writer 不改；仍无跨进程/跨崩溃事务保证。

# codex-rs/network-proxy/src/attribution.rs

全文 1–143，45c9d9a6ce4f33ab20e38d2a6b5c6d161825ae1a / 4608 B。它是 http_proxy_service 最外层的实际连接归属器，不是模型 encoder。

- 固定 preface magic、128-byte token 最大值与 3-second frame timeout 定义于16–18。写方 write_attribution_frame（123–139）在写任何字节前拒空/超长，以 u16 big-endian 发长度，再完整写 token；三次 write_all 逐项保留 io::Error。并未承诺跨三次写的原子性。
- read_attribution_token（74–119）先 peek 一字节。EOF 是 UnexpectedEof；非 magic 首字节不消费，返回 None，保留普通 HTTP 输入；magic 开始则在 timeout 内检查完整 magic、非零/≤128 长度，之后才分配 token Vec，并要求 UTF-8。
- 3 秒范围从识别 magic 首字节后开始，不含74–81的首次 peek。只能据此说带前缀帧的后半读有期限；不能说所有空闲连接或 listener 生命周期已有3秒硬界。本文件没有整个 listener 并发上限，必须另读框架/owner后才能判定资源缺陷，未把此局部边界直接升级为生产泄漏。
- serve（48–70）对显式 token 使用 state.for_execution_token；未知 token 真实 PermissionDenied。没有 token 则 clone 原 state。若状态已有 environment_id 且不同于期望，拒绝；已有状态 environment_id=None 不在该分支拒绝。随后将选定 state 写入实际 TcpStream extensions 再调用 inner。
- 本层是已配置内部 bridge 的功能归属合同；没有新增授权、密码算法或密码弱点分析。完整 registry/token 生命周期的实现不在本六文件中，不据单个标记声称调用者得到所有权。

source-only、测试未执行；外置 attribution_tests.rs 未在本包补读，0额外测试信用。

# codex-rs/network-proxy/src/http_proxy.rs

全文 1–1854，e9f39859710b9abef033dd0f7a143f9ec696a7e1 / 69512 B。六个连续读取区间覆盖 EOF，含1211后的全部内联测试。

## 实际入口与取消

run_http_proxy 绑定、run_http_proxy_with_std_listener 转换已有listener，最后 serve http_proxy_service。服务选择 HTTP/1；CONNECT UpgradeLayer 的接纳调用 http_connect_accept，升级后调用 http_connect_proxy，普通请求走 http_plain_proxy，外层由 BindConnectionAttribution 包住。升级复制的是 state/target/mode/mitm state，源码明确避开引用 inbound IO 的 wrapper，不能把 Extensions 统拷贝冒称无环。

CONNECT 223–415 与 plain 566–958 都真正 await evaluate_host_policy。267–285、771–789 各建一个 disconnect metadata并包装实际 future。时间点取入口开始，因此 abandoned-request elapsed 包含包装前开销。该 wrapper在被丢弃时记录时间；服务框架何时丢弃 request future 不是本文件单独证明。

## 执行约束与反证

CONNECT先校enabled、host policy，再取network mode和host interception requirement。Limited或Always必须有interception state，缺失则拒绝。DetectTls交给既有detect函数，随后选择原转发/拦截；本审只记录正常库调用和状态合同，没有分析密码算法。

plain流程先读取method_allowed；Unix socket分支另校enabled、method、平台及明确allowlist。普通目标检查absolute-form URI与Host一致、enabled、host policy、host拦截要求、method guard；全部放行后才可按显式配置注入明文请求凭据，再选择UpstreamClient并剥离hop-by-hop请求头。函数名plain并不意味着所有URI都强制http；测试http_proxy_blocks_absolute_form_https_for_hooked_host明确覆盖absolute-form HTTPS的原限制。

host allow并不直接代表最终连接成功：TargetCheckedTcpConnector仍在后面的上游连接层；interception/method guard还可以拒绝。Unix socket的真实路径权限实现由state方法承担，本文件调用存在不等于该依赖已全文审计。

## 结果与观测

record_blocked 的 Result在各拒绝路径被有意忽略，HTTP拒绝本身继续返回。CONNECT升级后隧道错误记录warn，handler本身返回Infallible Ok，故外层Ok不是隧道转发成功凭证。普通上游错误映射502；状态读取错误映射500。响应头与内容保留明确policy reason/source。

upstream dial/forward.elapsed_ms是特定区段日志，既无完整body字节/质量、也未调用NDU cost ledger。不能把allow审计或日志时间当作模型实际费用/收益law已闭合。

## 既有资格定义

已读全部内联测试：limited-mode拒绝、full allow、environment传递、延迟协议探测、显式plaintext opt-in、hook目标、server-first opaque通道、absolute-form拒绝、Unix socket平台/方法、denylist、Host一致性和hop-by-hop基本清理。没有执行任何测试；外部依赖代码和所有网络协议角落不因此通过。当前六源中未建立新的独立P0/P1；已证的manager取消窗口另包处理。

# codex-rs/network-proxy/src/network_policy.rs

全文 1–1061，0a3ddacd8d655a763775da0fc80290caa30dd08d / 37252 B，含完整cfg(test) collector和测试。

NetworkPolicyRequest（97–148）携带host/port/protocol/environment/client/method/command/hint，new把execution_id与disconnect设None。actual evaluate_host_policy（338–417）从当前state取得execution_id并先host_blocked：
- Allowed直接Allow，不咨询decider。
- 仅NotAllowed才可await可选decider；request clone保留disconnect，缺environment时才补state值，execution_id绑定state。
- 其它明确Blocked reason不交给decider覆盖。
- decider的Deny/Ask强制source=Decider；Ask在类型上仍是NetworkDecision::Deny，只保留decision=Ask。不能把ask当作通道已允许。

domain audit在decision算完后才发；若host_blocked返回Err或future在await中被丢弃，这里不会生成完成事件。非domain guard另走emit_block/allow。observer类型29–48有“立即返回、best effort”契约；260–303是同步调用Fn，没有自己的调度/容量/异常隔离，所以它是调用者责任而非实现强制的非阻塞证明。

tracing事件带metadata和execution.id；NetworkPolicyAuditEvent面向observer的结构则刻意不带tenant/session identity。都记录决定，而不是网络响应成功/完整输出成本。HTTP中更晚的mode/method拒绝可与先前domain Allow并存，scope必须保留，不能把多条decision事件盲当多次任务成功或重复计费。

cfg(test) EventCollector把日志存入本地Vec，仅是测试collector，不能据此诊断production队列无界。测试定义覆盖domain/non-domain、override、execution ID不是原token、ask、metadata与local拒绝；未执行，未把旧测试存在计作本次实际通过。

# codex-rs/network-proxy/src/request_disconnect.rs

全文1–45，b56aa09a87057b7c8a41f88fc5eeadf99203576d /1319 B。

NetworkRequestDisconnect是共享OnceLock<Duration>；elapsed只是读取已记录的时长。track_http_request先pin传入future，再创建HttpRequestGuard。正常await返回后将guard解除；如果wrapper在pending时被丢弃，后创建的guard先析构并set elapsed，然后里面的policy future析构。OnceLock使共享副本最多保存第一次记录。该类型没有CancellationToken、没有主动cancel reviewer接口。

外置request_disconnect_tests.rs完整41行作为support保留（f9ebc3a15e6353465018995fae72e94039fdda68，不在1914 canonical remaining中，新增信用0）。原测试定义一个Drop observer，在真实pending future清理时要求elapsed已出现；另测普通完成不设elapsed。这是已存在源码回归定义，本轮没有运行。

它补足manager取消反例的真实HTTP包装前件，但不证明任何物理断线都会被框架立即转成future drop；也不负责disk/policy事务或NDU费用。

# codex-rs/network-proxy/src/upstream.rs

全文1–298，5da54262e92f651d1d66eb09e958140e1453701a /9626 B。

ProxyConfig::from_env读取明示HTTP/HTTPS/ALL大小写变量；read_proxy_env去空白、解析且只接受HTTP类或省略scheme的proxy，非法值记录warning再尝试下一个。secure优先https→http→all，普通http→all；is_non_public_target时不选env proxy。该判断依赖完整target connector，不能由此推断所有DNS目标都已在本文件验证。没有新增NO_PROXY语义的宣称。

UpstreamClient的direct/from_env等构造统一经过TargetCheckedTcpConnector；macOS unix_socket单独固定UnixConnector。serve依据RequestContext决定target/proxy，把proxy放extensions后调用connector；连接失败保OpaqueError，连接成功再转发HTTP request。response headers成功就返回Response，body仍由返回类型继续消费；日志明确写headers received，不能误记为完整响应体已读或任务成本完成。两个elapsed_ms分别量连接和等响应头，未进入预算/NDU目标。

正常TLS调用使用既有root store、ALPN adapter与原连接库配置；本审仅验证功能接线，不进行密码算法/弱点分析。底层connector/HTTP库的全部timeout/cancellation/header规范不在本包内已证明；外置upstream_tests.rs本轮未补读，0测试实际。

结果：补完HTTP实际出口，支持“策略完成事件≠完整网络结果/费用”的明确边界；没有在该源中找到可直接接入训练cost的现成回调。
