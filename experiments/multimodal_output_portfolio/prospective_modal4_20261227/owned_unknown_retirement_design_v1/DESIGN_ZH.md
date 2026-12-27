# 独占 UNKNOWN 会话的管理终止：仅设计，不是可执行恢复入口

本目录不修改或调用 HeptaRuntime，不提供 SDK 旁路，不创建、解绑、停止或重启远端资源。它把现有合同中的缺口与一个可能的新管理能力的必要条件写清楚，供 root 决定是否值得另立实现任务。GPU V3、旧 metadata UNKNOWN、已发布 release map 和全部原件保持不动。寻找另一个正常可用资源的工作不依赖本设计。

## 现有合同为什么不能直接收口

原 metadata job 是 `63c872ab-21f3-4adf-9469-4df99c05f9e7`，原 key 是 `ndu-colab-encoder-metadata-29c21622-v1`。已保存事件显示一次 dispatch claim 后仅记录 `HTTPError` 类型，随后读取状态失败；没有保存 HTTP 状态码、响应正文、云端退出回执或可靠的终止证明。最近的两个正常只读作业成功，只证明 inspect-key 和原 ledger 读取完成。

| 现有入口 | 源码条件 | 当前结论 |
|---|---|---|
| `Ledger.submit` | 同 endpoint/kernel 的 ACTIVE 含 UNKNOWN | 新作业必须拒绝；不删除或改写 UNKNOWN 绕过 |
| 普通 `Manager._release` | endpoint 上不能存在 ACTIVE/UNKNOWN job | 必须拒绝；不直接调用其后端 unassign |
| `close_unstarted` | 未曾派发，或严格的本地派发前取消证据 | 原 submit_attempts=1，不满足 |
| `stage-inspect` | 原 private_input 合同存在 | 本 metadata job 的 private_inputs 为 null |
| `stage-retire-absent` | 特定 private source/receipt/key 与 absence 合同 | 本 job 不满足；不伪造 private 证明 |

证据来源是 `runtime_hia_colab_encoder_execution_v1/metadata_recovery_v1/RECOVERY_REVIEW.json` 及其 FILE_INDEX。`hepta_colab.py.original` 中 ACTIVE、submit、claim、problem 的语义与 `manage_colab.py.original` 中 `_release` 的顺序是设计基线。原请求与未知执行历史仍然真实存在；状态文件或 IOPUB 不存在不等于“没有执行”。

## 若以后实现，必须是新的显式管理能力

未来接口应是正式 manager 内一个单独的、默认不授权的 owner-scoped 管理操作。它不能扩大普通 release 的接受域，不能将 UNKNOWN 改为 failed/cancelled/succeeded，不能通过伪造旧 private receipt 接入旧入口。这里没有选择命令名或编写可调用 executor，因为现有管理 API 没有满足全部条件的分支。

最小授权对象必须完整固定：account、provision key、notebook allocation identity、endpoint、kernel、server/client session、profile fingerprint、原 ledger 身份、原 job/key/source/payload/runner SHA、管理请求唯一 key、审阅源 SHA、固定预算和用途。仅凭 endpoint 字符串不够，必须防止重新分配或 endpoint 复用。

preflight 必须在同一正式管理锁与原 ledger 的一致性快照下验证：任务真实拥有 runtime 与 kernel，原创建/绑定记录和当前官方 assignment 相符；完整 kernel、session 和 ledger inventory 中没有其它任务或外部会话；只允许授权清单中的一个 metadata UNKNOWN。网络错误、分页不完整、权限失败、schema 不明或新外来活动立即拒绝。仅在旧记录里存在 `owned_runtime=true` 不代表当前仍然独占。

## 派发竞争与终止证据

新能力不能仅写一个管理标记后就声称旧派发被隔离。未来实现必须给出以下两层真实机制并单独审阅：

1. **本地派发隔离。** 管理 intent 的完整内容先 durable，之后所有正式 submit/claim/重连路径对这个具体 allocation 的 fence 一致拒绝；已在途的原 worker 也必须按真实 PID 与 start ticks 匹配并确认停止，或由已实现、可验证的正式机制证明它再也不能提交。现有源码没有这个新 fence，因此本设计不能调用远端终止。
2. **远端不可继续执行。** 通过正式 manager 的明确授权管理动作终止这一个自有 allocation；最多一个 mutation attempt。成功 HTTP 返回本身不等于该 kernel 已终止。需要官方作用域内、完整、身份匹配的最终证明，足以说明原 allocation/kernel 不再执行，并确认没有被新 generation 偷换。若现有 provider 只能给出不完整 inventory，就保持管理 UNKNOWN，不能生成新 binding。

本地 worker 不存在只能排除该本地 worker 继续派发，不能证明云端已停。反过来，旧 kernel 短暂不在一次 inventory 里，也不能证明稍后旧本地 worker 不会重新触发动作。两者与不可重派发的 fence 都要成立。

管理 mutation 超时或返回丢失后，下一动作只能是同一管理 operation 的只读恢复。不能重新发送 unassign，不能换管理 key 重试。所有错误和原始返回先保全；source/normal/控制最终成功需要完整读回，不以某个 marker 的存在替代。

## 状态分离

原 job 的执行状态永远保留 UNKNOWN，除非以后取得它自身的合法执行回执并按原协议 reconcile。管理动作有独立状态：`review_only → fenced → termination_attempted → termination_unknown | termination_verified`。终止成功只允许增加“此时以后不能继续执行”的独立事实，不说明过去是否执行、是否完成、是否产生输出。

只有经审阅的 fence、精确原 worker 停止证明、官方终止与完整 absence/generation 证明、最终管理 normal/原件保全全部成立，才可讨论另一个正常免费会话的创建。新 binding 和 GPU source 是独立版本，旧 ledger、profile、endpoint 和 V3 的 exact identity 不被替换。

## 有界离线验证的范围

`verify_design.py` 只枚举布尔证据门和一次性状态转移，不导入 SDK、不访问网络、不读真实账户/进程/目标、不修改 ledger。它验证两类错误不能被设计自动提升：原观察失败不能形成终止证明；一次 mutation 后任何未知状态不能恢复为再次 mutation 的许可。这个抽象模型不是 manager、provider 或 Linux fence 的实现资格，也不能证明真实证据可取得。

真实实现仍缺：全路径 fence 的可执行集成；legacy in-flight worker 的精确隔离协议；官方 allocation generation/终止证明能力；完整当前独占 inventory；正式授权与审阅后的 normal executor。当前所有实际动作字段都为空。默认 release/SessionBusy 必须继续拒绝，且本目录不能成为放行依据。
