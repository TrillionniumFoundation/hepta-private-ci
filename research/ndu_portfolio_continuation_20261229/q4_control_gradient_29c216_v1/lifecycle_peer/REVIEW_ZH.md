# Q4 本地生命周期与保存来源：独立源码同行审阅

## 1. 结论与唯一冻结身份

**ADMIT_CONDITIONAL_LIFECYCLE_SOURCE_ONLY**。本次全文范围内的三个必须修改项 Q4-L01/L02/L03 均已在最终源中关闭，没有剩余确定源码必修项。执行入口仍须按下述 Q4-N01 从完整 argv 重新生成 canonical normal，不能直接替换带引号占位串。这只准许 root 继续其完整数学/source 审批流程，不是作者或本 peer 对实际运行的批准。

唯一对象是 four_coordinate_control_gradient_v1/source：

- SOURCE_MANIFEST.json：6657 B，SHA256 687da1ee13f86a1fb9ba6bdadfd80cd4eb3bba846ac6eb35309164c667492504。
- 完整 SOURCE_ORIGINALS.zip：1355151 B，SHA256 103b31500e3e260b9b6715fe8f01cb629868f5243930b31f1cdbf12af0948d3e；46 payload 加 manifest，共47成员。
- FORMAL_NORMAL_TEMPLATES.json：6845 B，SHA256 ddaa449a1946a48bd8278db06e34a55ddcc8efa7ef1681fcef719a9959e9f9a4。
- 作者 HANDOFF.json：5527 B，SHA256 3ad78635b6ebfe2aeeed6e471cc7e1d323b1f7d5057f2172b1c768e15de15d94。

Git API 当前限流，本 peer 没有 Git 调用，亦未将作者的计算 identity 称作已上传。实际、root批准和新科学成功均为 null。

## 2. 完整读本与排除范围

完整逐行读了五个活动模块：q4_bounded_runtime.py、q4_local_origin.py、q4_saved_origin.py、RUN_Q4.py、READ_Q4.py。修后合计43021 B。旧草稿全部保存在 snapshots/draft01；修后读本在 snapshots/repaired01，最终原件与完整sourceZIP在 final_originals。

还完整读取了 README、EXECUTION_CONTRACT_ZH、RESOURCE_PROFILE、内外两种normal模板、root review模板、SOURCE_LINEAGE及作者handoff；完整读取 q4_read_exact.py 并窄核 asr_exact.same/parse 的精确类型语义。23份Python的AST只用于语法、静态导入及字节关系，不执行函数。本 peer 没有另行重做新数学/suite/16数学负例的完整证明；这些由 root 的明确主审负责。完整包字节检查不等于每篇数学正文已在本任务中语义重审。

最终活动身份：

| 模块 | 字节 | SHA256 |
|---|---:|---|
| q4_bounded_runtime.py | 13802 | eb88eb37e8af325dc6e07f965a9a4ad940c5e7c88186272692ae360ee3da662a |
| q4_local_origin.py | 12920 | 94e8f54631bdf9ccd875441e56f076514006fe8ddbf3e8ba5ded8d467f53dd3c |
| q4_saved_origin.py | 9320 | 6369f1c11e24ff1075856a998e41232c7466ea779daefa2a0fea49af4711c4de |
| RUN_Q4.py | 1454 | 4863c13fe2f4c5ef57dfd873b05c58b03954796cba5875a628305e363b6ff11d |
| READ_Q4.py | 5525 | 498f638021e1559c560f03df63edee8d0ca64426fdbc7787adb374c45a1281c3 |

## 3. 发现、修复与独立关闭

### Q4-L01：失败残片没有计入总写入额度

初读 runtime 第170行只检查成功累计 total；182—183行在完整write/fsync/readback成功后才登记。写满但fsync或回读失败的文件仍在目录中，其字节未计入；fail又可添加原件，因此原“512MiB全部失败路径总帽”不成立。

最终 emit 在 open 前发布完整 (reserved_bytes, reserved_names) tuple，预留该次全部请求字节和名字，不因 O_EXCL、write、fsync或readback失败退款。关闭错误原件也需要剩余额度。同名失败尝试不能再次使用新额度。成功 manifest 的实际字节另计，成功关闭前要求预留集合/字节与完整登记相同。

因此每个已创建文件的实际逻辑长度不超过其不可退款预留，所有预留之和受512MiB约束；256名字槽也覆盖partial。这个论证只涉及本输出目录的逻辑文件内容，不是文件系统块、目录、外部tee日志或root后续ZIP的总物理峰值。没有实际故障注入记录。

### Q4-L02：普通 JSON 相等接受 bool/int 同值

原 saved origin 的 before==after 只对before token作strict int；after的nlink 1换true仍可通过。原空stderr pin的bytes=0换false、stdout receipt的true换1也存在同值宽容。

最终 before/after、各原件pin、source/current/source-original pins、stdout receipt统一采用完整递归类型一致。before的六字段token为非负int且nlink=1；after既然同类型同值，也获得相同限制。READ_Q4数学index的pin同步改为typed join。E.same先检查type相同，再递归dict/list；该修复没有放宽语义门。

### Q4-L03：构造失败的一秒计时刷新

原 dispatch 只在 Runtime.__init__成功后取得runtime；构造失败时无条件新arm一秒。若原work alarm已开启close，异常展开消耗到原关闭剩余不足一秒，新timer可能越过原截止。

最终 dispatch先持有Clock实例，再初始化并传给Runtime；构造失败仍调用同一Clock.begin_close，没有新的1秒timer。若连started/close_state均未建立，则硬退出。normal finish/fail和构造失败都沿原min deadline，不能续时。

三修只改变控制与元数据核验，没有改变本次参数点、数值门或资源额度。额外的目录修订在mkdir之前明确producer原件目录与新reader out双向不相交。完整旧读本、作者九成员修前ZIP、作者patch及本peer独立差分均保留。

## 4. 工作/关闭与资源语义

Clock.started为本Python内层计时起点，work120秒；进入close后截止不晚于started+180，也不晚于首次关闭采样+60。候选deadline以tuple发布，后续取min。work信号先arm关闭再raise；普通fail先进入close再构造错误输出。hard handler以_exit(124)结束，到期不补造成功receipt。

CPU90/120秒、AS768MiB、FSIZE40MiB、NOFILE64、一个已有CPU、nice≥15均在Python内实际设置并由LOCAL_BEFORE/AFTER保存。单完整artifact32MiB、总不可退款逻辑内容512MiB、256名字槽是新合同；没有工具级512MiB内存限制。资源profile中的 completion_within_caps_proved=false 保留，合理：固定输入仍可能触位长、时间、内存或输出帽；本版必须失败而不能删表、负例或扩帽。

内部Clock不计整个工具服务从请求提交起的时长。正式外部timeout包住Python命令，210秒TERM、再5秒KILL；tee是管道的另一个进程。不能把这解释成整个工具、存储服务或tee一定在215秒内返回。程序首段stdlib加载/常量定义也不属于已登记的新科学成功。

硬退出可能只有先前已fsync的文件前缀和外部日志，没有最终manifest/receipt。缺完整关闭不得准入。代码没有额外证明突然机器断电时目录项持久性；本peer不授予这种文件系统保证。来源成功要与实际完整读回合并。

## 5. Source、输入、root review和namespace

source flat namespace精确等于manifest文件集，manifest本身通过外部source SHA绑定；所有原件逐字长度/SHA、前后stat token、完整EOF都检查。运行中source originals逐件保存；finish完整重读同一源并要求同pin/token。完整源码ZIP和flat源47件已全部核同，没有通过截断目录获得通过。

out必须为新absolute/canonical目录，位于source外；每件O_EXCL/create-only。reader额外要求producer原件目录与out既不相同也互不包含，防止错argv污染原目录。正式normal把source_verified、producer_v1、reader_v1、reviews和logs分开。

root review由root另行创建；source模板 approved=false、source_manifest_sha256=null，producer observation=null。真正运行时严格要求approved is True、mode、最终MF和固定input SHA完全一致。producer的observation仍须null；reader的observation须为该producer实际资料。作者模板或self-reported passed不能代替root批准。

新profile是root_local_process，不是H、GitHub Actions、Colab或旧497e actual。当前包装身份与原数学身份分开，不能从父源成功推断新图已经执行。

## 6. 外部producer实际链

q4_local_origin保留完整/proc/self/stat、boot_id、hostname、PID namespace、pid/start ticks、argv/cwd/解释器/版本/flags/resources。stat用最后右括号之后的field22，避免comm中空格/括号误拆；pid/start严格int。它们是经审源码的self-observation，不是独立调度器认证。

REQUEST、PROCESS、LOCAL_BEFORE/AFTER、root review、原stdout receipt相连。saved端核外部全部exec_command/write_stdin原请求/原返回。首次request必须为指定pipefail/timeout/Python flags/shlex argv/分离stderr和tee stdout；后续只能同session空chars轮询；只接受最后唯一整数exit0。最多24轮，不能删除中间原件规避帽。所有返回output原UTF8拼接逐字等于完整tee stdout；成功stderr必须完整且为空。

每份原request/response保留至reader输出，并核pin。wall_time_seconds仅在工具元数据中接受有限float；数学JSON仍拒绝浮点和非有限常量。大整数在Python原JSON中完整读取，不通过JavaScript number重建。原件针对此root批准的producer；unknown或缺终态不得补写成功。

saved origin将producer完整目录初读为pin/token清单，再按准确inventory核payload、OUTPUT_MANIFEST、RECEIPT、PROCESS、RESULT及source。数学/negative消费后，再完整读取所有原件并复核目录和文件token。不能只凭最终RESULT摘要通过。

reader自己的外部exit/full logs由root最终独立核，不由reader给自身外层签署。这一责任仍存在于完整normal模板，不在本peer中代填。

## 7. Reader导入隔离、产物和文件槽

最终静态本地闭包有13模块：READ_Q4、asr_exact/asr_support、q4_bounded_runtime/q4_local_origin/q4_saved_origin、q4_read_control/directions/exact/graph/negatives/suite、verify_gplus。没有physical_model、q4_suite、q4_control、q4_directions、gplus_kernel或as2构造核，未见动态import/eval/exec入口。该结论是源级隔离，不能称实际运行已测得零求根；后者等真实reader。

READ_Q4先把两个注册输入与本source逐字相等，再核全部40数学原件index、独立保存数学核及16完整negative核；记录producer RESULT与完整source/actual关系。它读取原producer目录，不重新复制13张大图到reader输出。最终交付必须保全producer、reader两完整目录及两个外部生命周期，不能只交reader摘要。

令S为含manifest的source件数。producer成功目录为S+70；当前S=47，所以117件。reader在24轮全部外部记录时，source S + startup4 +两input/两review4 +两stream2 +48份exec原文 +external join1 +producer索引3 +finish4 +manifest/receipt2，至多S+68=115件。通用S≤64仍不超过132/134文件，都在256槽内。这是结构计数，不是全部内容必能写入512MiB的时间/容量保证。

根据此还须把数学“完整产生/完整核对”与候选严格改善门分开；单独passed字段并不自动表示新参数已被接受或生成质量上升。

## 8. 最终字节与父源关系

独立核了47成员全部CRC、长度、SHA、EOF、唯一名称和本地原字，23AST通过。正式两份未填 normal 模板的命令串用独立 stdlib shlex 按占位 argv 重建，相等；该检查只覆盖占位版本。两边 profile、最终 MF/sourceZIP pins 同值；review 模板 false/null；poll 仅空 chars、session 待 actual。

**Q4-N01：root 在最终入口审查发现的 canonical 命令收口。** 模板中的 `<ACTUAL_*_REVIEW_SHA256>` 含 shell 特殊字符，因此 shlex 为其加单引号。将其文本替换为真正的 64 位十六进制 SHA 后若保留单引号，shell 实际 argv 虽相同，saved 的 expected_shell 完整字符串门仍会拒绝。必须先在 argv_template 填入真实 root review SHA，再用标准库 shlex.join/quote 重建整个命令，另存实际 normal。不得删除或放宽该完整字符串门。本 peer 用明确非实际的 64 个零作纯元数据例，独立验证了两角色的上述差异，保存在 NORMAL_CANONICALIZATION_ADDENDUM.json；没有运行命令，也没有代签 review。冻结源与模板原字保持。

六份算术父核逐字等于内嵌c441原ZIP的对应成员。physical_model.py与FIXED_INPUTS逐字等于登记physical3d477原ZIP。内嵌497e包是明确命名的snapshot.zip，25件正文逐字等于旧source_final；它不是历史ZIP身份或actual归档，SOURCE_LINEAGE明确注明。这些父闭包不产生actual继承。

本次独立查明旧497e也有同类失败路径/严格类型限制，另封 finite_local_497e_failure_scope_addendum_v1。旧实际的62/43文件均远低于80MiB，真实source snapshots、stdout flags和stderr pin类型正确，没有这三项失败轨迹。旧八图成功保持；不能借它扩张失败路径保证。

## 9. 执行前剩余条件

root必须完成其完整数学、suite、负例及实际源/输入主审，独立stage这47原件并签实际review，建立新输出/日志目录和精确normal。只有producer真实终态、完整原件和外部日志核齐后才能填写reader observation；最后还要独立核reader实际。没有这些事实，本包仍source-only。

本peer执行了本地文本、AST、hash/ZIP/路径与normal元数据核验；0项目函数、0数学程序、0H、0Git。当前actual=null、root_execution_approval=null。没有改作者冻结源或旧实际。
