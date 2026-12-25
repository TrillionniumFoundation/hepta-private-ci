# 固定 f13 完整函数的条件组合资格（revision_02）
## 对象、历史与准入
本次仅消费同一 d3 actual flat image 的 f13 [26802,29314)，完整 7-block / 52-operation Core、唯一四参数 f12 调用和四处 IMUL；不重编 image，不修改 compiler、installed runtime、原 source 或 public proof profile。
原 f13 A/B/C 在 source-only 独审中发现旧 call-window decoder 的75 B /11条上限误拒本函数89 B /13条窗口，未实际派发。revision_02 只改 binding：用既有完整 f13 decoder 截取窗口，精确核连续边界和全部13条 Instruction；原旧75/11规则不变。REVISION_02_MANIFEST是先前局部修订的历史交付记录，最终完整准入以本目录 SOURCE_FREEZE、SOURCE_MANIFEST 和唯一请求为准。
原 f12 实际 H 1a2a92a4f51-d253-1ecf5 已由 Root 核 H0/三终态/双EOF284+0、全部21件499834 B、14案例/9查询，并发布11d0d796a70fa34fdc4e4307287b27cb778d64e1。本次固定其三metadata和全部原件，运行时首末读并核主5对/反例4对 query-result。f12原56件f10/f11来源由其固定原报告传递；本入口不声称重读该56件，不重放旧25查询或f12九查询。
## 新证明与调用前提
主任务建立同一 f13 全Core模型和全机器DAG模型，独立求5义务：有效地址假设SAT；机器访问越界UNSAT；SysV栈/保留寄存器违例UNSAT；Core或机器无终态UNSAT；返回值、abort与可观察字节差异UNSAT。
callee在两个模型中共享按四实参索引的abort/value纯函数，但机器从实际scratch地址独立取得参数。完整f12证据必须先验证；实际同image的调用/返回、终止、frame约束仍是条件。f13父普通栈访问门为4096 B，f12整个child门8192 B，完整地址分离前提为12288 B；未据文件SHA宣称实际loader/硬件映射已核。
固定text必须不可变，并与可写result及整个组合栈分离；外部参数/result/stack初始化有效且彼此满足门，无并发写或异步故障。callee私有字节可任意改变，投影依赖已核frame/DAG与低于当前RSP禁读，不把child私有字节写成保持不变。
四IMUL沿既有d3语义：128位符号积取低64位；CF是signed截断，ZF每次任意新值；只解码既定无符号条件。低积等于u64 wrap乘法的引理不证明真实CPU/loader。f13全部u64输入的模型组合与binary64有限输入数学正确性、whole affine分别列明。
## 17项有限资格及独立oracle
F01–F03分别核固定源/image/窗口、5个实际主查询和完整保存回执。F04–F12为9项指定拒绝：整image变字节、E8目标+1、缺/坏f12原件、缺新查询、缺text前提、非法全局提升、IMUL编码C1→C2、缺实际callee pins。必须拒于规定异常及精确规则，不将任意异常视为通过。
F13–F17为5个错误Python模型：第一参数错读、返回字翻位、abort改外部字节、RBX被破坏、第一IMUL改ADD。每项须真实Solver.check得到SAT并保存查询/结果与精确u64 witness；不运行或改写错误image。测试对象模块全局不改，只改独立machine实例/输出列表。
F17固定两个字均3ff0000000000001：二者显著数低32位均1，原第一分肢乘积1，错误ADD为2，因此传给f12的低积不同；共享任意返回函数可区分这两个实参。该反例检测组合模型对乘法改动的敏感性，不声称错误程序在某真实浮点输入的最终数值已执行。SAT model字符串只是诊断打印，manual truncation字段不保证完整valuation。
总数事前固定为17案例、10新Solver.check（6 SAT /4 UNSAT）；任何缺项、unknown、错误拒绝或中途失败都非通过。全部partial、最先异常、cleanup异常与已开始/已返回查询分别保留，不自动重试。
## 工作与资源
单H进程，180 s /512 MiB /CPU100；复用原R2字节IO、160 s外层monotonic门并在stdout flush后再核。主5查询合用60 s；5错误模型合用20 s，不为其单独重置20 s。无子进程/Native/新编译/神经模型/旧solver重放。
正常完整路径有6次Core reference与6次机器解释（主1、反例5），每模型最多1024 Core blocks/8192 Core ops/512机器路径/65536机器步/1024总摘要调用。主模型counts只描述该一次建模，反例各自finally登记真实部分计数。
r2 binding额外完整解码一次：3次正常bind各1次，6次machine构造各1次，2个编码拒绝各1次，共11次decode调用，最多各768条；主proof.decode字段只属于主machine那一次，不能当整个程序的总解码费用。callee机器步/新callee solver均为0。
统一read()累计预留上限256 MiB，输入单次extent+1、同fd到真EOF、全SHA/前后stat、close首错规则不变。1080 compiler files两遍实际71953524 B；17 inherited源两遍277332 B；6固定输入两遍610880 B；21 f12原件两遍999668 B；再加新源/selection/freeze、最多18 MiB保存主query回读及两次完整输出盘点。最终原始元数据给出实际费用，不把上界写成实测。
source_identity另有每遍5 MiB共2遍；solver identity至多3遍、每遍binding4 MiB+library128 MiB；bootstrap预留19059 B。连同统一256 MiB，显式read API最大少于663 MiB；这不是内核所有隐含import读的计数。
每SMT2/结果文件≤1 MiB，两个目录各18 MiB/40文件上限仍在。固定计划最多20个query/result文件20 MiB，加3个各≤2 MiB的metadata，结构总上界26 MiB；最终含所有metadata的库存≤32 MiB/64件，正常成功恰23件。部分写入/保存失败保留原件，不删错件或另换key。
## 真实终态与范围
成功需要17项全部成立、10查询实际开始并返回正确答案、全部来源与原件首末同一、完整23文件最终盘点和post-stdout期限，另外由Root独立核实际H0、双流完整EOF、complete/durable/terminal_confirmed。RESULT是最后inventory和stdout前快照；若随后失败，H非零不得以较早passed字段准入。
本包在封存时仅源字节创建/完整回读，0 import、0 AST、0 SMT、0 Native、0模型、0 H dispatch。新请求未执行。serialized receipt不授权执行；whole_affine_lowering_refinement、hardware_ISA_proved、production_adopted始终false。f0循环/3buffers/原子输出、f1/f3/f7/f8与原公共lowering门保留未闭合。
