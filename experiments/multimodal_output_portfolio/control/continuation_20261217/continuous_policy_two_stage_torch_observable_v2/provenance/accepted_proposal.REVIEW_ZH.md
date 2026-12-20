# 原 F32 index3 验证：最小可观察性差异提案

## 结论

建议只增加有界阶段 stdout，保留全部原科学代码、调用顺序、候选、阈值和资源限制。当前 import-only 成功说明原 Python 环境在这一次新诊断中能够导入 Torch；它没有验证 index3 的实际 F32 policy law，也没有确定原 c1b8 的失败根因。若要闭合原 index3 的实现验证，仍需要一个独立版本、独立目录、一次冻结请求的科学验证。实际 T 运行中不并发启动该验证。

本目录先交完整源码差异和理由，不准备或发起 H 请求。新源是审阅提案，未 AST/compile/import/执行。科学记录 schema 保持原格式；新增 stdout 使用独立 observability.v2 schema。执行身份另在 VERSION_SCOPE.json 固定为 observable-v2，禁止覆盖原任务。

## 已有证据支持什么

原 source 为 48,773 B / SHA256 1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de。原 FAILED exit1、checks=37590、policy_entered=policy_returned=0、自身85秒alarm和空科学产物保留。独立计数证明只将历史区间限制在最后一次 fresh_output_directory need 入口后、下一次 exact_Torch_version need 入口前，不能确定 mkdir 或 import 的进出。

新 import-only job 1a29334e151-774e-c302 的正常完整 stdout 为 7,361 B / SHA256 edf330cc36a535fea2f1186d42498a4d6677d73e2c3c0ede89f05815be36f616；stderr 281 B / SHA256 ed462b5a4b5363dcaa83879659497442b1d14285dc3aa3374db7c4f8a3b85b66。当前 ROOT_NORMAL 与两份原输出全字身份相等。

新记录的 TORCH_IMPORT_RETURNED 在 whole wall 6.562245143 秒、process CPU 4.89135914 秒出现，版本2.14.1+cpu；实际 cgroup memory.peak=267468800，memory.events 的 oom/oom_kill=0。一份5秒 native栈位于 importlib.get_data / torch._higher_order_ops 的导入链。这些事实只属于新诊断。不能把新栈投射到历史失败，也不能由当前成功推出旧故障是缓存、I/O、OOM或import中的某一行。

systemd-run stderr 的 Memory peak 3.4M 与进程内明确 cgroup 读数不同；本提案引用后者并保留原stderr，不混用两种口径，也不据差异猜测原2.4M记录代表什么。

## 精确修改

增加两个仅用于输出界的变量、一个 trace_stage helper，以及主流程中的22次调用。没有修改原 need、budget、alarm、runtime admission、catalog/index3 admission、query_law、Hamilton/fine64、leaf law、递归NDU或结果写入函数。SOURCE.diff 给出完整差异；EXACT_DELTA.json 给出20组精确文本插入和逆向全字恢复证明。

每条阶段只含固定 schema/label、序号、whole wall、process CPU、原 checks 和 policy entered/returned 计数。使用一次 os.write 写 stdout，不创建额外科学文件、不输出输入内容、参数、凭据、环境或argv。新增记录不调用 need，因此不增加原科学检查计数。

记录单条最多1KiB、总量16KiB、最多32条，固定成功路径实际为22条。超过输出界或短写直接失败，不伪造完整日志。没有新增采样线程、signal handler、timer、sleep或子进程。原 terminal success/failure JSON 仍是最终 stdout 行，七个科学文件名称和格式保持原状。原 carrier 依据七文件、manifest和正常退出收集结果，不将整个 science.stdout 当作一个JSON解析，因此阶段前缀不改变其科学完成门。

| 已完整收到的标记 | 可以确认的边界 |
|---|---|
| BEFORE_OUTPUT_MKDIR | 原 fresh_output_directory need 已返回 |
| AFTER_OUTPUT_MKDIR | mkdir 返回且 OUT 已赋值 |
| BEFORE_TORCH_IMPORT | 紧邻导入之前的原 budget 已返回 |
| AFTER_TORCH_IMPORT | import 返回；版本检查尚未由此证明 |
| TORCH_CONFIGURED_BEFORE_FIXED_MODULES | 原版本/线程/确定性设置已完成 |
| FIXED_MODULES_LOADED | 四个原固定源码模块已装载；随后runtime snapshot仍可能失败 |
| BEFORE_CHECKPOINT_BUILD | 模块装载、runtime snapshot和原同cgroup门已通过 |
| AFTER_CHECKPOINT_BUILD | layout parse与原from_checkpoint均已返回 |
| CHECKPOINT_VERIFIED_BEFORE_ADMISSION_SAVE | 完整checkpoint/参数原门通过，尚未证明ADMISSION落盘 |
| ADMISSION_SAVED | 原ADMISSION保存和全字回读已经返回 |
| AFTER_BASELINE_POLICY_QUERIES | 原baseline query_law完整返回；原后置参数门仍须通过 |
| BEFORE_CANDIDATE_POLICY_QUERIES | baseline精确一致门、115候选word安装及参数门已通过 |
| AFTER_CANDIDATE_POLICY_QUERIES | 原candidate query_law完整返回 |
| SEVEN_OUTPUTS_VERIFIED_BEFORE_FINAL_BUDGET | 七文件namespace原门通过；最终budget/exit仍须另行确认 |

BEFORE标记不声称下一调用已经进入。缺失AFTER也不能严格断定卡在该操作：信号可落在相邻语句之间，或后置日志本身可能尚未写出。只有完整收取的记录可用于定位；不把进程内准备打印的状态冒充已交付证据。每条记录携带原计数，能进一步区分policy调用进入与返回。

## 资源和科学菜单不变

工作CPU26秒/wall75秒，publication CPU29秒/wall80秒，自身alarm85秒，RLIMIT_CPU30/31秒，science service90秒均保留。source START/BIRTH不重置、不补偿日志时间；日志开销全部消耗原预算。没有继承 import-only 的10/11/20秒参数，更没有放宽原预算。

完整原 resource/菜单列于 PRESERVED_CONTRACT.json：1GiB/swap0/100% CPU、CPU0/nice15、AS保持原继承、FSIZE4MiB、NOFILE128、CORE0；carrier原128MiB、CPU20/21、alarm115秒、H120秒，以及原stdout/stderr各2MiB界不变。新日志只使用原stdout容量中的一小部分。新源50,621 B，仍在原64KiB源码读取上限内。

候选仍只选固定index3，完整full677d不换；115候选F32 words不变；baseline72与candidate72 policy调用不变；continuous_q/fine64_q/legacy_hamilton16三law、三profile和原32κ不变；fine64随机源/代价仍不宣称验证，仍无adoption。新增阶段不是额外科学查询。

## 为什么新的实现验证仍有独立价值

import-only没有创建模型、读取checkpoint、覆盖115候选word或查询72保存节点。实际T即使正常完成，使用的也是固定incumbent和episode-column控制器，不能替代index3候选的实际F32概率、fine64/Hamilton差异及质量/NDU结果。因此实现证据的缺口仍在。新的有界验证应为取得这些缺失结果，不应被包装成重复一次import来猜旧根因。

若ROOT决定继续，必须先完成新目录的source/input/launcher/RUN/stage/request全套immutable pins，验证正常stage并保留旧失败原始载体。VERSION_SCOPE给出了具体新task/unit/key；本次没有制造可误发的半成品PROCESS。实际T终态确认前不启动新科学工作，不因为当前导入成功就增加预算、改变菜单或自动重跑。
