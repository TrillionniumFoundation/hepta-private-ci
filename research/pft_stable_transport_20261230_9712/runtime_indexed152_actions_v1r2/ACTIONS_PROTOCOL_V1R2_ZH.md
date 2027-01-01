# Indexed152 Actions V1R2：有界文件系统重扫，科学源码不变

状态：R2 Actions 科学入口仍为 SOURCE_ONLY；Root 已唯一执行下述 9 次无模型文件系统 helper 控制并通过。本版本供应、模型及 HIA 尚未执行。原 V1 与 V1R1 运行、失败和所有原始输出分别保留。Root 是唯一 admission 和 ref 写者；本文件不授权新的运行。

## 1. 修复所依据的真实观察

V1R1 run 53167599817 / job 164642088492 由提交 aba2470d29fe5d0d096255e4510d46625f28a98b 唯一触发。四份上传 artifact 共 26,073,611 B 已完整下载，长度、SHA、全部成员 CRC 均核对。接口控制实际 8 组、9 个 API 入口通过；6 个环境供应阶段成功。模型阶段已有 86 个完整 probe 响应（49 field、37 parent）、1148 个返回位置、49 次原生路由返回。所有已返回 probe 都有三套 76 字段状态与恢复凭据。另一个 parent probe 只保留请求与 pending，没有响应，不能推定其是否已前向或恢复。

模型监督 phase 在约 84.46 秒处保留 FileNotFoundError 类型，然后依原 PID/parent/starttime/pidfd 所有权规则终止两个自有进程。wait4 均为 SIGKILL，整个自有树已空；这不是超时终态，也不是科学全部完成。原错误没有 filename、errno 或 traceback，不能事后补成确定消失文件。

静态可证的缺口：原 disk_usage 对整个活动任务树执行 scandir，再对每个 DirEntry.stat；任何文件在枚举后删除都会抛出未处理的 FileNotFoundError。冻结 ArtifactStore 的 atomic_create、put_bytes、put_json、put_tensors 都使用 .pending- 临时文件并在提交后 unlink，因而合法活动输出存在这种时间窗口。候选其他来源包括固定 phase 日志的 stat/lstat 和目录枚举；原实际没有足够诊断将它们排除。Popen 已返回 handle、正常 poll 尚未收 primary terminal，故启动路径缺失和正常 primary 终态后的 children 查询不符合本次记录的执行位置。上述是来源范围与最符合源码的解释，不是观察到了具体 .pending- 名称。

## 2. 最小运行逻辑变化

保持原 4 GiB 任务逻辑字节门、每次 150000 个目录项门、原文件类型与符号链接范围门、Linux ownership/proc/pidfd、单 CPU、CPU/AS/wall 和日志门。

每次 disk_usage 最多四次尝试。只有“当前尝试已枚举的子项”在 stat 或随后打开该已枚举子目录时返回 errno=ENOENT，才允许重新从 OUT 根开始完整遍历。每次 total/count 都从零重新计算；失败尝试的部分数值仅作诊断，不能作为有效使用量，也不能返回旧 disk_last。根目录缺失、权限错误、非 ENOENT、类型/范围/字节/数量/截止时间失败均立即拒绝。第 4 次竞争仍失败则 DISK_SCAN_RESTART_EXHAUSTED，继续原 owner 的已知失败收尾，不再尝试第 5 次。

所有实际尝试、枚举项、DirEntry.stat、目录打开、重扫、失败调用及累计 CPU/wall 都记账；根目录 lstat 成本含在 CPU/wall 中，不计入 DirEntry.stat 操作计数。扫描成本已经包含在 owner 进程实际成本中，不能再次相加。每条竞争记录保留调用号、尝试号、errno、filename、调用栈位置及丢弃的部分统计；整次 owner 最多保留 32 条，超过即失败。每条诊断有 8192 B 门；超过时明确记录不完整诊断并失败，不能删减后继续科学。此观测仍不是原子磁盘快照或硬 aggregate quota。

phase 的其他异常也新增有界 errno/filename/traceback 诊断。没有网络请求重试、模型请求重试、旧 pending 重放、身份或科学阈值变更。

## 3. 固定无模型回归候选

controls/check_disk_scan_races.py 只解析并抽取固定旧/新源码的 need/tick/encoded/disk_usage 与新诊断函数，不导入 Actions 主模块、不调用 Popen。测试使用实际临时目录和实际 DirEntry。枚举与 stat 之间的删除通过受控包装器安排，文件删除本身是真实文件系统动作。EACCES 案例仅异常来源明确注入，不宣称本机权限隔离已实测。

总 9 次 helper 入口：旧函数实际删除竞态演示 1 次；新实现 8 组为稳定树、单文件消失、已枚举子目录消失、连续四次竞争耗尽、根缺失、EACCES、重扫后字节门仍拒绝、外部符号链接仍拒绝。预期新 3 返回/5 拒绝。CPU 10/15 秒、wall 20 秒、AS 256 MiB、FSIZE 1 MiB、结果与 stdout 262144 B；模型/HIA/网络/子进程均为 0。完整每次返回或拒绝与计数都会保留。Root 完整审阅后已唯一执行：旧竞态 1 次、R2 八组全部 PASS，R2 实际 3 返回/5 预期拒绝。完整 DISK_SCAN_CONTROLS_V1.json 为 9053 B / SHA256 a7a101fa92fc0bcb6a0b0e190b6ba056a13441403b27e654415c75cb56eabe82，与准入和工具终态原件一同保存。工具界面 stdout 被截断，但独立 JSON 文件完整；不称工具文本本身完整。记录的进程成本截止 final encoding 前：user 0.487170 s、system 0.083844 s、wall 0.41300119700463256 s、RSS 20168 KiB；不外推成完整结束成本。没有重复旧接口资格，R2 模型尚未运行。

## 4. 新入口与未改边界

新 namespace 为 pft971240-runtime-indexed152-actions-v1r2，workflow 仅监听新 runtime_indexed152_actions_v1r2/ADMISSION.json 的 push，run_attempt=1，无 workflow_dispatch/schedule、无 rerun。Root 填写 fresh parent 和 admission SHA 后才可触发。

上游仍使用 runtime_pythia_indexed12_provider_v1r1 的同一 381 个 bound 文件、同一 337 Python + 2 精确 HIA 资源闭包、generation2、fixture、6272 B packed body、18432 B 候选与 22224 B ELF。全部科学源逐字不改。Actions 的 12 个 bound 文件只有 actions_once.py（此修补与 namespace）和 seal_delivery.py（namespace）不同；另外 10 个供应源、锁、绑定与二进制逐字不变。旧运行输出目录和 request 身份不复用。

仍是 44 个固定下载对象 306,218,450 B、39 个 wheel、六个供应阶段；原精确 Python3.13.18 和所有软件/类源检查不变。新 owner 接口8组9API必须完整通过、封装并上传后才进入模型。完整正面科学仍需 152 forward / 2032 positions / 88 HIA 调用；全部原 margin、保护、真实递归、完整 head、generation、76 状态恢复门保持。CPU350/360、AS8GiB、worker wall480、owner观察550、600秒科学包络、160MiB artifact保持，setup成本单列。

## 5. 保全与限度

原 V1R1 的 12 个 teacher 保存值都达到 margin>=1，已完成的 37 个保护对全50304 logits及hidden逐字相同，这是部分已完成证据；其余保护与递归未完成，不构成全152验收。保存原件核查为2821接口检查、4,523,571部分模型检查；后者含已存F32词读取/比较，不是新的前向。最初核查器把源映射摘要遗漏末尾LF导致停止；该失败、单行修订和按生产者JSON+LF通过的后继报告同时保留。

新版本未继承以上部分值为自身结果。known-terminal 失败仍按原完整原件归档；UNKNOWN仍不得继续科学或自动重启。原 native runner 没提供的独立 stdout/stderr bytes、wait4 CPU/RSS仍为 null。原 86 个完整返回和第87个未回答 probe 均不由新版本替写、恢复或重放。
