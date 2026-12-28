# 分块 runner 的实质版本合同与八项有限功能资格

## 原失败边界

第一版正常 source upload 与 source stage 已成功，39 件原字完整核验；唯一 release prepare 在 PREFLIGHT 真实 exit2，copied=[]，registry_writes=0，CAS0。原 dispatcher `_release_map` 拒绝两个 job release 共用同一 runner SHA。原始失败、原 9 个 release、旧 stage cache 和全部回执保留。本包不重试该 prepare，不改变 validator，不删除历史 job，不用空注释制造 runner 身份。

## 新 runner 的必要行为

新增纯函数 `_hepta_chunk_transport_context`，并在 `_hepta_main` 开始、任何远端 claim/file/child 动作之前调用。对于 private inputs，它要求真实 phase capture 中 adapter/sink SHA 精确等于已经完成 12 项功能资格的 `0f6cd786...` / 原 sink `0d7a935f...`，同时要求 private protocol SHA 为固定原 `c0b0e80b...`。这些检查是新版本所接受的具体源闭包合同，不是只检查字符串形状。

它还检查输入 manifest 的 SHA 格式、archive 的精确二字段 schema/正整数尺寸/原9MiB上限/SHA，以及 router binding 的原三字段身份。固定 1MiB 分块下，返回一个新的声明性上下文：manifest、archive、router/source pins、chunk bytes、最大 PUT 次数、预期 chunk 标记、不自动重试和必须 whole archive readback。单块预期标记为 `[null]`，表示实际请求省略 chunk 字段；多块为正序 1..n−1、最后 −1。

该函数不拥有 ZIP 或 HTTP 回执，不声称验证过 manifest 字节、archive 与 manifest 的实际对应关系，或成功上传了任何块。`scope` 明确为 source-bound declared transport；`observed_chunk_success_claimed` 固定 false。实际成功仍须原 adapter authenticated Contents / whole-bytes SHA / private protocol 输入证明和独立 stage phase 链。

runner 将这个上下文放入 `request.json` 与初始 `status.json`，最终 status 继承同一上下文。已有 `Ledger.reconcile` 保存完整 terminal receipt，`public_job` 返回完整 `cloud_receipt`，所以正常 inspect/collect 能保留新字段；不新增 artifact、不修改 attestation 的既有精确 schema、不修改 phase sink。对于 private duplicate claim，除原 identity/capture 核对外，要求原保存的 transport context 完全相同，失败时保留原 claim。非 private 路径仍无这个上下文。

原 `_hepta_phase_capture`、资源验证函数，以及 main 其余主体逐字保留；main 的实质差异只有新增上下文计算、上下文写入现有 receipt dict、duplicate 的额外一致性检查。原资源 profile、stop/terminal 权限、artifact SHA、owner/auth、无重试和 child 行为都保持。新 source SHA 因这些实际行为变化而变化；正常 registry 继续使用原唯一 runner hash validator。

## 八项新检查

仅执行本包列出的八项，每项保存 durable started/completed、fixture trace、原 stdout/stderr 和资源/终态。它们不重跑旧 12 项上传测试、sink11、route7 或科学实验。

1. 953B、精确1MiB、1MiB+1、精确2MiB、原9MiB上界的声明/标记/次数；检查 returned nested dictionaries 不反向修改原 payload。
2. 错 adapter、sink、private-protocol 身份，实际 `_hepta_main` 必须在创建 claim 前拒绝，0 child。
3. 错 manifest/archive/router 的字段与尺寸类型，纯声明函数拒绝，0 PUT/child。这是 metadata fixture，未代表有效真实 ZIP。
4. 完整绑定 private duplicate 的实际 main 路径接受原 claim、不写新 claim、不启动 child。
5. 缺失或改变 transport context 的 private duplicate 被拒绝，原 claim 原字不变。
6. 新 root 的实际 main 路径，在显式 fake stage/bootstrap 和 mock Popen 抛错下，request 与失败 terminal 都保留声明性上下文。mock Popen 调用一次、真实 Popen0、真实输入 stage0、entry0；不把这个失败 fixture 说成有效 Colab 执行。
7. 非 private duplicate 保留原合同，无新 transport 字段、0 child。
8. 固定原 dispatcher 的纯 `_routing_map` 对原 rejected candidate 仍拒绝 AMBIGUOUS；对实质 runner 修订后的 metadata 接受，保留全部 9 旧 job、runner/source/control identity 一致。只调用纯 metadata validator，不调用 `_verify_release`、账号、SDK、配置安装或云。

测试只加载已 pin 的完整 runner 和 dispatcher 源到隔离 namespace，不设置 `_HEPTA_PAYLOAD`，所以模块加载不执行 main。所有 main 调用都位于明确 fixture path；允许的是本次新功能普通测试，不是科学预算。候选 release-map 是测试输入，真实 registry 不读取或写入。

## 有界执行和后续准入

复用已审核普通功能 parent/child 的短时资源与 audit 拒绝策略：CPU soft5/hard6、wall15、AS256MiB、FSIZE4MiB、NOFILE64、CORE0、单核、nice15。禁止真实 SDK/numeric import、网络、进程、真实账户路径；预期的 mock child 调用没有系统进程。每个输入前后完整 SHA，create-only execution root，唯一 child；错误、timeout 或已开始未知项目全部保留，不自动重跑。

当前仅源码生成与 AST/字节核对，没有执行八项或任何目标函数。通过后才能把这一实质 runner 与已合格的 adapter 组合，准备同失败 release 任务的显式 v2 续接。其 source root、请求与 pin 都另行审阅；最终采用原 validator、保留 9 旧 job、固定版本 native CAS，不改 release guards。真实两块 Colab probe 和 Adam 仍等待正常注册、完整 readback 及各自准入。
