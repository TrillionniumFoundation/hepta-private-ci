# Robust successor 请求解释器 v2：独立窄复审

## 结论

限定修订范围内未发现新的确定源码阻断。旧 metadata 的真实失败保持；新请求把三条物理入口接回原已声明的物理解释器，没有改变运行 epoch 的认证标准。结论是 SOURCE ONLY 的接线审查，不是新装配、metadata、32资格或模型端点执行通过。

本次完整读取12个新文件、8个父版本/原实际计划、13个消费者/运行 profile/旧失败原件，共33个不同文件270584 B。末次再次全文读取，文本、长度、SHA及version均与首次相等。未运行H、候选、AST、import、资格、模型、AD、LP、Native、Git；未读取控制侧件。

## 1. 差分精确性

对 MECHANICAL_REPLACEMENTS 的六个目标逐条核精确出现次数，再用原全文有序替换；六份最终完整文本与新文件逐字相等。REVISION_02.patch 两个 hunk 独立应用，合计+3/−3，与新装配入口和 LOCATIONS逐字相等。

- assemble_successor.py 只改 SOURCE 和 RUNTIME 两个字面路径。
- LOCATIONS 的10个输出/cache路径全部进入独立 runtime-v2；长度仍1159 B。
- 133个 canonical成员仅 LOCATIONS.proposed.json 的来源路径与SHA变化，其他132项 path/bytes/SHA完全相同。
- 原实际 SOURCE_PLAN.json 的133个成员与旧map逐项相同；不能拿旧计划SHA充当新计划SHA。
- 六目标中其余map、请求、publication模板和预算元数据的变化均被明确机械替换表覆盖，没有隐藏代码变动。

本审未重新执行133成员物化；原未改源的更大范围结论仍是既有审阅范围。

## 2. 五请求与实际消费者

|阶段|固定解释器|核对结果|
|---|---|---|
|byte_assembly|/usr/bin/python3.14|新来源入口、新mapSHA；只字节物化；独立输出/root|
|metadata|原physical-recovery-v1/venv/bin/python|prepare_identity先调用原recovered_runtime.runtime_check，argv的root/plan/output/cache与新LOCATIONS一致|
|32有限资格|/usr/bin/python3.14|robust_boundaries仍核158-file profile的interpreter与实际sys.executable解析路径，不随物理请求改动|
|prelaunch|原physical-recovery-v1/venv/bin/python|两次原gate.snapshot；新freeze/publication/receipt占位必须由真实后续产生|
|science|原physical-recovery-v1/venv/bin/python|collect_once先原gate.snapshot；实际child command首项为sys.executable，故run_once继承同P|

P的完整路径为：
`/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/venv/bin/python`。

物理 profile 的 executable、sys.executable、sys.prefix、sys.exec_prefix和完整版本需同时一致。P与系统解释器程序字节SHA相同不足替代该条件。新请求没有修改recovered_runtime.py、RUNTIME.json、703成员runtime_extra、模块路径/包版本/线程/rounding及收尾门。

五请求的cwd均与v1相同；每个limits对象逐字段完整相等。--phase science、bootstrap长度/SHA、原子进程回收与最终SOURCE/输出检查均继承原文。不存在放开旧运行库或自动回退解释器。

## 3. 真实失败与新命名空间

完整读取旧metadata RESULT1687 B / e7136c743104b952bd71f3d739f580d80dddb0cb37353f353098c801950c6df9及其manifest，首错为same_explicit_physical_epoch；arrays_decoded/scientific_imports/model_calls均0。其7 opens、24 read_calls、11705751 reserved bytes、11705737 returned bytes与空cleanup保留。

该小结果自身不含H request digest，SOURCE_BINDINGS保留null，没有伪造。原job/双EOF等外部实际事实由Root记录；本审没有另查或重启H。

新RUNTIME输出根是runtime-v2，但物理RECOVERY/VENV/EPOCH路径和profile仍原值。新source_plan、SOURCE_FREEZE、publication及资格H保持未完成占位。实际metadata必须再经过原完整环境门；若环境变化，依旧失败。新目录不能用旧metadata/cache绕create-only。

## 4. 有限预算

手核源输入合计1048491 B，133→135。
Book请求数：2 map+2 entry+2旧freeze+1 helper+3×133源/目标+1计划=407，低于768。
新map33916 B比旧多2 B，两次读取使完整Book预声明上界为4332797 B，低于32MiB。
总写上界1048491+1048576+4194304=6291371 B，低于8MiB。
bootstrap helper与末尾两artifact读取在预算文档中另列，未被冒充为Book计数。

assembly45/55/60秒；metadata90秒；资格100/120秒；prelaunch30/90秒；science2400/2640/2990/3000秒、2GiB、CPU200、4GiB输出等均与原请求相同。没有给旧失败续时或静默增帽。

## 5. 审查边界

没有由新v2 SOURCE ONLY推导任何H0、32项通过、原10/新14槽通过或鲁棒NDU改进。这里仅认证已读修订与实际消费代码一致，原五门+新增四门、固定512输入/96字/8槽/顺序、旧失败及未运行槽语义均未改。

完整读身份见READ_IDENTITIES.json；该清单保存原路径、完整SHA、字节和首末version，足以定位复审输入，不复制整个源树。
