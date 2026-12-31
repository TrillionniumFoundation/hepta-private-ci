# general-K 本地两角色 owner

状态 SOURCE_ONLY。原 a7bc93e7 数学15成员全部原字复制到 source_verified；原70c41 source/actual与其18c530 owner不改。新root为本文件所在 polytope_allocator_local_v1，producer_v1和reader_v1尚未创建，reviews与logs只是空准备目录。

## 最小运行次序

1. Root全文审 owner.py、OWNER_ADAPTATION.patch、PREPARE_NORMAL.py及固定数学source。复制 reviews/PRODUCER_ROOT_REVIEW.template.json 为同目录 PRODUCER_ROOT_REVIEW.actual.json；由root填写 approved:true，其余source/owner identity保持。作者未代填。
2. Root只运行 metadata PREPARE_NORMAL.py --mode producer --review <该actual review绝对路径>。它只读取/校验来源并O_EXCL保存 PRODUCER_NORMAL.actual.json，绝不执行owner或数学。该normal是可直接传给exec_command的对象：本地timeout180秒、TERM后5秒KILL，python3 -E -s -S -B -u，完整stdout/stderr重定向到新logs，noclobber禁止覆盖。
3. Root唯一执行该normal，完整保存工具normal/start/最终exit与两条日志。owner的passed只表明该角色完整关闭；数学ALL_GAP_TARGETS_MET或BUDGET_HOLD在 math/RESULT.json及SUMMARY独立保留。不可用前者代替后者。
4. Root核producer实际exit0、完整RECEIPT/OUTPUT_MANIFEST原字pin、完整stdout==receipt且stderr空，再填 READER_ROOT_REVIEW.actual.json.parent_observation：严格整数exit_code0、receipt和output_manifest各{bytes,sha256}、两个实际producer日志绝对路径。根批准reader approved:true。尚无这些实际时不生成准入。
5. 运行metadata PREPARE_NORMAL.py --mode reader --review <实际reader review>，生成新 READER_NORMAL.actual.json；root执行一次。reader是独立Python进程，只import verify_polytope，不import producer、不求QP/root。

两个*_NORMAL.template.json已列出精确metadata准备argv和未来路径；它们不是已经批准或执行的normal。根审批是现有用户授权下的独立来源审查步骤，并非新增等待用户批准的要求。准备器不修改任何review、不填实际观察。

## 来源与输入

owner严格锁数学MF a7bc93e783196b2602adb39a38948c7c1cea81935db0c1fb062eb07593c5179d及完整固定输入5ea24d031dd713f819b24a3b19c1665e2ebc57684bda145aa9092ba90d59890c。每角色完整15源成员和owner自身前后逐字/稳定token核对；无pycache（-B）。reader还把producer SOURCE_BEFORE/SOURCE_AFTER逐项接到同一current source generation。producer所有完整文件经manifest/receipt及root真实观察绑定，reader逐原件全字读取；全过程不重新运行producer。

root正常的完整tool封套与外部normal/stdout/stderr由root保全，owner不冒称证明调度器。runtime字段始终local，H_execution:false。source_verified已完成纯字节/CRC/AST复制，见SOURCE_PREPARATION，不是数学实际。

## 精确差异与预算

原Clock类除任务错误文字外AST原字：每角色work120、close30、absolute150；CPU90/120、AS768MiB、FSIZE8MiB、NOFILE64、单CPU、nice15。close在普通异常处理与文本格式化之前安装，最早deadline不延长；完整初始化源读仍位于clock.setup后的try内。新库原RESOURCE建议的120/60/180是未批准owner建议，本本地后继明确采用已审更短close/absolute。

每角色不可退款总帽96MiB、352文件，分成数学64MiB/288文件/单件1MiB和metadata32MiB/64文件/单件8MiB。单个tuple在任何写入前发布总/分类reservation；O_EXCL、NOFOLLOW、单链接、文件fsync+全字读回+父目录fsync后才登记complete。成功最多281数学+8metadata=289文件（reader仅保存摘要和完整观察），所以不再沿旧256上限。

metadata预留覆盖8MiB完整逻辑数学failure prefix、1MiB pending原字及identity、1MiB完整traceback、源前后/owner/review/process/manifest/receipt。这里本地FSIZE8MiB可直接保存该prefix，不套用云4MiB规则。固定source安装与四条外部stdio日志不属于各role Output ledger；完整源120187B已预置，日志由normal及root保存。没有硬目录quota或已保证完成的wall/CPU结论。

新增数学API必须传guard：producer(input_bytes,put,clock.work)、reader(input_bytes,read,names,clock.work)。AllocationFailure.prefix实际含Fraction，故仅该字段使用冻结producer自身encode精确可逆序列化，不能plain json/default=str；reader路径绝不导入此编码器。pending保存原字+原名字/pin。普通ValueError也经full traceback保存。close时间/不可捕获终止/底层写入失败可能限制尾部保存，所有捕获到的保全错误明确输出，不伪称完整成功或重新执行。

## 已做与未做

作者只做全文静读、父Clock AST比较、源ZIP CRC/SHA/原字和normal metadata检查。0候选、0保存数学、0H、0Git写入。两个库的原值与误差界、全部五例、拒绝/HOLD语义不变。独立root review与实际执行仍待进行。
