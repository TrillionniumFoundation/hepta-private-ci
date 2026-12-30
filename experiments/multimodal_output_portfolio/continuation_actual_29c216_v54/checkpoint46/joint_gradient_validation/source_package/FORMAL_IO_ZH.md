# 正式 normal 与两阶段原件合同

## 1. 不可省略的实际材料

source 安装只需要固定 SOURCE_ORIGINALS.zip、对应 MF 和交付中的原 installer。normal 的 stdin 小于1 MiB，installer不执行数学。producer 正式输入需要 root 在完整审阅后生成 `inputs/ROOT_PRODUCER_REVIEW.json`，填其完整 bytes/SHA，并将同一原 stdin 字符串放入 producer normal。模板中的 false/null 不能直接通过检查，也不能由作者脚本改成批准。

producer 成功后 root 必须保存以下八角色，才能构造 saved 输入：

| 角色 | 固定路径（相对本任务 ROOT） |
|---|---|
| archive | first_producer_v1/ORIGINALS.zip |
| report | first_producer_v1/ARCHIVE_REPORT.json |
| receipt | first_producer_v1/RECEIPT.json |
| normal | inputs/PRODUCER_NORMAL.original.json |
| start | inputs/PRODUCER_START.original.json |
| status | inputs/PRODUCER_STATUS.original.json |
| logs | inputs/PRODUCER_LOGS.original.json |
| root_admission | inputs/ROOT_PRODUCER_COLLECTION_ADMISSION.json |

每角色固定 path+bytes+SHA，另有同一个实际 job_id。start/status/logs 保存完整 MCP 原封套中的原 text；若其外层为 request/response 或 fulfilled/value，也逐原封套保留。禁止只保留浮点化的 structuredContent。status必须succeeded/exit0、完整耐久、无cancel/timeout/automatic_retry；完整 stdout 必须逐字等于 receipt 文件，stderr 必须为空。stdout 中出现内层 passed 但没有这些材料不能准入。

root collection 文件的严格 schema 与全部字段由模板给出，包含每份实际原件的完整 pin。其 `independent_saved_reader_actual` 仍为 null，表示此前没有借用未来读者。saved 的 root review 还要逐字绑定同一 producer_actual 全对象。随后 saved normal 使用新的 `-saved-once-v1` key，由 root 单独启动；没有自动重试或循环任务。

## 2. 两阶段完整关闭

producer 必须保存其正式 INPUT、REQUEST、root review、limits、完整 source-before/after（源路径/token/全部正文），十件数学原字和函数stdout/stderr。完整成功归档的成员集合写死为这些角色加全 source，不接受漏件/额外成员。archive report 与 file-index 都连接实际每成员 SHA；ZIP header、中央目录、无缝位置、CRC 和 EOF 全部核。

saved 进程只读 producer 目录和当前只读 source，所有新文件在 first_saved_v1。它在保存数学检查前先完整保全八角色；随后只运行新 reader，明确拒绝 sys.modules 中出现原四数学模块或新 producer。其 PROCESS 仍仅记一个 reader entry 调用。reader的全关系日志和负例报告保留，最终只由完整source闭合、归档、report、receipt及真实进程exit共同判定成功。

最终 root saved actual admission 由 root 在回收两套完整原件后另写，程序和作者模板不自签这个权限。包中 `ACTUAL.template.json` 的所有身份、PASS 和端点结果均为 null/false。

## 3. 失败材料

工作期异常触发本进程关闭，保留发生异常之前已落盘原件及完整stderr；state不预填passed。close硬期限后可能只有已fsync前缀和H日志，文稿不承诺不存在的完整archive。失败任务不重用原key；若确需源码修订必须新source/normal/namespace，并保存旧失败身份。no-output的bootstrap失败也必须保留H原封套，不能伪造本地receipt。

这些合同只控制本有限小实验。不得在流程中插入 model/native/codec/target 或真实W训练，不得把当前桌面程序冒充Colab私有profile。资源或路径不可满足时保留明确阻断，不能改权限或借用其他任务身份。
