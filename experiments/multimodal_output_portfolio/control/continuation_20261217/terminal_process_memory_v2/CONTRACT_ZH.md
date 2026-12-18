# Terminal-table V2 成本观测：第一可独立合入阶段

## 固定身份与状态

- 基线：fc6733d6e51548528c5a2c9a9ea077eecc23f677，tree b389d524d766de0c159cf543e6708b3165b24cfc。
- 新 3 源、旧 5 源只追加，共 +464 / -0；新非测试模块 272 行，全部候选仍未编译、导入、AST 解析、测试或格式化。
- ROOT 的既有工程门没有覆盖本阶段；实际 just test / fix / fmt 与必要原件由 ROOT 后续固定新 source 单次安排。
- 这是 TerminalCellProfileV1 真实拟合上的显式新过程观测。HEPTTB01 不是 SparseConfig；本阶段没有实现通用 CellUpdatePortV1 或 NDU credit。

## 已实接的生产路径

新增 typed TrainBoundProcessObservedV2，经原 64-slot native actor 队列和 Fleet admission 接入。
调用者只给原 policy、owner dataset、terminal profile、Generator 签名关联、WorkControl 与新过程预算。
调用者不能传预训练 artifact、内存观测、批准标记、伪造 meter 或 writer。
原 train_bound_observed 继续执行 Memory source 读取、真实 with_writer、签名关联、owner terminal-plan freeze/fit、ledger 与 Memory 后复核。
该旧入口复核 receipt 与当前 active records，不重新验证原 Evaluator freeze 签名；本成本阶段没有把调用者 receipt 升格为新的 owner-generated frontier。
新包装保留原 WorkControl 的同一 deadline/cancellation；Clone 不创建新预算窗口。
最后一次进程观测之后再次核实际 required_units 的 control，随后仍走 native actor 的最终 owner admission 检查。
新增 Reply / Error 只是 process-local Rust 枚举；没有 JSON、CLI、授权令牌、网络协议或 signer 入口变化。

## 新预算的精确定义

SharedTerminalProcessBudgetV2.maximum_reported_process_peak_bytes 限制两次 OS 报告的全进程 VmHWM 数值。
Linux 的固定 /proc/self/status 每次最多读取 65,537 B，超过 65,536 B 拒绝。
只解析唯一 Pid、VmHWM、VmRSS；单位必须 kB，以 checked 乘 1,024 转 bytes。
保留两次原文、Digest32、PID、报告高水位与 resident 值；缺字段、重复、溢出、PID 不符、resident 高于 peak 均拒绝。
非 Linux 返回 UnsupportedPlatform，缺测返回拒绝；不猜测替代数值，也不设置进程或 cgroup 内存限制。
基线已高于预算就不进入 fit；after 高于预算、缺测、PID 改变或高水位倒退，销毁本来成功的 candidate。
高水位是整个进程历史及并发线程共享的报告，不是本次 fit 独占峰值；不计算 RSS 差分来冒充本次分配。
Linux 文档明确 VmHWM/VmRSS 可能不精确；本预算只约束所观测的报告值，绝非真实物理内存上界、硬 MemoryMax 或完整采样。
两次观测也不能检测中间所有 reset、所有临时峰值或子进程资源；可信本机 /proc 语义是运行前提，原文 hash 不是 OS 身份签名。
原 CellUpdateBudgetV1.maximum_working_bytes 未改义；原 TerminalCellFitWorkV1.peak_working_bytes 仍 None，require_cell_update_memory() 仍拒绝。

## 失败与时间

既有 completed_sample_units / completed_cell_units / required_units / fit elapsed 原样保留，不用理论循环数充当已完成工作。
原 fit、source、ledger 或 native runtime Err 保持优先；后续 memory_admission 独立保存在 process_work 中，不覆盖先发生的错误。
尚未进入拟合时 fit_work=None，含义是未进入，不是零内存、零成本或已完成清账。
observed_elapsed 使用 Instant，窗口为本次 native dispatch 到最后进程观测和 control 检查；不含队列等待、回复构造或更晚的最终 Fleet admission。
队列等待仍消耗原 WorkControl 创建时开始的 deadline。该门不提供中途 OS 硬终止。
最终 owner admission 变化会销毁成功候选，并保留 process_work 和已完成 fit_work；已有失败保持原 Err。
panic、进程死亡、OS 强杀或回复丢失不能承诺完整回执；本阶段没有写入新的耐久成本账。

## 必要验收，尚未执行

两个独立 unit tests：报告历史峰值不可用“本次差值为零”规避；缺测/倒退拒绝；单位、PID、溢出、重复和缺字段拒绝。
已有 native_original_sink_to_bound_training_publication_load_and_current_use 真实签名 fixture 新增四个 request：
成功、进程既有峰值超出 1-byte 报告预算、已取消、实际样本不足。
Linux 成功分支使用真实 /proc 观测，核原文摘要、PID、实际完整 artifact/source digest 与旧路径相等、partial work 与原 Err。
原 V1 内存依然缺测拒绝；后 admission 转换保留完整两类回执；各次 owner ledger 快照全相同。
非 Linux 四次均明确 UnsupportedPlatform/Unobserved 且不进入 fit，不把该分支称 Linux meter 通过。
这是两个新增 test leaves 和既有一个 test leaf 内四次 request，不虚增 test 数量。
Agentd 当前 Cargo 没有 pretty_assertions dev dependency；沿既有断言风格，不为本阶段增加依赖或改 lockfile。

## 后继最小阶段

下一阶段仍待实现：私有 Terminal-table update candidate，从真实 owner-resident base 得到 generation/manifest、完整表参数集合和当前 registry。
结合实际 owner dataset frontier/correction/revocation cuts、真实 source relation、这项新成本回执生成 owner binding，再由受检 publication 要求该 lineage。
本阶段不会把调用者 profile/generation 当这种新 update binding，也不把条件均值目标叫动态 NDU credit。
旧独立训练/发布兼容入口保持原有授权语义，新的观察成功没有扩大任何 grant、选择、执行或部署权限。

## 原始依据

- 固定 root AGENTS.md：faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；codex-rs、hepta-agentd、src 三个嵌套 AGENTS 正常查询均 404。
- 原 WorkControl：e5d070ea8162e98353961aa133636c5d965bbfdc；原 observed fit / runtime / consumer 前像见 SOURCE_MANIFEST。
- 本次读取 Linux man-pages 的 [proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) 与 [proc_pid_statm](https://man7.org/linux/man-pages/man5/proc_pid_statm.5.html) 相关正文摘录；只用其报告字段/不精确性定义。
- Library 路由已读；本任务是已外部同步 Git 项目，候选留在指定 publication_queue 并 create_blob 保全，不另复制到 Library。
