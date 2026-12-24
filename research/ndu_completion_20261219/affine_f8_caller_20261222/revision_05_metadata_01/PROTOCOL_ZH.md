# F8 同映像完整 caller：有限资格与薄入口
状态：SOURCE ONLY；未运行本包。F7 V1 query byte cap、R2 unsupported operator:if、R3第六查询UNKNOWN(timeout)与R4 guard双射拒绝均保持原样；本修订只接受 F7 R5 metadata01；其实际成功证据由 Root 独立绑定，源码模板不填实际通过、H 身份或未来 SHA。
本包不修改固定 d3 编译器、原 affine image、leaf/call/f7 源，不新增 owner，不调用 Native、编译器或模型。
## 固定输入与唯一未决输入
完整来源、大小、SHA、实际 build 的 1080 文件 inventory 与已存在 Z3 selection 均在 SOURCE_BINDINGS.json。
新源码 10 个 Python；原 leaf 六核心＋byte IO、call 两核心、F7 R5 metadata01 十核心（含 dag/identity/observable）共 19 继承件，均逐字固定。只有 evidence/proof/entry 三源的版本依赖接线改变，其余七源逐字保持。
六个实际 build 输入 305440 B；原 leaf 33 件 128365 B 首末重读。F7 必须是真实完整 25 件，source freeze de72ddbe…、RESULT source_revision=5 及十源 SHA 不得替换。
Root 收齐 F7 R5 metadata01 的实际 H0、三终态、两 EOF、原 metadata 与全部 query/result 后，按模板 create-only 写 transport_v1/F7_ACTUAL_BINDING.json。
该实际绑定每行有 name/path/bytes/sha256，全部 path 只能在固定 F7 revision_05_metadata_01/qualification_run_v1；三 metadata pin 与 manifest 必须逐字一致。
唯一请求模板的 __ROOT_ACTUAL_F7_BINDING_SHA256__ 必须改为该实际文件的完整 SHA256。其他源/镜像/预算/key 不变。
实际绑定不属于将来可改写的 source freeze；它是明确的请求输入，entry 验证固定 SHA 并首末相等。保留原模板与实际版本，不在模板上改写。
该文件的 actual_H 是 Root 已观察结果的固定投影，entry 不查询 H；Root 对新 f8 任务仍须独立读实际 exit/全部终态/完整双流。
## 整函数与组合条件
f8 原范围 [16276,19473)，3197 B；原 12 Core blocks/40 ops、92 SSA、frame 2064 B；机器静态 495 指令。
完整 source/body hash、整个 image hash、三个 E8 绝对目标、连续 call window、全部 CFG、真实 first-encounter 槽映射均由已冻结 A/B 核验。
静态窗口是 f6 61 B/9 条、两个 f7 各75 B/11 条；旧窗口上限保持75 B/11条，f8没有新的89 B扩额。
f6 的 private frame 假定4096 B；f7 的已组合 private span假定8192 B。新 caller 明确整12288 B combined span与代码、external result分离。
CALL写真实返回地址，逐实参读取，并保留callee normal/abort、volatile clobber、callee-saved及返回地址ABI检查。
child-private bytes可任意改变；frame投影只基于原内存拒读当前RSP以下、DAG及固定prologue/LEAVE，不能称逐字保持。
R5 check_f7_receipt先消费全部保存query/result的原字节、DAG roundtrip与solver断言身份，再核check_reduction的同次coverage/H+AST、全部原return行/完整Array Store8、原merge和scalar身份及纯API账本。第六等价依赖F7本次coverage已证明及固定priority-merge/纯simplifier语义；不要求guard双射或互斥，不称无条件AST同一。F8仅消费保存字节，不调用旧simplify、parser、solver或F7模型。
五个新义务是非空 SAT，内存/ABI/完整覆盖/返回与abort及全部observable result bytes 对应各 UNSAT。
完整F7 proof的assumptions列表及observable_reduction profile/equivalence scope明确保存在F8 callee合同中。所有callee语义都附带原前提；f7的额外总jam义务须实际通过并由保存证据消费，不能由当前预期推成事实。
## 固定18案例
A01–A03核整body绑定、五义务及保存query/result。A04–A13分别改变image、E8、缺/改f7原件、缺当前query、删immutable前提、越级whole claim、缺actual pins、缺直接f6原件、错f7嵌套frame，须精确拒绝。
A14–A17只改资格中Python模型：第一实参槽、E8返回字、abort写external byte、callee result时RBX翻转，须产生SAT反例。
A18只把复制的Core b3/v23 bool.and改为bit.or；固定两输入词3ff0000000000000。两同号等幅输入的正确AND不走取消分支，错误OR返回0，UF模型允许实际machine正常返回非0，故预期SAT。
A18是模型语义负对照，不把任意UF返回称真实IEEE加法值；所有原Core/image字节不变。
五个反例的完整query/result保留，witness为u64词；printer可自行省略，manual_16384_character_truncation只表示本程序长度截断。
整套最多10次新Solver.check，预定6 SAT/4 UNSAT/0 unknown；旧leaf15与f7的11查询只读、不重跑。
## 费用和资源
H180s、512MiB、CPU100；main proof 60s、五个反例合计20s、byte IO及stdout后统一160s截止。任何超时/unknown都是未完成，不重试。
每个Core模型1024块/8192操作；machine512 states/65536 steps。每一对reference与machine共用同一CallerTheory累计summary帽1024，并非两端各1024；六对模型共享调用总上界6144。
完整decoder每次最多768条，共7次尝试（main/五个反例/错误E8）；三次成功binding共9个旧窗口解码，固定93条窗口指令。
调用摘要不模拟child指令；new_callee_solver_checks=0与child_machine_instructions_executed=0不是未来真实机器成本估计。
原byte Book上限256MiB不变。按32MiB最大f7输入、两遍compiler/input/source、28份保存query读取、两遍最终库存的保守Book上界230246798 B，小于268435456 B。
source_identity另两次各≤5MiB，solver_identity三次各≤132MiB，bootstrap19059 B；合并全部API最大694176371 B，分别登记，不藏入Book计数。
每query及其独立result各≤1MiB；两个QueryFiles目录原40文件/18MiB门不改。实际计划20个query/result文件，三metadata各≤2MiB。
固定完整23文件的结构上界26MiB，最终原32MiB/64文件门不变；RESULT与OUTPUT_MANIFEST写后再扫描全部文件并在stdout flush后再次检查截止。
## 停止、保存与原始错误
任何阶段失败保持首错；proof可得时写完整F8_PROOF，随后执行source/inherited/compiler/input/实际绑定/retained证据首末检查。
清理错误另列，不能把未完成或未知写passed。metadata截止失败尽力有界保存原RESULT并返回非零，不能接着求解或盘点。
所有H stdout/stderr由Root原通道收齐；新source不声称替代外部H实际终态，也不重放任何旧任务。
## 明确保留的未证事项
不可变text与disjoint writable mapping是caller/loader前提；文件SHA不证明当前页权限或硬件映射。
当前proof只在固定Python Core/x86模型、固定Z3及callee合同下成立；不证明硬件ISA、原公共lowering_refinement、f0三buffer循环或生产采用。
缺失f7实际输入时execution_ready=false。本包可以先审阅/发表，Root取得实际证据后仅填规定请求输入，再唯一派发。
