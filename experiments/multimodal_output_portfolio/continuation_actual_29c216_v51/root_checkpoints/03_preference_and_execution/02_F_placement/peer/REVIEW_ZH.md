# Fresh F placement V2 独立源审

结论：**ADMIT_CONDITIONAL_SOURCE_ONLY**。在实际全文读取的新增控制、五处运行差分、完整安装与 metadata 入口范围内，未发现确定必须修改的执行阻断。此结论不替代新 F 的实际 normal、四模态返回、完整归档及 CONTROL admit，也不把 root 已报告的安装/observer 成功当作模型成功。

固定输入：source MF `ee4d9633a5504408e843b47915bc0b73a009027d7decd21b66a068ca851923c5`，13624 B；完整 source ZIP `60260758946123931f990c22b9de4edf5f10f8ecca141232b10de5aaef7a75f1`，218904 B。独立核 86 payload / 87 ZIP；父 544fbf 的 61 payload 中 53 原字、8 改变。8 个数值入口和全部 13 encoder 依赖原字，共 21 件；不把仅字节核对写成这轮全部数学重新证明。

## 读取范围

全文：`desktop_placement.py`、`desktop_performance.py`、`OBSERVE_PLACEMENT.py`；`CONTROL.py`、`DESKTOP_ENTRY.py`、`desktop_contract.py`、`desktop_io.py`、`ep_entry.py`；原 `ep_recording.py` / `ep_bootstrap.py`；source 外 `INSTALL_SOURCE.py` / `MAKE_FORWARD_INTENT.py`；完整运行差分、profile、ROOT_SEQUENCE、资源/计数说明、所有 normal/admit 模板。另精读继承 `desktop_admission.completed_unit` 的新 receipt/归档兼容关系。

295 项来源/原字/ZIP/请求绑定检查及 31 个 AST 通过：29 源 Python＋2 外部控制。没有导入候选模块，没有运行 observer、metadata builder、模型、reader 或 H；没有 tree/commit/ref 写入。每个读取路径和 SHA 在 `METADATA_CHECKS.json`。

## CPU 选择与读取边界

placement 必须由 root 提供准确整数 CPU 与原观察文件 descriptor。入口拒 bool 伪整数、相对/不规范路径、缺失 pin；按完整 SHA/EOF 读回观察，核本 source MF、passed/零模型、原 allowed 集、当前 allowed 集及对应非负有效 CPU counter delta，再设置单 CPU 并立即复核。没有隐式选第一核或自动求最好 CPU。

observer 只读 `/proc/stat`、allowed CPU 的三项 topology，及明确给出的最多 32 PID。PID→job 仍由 root 提供，不声称 observer 证明归属；`starttime_ticks` 正确取 `/proc/<pid>/stat` 去 comm 后第 19 索引。未给 PID 不等于没有其他任务。0.5 s 采样窗及忙闲计数只说明该窗口；不保证独占、未来空闲或性能。

observer 从原 START 使用 30 s 绝对期限、CPU20/25、AS256MiB，normal45 s/384MiB。输出在固定新 root 的 create-only 命名空间；同路径重入拒绝。若提前失败或被硬终止，只能依赖已耐久文件和原 normal，不虚称已有完整 observation。源码观察前后完整 pin 相同。

## 观察器回调与原 ABI

`Budget.check` 的前后 `time_check` 保留时间检查；`Checkpoints.mark` 写文件时仅调用 `budget.time_check`，不再次调用 observer。`in_sample` 与 `sealed` 防止递归/封口后采样。读取的 `Calls.number/captures/failed/rows` 与原 `ep_recording.Calls` 字段一致，last-call 三个标志保持 bool，未查看 tensor 内容。

每条 sample 先记录 intended pin / attempt，再完整 create-only 写、fsync、读回和父目录同步后标记 complete。结束时复读全部 completed samples，并记录未完成 attempts。最多 96 条、单条 64KiB、总 8MiB；仍受原完整 96MiB archive 与成员门限制。超限会实际失败，不能靠观察说明忽略门。

source copy、环境/model open、四模态 forward、seal/typed readback、source-after、closing 的固定阶段采样均在原 ENTRY 时钟内。区间包含原保全、观察器和调度成本；不是纯 kernel timing。`/proc/<pid>/schedstat` 明确是主线程；wall−CPU 不直接标成 I/O 等待。最终 receipt 的 archive 后快照明确早于 receipt 自身写入，normal 仍是完成状态权威。

## 控制、时间和归档

`DESKTOP_ENTRY` 原 ENTRY 通过环境变量交给 `ep_entry`，没有在 CPU 选择、来源检查或环境扫描后重置。1200 work＋180 closing / 1380 总限、CPU1260/1320、AS16GiB、1440 normal、typed raw72MiB 均保留。closing 使用同一锁定期限；观察 close 异常将 code/outcome 置失败；最后 flush 后 `_exit`，不取消原定时器以增加退出宽限。

源/输出改为新 `/data` 命名空间，原模型、venv、observed 与 V4 preparation 留在原路径，精确环境转移 gate 原字。`ep_entry` 的 min-affinity 发生在外层已选出的 singleton，未扩回 CPU 集。F-only 的 unit/CONTROL gate 仍拒 R；遗留 replay 模板不是本版新增 R 资格。

安装 normal 的 `stdin`、完整 source ZIP/MF 及 `-I -B -S -u -c` 代码原字一致。安装器仅 create-only 写这 87 件、逐件 fsync/读回和 29 AST，失败复位 passed；不导入候选或运行模型。原 120＋30 安装期限、180 normal 不加。

MAKE_FORWARD_INTENT 先核 manifest 和三个 metadata 模块再导入；60＋30 与启动前 90 s 防护共用 START。它保全实际 placement 选择/观察原字，固定两开发 packet / 四 observed 原 pin，仅产生 CONTROL 请求。全部 future actual/CPU 仍 null，`preparation_pass_inferred_here=false`、`forward_pass_inferred_here=false` 保留。

成功消费仍先核完整 normal、合法 stderr 分类和 stdout 的 receipt 语义 JSON，再全归档 SHA/CRC/EOF、原科学 binding/source before/after、12 calls/42 captures/44 frames 与 typed report。新增 receipt 字段被完整语义比较保留，不删除原日志、不合成旧回执；新 source whole MF 与 entry 不冒充旧 08d/544f。

## 结论适用边界

旧 fresh F 的视频阶段超时仍是失败；N1 `/data` 的成功仅是另一已保存执行的动机。V2 同时改变 CPU 选择和存储位置，即使后续实际成功也不能独占归因于其中一项。这里没有新质量、性能、NDU、全网梯度、当前环境永久有效或全部下游兼容的结论。下游硬锁旧 whole MF/entry 的 consumer 必须另行明确接纳新来源。

没有要求更改冻结源。root 按原请求、原预算和实际来源执行；最终实际资格仍以真实 F 结果及独立完整读回为准。
