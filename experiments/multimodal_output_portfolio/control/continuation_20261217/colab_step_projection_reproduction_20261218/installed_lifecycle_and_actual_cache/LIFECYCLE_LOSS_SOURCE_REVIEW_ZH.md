# Colab：科学终态已保留、原数据尚未收齐的生命周期审计

本稿只读既有安装源码与 ROOT 的实际事件报告，没有调用 H 或再次启动科学/collector。当前问题是原 job 的数据持久化和回收，不是第三次复现。

## 当前事实的范围

ROOT 报告同一新 reproduction 的 provider job 为 a21fb569-6f02-4442-bbbf-7edd99090b06。inspect-v5 的原 stdout 8629 B 给出 REMOTE_TERMINAL、compute_succeeded=true、cloud_execution_stopped=true、原 source/payload/kernel/session 绑定和 21 项 manifest，合计 529038631 B。随后唯一普通 collect-v2 原 job 1a288c4e821-774e-505a 实际 exit 2，stdout 原文错误码 COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS；源身份和两个路径各 308028084224 B 的可用空间预检通过。

本审已独立读取这份原 stdout，SHA256 81499b4b24eb4aff29a2f483168e74e1347572844fe9b582a42c5beb59a467c4；collect 失败和 CAS 目录列表仍为 ROOT 的实际观察。随后又独立读到 ROOT 保存的正常 inspect-key 原 stdout 7068 B，以及完整 449 B CAS 日志正文并核全 SHA，详见下文。终态和 manifest 证明当时的执行结果及声明身份，不能据此证明 19 个数据文件已经持久存于 ROG。错误码表示该 fetch/read 路线不能再取得固定 runtime；未凭此断言是谁何时释放、runtime 是否在 latest inspect 时仍存活，或本地不存在任何部分原件。

## 已实际复核的 router 顺序

来源是 installed base 原 115383 B / SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9（Git 7b440647992d6a19747b72552a3be602a9542584），本次重读 execute、observe、collect、release、retained-output、effect 与原身份恢复分支，未声称全模块审计。

1. execute 以 normal manage create/bind、run submit/run 各个 effect 推进；run 的调用 timeout 是 intent.timeout+120。超时会保存原 effect=unknown，并继续普通 observe；没有再次执行同一未知科学 effect。
2. base.observe 直接保存 adapter status 的 terminal 和 artifacts size/SHA。其下游 adapter._refresh 另有自动缓存全部 payload 的逻辑，不能把 base 的 metadata 逻辑概括为整条路线没有自动缓存。collect 使用 prefer_retained_colab=True，可先读 adapter local status。
3. collect 先处理同一 record，若已有 outputs 则进入 retained-output 检查；否则取得 REMOTE_TERMINAL 后先 read stdout/stderr，再按冻结 intent 的名字逐件 fetch。当前名字排序使 step_projection_00.zip 至 step_projection_16.zip 先于两个 JSON。
4. 逐件 target bytes/size/SHA 与原 manifest 核对完成后，才一次写 record.outputs 和 artifacts_verified_and_retained 事件。
5. 随后才调用 release_after_colab_collection，要求正常 ownership 和原 provision_key，再 normal manage release/reconcile。只有 release.phase=released 才 finish_collection 并写最终 router-receipt.json。RELEASE_PENDING 与数据持久化是两个事实。
6. 正常 inspect/collect 还调用 reservation_retirement.evidence_for。现已全文读实际 5717 B 原件并核固定 SHA：已 run 的 Colab record 必须已有 truthy outputs、原 terminal/stopped/job/endpoint，才调用正常 manage inventory 并复核 retained outputs。该原件没有 release/create/kill 或缺件 fetch。当前缺 outputs 的失收不能由此 retirement 分支解释；外部释放来源仍未确定。

因此，已读 base 不支持“它先主动 release，再开始下载”的结论。实际 adapter 先保存 terminal/manifest，再尝试完整缓存；缓存失败不撤销 terminal。已缓存的原件可以离线取回，尚未缓存的原件仍依赖云内固定 runtime。下文给出这一实际代码机制；没有据此确定 runtime 释放主体、时间或完整因果链。

## 已读 remote runner 的持久化范围

实际 runner 原 11401 B / SHA256 e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7（Git c0f712d8144b0636fa3924c79a3f211635e5d627）：

- 等 child/process group 停止后，哈希云内 stdout/stderr 和声明文件。
- 将 artifacts.json 及 status.json fsync/atomic replace 到该云 job owned root。
- terminal stdout 只打印 identity/state/stopped 摘要；没有将 529 MB payload 写回 ROG CAS、对象存储或 Git 的分支。
- cloud_execution_stopped 指科学进程组停止；它不等于云 runtime 已释放，也不承诺 runtime 文件的保留时长。

所以 terminal/manifest 元数据和云 runtime 里的 artifact 内容有不同持久化范围，必须分开验收。

## 已读实际 dispatcher、release-map 与普通 adapter

shell 1026 B / 17 行（SHA 86ed8ff29df8c3362ec6fd9f014032675d672e7259a9ce9987a55bcd0c8b61c8）、dispatcher 25558 B / 522 行（SHA 6c94197c4da9211201fbbac3a748804eb37619f7ddf24c475230bc1d95cc4800）和 retirement 5717 B / 111 行（SHA 18d13c75f9cc3b99457fec040307bc0b9244408769ee8136964d93edb54b4b67）均已全文读并核字节。shell 使用固定哈希 system Python；run/status/read/fetch 按原 ledger.runner_sha256 选保留 release，manage 才选独立 control。

实际 release-map 原件为 12509 B，SHA256 06355595dff88ab93378bdbd224bcd99494ac5a5bfa7a931c575f5ae10172f96，完整 binary 原件已核。current 是 research-30ec7cd-20261130；research、v4、v7 的 hepta_colab.py 同 SHA。不能用 current 替代已有作业的原 runner 身份。

已全文读 research 的 account_launcher.py（9050 B / 185 行，SHA 55a3cc7a5dced8da73b6047b360d0aafe45b3eb4add5784b2191eb54fc6478ce）和 hepta_colab.py（48719 B / 1021 行，SHA df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e）。此前只依据 map 和当前默认静态来源；现在原 key 的正常 inspect 返回已把实际 runner 唯一绑定到 research-30ec7cd-20261130 这套 release。没有从普通 router receipt 编造 runner 字段，没有直接读取 accounts.json 或 DB。

普通 inspect-key 使用 mode=ro/query_only，在构造 Engine/云 Provider 前分派。原 H job 1a288d99953-774e-512a 后续只被观察，未重新启动；实际 succeeded/exit 0，output_complete/output_durable=true、stdout7068B/eof。其原 stdout SHA256 为 9d5d19e09bd484574946404ae84e5442e2915bdb02dacdaa4dd6ab3b4346cb5e；本审核 H 原 bytes_hex、text、单独保存的原 stdout 完全一致。

原 request.runner_sha256=e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7，runner_matches_current=true。这是 remote_runner.py 的身份，不能混同 adapter 的 df65… SHA。与实际 release-map 对照唯一匹配 research-30ec7cd-20261130，其文件表正好绑定上述已全文读 launcher/adapter。原 job/source/payload 和21项 size/SHA与之前 router metadata 逐项一致，submit_attempts实际为1；读取没有新发科学执行。

### 自动缓存与保留终态

Engine._refresh 先核原 status/manifest 并 ledger.reconcile 落 terminal；随后遍历 manifest entries，逐项 _verified_bytes 写正常 CAS。每件缓存失败只记录 artifact_cache_failed，不撤销已保留终态。run 返回前和 status(refresh=True) 都可进入此逻辑；整批缓存没有独立总 deadline。

base 的 run timeout=intent.timeout+120 包含 provider.execute 结束后的自动缓存尾部。单个 contents 请求显式 timeout=(10,30)，不是整批约529MB缓存的 wall 保证。因此 terminal 已落库、run 后续超时并不矛盾；但没有实际逐项 cache 事件，不能声称已证明本次所有耗时原因。

Engine.status 在云 Provider 初始化失败后仍返回原 terminal，另带 cloud_observation='retained' 和 refresh_error。Ledger.problem 不改 terminal 的旧 error_code/updated_at。base.safe_receipt 恰好过滤掉这两个 freshness 字段，而 observe_locked 按 succeeded/stopped 判 REMOTE_TERMINAL。故 router inspect 的成功终态和 error_code=null 不证明云仍在线。

原 stdout 的 router updated_at 为 10:44:47.990765 UTC；adapter observation.updated_at=1797585884.0601885，即09:24:44.060189 UTC，约80分钟之差。run effect 09:19:06→09:31:06超时。21项总529038631B中 stdout449B/stderr0B，19科学件为529038182B。CURRENT_ORIGINAL_JOB_EVIDENCE.json 是原 router metadata 的派生投影，不是重建的原 provider manifest。

### cache-first 和 runtime-gone 的确切分支

CAS 规则为 <account state_dir>/jobs/artifacts/<原job UUID>/<manifest SHA256>，无扩展名。_verified_bytes 先 O_NOFOLLOW 读本地并核完整 size/SHA。fetch/read 在 terminal＋manifest 下先以 provider=None 尝试这一分支；命中不需要云 Provider，缺文件才建立正常 provider。损坏缓存明确报错，不静默信任。fetch/read 在缓存缺失后还会先进入 _refresh，从而可能再次承担整个 manifest 的缓存；150 秒的单次 fetch 窗口不等于只处理一个目标文件。完整边界另见 CACHE_MISS_TIMING_ADDENDUM_ZH.md。

OfficialSDKProvider 在 proxy token 不足5分钟或无到期信息时正常 list_assignments；若原 endpoint 不在返回中，抛 fixed_cloud_runtime_no_longer_exists。该错误不证明所有 CAS 原件都缺，也不证明平台或人的具体释放时刻。adapter.close 本文件仅调用 SDK runtime.stop(shutdown_kernel=False)，没有 assignment release 调用；未把这一参数变成平台保留承诺。

## 原数据的只读核查

ROOT 已正常只读该次 CAS 目录 /home/qian-qi/.local/state/hepta-colab/jobs/artifacts/a21fb569-6f02-4442-bbbf-7edd99090b06，报告仅有 stdout 的 9c7b1473e1ee4db03c9a1bdec0f0efc3a1f713ed2bf87a2933922d95e4d171c3（449 B）和空 stderr 的 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855（0 B）。stdout file_info 的全 SHA 与本次 manifest 匹配，version=66306:38178393:449:1797585887546929074:1797585887549266845；delivery hash 74c04888d5a9db327a7f83c8a24cf4118cad7124d258311cf986ad4beb8679d5 明确 FileNotFoundError。449 B 正文最初读取遇 SSH connection closed；现在 ROOT 的原 H 完整读取已成功，本审从 COLAB_CACHED_STDOUT_READ_TRANSPORT.json 的 eof=true 原 text 独立取得449B并核 SHA9c7b…171c3 全等。CAS 目录列表仍归属 ROOT 的实际观察；本审没有调用 H。

原449B正文 self-report complete/scientific_complete/transport_complete 均为 true，actual_completion_seconds=320.73625979999997，step_projection stage elapsed_seconds=311.62825876400007 / exit_code=0，present_declared_bytes=529038182，delivery声明4691B及SHA74c048…679d5。原 cloud_receipt 的 started_at=1797585551.8843493、finished_at=1797585874.5648117。这些是云端本地执行及打包完成的证据，不是接收端文件完整性或独立科学验收。

这次目录观察中仍没有列出19件科学 hash 名，不能宣称17ZIP＋2JSON完整可得。全路径/预期size/SHA来自新的原manifest投影 CAS_EXPECTED_FILES_FROM_CURRENT_ROUTER.json；不要用旧 b41… 原件、旧 hash 或新生成文件补作本次结果。绝对 CAS parent 的依据是 ROOT 已观察的本任务路径，未把账号配置假设成源码硬编码。

可核的三层是：原 status/manifest 小 JSON；正常 CAS 中按本次 SHA 命名的 bytes；router outputs/artifacts 和 logs 中已成功写下的原件。每项记录存在/缺失、size、全 SHA、来源路径。只有完整 17 ZIP＋2 JSON 才进入原 transport reader；部分文件只保留证据，不运行注定缺输入的科学 auditor。

旧 18 cells 的同一冻结 source 新执行已经实际发生。wrapper 或旧 verifier 硬编码的 scientific_source_reexecuted=false 只描述其原文本/自身未重演计算，不能覆盖此次新 provider execution 的事实。

## 后续独立工作：正常接口的紧接收集协议草案

不再次运行本 18-cell 科学源。后续确有独立研究工作时，由同一个已有授权的 owner/controller 串行调用普通 CLI；先完成源码、真实完整产物集合和取回预算审查，再正常 plan 并保存真实固定 request/digest/source/provider/account 及 lease。

execute 对新业务只调用一次；保存整个原 stdout/stderr。若同 ID 已满足实际 terminal/stopped 和原 identity，下一步立即 normal collect，不插入 Git 发布、额外研究、人工等待或新的管理作业交接。若 execute 返回未知，只在同一控制进程的预先有界窗口做 normal inspect 原 ID；不再 execute/allocate。每次原返回先写小 receipt，再判断，不能仅用外层 exit 0。

collect 仍只有一个 owner，保留正常 max-bytes、每文件限制、空间前检及真实外层 deadline。整个窗口要包含 run 内的自动缓存尾部、正常观察、后续 collect/hash 和 release。不能把多段 fetch 的预算加总遗漏，也不能承诺 terminal 后必有固定保留时长。19×150 秒只是当前 base 的单件调用最坏预算之和，远大于一次 900/1800 秒外层门；单次上限并不保证最坏完成。新工作的产物规格应在科学证据完整的前提下按真实传输预算设计，不能删必需证据伪称完成。

若任一普通动作未知/失败，停止后续 effect，保留原身份、所有已落盘部分原件和未知历史，再正常对账。不要改 locks/DB/state-dir/profile，不换账号或内部执行路线，不重发未知动作。只有完整 manifest/bytes/hash、正常 resource release 和实际科学审阅分别达成，才分别标记对应门通过。

这个协议缩短 controller 与人工/H 往返的间隔，不能修复 provider 未保证的 runtime 保留。真正持久化保证仍需现有 adapter 证明“终态后的原 payload 已取回”，或另行审查正式支持的 provider 输出存储能力；不能用小 receipt 代替。

## 原件索引

六件实际安装原件均已完整读、按 UTF-8 bytes/SHA256 核对，并用 Git create_blob 后逐字读回。

| 原件 | Git blob |
|---|---|
| hepta-colab-account | `94fc7230dac4c835ec0f92427bfddeab02802c6f` |
| reservation_retirement.py | `2a0d5f7c6607a517fca6eb731e7a7c50cc0783ad` |
| release_dispatcher.py | `8836bfe6a124a3457e038d09f840ad284c4e72f7` |
| account_launcher.py | `2ee8eab5e18cfafb3097326636251120ea5aee28` |
| hepta_colab.py | `cecd2673c5976f816f334afce68f6f603a80bd19` |
| release-map.original.json | `c86124f03985e015d412ba2013eb2315c965ae28` |

精确安装路径、原 H 传输所在文件、读取范围和仍未闭合项见 INSTALLED_DISPATCH_CLOSURE.json。CURRENT_ORIGINAL_JOB_EVIDENCE.json 与 CAS_EXPECTED_FILES_FROM_CURRENT_ROUTER.json 是标明来源的派生索引，不能冒充原始 provider manifest 或原始 H 响应。

本稿没有新执行代码、没有 runtime 分配、没有训练或验收执行。安装原件的复制和哈希属于只读证据保全。Kaggle model-source 源码审计及 Version 1 计划已另交 DELIVERY d55e1ec64449c57fc43c6070e04e89c75500efbf。
