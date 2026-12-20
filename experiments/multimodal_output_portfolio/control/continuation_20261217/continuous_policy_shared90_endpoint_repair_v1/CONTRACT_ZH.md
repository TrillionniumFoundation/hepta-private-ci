# endpoint_repair_v1 执行合同

## 冻结对象

目录：/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/continuous_policy_shared90_endpoint_repair_v1

执行源 repair_shared90.py；INPUT.json 固定23个已有输入，总2,524,042 B。读取自己的源与stdin原件后共25个read_pin角色；单输入2MiB、总已有输入6MiB帽保持。原v2源/INPUT/ROOT_NORMAL和全10产物、当前strict ROOT_NORMAL/RESULT均逐字固定。SHA、Git与本地路径在STATIC_PREFLIGHT.json；新源与INPUT pin在PROCESS.json。

只允许ROOT在完整审源后调用一次PROCESS.json中的exec_command_request。RUN.js给出同一实际调用，未执行。使用此前正常v2的primary Python3.12.16，NumPy2.3.5、SciPy1.17.0，-I -B -u；无H、云、网络、模型下载、外部子进程、项目模块import或HOME重设。它是一个新的小型数值producer，和任何Torch未知任务身份无关。

## 数学与公平预算

原full F32头1/14是不同的修复起点；原80iter训练的共同720B初值由历史admission/trace/normal绑定，不重跑训练。每目标固定3轮，每轮1个90维最小范数QP，SLSQP64iter/ftol1e-14、零修正初值，每轮完整7个trial。两目标相同η=2^-20、domain reserve2^-36、pre-RNE step∞≤1/8、原full投影距离∞≤1/4（QP full target使用1/4−2^-16内半径）。

原box4/hexagon、32κ、24原δ/γ守卫、所有profile都保持。解析质量Jac由相同mean routine计算；候选本身仍同时算mean、recursive_mean_variance、implicit_cubic_q8over9。QP原状态和不可用方向全部保留；有限返回点未过检查就用零修正继续完整trial，不能称为QP最优或已修复。

每目标额外8CPU/12wall；整次工作25CPU/40wall、封存28/43、RLIMIT_CPU30/31、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、45秒alarm、单核nice15。所有solver包装调用上限/全菜单计数在WORK_BUDGET.json，均在源内检查。没有新增cgroup或外部watchdog，保持原carrier的实际限制语义。输出每件≤1MiB、总≤4MiB，超限只能是不完整失败，不能静默裁剪候选。

## 产物与完整正常门

只创建新actual_one目录，不覆盖任何旧目录。正常完整必须exit0且publication_complete=true，并有：

ADMISSION.json、GRADIENT_CHECK.json、TRACE.json、CANDIDATES.json、HEADS.f32le、
NODE_LAWS.json、LIFT_CHECK.json、RESULT.json、RECEIPT.json、STRICT_FOLLOWUP.json、MANIFEST.json。

HEADS只含42个新460B头，总19,320B；原27整件HEADS以pin继承。TRACE记录6次QP和两侧campaign，所有输入后像必须逐字相等；输出在每次写入后全文回读。ROOT再独立核manifest/所有原字/正常operation与终态，不以producer自述代替正常回执。

任一输入、资源、solver异常、数值不变量或封存失败产生不完整前缀。不得把“已有部分好候选”当作双目标完整比较；不自动重发未知身份，不把工具异常当作科学结论。源可能保留部分manifest或文件，这些失败证据应归档。

## 角色与严格后继

原27+新42全部保留。每目标35件池，不删strong mean。A=mean池的mean最强，B=同一mean池的主NDU最强，C=NDU池的主NDU最强；实际B>C必须照报，A=B仍三角色。旧数值记录明确标 inherited，新记录全部实际重算。不预填任何新分数。

STRICT_FOLLOWUP在前9输出正常写完后生成，绑定源/INPUT、全旧家族、新输出、角色old/new整体HEADS pin和片段、完整pre/post-RNE及lift。ROOT正常终态和最终manifest尚不可能由producer自己提前提供，接口明确要求ROOT另绑定。

原strict v1固定half-ray/27/A2B2C15，不能直接复用其admission；需要新版本admission再复用原interval kernel精度。producer不新增strict下界，保留当前32288/de8dc1的三个已接受下界和原上界。最终F32实数law、真实Torch、fine64/Hamilton16分别验收，不能互相替代。

## 静态验证记录

全文审过原v2源908行，静态比较保留36函数块以及前143行效用实现。新源全部新函数逐行静态审阅；未AST、compile、import或运行。一次纯文字元数据提取在local_value处因包含模块globals误报，chunk5be327 exit1；改为首143行直接比较后844a57 exit0，源未因此改动。另有冻结前缩进文本替换未匹配，已在首次本地源写入前纠正，均未运行。PREPARATION_HISTORY.json保留这些事实。

最终是否找到有效全步修复，必须由实际完整producer和新strict证据决定；本包是可审可运行提案，不是已完成实验或最优性证明。
