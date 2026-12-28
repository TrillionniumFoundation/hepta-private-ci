# 完整 24 批 Q13 输入绑定的纯元数据准备

## 执行边界

本包是根代理审阅后使用的本地准备入口；作者只做 AST/compile，不执行入口。它不调用 H、不导入模型/Core/native/SMT 或候选，不运行完整 official reader，不新增科学案例。读取已有 JSON 的元数据、完整分页 content 字符串、stdout/stderr 和哈希不会触发服务执行。

最终官方读回仍由冻结 R6 reader 完成，其 SOURCE_MANIFEST SHA 是 `f1e11b87bf4ecd6310e7ef810b4519211ab19221a8177b967104dab3612bf31a`。该源不改。本准备入口在导入前后逐字核 R6 的 13 件；只导入其中五个纯分析 helper：q13_build_binding、q13_capture_plan、q13_io、q13_metadata、role_join。后两者只加载定义，不调用其科学词/MAP/边验收函数。原文件不写 pycache、不改模块或源码。

## 每批唯一来源

SELECTION.json 显式列 24 行，不扫描多根自动选取。

| 批次 | 服务来源 | artifact 来源 |
|---|---|---|
| 00 | root_q13_batch00_new_context_v4 完整新七阶段 | root_q13_new_qualification_artifacts_v4/batch_00 |
| 12 | root_q13_batch12_new_context_v4 完整新七阶段 | root_q13_new_qualification_artifacts_v4/batch_12 |
| 20 | 已封 terminal-custody 目录；只有非科学 workload 上传使用显式丢失 initial 模式 | 已恢复四份完整 Git 原字及其 TRANSPORT_MODE；不伪称历史页链重验 |
| 其余 21 批 | 已核原始或归一化服务目录 | root_q13_official_artifact_readback_v1 的对应批次 |

因此 v1 中旧批 12 的 proof 页绝不会与新 12 的 context/evaluate 混用。00 源封存时仍待根完成新资格；路径是明确的待消费位置，不是成功记录。旧 00 成功 normal、缺失 wire 说明、旧 12 过期失败及真实缓存容器作为 18 件历史输入保留。

## 准备过程

每个 00/12 必须先存在完整 RESULT 与七阶段源。只将真实 CALL_0000 原字映射 INITIAL，后续真实 CALL 按序映射 POLL；有 synchronous completed 时不伪造 accepted。每份 CALL 的原 dispatch、完整 tool wrapper 也复制保全，目录 create-only，源不覆盖。完整 proof/evaluate normal 必须实际成功、两流 EOF 且与原 operation/request SHA 及 completed response 相同。

每批直接调用冻结 helper 的 service_files/artifact_files 构造输入 pins。四类 artifact 必须由该批原 proof/evaluate 中的真实 ref 决定。分页只按原 request/cursor/EOF 拼接 content 字节并核 whole SHA，不解析测量中的 native words；Git 完整原件按其完整 SHA 与官方 ref 核同，保留历史页未重验的限制。任何正文或末页未齐、正常作业未终结、来源冲突都失败，不自动换根、不重新读取服务、不填 expected。

全部 24 批的 96 artifact 传输完整后才写 ROOT_BINDING.json，默认 `authorized_saved_data_readback=false`。根可在本次明确准入后加 `--authorize-saved-readback` 生成授权只读绑定；`new_service_native_model_execution_authorized` 永远 false。这个标志不执行 reader。

## 固定资源与失败

本准备最多 90 秒墙钟、60 CPU 秒、512 MiB AS、单核；这些是独立元数据上限，不修改 R6 的 300+60 秒预算。单原件 8 MiB、单生成元数据 16 MiB、每批各 artifact 至多 128 页由旧 helper 限制。入口超时硬退出 124；已 fsync 的副本保留，不继续隐式清理、不重试。普通异常保存 FAILED_PREPARATION.json 后非零退出。失败时可能只有部分 batch binding，不能当作完整 ROOT_BINDING 或最终 PASS。

## 实际交付与未做事项

本包源码只有一份新 Python、固定选择表和请求。作者未运行该入口、未运行 R6、未核 4512 candidate/baseline words 或 3760 组合边。SOURCE_MANIFEST/STATIC_REPORT 只说明原字与 AST；完整科学原字验收、全 24 批成功结论和性能声明均不能从本准备包得出。全部原官方失败、UNKNOWN、wrong-baseline 和旧预算记录保持原处，未恢复的 wire 不补造。

## V2 source-only reader 版本同步

本版仅将prepare_binding内固定reader MF与SELECTION的reader根/MF切到R6；24个批次的service来源、artifact来源、00/12新v4选择、20 Git完整body、metadata容器和全部历史原件选择逐字段不变。SELECTION的batch00_pending_at_source_freeze继承V1历史声明，不是当前ready状态；实际仍必须逐个核当前原chain和全96档EOF，不据该旧声明推断缺失或成功。输出目录另立first_binding_v2，V1与已冻结R5保持原字。唯一新增reader修订是terminal guard后直接OSexit且timer不取消；本preparer并不运行完整reader。作者仅AST/compile与输入选择同一性核查，0prepare/reader/H执行。
