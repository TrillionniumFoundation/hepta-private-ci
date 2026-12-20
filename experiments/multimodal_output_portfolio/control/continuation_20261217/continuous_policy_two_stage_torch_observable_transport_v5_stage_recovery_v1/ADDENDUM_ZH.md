# v5 纯字节 staging 的独立管理恢复

## 明确结论

可以复用已经正常上传、完整 size/SHA 仍一致的 v5 wire 与其中 21 个原 payload；无需为这次管理身份恢复重建 v6 科学包，也无需重新上传 1 MiB 相同数据。此方案是一个新增、单次、经 ROOT 审阅的管理恢复合同，不能把它写成原 v5 stage 请求的重放，也不能覆盖原冻结合同、attempt key 或 UNKNOWN 历史。

新 STAGE_PROCESS.json 的唯一变化是 idempotency_key：

- 原：`ndu-two-stage-index3-torch-observable-stage-v5`
- 新：`ndu-two-stage-index3-torch-observable-stage-v5-recovery1`

其他所有原始字节不变。新请求为 12,009 B，SHA256 `8964c4688c7a22961dc3b23dd912cff24249b55a41d90222a94e68faf278b76c`，Git blob `3f67b9cb9446c3dbe4abaa3edb421ad5cf343c25`。它包含完整可执行请求，没有占位符；本作者没有调用它。新的管理 attempt 记录使用 `ndu_index3_observable_transport_v5_stage_recovery1_start`，原 `ndu_index3_observable_transport_v5_stage_original_start` 保留。

## 为什么当前可以保留同一可写任务名称

已全文复核原 stage.py：11,248 B，Git `c39d05cdf1f52f6398eae7da592355f76d352db5`。它与新请求 args[5] 的全部字节相等；请求的 source/wire SHA 与原件一致。判断依赖的是源码中的排他所有权，而不是把目录缺失当成旧进程已停止的证明。

- 第 24 行初始 OWNED=False。
- 第 149 行先做 `TASK.mkdir(exist_ok=False)`，成功返回以后才置 OWNED=True。
- 所有 payload / checkpoint / environment 写入都在成功取得目录之后；第 83 行每个目标文件还使用 O_CREAT|O_EXCL。
- 第 206–207 行只有 OWNED=True 的实例才尝试发布 STAGING.json；该报告同样通过 O_EXCL 写出。
- 此纯 staging 源码没有 subprocess、科学调用、目录删除、文件替换或失败清理旧目录的路径。

所以即使旧 stage 的历史仍 UNKNOWN，两个固定代码实例也不能同时正常取得一个未被删除重建的任务目录：若旧实例先取得它，新实例在 mkdir 失败，OWNED 仍为 False，既不写 payload，也不写报告，ROOT 保持 science gate 关闭；若新实例先取得它，旧实例不能获得目录并继续写入。任何旧实例的迟到文件写入也不能覆盖新文件。恢复流程禁止删除、重命名、清空或覆盖目标目录来促使第二次运行成功；存在路径或异常就保留状态并停止。

旧任务目录的最新缺失观察用于恢复前像，不能被扩写为“从未执行”。原管理 job_dir 的缺失也不证明旧请求没有开始。正常 retirement/future fence 只证明原 launch 不能在未来首次开始；不据此宣称当前所有旧 process 已 quiescent。原 v2/v3 与本次 v5 UNKNOWN 均保留。

若新 stage 因已有目录失败，不能自动采用旧目录、清理它重试，或仅看到完整文件就继续 science。此恢复合同要求新管理 job 的正常 exit 0 加全量接收；未满足时保持关闭。该要求有意窄于“任意同字节目录都可以接受”。

## 必须补充并保留的实际证据

ROOT 已报告原 desktop job `1a293ea1fd1-774e-ca3e` 已按原 digest 正常 retire_unobserved、future launch fenced，并已正常观察到整个 v5 任务目录缺失、原 wire 与 checkpoint 仍在且身份一致。这些是 ROOT 的实际观测，本子代理没有重新调用 H。ROOT_REPORTED_PRECONDITIONS.json 明确标注证据来源。

在新 dispatch 记录中，应关联 ROOT 保存的原 retirement/fence 与本次 file_info 原始回执，保留真实 request digest、operation id、工具正常终态和完整 SHA，而不是凭本说明生成一个假 receipt。不存在新的“科学已执行”记录。已有正常上传观察可与最新完整 file_info 一并引用，不重新触发 upload/commit。

新管理 job 正常 exit 0 后，ROOT 仍须完整接收并核验 STAGING/environment、25 个 staged file map、21 payload、原 checkpoint、科学 source/INPUT 和 wire 的前后像，再决定唯一科学启动。STAGING.json 的 source provenance 来自同一旧 stage 代码，因此应在新的 ROOT 接收记录中同时绑定新管理 job/request identity，不能只靠报告 schema 区分旧新管理尝试。

## execute_now=false 的实际语义

已全文读取原 launch.py（22,561 B，Git `826ac6ead7aa722e1ac403136b2479f98d2048cc`）和 ROOT_SCIENCE_CALL.js。RUN.json / SCIENCE_PROCESS.stdin 的 execute_now=false 是冻结准备元数据；launcher 全文没有读取该字段，因此它不是 dry-run 开关，也不会阻止 process_start 真正启动 science。

launcher 在 305–323 行解析并核对合同、source/input 和已完成 staging；327 行排他创建 carrier；334 行要求新的 unit 和不存在 run_01；347–350 行记录 scientific_start_attempts=1 并调用 systemd-run 对应 subprocess。只要实际调用到这一步，execute_now=false 仍会执行科学工作。

因此保留原 false 和原全部 INPUT/RUN/source pins，不把它改成 true 来“解锁”，也不因它为 false 而试跑 SCIENCE_PROCESS。真正的 launch gate 仍是 ROOT 对新 stage 正常终态、全量原件接收的审核，加“原 v5 science 从未 dispatch、原 science attempt 尚不存在”的记录，以及 launcher 已有的目录/unit/预算检查。原 ROOT_SCIENCE_CALL 的注释不是自动 gate；ROOT 必须先实际完成上述证据链。旧 science 请求及 key 原样保留，且只能正式发起一次。

## 范围与状态

stage 的 128 MiB / CPU 20–21 / 工作 CPU 18 / wall 90 / alarm 100 / H timeout 110 不变。科学的 26/29 CPU、75/80 wall、85 alarm、30/31 RLIMIT、90 service、1 GiB/swap 0/单核限制不变。没有模型、菜单、候选、原 72 baseline 门、输入、trace、unit、carrier 或 science source 改动。

PROCESS.json 将以上前置条件和 science gate 明确列出；它是静态合同，不自行发起 H 操作。该包未执行任何 stage/science，也未移动 Git ref。旧 v5 包仍保持完整不变。
