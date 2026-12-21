# Joint F64 数据接收器：最终独立静态审阅

## 结论

对 N 的完整作者包 f3216c19aea47b0c4455bb59d75ab8c504a6e0d0，最终385行源码、完整差分、具体INPUT的1363行、PROCESS及全部12件payload均已完成独立静态审阅。未发现阻止ROOT按明确合同进行唯一一次数据接收的源码、数学或具体字段绑定问题。旧13项F32功能失败保持原件；本记录没有接收器运行结果，未把生产者的新功能通过声明写成独立接收通过。

本次只做原文阅读、纸面RNE推导、JSON/字节/pin核对及纯文本差分回拼。没有H、模型、VJP/JVP、codec、LP、求根、Python源码import/AST/compile、接收器或项目测试执行，也未移动Git ref。ROOT是唯一实际调度者。

### 冻结身份

| 对象 | Git blob | 字节 |
|---|---|---:|
| 最终receive_joint_f64.py | 3e170337c62ee27a6f421e313e56335089274de5 | 27862 |
| INPUT.json | 85d6572d82e082dbe7d90ddf8755978624139578 | 56750 |
| PROCESS.json | d25ba2d33e7e927209bf5ac797c7f3e3f3d9d8e4 | 6352 |
| 完整旧新差分 | dd6eb28de2b40cef1ffaa19282d323670f029e23 | 28149 |
| 原生终态准入小差分 | c2c49890648d94bc17c66ab162a2669d4dd7da06 | 1987 |
| 原接收源码 | 09c14c6b0f19c9d30f2b1308a623eb8649ff98be | 11778 |
| 作者最终DELIVERY | f3216c19aea47b0c4455bb59d75ab8c504a6e0d0 | 6413 |

最终源码SHA256为b4eac31de8ef86837c27c9ee8855aea6e2a652174b37d77710874b775fd999c9；INPUT为586930a972be2fca89fbd972606321e815960380731bcca72836a90936b8b20e。完整差分6hunk、252新增/30删除，纯文本正向和反向逐字重建两端；终态差分2hunk、3新增/4删除也独立双向完整重建。没有只依据diff摘要代替完整源码阅读。

## 1. 完整接收、功能结果和训练结果分开

accepted_complete只能在原件、保存数据关系及最后105输入后像核验全部结束后设为true。scientific_functional_passed则代表固定功能菜单本身的结果。数据完整而功能菜单失配时，接收器可正常exit0，同时明确accepted_as_complete_mismatch=true；这不改变原科学exit1。

源码同时保留旧作业1a297eca272-d253-307b的完整13条失败、旧exit1及旧已完整接收回执32722d460ce411e578d3f9c0005643994b941749。原失败位置仍为每个context的resource偏置差方向，以及context 1、3、5、6、7的NDU偏置差方向。新F64连续局部提升不重建、更不重判旧F32梯度。

当前固定partial checkpoint仍为d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，质量状态79/96、thetaF=null、零新checkpoint、零训练臂、零优化器。有限功能通过与真实96门可行、全局NDU训练成功均是不同命题。

## 2. 真实原生终态和输入闭包

具体科学作业为1a2982e7dd8-d253-3311，nonce为e7de8dbda5a9d81108fd14cd5cddd966。真实502B exit.json已从Git完整读取：338aa126f764756b2534ca396eddb1a7fda4e9a1，SHA256为29bf7ff3c24feb64c0492803a6ce61be6426360aacdef4d8c2bdc6cacfa558b6。源码核job/nonce、整数exit、protocol1、正时间戳、output_complete/output_durable、未取消/未超时及完整日志同步/长度。

先前初稿假定另一种PROCESS_STATUS形态，最终小差分删除实际不存在的state、terminal_publication_confirmed、audit_recorded、automatic_retry要求，改核此原生exit字段。没有捏造wrapper或修改终态原件。科学manifest通过对应exit0，完整功能失配对应exit1；非完整菜单不能套入此完整接收合同。

模板和实际科学INPUT均完整固定，后者Git9528dd54ea10e7f5fbe47050c143f722967c63db。独立JSON核对确认实际科学INPUT与原模板仅execution_binding_complete=true及affinity=[0]不同。接收器据它导出全部105件源/数据pin，INPUT中的全列表与该导出逐对象相等。8份原archive、16块参数形状、8个context次序也与旧完整接收输入一致，没有换数据或锚点。

新科学manifest Git8be8bd86c4dab318c25c9b474fb03376e4c105e0、RESULT Gita24deef657af4a6a03943042fd3a7286a2b099b5均已完整读回。INPUT嵌入的original_result与该真实RESULT结构完全相同；36件files与真实manifest列表完全相同。这只是绑定原声明，不等于已经执行新接收器验算。

read()要求绝对规范路径、普通单链接文件，核完整长度/SHA及读取前后dev/ino/size/mtime/ctime。105件输入各完整读两遍，第二遍在最终接受之前。目录集合必须恰为36件payload加ARTIFACT_MANIFEST.json。此名称是这个科学产物目录的实际名称，不能替换成其他历史receiver的MANIFEST.json。

## 3. F64到F32的整数RNE参考

设有限binary64词的sign为s、指数域为e、fraction为f。e=2047先拒绝。正规数取m=2^52+f、power=e−1023−52；非正规数m=f、power=−1074。精确绝对值为m乘2^power。m=0时直接返回相应符号的F32零，保留+0与−0。

整数辅助函数对非负m进行二进制缩放。负移位时用商q、余数r和半格half；r>half时进位，r=half仅当q为奇数时进位。因此是nearest-ties-to-even，而不是依赖原Torch导出结果作参考。

令k=bit_length(m)−1+power。k<−126时，舍入m乘2^(power+149)到F32次正规格，结果0至2^23；2^23恰好编码最小正规数。k≥−126时舍入到24位有效数；结果2^24则有效数右移并k加一。进位后k>127返回overflow，不能饱和成最大有限数。其余分支编码sign、exponent=k+127和fraction。负数先对正m舍入再加sign，故次正规、带符号零、最小正规进位、最大指数进位均保持正确语义。固定±2048移位上限覆盖有限F64域。以上为纸面证明，没有执行试例。

每份receipt保留5个policy_b F64完整字节，共96×5=480词。其SHA须等于该梯度块保存SHA；独立整数算法得到的20B F32导出逐字比较，另核非零变零索引。任一导出overflow时必须明确F32_export_available=false、无伪造正文和固定原因。F32导出不是主native比较。

每context前9份receipt的第二个方向由实际两个F64词相减，完整hex须等于保存policy_b[0]−policy_b[1]投影，共72条链接。它不证明旧F32反向：最终两F32词独立RNE仍可能丢失一个很小的差值，旧13条失败照留。

## 4. 原前向字节、alias与保存摘要的证据边界

16个FORWARD.bin各3647856B，总58365696B。每件的名称/大小/SHA须与旧已接收manifest对应原行一致；全部新容器完整读回后，212片段逐一检查offset、shape、dtype、长度、SHA和所有浮点词有限性，片段必须恰覆盖全容器。固定预期是3392片段、14580704有限词、1216原head绑定和288原state/policy绑定。这些是待执行接收器的固定计数，不是本静态peer的实跑计数。

原8 ZIP只解析已保存TREE和目录，核78项和每archive解压总量不超过2MiB；没有重新codec解码。初始状态、76head及9个policy/state节点绑定到TREE的真实词/SHA。quality和objective两用途的容器全SHA须相同；公共分区、canonical映射与reference摘要也核对。节点2与1共享canonical身份，不能拆成独立参数。

每图9份policy primal诊断包含pre_tanh、tanh、softmax和slope字节。pre_tanh与softmax联系到真实容器片段，同canonical四组字节须相等。16图共144份保存记录和720个保存slope词，其中包括别名重复；生产者640次独立native F64 tanh是另一项来源计数，不能把720词接收写成720次新tanh计算。

此接收器明确没有做以下推断：

- 其余15块梯度数组仅有SHA和来源标记，不能从摘要恢复827123词全VJP；policy_b的5词是本轮新增的完整可验字节。
- backward节点的gp/gz只核有限性、call、canonical节点和保存结构，不重新执行十对差反向公式或tanh。
- channel与alias的全块检查是保存摘要；可核其字段和总结果逻辑，却没有原完整梯度数组来独立重算。
- 保存的316次局部法则值比较及最大误差只作元数据/范围核对，没有新的图求值。
- 整数RNE导出关系和有限方向一致性均不等于硬F32、Q32、Hamilton、codec机器映射的真导数。

## 5. 固定功能菜单完整性

每context12个native角色顺序固定：quality_0至quality_5、mean、ndu、resource、ndu_terminal_only、ndu_raw_weight_only、same_text_alias_cancellation。16块名称、形状、保护标记、SHA格式及结构零/返回tensor状态都核对。结构零的policy_b可由完整40B零词独立验证；其他块仍是摘要范围。

每context27方向、120actor、3value的标签和次序固定。compare()从保存的两个有限binary64 hex重算error、原2^-32+2^-10 maxabs容差及passed，不调容差。前9角色投影逐项联系方向行。value用Fraction核原2^-40尺度门；mean/NDU原区间来自固定half assessment，resource采用73叶原概率和固定深度费用，共584有理乘积，没有新求根或额外扣费。

科学result、runtime、manifest、terminal和逐context结果交叉一致；成功或完整失配都能保留全部菜单。原16容器是否同字也是整体功能结果的必要条件。源码最后仍须完成105输入全SHA后像，才能accepted_complete=true。

## 6. 具体PROCESS、资源与正常读取量

新目录为/home/qian-qi/HeptaRuntimeTasks/ndu-joint-f64-adjoint-reception-v2。仅独占创建3件新文件，共119448B：接收源码、原科学模板完整字节副本和具体INPUT；实际科学原件全留原路径只读。接收输出actual_one不得已存在，也不得落入旧科学actual_root。

PROCESS给定已固定Python3.12.3解释器、-B、真实源码路径、--input-sha256及完整56750B stdin，不能追加换行。__file__必须是被核pin的真实路径；不允许-O，环境只设PYTHONDONTWRITEBYTECODE和空PYTHONOPTIMIZE，不改HOME。标准库入口没有子进程、网络或第三方模块调用。PROCESS没有假造H wire，ROOT须把已核argv/stdin和carrier属性准确交给其正常原生接口。

| 限额或规模 | 本轮具体值 |
|---|---:|
| work CPU / wall | 20 / 35秒 |
| publication累计CPU / wall | 24 / 43秒 |
| RLIMIT_CPU soft / hard | 25 / 26秒 |
| ITIMER_REAL / 外层wall | 43 / 45秒 |
| 实际cgroup内存 / swap | 512MiB / 0 |
| CPU配额 / affinity / nice | 100% / [0] / 15 |
| 工作完整文件读取上限 | 134217728B |
| 单件读取 / stdin上限 | 8MiB / 262144B |
| RESULT及MANIFEST | 各1MiB，总2MiB |

从已冻结INPUT长度独立求和：105输入19484358B；两遍共38968716B。36科学payload60806992B，manifest5008B；source/template/scientificINPUT/terminal加manifest共103056B。正常251次完整读取共99878764B，另stdin56750B，合计99935514B，低于128MiB。所有正常单件都在8MiB内。该统计只读文件元数据，没有读取或验算本次全部约100MB科学原件。

预算依据是旧真实完整接收回执32722d46…中的CPU3.274159秒、wall4.136714048683643秒、RSS58626048B、完整读99348385B和241次读取；已独立从完整原回执核对这些字段。新检查量增加480词整数RNE和有限诊断结构，主体14.58M前向词扫描不增加，新增完整读约0.53MB。20/35工作预算相对于这份旧观测有余量，仍不保证新载体必完成；当前CPU争用、磁盘和机器状态可能不同，实际超限必须照原合同失败。

一处非阻断文档精度问题：WORK_BUDGET.old_actual_basis.old_work_limits.cpu_seconds写25，它对应旧RLIMIT soft值；旧源码check()实际用24秒CPU、45秒wall条件。新合同已明确20秒工作、24秒累计出版、25/26秒RLIMIT，彼此一致。此笔记纠正旧值的名称，不要求改已冻结源或改变新预算。

## 7. 失败、出版与实际接收门

常规try内部异常保存receiver_error和traceback，再进入独立publication检查空间。早期stdin/schema/新目录准入在try外，硬CPU终止、总43秒alarm、出版异常也可能没有完整两件输出；这些情况必须保留真实外部终态和已存在前缀，不能合成正常RESULT。

publication使用独占文件创建，RESULT最多1MiB，随后MANIFEST列其完整字节/SHA和accepted_complete。原256KiB单输出帽变为两件各1MiB是明确的接收输出变化，用于完整新诊断和失败列表；没有增加任何科学case。CPU/wall上限一直生效，出版不是绕过内核限制的后台延长。

最终实际验收必须同时看到receiver正常exit0、两件完整输出、publication完整、accepted_complete=true，之后再分别解释scientific_functional_passed与旧13失败。先有RESULT但进程/manifest未闭合不能称正常。CURRENT科学RESULT中true只是被冻结的待验原件，本peer没有独立重算这些数值。

## 8. 静态检查与未执行边界

本peer共1702项有证据作用的纯文本/JSON/hash/字节长度断言：完整主差分1214项、最终合同393项、终态小差分及原context/16块关联95项。合同脚本另有一次自身比较不提供独立证据，已明确排除计数；未拿它作验收依据。作者318项metadata只保留为作者历史，不冒成本peer执行数。

全12payload、作者DEL、真实RESULT/manifest/exit都正常Git完整读取并核字节/pin。原模型与F64伴随生产者的前序独立peer另为a22316347732da5bec8df8cf109ca94e3fa854b0；本包不重复扩展其科学范围。完整105个远端文件、16个原始二进制容器、480个实际词关系及新receiver的运行仍由ROOT后续唯一执行。本peer未修改冻结文件，未重放任何UNKNOWN任务，未触碰ROOT工程工作树。
