# C3-1：神经微批 FinalUse 的 typed Unix 客户端

本补丁关闭一个具体装配断点：原 Unix issuer 客户端只能请求
`runtime.codex.turn_start`，现有神经微批 worker 的 destination 却是
`neuron.microbatch.worker.v1`。新客户端接受真实 `NeuronMicrobatchPlanV1`，
以独立 operation 请求完整 plan binding，再将未消费的签名提案交给原 worker。
它不安装 issuer 服务，不签发 grant，也不改变普通 daemon 的默认配置。

基底为 C1 #8220：`c54a7787103a01af897c686005d5b313951b710d`；
`codex-rs` tree 为 `ac56ef43eee0d787d55b220da69555accb68164f`。
这是已发布 C1 上的独立补丁，不包含后续 C2 artifact 注册或 C4 真实 CPU observer。

**实际完整 crate 编译后的限定验收：v2 为 15/15，通过 8 项新用例、6 项原单元用例、
1 项原进程用例；零重试，范围外 133 项未运行。** 原 `just fix`、`just fmt`、
`just fmt --check` 随后均 exit 0。首轮 v1 的 8 通过、6 失败及自动重试原件完整保留，
不会计入 v2 的通过数。

## 生产路径与信任输入

`UnixNeuronFinalUseAuthorizerV1` 的配置只含验证 key ring 和 epoch 窗口，没有签名 seed。
`open` 读取原受保护配置，`from_config` 调用既有
`FinalUseAuthority::open_state_dir_with_issuer_keys`，显式接收宿主的
`AuthorityClock` 和外部 `AuthorityFrontierStore<FinalUseFrontier>`。
Linux 进程 pin 是新配置的必填项；原 socket 权限、peer UID、进程起始身份、
有界帧、期限及交换前后 executable/cgroup/boot/start-time 检查继续实际执行。

新 `new_worker` 将同一个 authority 实例交给现有 `NeuronMicrobatchWorkerV1`。
`request_grant` 检查 schema、单一 outcome 与完整 binding，并向这个 owner 同步
pinned endpoint 的撤回头。返回值仍是未消费提案：签名、实时期限、epoch、重放、
唯一 nonce claim、最终 effect fence、dispatch intent 和 terminal metric 均由原 worker 处理。
没有新增 receipt 签发回调、模型 backend 或平行账本。

```rust
// API 顺序示意；各输入须来自实际宿主 owner，不是部署配置或自授授权。
let client = UnixNeuronFinalUseAuthorizerV1::open(&config_path, clock, frontier)?;
let mut worker = client.new_worker(worker_id, generation, scope_digest, metrics)?;
let signed = client.request_grant(&plan).await?;
let execution = reconstruction.execute_authorized(
    &mut worker, now_unix_ms, &plan, &signed, resources,
)?;
```

旧 turn/start 公开配置、wire shape 与旧构造的语义保留。共用 transport 的提取仅以私有 enum
区分两个固定 operation，调用者不能传入任意字符串，也没有超时后的 operation 降级或自动重试。
原 transport 的机械核对记录在原件中的 `audit/TRANSPORT_EXTRACTION_REVIEW.json`。

## 为什么首轮失败，以及第二轮改了什么

v1 将受控 issuer 放在当前 libtest 进程中。实际 peer executable 为 498,054,328 字节，
原进程身份检查会真实读取它；包含两次 pin 的请求耗尽原 10 秒预算，导致 6 项新用例失败。
5 秒无响应案例也在完整请求前耗尽预算，不能作为正确的超时路径证据。
nextest 原默认策略使这 6 项各重试一次，仍失败。完整命令用时 133.502 秒。

v2 只给既有 `test_final_use_issuer` 增加私有、无签名能力的字节 relay fixture，
并把它加入 Bazel 的测试运行资料。真实被 pin 的 Unix peer 是这个 629,144 字节的小进程；
受控测试 task 仍负责响应与测试签名。这个配置验证真实 peer pin/transport，
**不证明签名密钥由独立生产服务保管**。
生产三个文件、10 秒正常期限、5 秒无响应期限和双 pin 算法在 v1 与 v2 间逐字未变。
为保护既有 fixture 模式，v2 范围加入原 `final_use_process` 一项，并显式禁止重试。

```text
just test -p codex-hepta-infer-worker-host --lib --test final_use_process -E 'test(final_use_authorizer::) | test(linux_connected_peer_is_bound_before_and_after_grant_exchange)' --test-threads 2 --retries 0 --success-output immediate
```

| 新用例 | 验证的实际行为 |
|---|---|
| exact_neuron_operation_reaches_original_worker_once | 新 operation 和完整 binding；请求后 nonce 为 0；原 worker 唯一 claim 后真实成功 receipt、精确 Q24 数值、terminal sequence 2；冷重开拒绝重放。 |
| mismatched_grant_binding_rejected_without_claim_or_intent | subject、destination、request、scope、payload 五个字段逐项不匹配时拒绝；无 nonce、intent 或模型调用。 |
| revoked_expired_or_forged_grant_never_dispatches | 实际原 worker 分别以撤回、实时期限、签名错误拒绝。 |
| denial_advances_same_owner_and_stale_head_is_rejected | denial 推进同一 owner 的撤回头，已建 worker 拒绝旧 grant，旧 head 不能回退。 |
| malformed_or_oversized_response_never_dispatches | schema、互斥 outcome、帧上限、JSON 解析错误均拒绝且无执行。 |
| timeout_does_not_fallback_or_claim | issuer 已收到完整请求，随后观测超时 EOF；100 毫秒观察窗无第二连接；无 claim/intent。 |
| strong_trust_uses_provided_clock_and_frontier | 不可用 clock 阻止创建本地 authority；真实 retained FileFrontier 不匹配被拒绝。 |
| pinned_process_mismatch_rejects_before_request | 错误 executable 身份在发送请求前拒绝；issuer 观察 EOF，模型与 WAL 不变。 |

## 实际数值、耗时与恢复范围

正例使用 C1 原 5 维 diagonal reconstruction：`drive=x`，`prediction=diag(w)x`，
实际 Q24 运算和原 feature verifier 均执行。v2 新用例一共完成 1 次成功重建，所有输出
仍为 `DENY_ALL`。这不是任意 PRED/CTRL head，不是训练实验，也不是把 1024D embedding
截断到另一个域。observer 的 runtime/RSS/calibration 输入仍是受控 fixture。

v2 命令用时 25.312 秒，其中 nextest 阶段 5.472 秒。记录了 18 次完整
`request_grant` 调用的时间，而不只 socket 交换时间：15 次走到交换后 pin 的路径为
16.820–22.526 毫秒；错误 pin 提前拒绝为 8.608 毫秒；超大帧提前拒绝为 8.202 毫秒；
5 秒无响应路径为 5001.170 毫秒。初始 peer 身份 capture 的 17 条时间记录另列原件。
这些是共享宿主、CPU 配额 200% 下的受控观察，不能作为生产 SLO 或吞吐基准。

冷重开在同一个测试进程中重新创建本地 claim-store、metrics writer 与 model handles，
保留外部 clock/frontier owner，确实重读原 nonce/WAL 并拒绝重放。
它不等于机器重启、独立密钥保管或对抗整个宿主共同回滚。

`just fix` 用时 12.116 秒，只将测试日志的一处 `|e| e.to_string()` 改为方法引用；
生产源码未变。随后原 formatter 用时 0.359 秒，检查用时 0.291 秒，均成功。
实际使用官方 DotSlash 0.5.9 及原仓库锁定的 buildifier；工具 SHA 与下载元数据保留。
无 Rust 依赖变化；没有执行 Bazel 测试。按原 AGENTS 顺序，fix/fmt 后未重跑行为测试。

## 可复核原件

`SOURCE_MANIFEST.json` 绑定 8 份最终源码、两个冻结 payload、测试前后和 formatter 前后摘要。
`VALIDATION.json` 分列两轮结果、测试名、命令、请求时间、实际 ELF 与工具身份。
`ORIGINALS_MANIFEST.json` 对 `evidence/originals.tar.gz` 的每个成员给出长度与 SHA256。
归档包含完整 stdout/stderr、JUnit、实际 command records、runtime 终态、计划、源码、
原编排脚本和差异；仅含相对路径的普通文件。先验证成员摘要，再解包到独立目录。
远端实际 ELF 已独立复制并核摘要；大二进制与第三方工具 binary 不作为 Git 原件上传。

先前 transport/assembly 审计文档在归档中作为执行前记录保留；其中同进程 issuer
描述对应 v1，最终 v2 的真实边界以本 README 和冻结源码为准。
审阅 commits 分开 transport 提取、typed client、fixture、行为验收与证据；
中间 commit 是审阅单元，没有分别宣称编译或测试通过。

## 仍开放的普通宿主装配

独立 microbatch issuer policy/socket 服务尚未安装。已有 signer、approver、revocation signer
工具不等于该服务：issuer 必须从自己的授权上下文核对 task、scope、reservation、
current NDU 与模型身份，不能看到 digest 就签发。这个补丁没有自授 grant。

`HostAnchoredAuthorityClockV1` 依赖可信 OS 初始时间与单调时钟，并消费独立保留的 floor。
`FileAuthorityFrontierStoreV1` 必须在本地 authority 的回滚域之外；分开目录、fsync、
trait 对象或本测试的临时目录不构成独立 custody 证明。当前撤回头信任 pinned endpoint，
没有新增独立 approver/distributor feed 验证。

交换失败不证明外部没有签发；客户端不自动重试。已 claim 后不确定的效果继续走原 owner
对账，不能退还 nonce 或另建 journal。C2 的 CURRENT/selection/withdrawal、C4 的真实观测、
普通 `NeuronInferenceControlPort` 注册与 Agentd host/input-provider composition 均为独立边界。
本补丁没有触碰暂停的 EVAL seal/subject，也不把限定验收称作 production 全接通或 RSI 收益。
