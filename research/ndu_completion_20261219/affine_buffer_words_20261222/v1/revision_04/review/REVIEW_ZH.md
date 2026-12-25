# Buffer R4：f3 同次 bounds／coverage 扩展独立源码审阅

## 结论与读取范围

完整冻结包及与已审 R3 的最小差分中，未发现确定静态阻断。此结论不承诺原时间帽内求解完成，不是 R4 资格或完整 affine／硬件证明。
源根：/home/qian-qi/.cache/ndu-affine-buffer-word-checker-source-282018167c22-v1/revision_04。
完整读取26件179386 B；另重读R3四个差分父Python及清单，共5件57982 B。本轮31件237368 B首末全文、bytes、SHA256、版本及EOF全部相等。
R4 SOURCE_MANIFEST.json：3619 B，dc0ed12bf7cfe064806c059400baa9e917d397c7ef11cfb6d82d6bb0fcd699d7；SOURCE_FREEZE.json：3436 B，ac9c2f287fdce1341eb0d395678e72b6aa74347e3fec7e9c4ef696af176eadf3。
R3清单3838 B／6be33d3c4b2ca1eb1ebc82830ab425e4badcda3fc28bb8d4a321df3406ccf25b与已审完整副本用于复用比较；未重复读取整个compiler、solver、image或R3实际输出。
本审无候选import、AST、simplify、parser、SMT、H、Native、模型、安装、provider或Git执行；只做文本／JSON／字节身份及数学审阅。

## 精确差分

REVISION_04.patch 7679 B／1ef06e47fcac3c7fcdfa8eb311703774be423499ecbf0dc91790d17b275e47fa已从R3原字节严格重构四源，9 hunks、20增／26删，结果全部与新文件相等。
coverage三hunk 4增3删：记录当前function，固定门扩为f1/f3，receipt核record.function=body.function。
proof三hunk 4增4删：两份函数列表及index1/index3选择同时扩为固定f1/f3。
receipt两hunk 11增18删：两个body均消费自己的第二／第四query及完整reduction；撤去旧f3必须无reduction的分支。
entry一hunk 1增1删：仅source_revision=3→4，root仍由实际__file__派生。
binding、decode、reference、memory、machine、bounds、qualification_cases七Python全文同R3。query_once、differences、七目标元组和machine.assumptions取得块另作逐字比较，均相同。
两原引理保留历史f1范围；新增F3_INTERVAL_AND_FRONTIER_EXTENSION_ZH.md明确承担本次f3扩展，不倒写旧证明。

## f3 区间与 frontier 证明

实际BufferMemory的mutbuf单字节访问先保存path∧¬allowed，再沿path∧allowed继续；allowed=L≠0∧UGE(A,P)∧ULT(A,P+L)。
原H[9]是同一P/L的L=0或P≠0且UGE(P+L,P)。helper逐AST.eq绑定该真实子式，不引入额外前提。
L=0时原allowed与ULT((A−P)mod2^64,L)同假；L>0时H保证整数P+L<2^64。A≥P时归为A−P<L，A<P时模差至少2^64−P>L。因此对全部u64地址二者等价。
该证明不依赖读／写、写值、Array、已写前缀或offset是否回绕。f3的48 B参数区仍由原argument_extent取得，未套用f1的32 B范围。
bounds本体逐字不变：完整捕获byte事件核path/address/allowed/fault与唯一真实列表槽，只替换这些项，其他fault保留；列表超限拒绝而不截断。故同次H下F↔F′。
Core f3 store在修改Array前保存非法index的abort及当前已写前缀；机器访问把非法支记fault、合法支更新Array。Store只改Array，不删除活动guard。
checked shift、jcc、Core branch互补分流；ret／ud2终态、完整cutoff、只裁字面False、pending耗尽与正常完成标记均保持R3逐源归纳。异常／未知操作／时间／容量错误不能进入约简。
固定完整执行器满足¬R↔Cr、¬M↔F∨Cm；原第四目标D=¬R∨¬M等价F∨Cr∨Cm，再由本次H下F↔F′得H⇒(D↔F′∨Cr∨Cm)。
这不来自终态数量、历史cutoff为空、旧f1 PASS、第二query的UNSAT或未来第六query。全部当前cutoff仍在目标内。
原共享caller Array、argument／stack投影、20条范围／分离H、u64 wrap和自由未定义标志域均保持。f3 abort前缀与ret结果字仍由完整Array／return／abort第五目标及独立八字节prefix第七目标检查。

## 本次活对象与保存检查

每body从fault_context=None开始；index1保存其(tuple(H),原F,返回F′,bounds记录)，index3直接消费，不解析旧日志或跨body借F′。
coverage核observed is machine.outcomes、machine.t is theory、当前函数、正常完成、完整reference数及全部fault/cutoff列表。
24次结构相等连接20条H、全部原F、R/M merge coverage与原第四goal；merge四元组来自本次原列表。九根目标和20根H完整保存，F/F′/H文本再与同次bounds相等。
query_once仍将原H及一个当前goal送入Solver，核assertions逐AST相等，保存query后执行原check并另存独立result，无隐藏check或新假设。
receipt按固定f1/f3顺序索引各自第二、第四query，核当前function、完整byte fault计数、列表数及query_join。两个实例不能互换记录。
不完整receipt仅报告complete=false；B02和最终入口仍要求14实际正确回答。保存身份核查不是对外来receipt独立重证守恒。

## 资源、失败和最终身份

每函数至多一次bounds与coverage，固定两body给总实例上限2；每实例原帽不变。
bounds合计≤16 byte事件、64结构比较、34 pure simplify、160 sexpr、262144 B；成功单实例比较数2+3N、根数24+7N。
coverage合计48结构比较、22 Boolean构造、58 sexpr、524288 B；无新增simplify／Solver.check。B03再核最多218根、786432 B。
原主60 s为两个函数共用截止时间；负例20 s、outer160 s、H180 s／512MiB／CPU100不变。新增纯工作占原门，静态审阅不保证其耗时结果。
原14主+4负、10case、预期6SAT/12UNSAT、成功39原件保持。query1MiB、metadata2MiB、总32MiB／64文件、tracked outer读256MiB不变；继承identity读425721856 B上界与bootstrap19059 B分列，未冒称逐项实测。
七Python中的原负例完全不变：反向读序、abort错误回滚、七字节循环、abort改结果字仍须检出。
首错、proof保存和cleanup分列，未运行case保留；最终source／input／compiler首末、完整库存、stdout后时门、同次实际H0与双EOF仍必要。任何UNKNOWN或收尾失败均不能以中间RESULT提升。
26件MF全部核同；freeze精确22 payload／164776 B，位于原32源／单件65536 B帽内。请求绑定当前freeze、revision_04及新v4 key和原selection SHA。
五组实际文本行数396、426、423、361、299均≤499；复用集合与五组精确覆盖26件。真实normal-ref／blob和Git改行由Root核，本审无Git操作。
PRIOR_FAILURE_R3.json是本次读到的历史来源说明，记录旧f3 bounds UNKNOWN/H1及旧f1七回答；本审未重复读取其引用的153162 B原PROOF或原H，未把来源说明当本轮证明。
旧失败仍保留，新R4尚未执行。完整18实际回答、39原件与终态须Root唯一后继取得。f0、真实loader／硬件ISA、public lowering_refinement、whole affine均不在结论内。
