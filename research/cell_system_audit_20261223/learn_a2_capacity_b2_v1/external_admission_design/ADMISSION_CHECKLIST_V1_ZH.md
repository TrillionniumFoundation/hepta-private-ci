# B2 容量资格：独立外部准入清单

状态：STATIC_ADMISSION_DESIGN_ONLY。本文只读已冻结运行器形成规则，不是实际资格结果、root GO 或正式 study 授权。没有执行 build、资格、CLI、Reader、native、模型或数据读取，没有修改生产合同。实际新 binary、build、GO、job、结果的身份必须从原件取得。

## 1. 已确认的 PASS 风险

wrapper_capacity.py（8419 B，a086d916a86ce2a81f762fbfd06ac72490a7c0264bf714da68da025674c5027b）在写 wrapper RESULT 之前决定其 PASS，写完才采样外层实际结束时间。因此可能出现 wrapper=PASS、写盘跨过原 deadline、OBSERVED=FAIL、原进程非零退出。原件应全部保留，不能因先读到 PASS 而准入。

当前冻结 storage_contract.qualified_a2 检查 wrapper/child 门；原执行计划明确要求 root 另外核 h 权威终态和 OBSERVED。本方案将外部责任明确为 H∧W∧R∧T∧O：
H 是原 h 作业成功终态；W 是 wrapper PASS；R 是 child RESULT PASS；T 是 child deadline gate PASS；O 是 outer OBSERVED PASS。
任一缺失、unknown、取消、超时、非零、来源或时间错配均不允许后续准入。未知不能填 0。

## 2. 必要原件与固定来源

资格根为 /home/alex/work/cell-fcf2-learn-a4-b2-capacity-qualification-static-20261223-v1/。
资格 manifest：69b32b8c2afe9fb99c8636ebb6b81ba4e549fe2de2e752dc7fc3a4f9572cf144。
执行计划：b1ac3f58f31172f796a1a766dbfd3b0b556aa6481c8f7ade4b4c32415d52170e。
新 A2 source manifest：636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1。
资格 core manifest：a0235c57aae45bb69aa18f39b6da9b116cd72c6e0354da1aca935c40dc6e84e7。
完整旧/新静态 pins 见本目录 ADMISSION_SOURCE_PINS_V1.json；不把未产生的动态值写成计划值。

证据根为 /home/alex/work/cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1/。读取原 root qualification GO、BUILD_RESULT_B2.json、实际新 binary 的 build pin、原 h request/launch/权威 terminal，以及：
- CAPACITY_QUALIFICATION_INPUT_B2.json、CAPACITY_QUALIFICATION_B2.command.json、原 stdout/stderr；
- CAPACITY_QUALIFICATION_WRAPPER_RESULT_B2.json、CAPACITY_OBSERVED_INTERVAL_B2.json；
- capacity-qualification-b2/RUN_BEGIN.json、RESULT.json、TERMINAL_DEADLINE_GATE.json、SOURCE_LINEAGE_BEFORE/AFTER.json；
- 六 case 的 input/BEGIN/PROCESS/CHECK、Python RESULT 及原生产调用记录。

每份记录 host、原路径、bytes、SHA256。只读小型元数据，不导入候选模块，不读取/哈希 padding，不打开正式 T/V/E。拒绝 JSON 重复 key、NaN/Infinity；时间/计数必须是真整数，不能把 bool 当 0/1。缺字段保持拒绝，不填默认值。

## 3. H 门：原作业实际终态

host=pocket4，唯一 key=cell-fcf2-a2-b2-capacity-six-cli-20261223-v1。实际 request 的 /usr/bin/python3、-B、冻结 wrapper 路径、--go-sha256、cwd、env、资源必须与原计划及实际 root GO 一致。静态计划的 execution_authorized=false 保持原样；权限来自后来实际 GO。

从 h 原权威回执核同一个 job/request/key 的成功终态、exit0、无取消/超时/未观察的工作状态，保留实际 schema/字段路径和 raw pin。不能以 shell exit0、stdout PASS、queued/started 或 wrapper 自述替代。不虚构尚未读取的 h JSON schema，不接受调用者裸填 authoritative=true。若实现 metadata adapter，必须先绑定原格式；无法唯一连接 job 就 BLOCKED。

h 外层240秒仅是终止/清理边界，不为资格180秒续期；实际资源为2GiB、CPU100%、nice15。资源失败或不确定子工作状态不能靠计划字段覆盖。


## 4. W/R/T/O 必须连接同一批原字节

W.schema=hepta.research.har.a2-capacity-wrapper.b2，status=PASS、error=null、original_child.returncode=0。原 child 对象必须与原 command receipt 相等；命令使用实际 INPUT pin。W.original_result 与 W.original_terminal_deadline_gate 分别逐值等于另读的 R/T，RUN_BEGIN 与 INPUT 全等。

R/T/O schema 分别是 hepta.research.har.a2-capacity-result.b2、hepta.research.har.a2-capacity-terminal.b2、hepta.research.har.a2-capacity-observed-interval.b2，三个 status 均 PASS。T.original_result_status=PASS、reader_reexecutions=0；O.within_original_deadline_after_result=true；W.model_reexecution_by_wrapper=0；所有 automatic_retries=0。

INPUT/GO/build/W 的 source/core/qualification/runner 身份相连。build.status=SUCCEEDED、returncode=0，product_head=555b6055d7ff17abf1e503821dd95f9839213511。新 binary path/bytes/SHA 在原 build、INPUT、lineage、W 与正式资产声明中相同，不能用旧 binary 补齐新 build。SOURCE_LINEAGE_BEFORE、AFTER、R/W.lineage 全等，原 source_before/after 对应范围一致。

## 5. 原180秒与原时钟

令 s=INPUT.original_started_ns、d=INPUT.original_deadline_ns，严格要求 d−s=180000000000。R/T 的 s/d 同原 INPUT，O.original_monotonic_start_ns=s。核：
s ≤ R.actual_end_ns ≤ T.after_result_write_ns ≤ W.wrapper_after_all_verification_ns ≤ O.actual_monotonic_end_ns < d。
O.observed_elapsed_ns=end−s，且 0≤elapsed<180000000000。恰好等于 deadline 不通过。

O.clock_id 必须是本次 CLOCK_MONOTONIC|boot_id|time_namespace；与原环境及实际输入 clock 连到相同钟域，不能以 UTC 或另一 boot/ns 的数值代替。六 BEGIN/PROCESS 的原 deadline、实际开始/结束及顺序须与 s/d 一致；没有同钟域依据时不拼接时间。

O 的 bootstrap_before_main_included=false、final_interval_receipt_write_included=false 如实保留。最终 OBSERVED 自身写入、stdout、解释器收尾由原 h 终态记录，不能声称计入它自己的 elapsed。嵌套子过程时间不相加；full_historical_total_active_ns=null 不能转0。

## 6. 固定六 CLI、17 Reader，未知项不能被预期值覆盖

R 必须同时满足 6 attempts、2 successful、4 expected_refusals、17 Reader、0 native、unknown_reader_upper=0、official_data_rows=0、production_study_executions=0、qualification_only=true；active_or_unknown_process、unverified_phase 都为 null。R.calls 恰六项，并与各 BEGIN/PROCESS/CHECK 原件逐值相等，不能只信汇总。

固定次序：old_reject、cap_minus、cap_exact、cap_plus、actual_train、actual_owned。第一项唯一使用旧 V9，余五项使用实际新 binary。最后两项真实成功分别16/1 Reader；四拒绝均0 Reader，且必须命中原 capacity/profile 分支及规定原件状态，而非任意非零退出。每项 attempt=1、timed_out=false；BEGIN.input、PROCESS.command 与原文件和执行 binary 一致。

cap−1/cap 只资格初始 Ledger 包含边界：写 BEGIN/INVOCATION 后 terminal cap 失败是预期结果，不称满额成功计算。实际 train/owned 在另一人工 unit 完成，原 cap+1 padding 保留。完整 CALL、CURRENT/owner、数值和消费者断言来自冻结 verify.py 对原件的检查；纯元数据外门不会重跑模型或冒称新增独立数值验证。

Python 单列6 case、retained4/audit7，共11次函数调用；原 RESULT pin、case名单、输入/返回/异常与 R 引用一致。人工 UNKNOWN case 含合法 INCOMPLETE 前缀并阻断后续，不能因此误判最终 A2 unknown0；反过来也不能用最终 unknown0抹去人工前缀。旧20/gross2、旧30/133不重跑、不并入新分母。


## 7. 容量、来源及历史边界

lineage 只允许 contract.rs 完整字面量128MiB→512MiB替换，17个其余Rust和58个产品引用不变；旧 qualification SHA 固定660c74f40c422d3d75dcbe6a9eab03925880da22fdcbb72e919e3e3f8a58f6ad。新6/17不等于重测旧30/133，旧证据也不能替新binary背书。

R/W 实际 cgroup memory_max_bytes 必须为正且≤2147483648，cpu_max=[quota,period] 满足0<quota≤period，并与本job实际cgroup相连。rlimit_fsize_changed=false；继承软限为原平台无限或≥536870913。不能提限来通过，不能把 OOM/限额/未知终态解释为成功。

资格 logical_output_cap=4294967296。原检查点及完整保留的终态树严格小于它，核目录元数据而不读 padding。padding合计3623878659B，原件不截短/删除/压缩替代。生产每unit=536870912、active=1200000000000ns、RSS=2147483648、entry_limit=131072不变；资格4GiB不替代正式限额。56单元、共享/56、112终端后E、数值算法/种子/候选/阈值都不由此资格改变。

旧B1失败和历史unknown保持原样。B2是显式容量新版本；本有限工程资格没有训练更新、正式数据、HIA或E。不报告“同旧容量通过”或“完整历史成本已知”。

## 8. 跨主机副本必须显式连接

原 q.parent_qualification 是 Pocket绝对路径，ROG无法直接读取。允许新独立 core 增加本地 FilePin，但必须核目的 bytes/SHA 同 q 原 parent pin，并固定660c…；原q字节和内嵌路径不修改。_roles/资产登记若增一份明确副本，应在新core diff和正式input manifest保留。

同理外部准入receipt中的原 host/path和目的副本path分列，所有小原件保留同bytes/SHA。不能字符串替换整份旧receipt。新 formal core 若仅改metadata读取/外部门，仍应给明确新manifest和diff；容量资格5个受测模块需逐字不变，不能把新core冒充原a023…全量已测。

Pocket合格binary的ROG迁移只证明同字节传输，不能称ROG动态资格。新增metadata准入可以消费同字节原件，不因此运行A2或重新构建。

## 9. 可落地的独立外部receipt

建议 root create-only 生成 ROOT_B2_CAPACITY_EXTERNAL_ADMISSION_V1.json。它须绑定本清单pin、实际 request/job/raw terminal、BUILD/GO/INPUT/W/R/T/O/lineage/六CHECK/Python RESULT 全部原pins，记录五门结果、具体跨文件等式、6/17/0/0实际计数、资源/时间、跨主机副本映射和未闭合历史边界。

只有全部明确满足时使用 ACCEPTED_FOR_FIXED_CAPACITY_DEPENDENCY；缺失或冲突用 BLOCKED_WITH_ORIGINALS_RETAINED 并列明原件。该receipt不是正式study GO。不得把待核模板写成PASS，不接受调用者自报h成功，不覆盖原证据、不自动重试。实际h schema未连接时保持BLOCKED。

后续新core如消费该receipt，要与实际q/W/O/h输入pins逐项一致，不能只检查“root已通过”的布尔值。root最终正式GO也应绑定该receipt及其原件身份；反之没有新core接线时必须由root在正式GO明确完成外部门，不能仅聊天声称看过。

纯metadata实现只读取允许的元数据清单、检查固定schema/类型/等式和raw SHA，禁止执行shell、导入生产模块、解析正式payload或调用模型。h adapter是对实际原终态格式的显式连接；本文不预设未见过的字段。可重审的判断依赖原h回执可信来源和root权限，不是密码学来源真实性证明。

## 10. 有限metadata负例建议（只设计，0执行）

在新core准入源冻结后，名册仅覆盖本次真实缺口，不重复旧科学资格：
- W/R/T均PASS，但O为FAIL/超过原deadline，必须拒绝；
- W/R/T/O均PASS，但原h取消、非零、UNKNOWN或job错配，必须拒绝；
- 把另一run的O/INPUT、另一个新binary或改过parent副本接入，必须拒绝；
- 完整同字节parent副本与实际五门绑定的正常输入，才可返回已审准入材料；失败后不产生可消费材料。

这只是建议范围；确切正/负例由新core的真实接口冻结，root统一GO。没有新增模型、Reader、native、数据或旧资格执行。实际原件未齐之前，本报告不作任何实际PASS判定。
