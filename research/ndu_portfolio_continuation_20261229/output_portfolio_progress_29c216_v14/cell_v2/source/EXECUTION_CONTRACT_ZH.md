# v2 两次独立本地进程合同

## 固定计算与硬上限

| 项目 | producer | reader |
|---|---|---|
| 工作／关闭／绝对墙钟 | 120／60／180 秒 | 240／60／300 秒 |
| OS CPU soft／hard | 90／120 秒 | 210／240 秒 |
| OS 地址空间 | 768 MiB | 768 MiB |
| CPU affinity／nice | 单 CPU／至少 15 | 单 CPU／至少 15 |
| 文件大小／新输出合计 | 32 MiB／512 MiB | 32 MiB／512 MiB |
| 新文件槽 | 256 | 256 |
| 文件描述符 | 64 | 64 |
| 外部保护 | TERM 210 秒，kill-after 5 秒 | TERM 330 秒，kill-after 5 秒 |
| 数学范围 | 完整 Theta；最多 4 split、9 center、18 表 | 全部保存原件重核 |
| 每中心值核 | 416 端点调用／根对，最多 3744 | 0 求根；核全部平方关系 |
| 错误输入 | 固定 16 个完整原件 | 全 16 个精确 code/path 拒绝 |

CPU600 云 profile 的文件和产物限制不适用于本包；这是显式 `root_local_process`。这些是硬预算，不是成功完成时间或内存的先验测量。达到限制须失败并保留可能保存的前缀，不能暗缩 Theta、删除 cell／动作／错误输入或放宽 epsilon。

最多 9×564=5076 个完整保存节点、9×814=7326 个动作槽；两张值表合计最多 10152 个节点行。单中心 104 个 Flow×2 端点×2 表=416。完整 4 次 split 时 journal 为 INIT、ROOT_COMPLETE、4×4 个 split 事件、FINAL，共 19 个事件。数学产物最多 94 件：一个原输入、9×6 个中心文件、19 event、JOURNAL、SUMMARY、MATH_INDEX、16 个 negative 和 NEGATIVE_INDEX。运行控制文件另计且总数仍受 256 限制。合法有理输入不保证所有中间整数都满足 8192／32768 位帽；原核会明确拒绝。显式算术计数不是 Python 内部运算的总计数，reader 不伪报独立计数 oracle。

## 工作与保全

Clock 从入口初始化起按 role 启动：producer 120 秒工作／180 秒绝对，reader 240 秒工作／300 秒绝对；两者关闭段均最多 60 秒。工作超时或 CPU／文件大小信号先发布完整不可延长的 close tuple，再安装不可捕获的硬退出 handler，才抛异常。所有正常结束与错误保全复用同一个 Clock；退出前不取消 hard-close。关闭期间不能启动新的科学工作，只能读回和封存既有结果。若主进程遭 SIGKILL、内核硬限制或关闭期限到达，失败前缀可能不完整，不能伪称保存成功。

每次 emit 在任何写入前不可退款预留完整 bytes 和文件槽；写入、fsync 或读回失败也不退。工作阶段留 4 MiB／8 槽给关闭和失败记录；关闭仍不得越 512 MiB／256 总帽。文件 O_EXCL 新建，原件不得覆盖。异常保存 ERROR 和 FAILURE_PROCESS，后者登记实际 signal、phase、elapsed、额度和已完成清单；不会从 TimeoutError 名称猜 CPU 或墙钟。

## 写前只读准入

source 的精确 MF、全部文件／目录／token／SHA、固定输入原字和完整 root review 先验证。新输出必须不存在，父目录已存在且路径为 canonical absolute。source、父 producer、reader 输出和外部 admission／日志的双向隔离在任何 mkdir／emit 前完成。由此拒绝 `--out=<parent>/child` 时不会先污染 parent。

producer 的 root review 完整字段由 ROOT_REVIEW.producer.template.json 给出，默认 approved=false。reader review 另固定完整 producer admission SHA。根仅在实际源码审阅完成后填批准字段，作者不代签。

## 两次命令

producer 固定 argv 顺序：

`python3 -E -s -S -B -u RUN_CELLS.py --out OUT --source-sha MF --review ROOT_REVIEW --review-sha REVIEW_SHA`

reader 在上述对应 READ_CELLS.py 参数后追加：

`--producer-root PRODUCER_OUT --producer-admission ADMISSION --producer-admission-sha ADMISSION_SHA`

所有 entry／OUT／review／admission 均填真实 absolute path。source 与后续 reader 使用同一冻结路径和原字；source 安装 token 若变化则不静默接受。producer 外层 timeout 为210秒，reader 为330秒，均 kill-after 5秒。根应先填写真实 argv，再用 shlex.join 构造外层 shell，不能替换已经引用的 shell 占位串。外部 shell 使用 `set -o pipefail`；完整 stdout tee 到 OUT 外，stderr 独立重定向到 OUT 外；保留 exec 及所有 poll 原返回。传回的终态 exit 需与完整日志相接。

## 根 producer admission

精确 schema 为 `ndu.q4.cell-producer-root-admission.v1`。完整字段是 schema、approved、source_manifest_sha256、producer_root、artifacts、external、root_full_original_admission。artifacts 恰含 RESULT／PROCESS／RECEIPT／OUTPUT_MANIFEST 的 bytes+sha256。external 恰含严格整数 exit_code=0、stdout 和 stderr 的 path+pin、非空 tool_records 列表（完整原返回，各 path+pin）。默认模板不满足通过门。

根准入承担外部工具语义和真实终态连接；reader 不将自报 PID 或 producer passed 当该证明。reader 自行再检查完整当前原字、严格 exit0、空 stderr、stdout 全字等于 receipt、全部 producer 产物清单及所有原件 pins、源 ZIP CRC／SHA／EOF、source 前后及当前一致、完整输入和 REQUEST argv、无 preservation_error。工具原返回按字节保留，允许其中服务原始浮点元数据；它们不进入数学 JSON。源码与数学对象拒绝 JSON float。

保存 reader 重算全部关系后，仍需根检查 reader 本身真实退出 0、完整日志和所有输出原件，才建立实际准入。完整搜索的 BUDGET_HOLD 可以有已验上下界；中断 FAILED/PREFIX_HOLD 没有本版的独立 prefix 数学读者，不能获得 gap 资格。

## 机器可读结果

producer RESULT 只说明原件创建完成，`producer_commit_is_only_a_proposal=true`、`independent_reader_admission=false`、`continuous_gap_actual_qualified=false`。reader RESULT 声明全 cover／bound／16 负例关系已检，保留 actual=null 及外部 reader 退出门。INDEPENDENT_REVIEW 含 exact feasible_lower、global_upper、remaining_gap 与完整状态；这些值不得由作者在执行前预填。
