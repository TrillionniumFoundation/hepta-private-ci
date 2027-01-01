# R14 正式运行与恢复合同的版本审计

## 结论

本次 R14 的科学源码及四输入没有变化。当前阻断来自正式恢复合同所固定的源族与正常 dispatcher 已登记的源族不一致。正常 `plan` 接受 private CPU600 合同，dispatcher 将新任务绑定到 `current-contract-base-282018-v24-r2`；其 adapter 为 `491247ea…`、runner 为 `2943b413…`。正式 `plan-close-private-stage-cpu600` 所加载的 v1 合同仍要求 `private-owned-encoder-v1` 的 `88cd82b7…`、`80b94654…`。它以 ORIGINAL_SOURCE_CHANGED 拒绝，拒绝本身正确，不能删除该校验或把原任务改绑旧源。

现有 schema-3 的 observation closure 只覆盖另一个账户的一项旧任务，且其原 runner 也不同，不是本次任务的可用入口。此审计没有改 release-map、已绑定源、数据库、工具配置或任何权限。

## 完整源差量

四原文件全部按同一版本分块读回并核对其完整 SHA256，见 SOURCE_READBACKS。两个 diff 是完整差量：

1. adapter 的刷新错误记录从 `error_code=?` 改为 `error_code=COALESCE(error_code,?)`，并补两行注释。新行为保留既有的首次错误。NULL 才由新值填入；空串也是非 NULL，不能把空串擅当缺失值，更不能把保存的首错解释成最新请求的失败类型。
2. runner 只把 phase_capture 所需的 adapter SHA 换为当前准确的 `491247ea…`。

其他全部字节一致。phase decoder、upload diagnostic 和 private CPU600 protocol 的源身份不变。这解释了版本不兼容，但本身不证明云上停止、不验证阶段链、不形成关闭准入。

## 原任务现状

已完整保存当前 38 行阶段原件（52,915 B）及原 upload diagnostic（2,164 B）。其显示分块上传在第二个 262,144 B PUT、offset 262,144 处遇到 ConnectionError / ProtocolError / TimeoutError；原诊断记 `scientific_dispatch_authorized=false`、`retry_authorized=false`。这里的展示仅读取字符串和小计数，未以 JavaScript 浮点重算含纳秒大整数的链哈希，不能冒称完成正式源绑定验证。原工具仍为 UNKNOWN，科学计数仍 null。

正常 collect 又返回 REMOTE_COMPLETION_UNCONFIRMED，资源未正式释放。只读 stage-plan 的两层完整拒绝已在 run_v1/platform 留存，0 provider calls、0 cleanup。原本地 worker PID 的一次不存在观察不等于云上静止。

## 修复候选范围

可审查候选应是另一个显式版本的维护合同，固定当前 coherent adapter/runner pair，并保留原 v1。它必须继续检查完整当前源、原正常审批/输入、精确 job/profile、完整带源身份的失败阶段链、原始诊断、原 worker 终止身份、当下 owned kernel/session/claim、两个精确 typed absence 观察及单次 unassign 意图；历史和科学 UNKNOWN 不得被改写。

该候选不得通过直接调用 SDK、改旧哈希、替换科学源、更新原 ledger 或把缺失文件当成未运行绕过正式流程。完整候选与入口接线需另行静审、资格和正式封装，审阅前不部署或执行。本目录只完成版本审计与原件归档。

## 成本与未完成记录

用于生成远端 source diff 的纯元数据 H helper 启动结果 UNKNOWN，目录及结果没有观察到，原身份保存，未重启。实际比较改用已有 H 二进制只读接口和 JavaScript 内存字节比较；0原模块导入、0 ODE、0字段、0 provider 调用。原件读取和静态比较不计作 R14 的科学资格，也不作为科学 13 门通过证据。
