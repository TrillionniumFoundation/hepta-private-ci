# R353 原任务只读阶段定位

本稿只分析原任务与已安装源码；没有执行新 kernel、提交、重试、释放、退休或状态修改。原任务科学入口次数仍为 UNKNOWN。

## 原身份和原件

Provider job `41536011-b61c-40e6-9c13-0ef8dca2e877`；endpoint `m-s-ase1c0-2jjwlte6nzoe7`；kernel `6981d731-6aab-456b-99a7-0557d133d220`；session `8038e655-7b32-416e-9cc5-8e756083bebf`。

实际 path-only 请求返回的 ledger_root 是 `/home/qian-qi/.local/state/hepta-colab/accounts/tomas/jobs`。没有猜目录或扫描其他任务。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| stage-receipts JSONL | 102522 | cae3b06cfeb9eb2480d4f44fafcb0f8288581711ebf204397576988a77e71488 |
| iopub JSONL | 178 | d7971a7d2342e7b58ea5aad3645353d5d6e244825cc98400206b18fa558e9ea4 |
| private-inputs.zip 的 file_info | 5085616 | 7861f5e3d11c8791faede27574a8e27d3238f789c6a7f7ea7e046ba0ca23153e |

阶段日志以固定 version 分两页完整回收，iopub 单页完整回收，整 SHA 与 file_info 一致。74 条阶段记录的 canonical JSON、前驱 hash 和 record hash 全部核对。没有导入任何候选或运行阶段验证模块；这是保存数据的结构与摘要核对。归档只取 file_info，没有新读正文。

## 确定的原失败顺序

`prepare_execute`、`claim_verify`、`local_archive_verify` 均 RETURN；20 次 `archive_put` 全部 ENTER/RETURN；`archive_readback_verify`、`archive_upload` 均 RETURN。第62条 `science_wrapper_execute ENTER`，第63条该调用 RAISE `builtins.RuntimeError`，第64条 `refresh_error_observed` 是 `builtins.FileNotFoundError`。随后 provider disconnect 返回；两组后续 provider open/disconnect 观察也完整保留。

因此当前公开的 FileNotFoundError 是 wrapper 调用 RuntimeError 之后的 refresh 次错，不是本地归档缺失或首次 archive PUT 失败。iopub 仅含 prepare 时刻 `private_inputs_claimed=true, scientific_child_started=false`；它不能证明后面的 science_wrapper 调用未进入科学进程。

## 真实源码解释与剩余未知

`Engine.run` 在 `_stage_private` 后调用 `provider.execute`，捕获异常并保存类型，随后仍 `_refresh`。`_refresh` 首先读取 `<remote_dir>/status.json`，失败后再次 `ledger.problem` 可覆盖公开 error code。

`OfficialSDKProvider.execute` 构造 `colab_cli.runtime.ColabRuntime`，核 kernel ID，调用 `execute_code`。该 adapter 代码块没有显式 RuntimeError。因此日志把首因定位到 SDK execution 范围，未保存的异常消息不能由类型重建。下一步可用随包 SOURCE_ONLY 请求通过该 SDK 的真实已配置 Python，以 `PathFinder.find_spec` 仅查源位置；不导入 colab_cli 或调用 provider。只读源可以解释可能的 RuntimeError 分支，仍不能凭源码替代当时堆栈。

Contents HTTP404 会映射为 FileNotFoundError；read_bytes 同时还包含本地临时下载结果 stat/read。原件不含异常参数、堆栈或 HTTP 响应，所以本稿不无证把这个类型进一步断言为404或临时文件缺失。没有成功 status receipt，科学进入/终态仍 UNKNOWN。

## 正常控制边界

当前 retire-private-stage-absent 要求旧 private60 协议、timeout60 和已验证 first_archive_put 失败。R353 是 CPU600，且20 PUT与整件读回实际返回，两项前件均不成立。不得改协议/timeout、伪造首 PUT 失败或调用该不适用入口。

inspect 可观察原请求。collect 对非终态拒绝 REMOTE_COMPLETION_UNCONFIRMED，完整成功路径还含收集后释放 owned runtime；它不是本稿的只读替代。Root 决定后续正式控制动作。本稿没有私有 SSH、任意远端执行或状态重写。

范围：只读工具共6次（3 file_info，3 binary_read）。source-location 请求仅冻结，未派发。实际上传成功返回、wrapper SDK RuntimeError、refresh FileNotFoundError 与 science UNKNOWN 均原样保留。

## Root 后续核对

Root 已核全部15成员身份与74条原始记录hash、previous链、ENTER/RETURN/RAISE接合和原job/launcher/CPU600协议。原19位时间整数保留词法，未以binary64重编码作为证据。只读PathFinder实际已完成，SDK模块导入/provider/kernel调用均零；得到确切runtime.py身份。随后再次使用原request-id正式inspect，H0/完整双流15976B/0B，但科学状态仍RECONCILIATION_REQUIRED；未重派、collect或retire。源码可能分支不能补造当时异常消息或堆栈，科学入口仍未知。
