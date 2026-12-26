# HIA 原任务异步完成与恢复接口

此说明只读取已保留的旧响应和当前工具合同，未调用任何 HIA／宿主接口。它为新的 10 条请求提供处理规则，不重新运行旧的 11 条请求或旧 618 次生成调用。Root 独占当前派发。

## 1. 接受与完成是不同的回执

原首条 artifact 的 accepted 原件为 109edb1678a97b791ae0b7b47fda7e2af3f2b3be；emit 的 accepted 原件为 d8b9333481688f7c2708b705efb305e8dba788ff。二者均返回 contract_version=hepta.hia.agent-native.v1、status=accepted，以及 operation.host、operation.job_id、operation.request_sha256；report_artifact 为 null。request_id 是 hia_ 加该请求 SHA，但不能将这个字符串传给另一种 request-result API。

保存完整 typed request／原 request_key／原 accepted 原件与 operation。accepted 不提供可供下步使用的新 artifact 或 build receipt，也不说明工作已经成功。无 operation 的传输失败保持未知；不换 key、不猜 job，也不因等待超时创建替代请求。工具明确允许原 key 恢复时，仍只能由 Root 使用完全相同 typed args／原 key 对原请求做协调，不能把该动作称为纯只读或保证原任务已执行。

## 2. 已取得 operation 时的唯一已证实查询路径

调用 h_process_status({host: operation.host, job_id: operation.job_id})。再调用 h_process_read({host: operation.host, job_id: operation.job_id, limit: 16384, stdout_offset: 0, stderr_offset: 0})，后续分别沿两个 next_offset 读取。host 与 job 不得从别的运行替换。limit 是每流最大页字节，不是完整报告上界。

原首条 job 1a2af96247f-d253-2a62c（x230）实际 stdout 951 B；原 emit job 1a2af9ad67d-d253-2a6b2（x230）实际 stdout 1636 B；两者 stderr 0 B，均直接从 process_read 的 bytes_hex 还原完整原字节。保存每页原响应、offset／next_offset、全 stdout／stderr pin 和完整 status；以原字节而非截断 text 或日志摘要作为报告输入。

h_request_result 当前合同只保留 host_list、host_health、effective_config 的受限 DTO 成功响应。它明确不是通用 get_tool_result，也不支持 HIA；本协议不调用它。report_artifact:null 时也不能臆造 hia_read URI。

## 3. 成功完成门

要求原 job 终态 succeeded/exit_code=0、output_complete=true、output_durable=true、terminal_publication_confirmed=true、cancelled=false、timed_out=false；两流 log_errors 为 null、log_truncated=false、log_synced=true、seen=stored。必须读到两流 EOF，页范围连续且累计字节与 status／read size 对应。终态失败、截断、身份冲突或尚未完整均保留原状态，不能提取为成功下游依赖。只对当前固定成功合同使用这些门；失败原件仍完整保存。

stdout 是 hia-agent-worker-report-v1 JSON 加末尾 LF；独立保存完整 bytes/SHA。核 report.complete=true、report.request_sha256 与原 operation 完全相等，report.tool 对应本条请求；catalog/backend/profile/worker 的完整身份须与 Root 刚读的当前已批准安装相等，不能只因旧值相等而宣告当前安装通过。再核 report.response.contract_version 和 report.response.status=completed。内部 r-* request_id 与外层 hia_* request_id 属不同层，不应误做相等比较。

## 4. 完整结果投影

严格沿原 c8d398d9c637d567da1a902a3870cf9c7e2102fd 的显式 alias map：1–5 项取 report.response.result.artifact；6 取 context；7 取 candidate；8／10 取 verification_receipt；9 分别取 native_artifact 和 build_receipt。后者本地别名 build.receipt 不是 API 的 result.receipt 字段。复制完整服务端返回的 id／sha256／uri 对象；任一路径缺失即停止，不从旧 artifact、摘要或预期值构造 URI。

新第 9 项 emit 原义仍是生成机器码，native_execution_observed=false 不能被改成测试成功。新第 10 项原生证据须绑定本次完整 Core/object/ELF；之后还需要独立新 Rust 4 例／80 FFI、编译器／动态加载依赖与 Root 批准。旧首条和 emit 的成功只证明这些恢复接口曾被实际使用，不是新程序验证结果。

## 5. 完整性证据

伴随 HIA_ASYNC_RECOVERY.json 保存 6 份父原件的完整 pins、两例共 20 个独立原字节与身份比较及各工具合同。两例已在会话纯 JavaScript 中对保存数据完成 hex／text／完整 report／SHA 核对；没有执行任何候选、HIA、宿主或模型，也没有修改 ref。新 10 请求实际值保持 null。
