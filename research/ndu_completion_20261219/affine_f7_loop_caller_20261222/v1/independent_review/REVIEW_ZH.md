# 完整 f7 loop caller 独立静审

## 结论、证据与执行边界

本轮未发现确定源码阻断。两个循环的 cutoff 均作为反例路径保留，并进入覆盖及循环不变式的 UNSAT 义务；新 f6 原 Core 到总 jam 公式义务必须先实际通过，才能构造 f7 的公式化调用摘要。该连接没有用任意未解释函数假设循环终止。

本次完整读取候选 23 件、130015 B；另读 9 件未改依赖和 3 件原叶子证明元数据。共 35 个精确路径、239849 B，结束时再逐件完整读回，全文、长度、SHA256 均相同。两遍分批读取不是跨文件原子快照；具体实际读取范围见 READ_IDENTITIES.json。
没有执行候选、import、AST、solver、Native、编译器构建、模型、H 进程或 Git；未打开控制侧件。以下是源码审查与明确已读原件事实，不能替代本轮 16 例、11 次查询的实际终态。

候选根：/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1
SOURCE_MANIFEST.json：3286 B；SHA256 18079da8591511d850c44841e81f620b65c402eac3e6f36f853e3f8331462002。
SOURCE_FREEZE.json：2592 B；SHA256 f1d86d700a6cc1a26499bfa26f9f3ee3e25edf5b0f986e2a0c732411b97ec811。
最终 freeze 19 payload 与候选清单相应文件逐件同 pin。A/B/C/D 的早期 source-only 状态不被说成实际资格结果；最终固定请求也没有预填成功。

## 原始函数、所有边与唯一调用

绑定原完整 image SHA256 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742，原完整 source SHA256 cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f。
f7 准确区间为 [13576,16276)，2700 B；文本 SHA256 9c916aae6c157729673845dac61816e39a94dcbf5a58852b9b5376d68bc639f5。源片段、三 u64 参数、一 u64 返回、13 个 Core 块、51 操作及 85 个词法首次出现的 SSA 名字均保留固定门；frame 为 1952 B。

bind_f7 核完整 Core 终结边表，只有 b4→b3、b7→b6 两条指定回边被结构 DAG 检查排除，余下所有块仍须覆盖。decode_f7 逐字解析完整 2700 B，核 435 条指令、完整分支表、4 RET、4 UD2 和唯一 CALL；仅排除 699→272、1177→704 两条已登记机器回边后，再检查全部指令节点不存在其他 cycle/escape。
排除回边仅用于结构检查，实际解释器仍沿它们推进计数；不是将循环体从模型删除。

f6 调用 PC572、绝对 14148，目标 12809，正常 continuation 14153。实际窗口 [14106,14167) 为 61 B/9 条，仍符合未改原 75 B/11 条 decoder 门；它不使用此前 f13 所需的新四参数窗口门。
两个实际参数字、结果槽、scratch 参数表/结果表及 E8 目标均与 Core 的唯一 call 精确匹配。所有 live 槽在父 frame 内且互不别名；原 f6 完整 image [12809,13576) 亦单独核 SHA256 0d4a4c8b2dd9151925537f76d0561cf92d9b71ca2a82021f2bdad94e5917314c。

## 循环与 cutoff 的数学/实现对应

此模型针对任意 u64 输入 s,e,x，保留加减的模 2^64 语义；不把任意 s/e 都说成合法 binary64 参数。x=0 直接返回 s。
总 jam 为 J(x,0)=x，1≤c<64 时为右移字 OR 丢弃低位非零标记，c≥64 时为 [x≠0]；位向量表达式分支完整覆盖 c=0、64 和更大无符号字，不依赖宿主整数右移。

高循环 x≥2^56，每次 x←J(x,1)。h 次后 x=J(x0,h)；非零保持。h=8 后 x≤2^56−1，因此第九次高回边不可达。只要已经执行一次高循环，当前 x≥2^55；e 的无符号回绕不影响该界。
低循环有 0<x<2^55 且 e>1 的守卫，左移一次的整数值≤2^56−2，不丢高位；最多 55 次达到 2^55，e 条件只能令它提前停止。若高循环曾执行，则低循环零次。低段 e−1 由 e>1 保证本步不回绕。

Core 头 b3/b6 与机器头 PC272/704 分别观察相同 (s,e,x)。机器使用原栈字 RBP−128/−144/−160 和 −304/−320/−336；额外每次三个观察读单独登记。头不变式包含 s=s0、e=e0+h−l mod 2^64、x=J(x0,h)<<l、非零，以及高后低次数为零的条件。
机器访问键为 (h,l,PC)，容许指定回边的不同次数；没有容许任意同状态 cycle。两解释器的高第九次、低第五十六次及高后进入低循环路径都存入 cutoff_paths，再停止继续展开。主第 4 项覆盖义务与第 6 项不变式义务都明确包含两模型 cutoff；任何一条 SAT/UNKNOWN 都阻止完整通过。没有以展开上限本身代替终止证明。

## 原 f6 证据与新公式之间的桥

第 0 项以独立 LeafTheory 解释同一 checked Core 中完整 f6，对两个自由 u64 字验证 coverage、无 abort、返回值等于 J、以及 external memory 仅按规范写八字节结果；违规公式是这四项的析取，预定 UNSAT，且没有附加缩小字域的机器地址假设。
只有 query_once 已实际得到该 UNSAT，代码才创建 LoopCallerTheory 与 LoopCallerExecutor。f7 summarize 返回确定的 jam 公式和 false abort；这个使用被第 0 项及原叶子 machine↔Core 事实共同约束，不是任意 UF 或只测 c=1。

原证据由 verify_leaf_evidence 强制精确 33 个文件、128365 B、32 成员原 manifest 加自身、15 对 query/result、实际原资格完整状态、六输入 provenance、同 canonical Core、同 image 和同 solver 身份。原 query 不重放，新第 0 项单独计账。
我本轮全文读了 LOCAL_PROOF.json、RESULT.json、OUTPUT_MANIFEST.json 三件，分别为 16325/5848/6256 B；SHA256 依次为 933f4597ce2af737bc1cb1cdd1369f94a2871cdac3846126302f61e8dc945670、46e5907c9ef9235b38bef6935df47082200f20e6a934072d1fdd450b70958597、07bbe2497eb2e74f847dd5232ed88b29496f9f2d5957383ec5dc159b03976f5a。其目录为 /home/qian-qi/.cache/ndu-affine-local-leaf-checker-source-282018167c22-v1/revision_02/qualification_run_v1。
原 manifest 的全部声明 pin 与新绑定逐条一致。已读原件记录 18 个有限例通过、15 查询为 3 SAT/12 UNSAT，f6 模型完整且 canonical Core 为 db2dea0cef514c07b94c059f5ee064da522493497daf0832fe7714023a9dbc9e。
我没有本轮再取其余 30 个旧 query/result payload，也没有重新观察原 H；正式新入口将按固定 33 件做完整字节消费。元数据静审、旧查询成功与新的 f7 查询成功是不同证据。

## 调用、内存与条件化范围

summary 验证真实 call site/target、参数与结果 scratch、SP/RBP 关系、调用对齐及精确 E8 返回字。callee 正常返回后允许全部指定 volatile 寄存器、CF/ZF 取任意新值；callee-saved 寄存器和 continuation/SP 保持原条件。
child-private 区不是被宣称逐字保留：它被投影为 caller 无法观察的任意变化区。完整普通指令扫描仅允许入口建立固定 RSP/RBP，LEAVE 后必须紧接 RET；原内存模型禁止读取当前 RSP 以下的旧 child 字节，下一次 CALL 又重写返回槽。外部参数/结果/完整组合栈按原门分离，原代码区不可变且与可写区分离是明确 loader 前提。
f6 的总性来自新公式义务，但外部异步故障、真实 loader、硬件 ISA、所有 callee frame 前提和 Python/Z3 实现仍不是本片自动证明的对象。没有提升 public lowering_refinement、whole affine、production adoption 或整模型训练/推理结论。

## 十六例、查询预算与失败

N01–N03 核实际 binding、七个主义务和保存 query/result custody。N04–N12 九项拒绝分别针对整 image、错误回边/目标、缺旧原件/改旧 query、缺新 query、缺 premise、whole-proof 升格及缺 f6 lemma 计数；只接受指定异常类别及消息片段。
四个 SAT 负对照有确定触发条件：高界 7 配 x=2^64−1；低界 54 配 e=56,x=1；f6(1,1) 与无 sticky 右移不同；发生调用时翻 E8 返回字。前三个计数/公式对象与最后的 ABI 故障都实际进入相应 query；临时 LIMITS 修改由 finally 精确恢复，不改原 source/image。
它们改变 Python 模型，不冒充错误机器码的 Native 实验。主 7 项预定 1 SAT/6 UNSAT，负 4 项预定 4 SAT；全部通过才为 16 例、11 查询、5 SAT/6 UNSAT/0 UNKNOWN。

主 proof 总 60 s 包括来源、建模、查询与末次身份；四负例共用 40 s。入口 IO 与 stdout 后 cooperative 截止 160 s，外 H 180 s/512 MiB/CPU100。原每 query 文件 1 MiB 更严格于模型声明的 2 MiB 包络；两门共同生效，每目录 40 文件/18 MiB，未扩大旧写入器。
成功 22 个 query/result 文件加三 metadata，准确 25 件；按每件上限为 28 MiB，最终仍核 64 件/32 MiB。旧 book 读帽 256 MiB、额外 source 两次各 5 MiB、solver 三次各132 MiB、bootstrap19059 B，上包 694176371 B；不说成全部内核隐式 IO 实测值。
Core、机器状态/step、摘要及 decoder 工作帽各自保留。超帽、超时、错误答案、未知、源码/solver 变化与 close/保存失败都须不完整，partial 及主错/cleanup 分开保留。中间 RESULT 不能替代最终完整 inventory、stdout 后截止和实际 H0/双 EOF。

## 文件完整性和发布边界

9 个继承源码共 81405 B；最终入口逐件读取已校验字节后执行，不在 SHA 核后从不同文件重新装载 helper。固定六输入305440 B、compiler 已有1080依赖/35976762 B 两遍、源码/solver/33叶子原件首末门保留。它不把1080依赖清单说成全2580 checkout。
五个发布组实际文本行数为 438、428、346、452、298，均小于500且与声明一致。本报告未修改候选、未发资格或 Git。
所有独审结论限制于所读源码与原件。Root 后续实际 11 查询、25 文件完整读回及 H 终态仍是必要独立步骤；本文不预填这些结果。
