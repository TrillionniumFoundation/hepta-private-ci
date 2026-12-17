# Provider 缓存的独立完整性验证

这个工具在 router 收集尚未获证时，从已有 provider 内容寻址缓存恢复 frozen step-projection 产物。它只读取、校验和重构文件，不执行归档内的任何源码，不触发训练、provider 提交、重跑或 runtime release。

旧 `verify_transport.py` v3 保持冻结。新 `multipart_core.py` 从 v3 blob `66cbfb4ebd03e8210eeb5f054eb19843f0facc30` 的纯重构主体复制，仅将 ZIP 读取替换为已验证的 name→CAS path 映射，并补充重构 wrapper 的实际源码 SHA 检查。新入口不生成 router receipt、outputs 或 COLLECTED 状态。

## 三个独立外部锚

调用者必须提供下列原始文件及已在外部验证的 SHA-256；不能从待验文件自行计算一个新 SHA 并当作外部证据。原件不重排 JSON，不补换行，不添加或去掉 envelope。

| 本次原件 | 字节数 | 已验证 SHA-256 |
| --- | ---: | --- |
| provider manifest | 4872 | `556af5468101d280f94654e212f760d6242cc1c71cc71e6e4bf83307589b7013` |
| cloud terminal receipt | 648 | `0547e5290b9a0072674dffa9e5adc536b5719c9c4a80e4f89449a7b52ab845ab` |
| 原 execute stdout | 5418 | `4ff04ad0ffa1548019a556f77a0f8580e0ada3616bab4a352d4e81e8e3aa045e` |

Manifest 与 terminal 都是原始 JSON 对象；execute 原件明确使用 `{ok,result}` envelope。入口只对该已知 execute schema 显式取 `result`，不会猜测或合成其他 receipt 格式。

原 execute 的 `intent.source_sha256` 与 `receipts.submit_local.code_sha256` 必须等于冻结 wrapper SHA：
`6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`。
其 accelerator、timeout、19 个科学数据文件名也必须匹配原 T4/600 秒合同。

`submit_local`、manifest 和 terminal 的五元 identity 必须一致：
`job_id/payload_sha256/endpoint/kernel_id/session_id`。
本次 payload SHA 是 `dad710895916736892ae99e92fb80513fc17403db604e82c6acb4eb8dfb8ccad`，与源码 SHA 是不同对象，二者不作相等校验。Terminal 另外绑定 manifest 的实际 SHA 和字节数，并报告 execution 已停止、process group 不存活及终态 exit code。

## 真实 manifest 与 CAS 读取

本次真实 manifest 的顶层为五元 identity 加 `entries/errors`。`errors` 必须为空列表；`entries` 必须恰好包含 17 个 ZIP、transport/delivery 两个 JSON，以及 stdout/stderr，共 21 项。每项只含 `remote_path/sha256/size`，不是 router 的 `name/path/bytes` 行。

Remote path 必须位于对应 job 的已声明输出位置。所有本地输入直接从 `cache_dir/<sha256>` 读取，拒绝 symlink；无需复制约 500 MiB 数据或创建 router 目录。两个 provider 日志也必须通过哈希和字节数验证，之后只有 19 个数据文件进入重构。

本次 21 项的声明总量为 529,038,644 字节，小于 512 MiB。每个 ZIP 必须严格小于 30 MiB；两个 JSON 和每个日志各不超过 1 MiB；同时限制总输入与解包总量为 512 MiB。校验使用流式读取，chunk 上限为 256 KiB。

Metadata 从同一次已哈希读取返回的原始 bytes 解析。完成重构后再次校验全部 21 个原始 CAS 输入，以及 manifest、terminal、execute 三个外部锚文件；只有所有终验通过才写 `integrity_complete=true`。

## 重构与报告语义

纯重构层保留 v3 的 index/delivery 相互绑定、17 ZIP 序列、严格文件与 chunk 路径、重复检查、连续 offset、精确大小/哈希、ZIP_STORED、非加密/非 symlink、空文件单零长 chunk、目录前缀冲突与总量检查。重构出的 `cloud_step_projection_bundle.py` 还必须具有冻结源码 SHA。

输出目录必须全新。每个文件先写入 `.partials`，逐块及整文件通过后才放入目标路径；任何失败保留已完成文件、未完成 partial 及 `provider_cache_integrity.json`。不会删除或覆盖旧结果，也不会执行恢复出的文件。

报告始终保留：

- `evidence_mode="provider_cache"` 与 `scientific_source_reexecuted=false`；
- `router_collection_verified=false`，不会制造 COLLECTED；
- `runtime_release_verified=false` 与 `runtime_release_action_taken=false`；
- `scientific_complete_reported` 和 `delivery_complete_reported` 仅转述已哈希 delivery 的布尔值；
- `integrity_complete` 仅表示这条 provider-cache 文件验证链是否完成，不能替代科学结果验收、router 收集或 runtime 释放证据。

缓存缺项时列出全部 `missing_provider_files` 和已验证的 `available_provider_files`，退出状态为 1。不会用完整 manifest 冒充所有文件已经下载。

## 运行

使用 `python -B verify_provider_cache.py` 并明确提供：

- `--cache`、`--output`：已有 CAS 目录和全新恢复目录；
- `--manifest`、`--manifest-sha256`；
- `--terminal`、`--terminal-sha256`；
- `--execute`、`--execute-sha256`；
- `--transport-request-id ndu-generator-step-projection-20261216-attempt2`。

模块仅使用 Python 标准库。源码和运行环境身份由独立执行回执保留；这个 verifier 不下载数据，也不修复 dispatch ledger。

## 实际工程验证范围

`python -B test_provider_cache.py --wrapper-source /absolute/path/to/frozen_wrapper.py --output verification.json`
实际执行了 19 组确定性合成协议 fixtures，Python 3.12.16，全部通过。测试读取上述冻结 wrapper 的真实 bytes 作为校验材料，但不执行它；测试不是 provider 科学任务，也不是实际缓存恢复回执。

覆盖三个错误外锚、五元身份、payload 与源码区别、manifest/terminal 绑定、21 项精确集合、缺少 19 数据但保留两个日志、CAS 损坏、路径/offset/重复/布尔契约、ZIP 压缩/额外成员、partial 保留、重构源码身份、metadata 与 terminal 哈希后的变动、512 MiB 上限、symlink 和已有输出保护。

另以本次真实三份原件对一个明确故意为空的本地测试缓存执行了负向检查：元数据绑定接受，随后因 21 个文件缺失退出失败。这个检查不代表 ROG 缓存的内容。最初真实 provider 缓存观测只有两个日志，19 个数据文件仍待恢复；后续真实恢复状态必须以另行采集的实际运行回执为准。
