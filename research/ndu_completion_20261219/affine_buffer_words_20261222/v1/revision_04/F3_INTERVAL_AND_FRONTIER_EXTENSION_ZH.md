# Buffer R4：把同次两项等价约简接到 f3
## 1. 本次具体范围
本片仍固定原完整 image、原 f1/readbuf 与 f3/mutbuf 两个923B函数体、原 Core、decoder、memory、machine、独立八字节规范和同一原20条 H。
R3实际只把两项约简用于f1；本片使 f3 的第二及第四目标也调用相同方法。R2/R3正文原件保持历史作用范围，不暗改为曾覆盖f3。
源准备阶段没有 AST、simplify、parser、SMT、H、Native、模型或 Git 执行。R3的f1实际成功只记录历史，不作为R4任何目标的假设或证明缓存。
## 2. 真实失败与固定 f3 的地址门
R3实际 H 1a2aa1c3045-d253-20b1b，digest89c41f80ca12c6d940a56d5a2a6b9e9d1a77593af3be2f1b3712516ca4cb3ad2，实际exit1且完整终态/双EOF由Root报告。
已只读完整三metadata与f3原query/result：9实际checks=2SAT+6UNSAT+1UNKNOWN；f1七义务均返回预期，f3合同SAT后memory bounds超时。它不是反例或完整通过。
本次f3原query为15303B/SHA dda83267b01b407be72a73e92015ed8200ea1a65ab91fa63e0bb575f114adad8。其H第9项与原BufferMemory.assumptions一致，参数区extent为48B，未误套f1的32B。
固定f3从Core读mutbuf描述符(P,L)、offset、word；实际字节写opcode8810在相对PC646。原BufferMemory对一次合法mutbuf/size1访问使用 allowed=(L≠0 ∧ A≥uP ∧ A<u(P+L))。
该分支被动记录(slot,path,A,allowed,fault)后才沿原path∧allowed更新；fault仍是path∧¬allowed。非法权限/size、栈等其他fault完整保留。
## 3. 非回绕引理与写入无关
令M=2^64，N=(L=0)∨(P≠0∧(P+L modM)≥P)。原H包含同一P/L的N。
L=0时allowed和((A−P)modM<L)同为false。L>0时N推出整数P+L<M。
若A≥P，则I=A−P，I<L等价P≤A<P+L；若A<P，则I=A−P+M≥M−P>L，两式同假。
因此所有u64地址A上，N⇒[allowed↔ULT(A−P,L)]。此证明完全不依赖本次是load还是store、写值、memory内容、offset是否回绕或先前写了多少字节。
R4不改reduce_memory_bounds本体一字。它仍从当前machine.loan和同次H[9]核原allowed/原fault/原列表槽，逐项替换仅被实际捕获的byte fault。
实际写值和Array从未进入这一替换；原路径也不被替换。得到的F′仅替换第二query的goal，原H完整不动。
## 4. mutbuf 的 frontier 守恒
Core f3 store前把path分为abort(path∧index≥L,当前已写前缀M)和继续path∧index<L；继续支执行Store并改变memory而不改变该guard。
机器合法byte分支把path分为fault(path∧¬allowed)和继续path∧allowed；继续支写Store。对零guard仍构造memory不增加任何活动路径。
UD2保存当前前缀；RET写result word并保存正常终态。它们与纯寄存器运算、ordinaryStore一样不破坏guard守恒。
其余分支、无效区域fault、纯False裁剪、cutoff保存、异常阻断以及pending耗尽，逐源完全沿原FRONTIER_CONSERVATION_LEMMA_ZH第2–3节，适用条件不依赖readbuf。
因此在原完整返回门下，¬R↔Cr、¬M↔F∨Cm，原D=¬R∨¬M等价F∨Cr∨Cm；同H下再等价当前F′∨Cr∨Cm。
保留所有cutoff，而不假定它们已为空；不消费第二query的UNSAT，更不借未来第六query。每个函数独立重新建立同次上下文。
完整Array/返回值/abort前缀的第五query及独立prefix第七query保持原字节，未因上述guard证明省略任何内存等式或写入。
## 5. 精确四源差异
coverage：function记录改为实际theory.function_name；原相等门只从f1扩为固定集合(f1,f3)；保存receipt要求该字段等于当前body.function且属于同一集合。
proof：report两functions列表改(f1,f3)；仅index1及index3的f1选择扩为上述固定两函数。每body fault_context从None开始，传原lists/merge/H/currentF/currentF′。
receipt：两scope列表同步；对两个body都消费其自身第二/第四query和其自身完整reduction。旧f3“必须不存在约简”分支撤下；其余查询、case、完整H0职责不变。
entry：仅source_revision从3改4，模块顺序和实际执行/完整输出逻辑不变。其余七Python逐字继承R3。
query_once、differences、七义务原声明/公式、same-H取得、bounds算法与机器路径均逐字不变。
## 6. 明确追加纯工作，不追加solver/time
每函数最多一次bounds和一次coverage，实例上限从1变2。每实例的原限额完全不变。
两次bounds合计最多16实际byte记录、64次结构eq上限、34次pure simplify、160次sexpr，返回根文本合计≤262144B；成功eq精确为两边各2+3N。
两次coverage合计48次结构eq、22次Boolean构造、58次sexpr，返回根文本≤524288B；无新增simplify或solver。二者合计最多218完整语义根。
每根≤65536B，B03相同218根/≤786432B再核身份；每实例实际started/returned/字节/时间及首错原样保留。
这些工作均计入原main60s，B03计入原outer160s。仍14主+4负例、10case、完整39输出、1MiB/query、2MiB/metadata、32MiB总输出、H180s/512MiB/CPU100。
未降低任何目标或输入域；UNKNOWN/异常/cap仍不完整非零。是否在原时间门内通过须Root一次新H实际取得，不预填。
