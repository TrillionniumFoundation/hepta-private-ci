# 可训练二次 critic：一次性32候选→封存→10参考资格

状态：SOURCE_ONLY / NOT_EXECUTED。固定ROOT core cf793fbe…与原6535 B fixtures逐字复制；
degree5参考cd0dcfae…原字节不改。独立新namespace trainable_critic_qualification_v1，
不覆盖joint26、ROOT core或独立参考源包。此文件不是实际RUN或执行授权。

## 1. 来源与接口

候选四源来自root_trainable_critic_core_v1，包名joint_mass_trainable_critic_v1。
候选公开API为directional_moments(JointDirection, deadline_ns=..., operation_limit=...)。
参考是此前独立的polynomial_reference，增加critic_direction但不读取候选伴随。
原ROOT fixed fixtures保留10P22R次序/字段/价格域，无抽样、无改例、无重试。
旧joint26捕获/不可变原件/首错机制完整源副本保留于source_history，
q_evidence和q_clock逐字复用；其他派生及新增比较模块由DERIVATION_MAP逐件标识。
旧来源清单只证明其历史身份，不冒称整套旧运行树都被重新执行。

SOURCE_FREEZE包含所有45个执行/依据/文档/历史文件。
运行时精确核source集合、字节、行数、SHA256和Git对象字节身份；
Git对象哈希只是本地内容身份，不发Git请求。模块还核__file__/spec.origin、
包__path__、本地函数code filename以及同名义类型。
禁止预加载候选、reference或qualifier，禁止pyc。输出根必须create-only。

入口由Runtime未来以同一固定Python3.12命令绑定：
python -B -I SOURCE/RUN_QUALIFICATION.py --source-root SOURCE
--source-freeze SOURCE/SOURCE_FREEZE_V1.json
--source-freeze-sha256 EXPECTED_SHA256 --output NEW_OUTPUT_DIRECTORY
上列仅接口示意，没有在此运行。freeze哈希来自末审控制清单。

## 2. 固定调用预算

候选32次：10返回+22首拒。每例操作门4096；R21保持例外operation_limit2100。
每例deadline=min(phase_deadline, 当前单调时钟+5秒)；R22明确传0。
所有32原件先封存且回读后，才导入10次参考。拒绝不调用参考，P01不再调用旧fixed-C模块。
参考每次8192步/524288位/5秒，原source字节未改。整个science phase240秒，
大于42×5=210秒并留30秒宿主准入/校验/保留时间；预算不足即失败，不扩帽重跑。

每个候选ENTERED先落盘；真正进入调用前才递增attempted。
OBSERVED保留原返回/异常、请求deadline、候选work、输入前后和检查。
每例另建递增PARTIAL，列仍未进入的固定ID。
参考同样保留ENTERED/原输出或原错误/各例PARTIAL。
fixture工厂的内部positive表构造属于host成本，报告不将其当新的candidate调用。

## 3. 源和结果封存顺序

SOURCE_BEFORE；
32×(ENTERED,OBSERVED,候选PARTIAL)；
CASE_SEAL（封存前97件、加封存98件）；
源码/模块复核及98件回读；
REFERENCE_MODULE记录实际导入起止时钟；
10×(ENTERED,OBSERVED,参考PARTIAL)；
REFERENCE_SEAL（31件reference原件含REFERENCE_MODULE）；
SOURCE_AFTER、HOST_TIMING、QUALIFICATION、TERMINAL_GATE；
最终完整inventory与flush后的phase终门。

任何候选/参考错误都停止后续科学调用，未完成字段与未进入ID保留。
不能先计算参考再仅把import时间放在seal之后，也不允许重算候选补输出。
记录passed在原判断加入内存列表后再assert；证据仍需完整实际写入/readback。

## 4. 精确数值门

六总矩、各branch的质量/方向、支持类型、两矩/方向逐项等于独立商式。
正质量还核全posterior、C二次式、g、psi1、psi2、r及四项方向分解。
边界核birth posterior/value、普通null字段和显式critic方向0；二阶项A4/A5保留。
详细代数与手算锚在COMPARISON_RULES及basis/HAND_ANCHORS。
所有等式是Fraction精确比较，不用FD/浮点/Decimal容差。

参考每例steps固定，合10970；两满形状P01/P07候选2934。
R21必须WORK_LIMIT、attempt2101、completed_branches1；R22必须DEADLINE、
attempt1、completed_branches0、expiredtrue，仅覆盖预先过期，不称late partial资格。
普通拒绝必须精确名义异常/首拒code且无部分结果，保留真实work而非填0。
候选Work、reference步数和host比较费用分栏，绝不强迫三者相同。

## 5. wire、文件与资源

FIXTURE_WIRE_BOUNDS给出候选3150位、参考3640位的固定表上界，
因此wire可用4096位；它不替换一般输入的524288位内部帽。
分子分母均十六进制，保留tuple标签和dataclass名义标识。
wire最多25000节点/32层；字符串最多131072 UTF8 B、metadata整数最多256位。

科学输出正常134件，含FAILURE时最多135件；显式白名单由固定ID×已声明suffix组成。
单件2 MiB，总32 MiB，包含已写partial和各manifest；正常纸面上界20928 KiB。
预定正常类型/字段超过帽也判失败，不能截掉科学字段后报通过。
unexpected失败最多按原保留机制尽力保存；若I/O或容量阻止完整保存必须由外层标不完整，
旧passed JSON、提前写出的TERM或stdout都不能覆盖失败exit。

入口要求实际1 CPU affinity、硬AS512 MiB、硬FSIZE2 MiB、Python3.12，并在末尾读回。
没有aggregate cgroup承诺，没有网络/下载/媒体/子进程/native/Torch/模型调用。
本science入口不创建supervisor；Runtime需另绑定已有已审监督器与总tree/cleanup/交付帽，
且总外层至少覆盖240秒phase以及启动和清理。外层未冻结前不称可实际运行。

## 6. Deadline与首错

PhaseClock持久expired flag；SIGALRM只负责触发，后续每个科学入口/检查/循环及最终flush后
还核monotonic deadline。保留期间捕到deadline不能导致下一候选/reference继续。
候选/参考5秒守卫维持原文；没有声称能抢占单个大整数primitive。
程序不得覆盖已有timer。首个primary连同traceback先登记；
write/fsync/readback/close、partial、diagnostic、disarm中的新错仅记secondary。
若此前无primary，保留或cleanup失败成为真实主失败。
已经写过的QUALIFICATION/TERMINAL_GATE永不覆盖；后继失败单独FAILURE/外层exit表达。

## 7. 成本与接受范围

host记录source/module准入、fixture构造、名义输入指纹、候选整阶段、参考含比较整阶段，
并记录main实际wall/CPU和资源。时段从CLI解析后main开始；启动/import/CLI、
回执后的动作与outer交付另由实际transport测量，不冒称已涵盖。
比较Fraction primitive总数未计时保留null；全费用、physical calibration始终null。
实际接受必须ROOT正式门、Runtime唯一一次调用、exit0、监督/ECHILD、
134件完整/容量、source与module身份、240秒phase和每例数值门共同成立。

这项资格只验证已声明有限仿射联合质量与可训练二次critic方向。
不验证一般NN训练，不给执行权，不解决真实encoder、HCSN、P更新或自然校准。
旧负结果、UNKNOWN及旧来源包均保持原状。
