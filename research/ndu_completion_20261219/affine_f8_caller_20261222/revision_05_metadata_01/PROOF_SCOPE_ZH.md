# F8 完整 caller：C 源码与证据消费范围
状态：SOURCE ONLY。f7 的实际 H、三 metadata 和完整输出须由 Root 单独核收绑定；本文不代替实际证据。
本包固定同一 d3 affine 的 f8 整体区间 [16276,19473)、三静态调用点和两个逐路径互斥的 f7 后继；不重新编译。
## 必须真实提供的前件
1. 原 leaf 33 件 128365 B，按原三 pin、完整 manifest、15 个 query/result 和原 source/image/solver 再读验证；不再次求解。
2. f7 必须提供真正输出的三 metadata pin，以及 manifest 所列 24 件加自身共 25 件。缺失、空槽、错误长度/SHA、不同 source/image/solver 一律拒绝。
3. f7 验证器源码固定 de72ddbe… R5 metadata01 freeze 的十核心（含 dag、identity、observable）；该字符串是 expected source freeze，不伪称本 API 读取了 H 或出版回执。
4. 完整 f7 receipt 必须经固定 R5 check_f7_receipt，逐查询核 DAG 原根身份、解析 roundtrip 和实际 solver assertions 相同，并核同次 coverage、原 merge/scalar 与全行 Store8 的条件约简；七主查询逐一配对，16 cases、11 actual Solver.check（5 SAT、6 UNSAT）、四反例及全部首末身份门均须真实成立。
5. f7 内原 leaf 合同必须与本次独立读取的 33 件所得合同逐字段相等；合计 58 件保留前件，所有新 callee solver checks 为 0。
## 五个新义务
沿原 ARTIFACT_OBLIGATIONS：前提非空 SAT；machine 内存门、ABI、两个模型完整覆盖、return/abort/八字节可观测 memory 对应各 UNSAT。
同名同参数的 pure-word UF 共享给 Core 和 machine，保留独立实参读取；不借任意 UF 推导 f7 数学性质。
f6 的 child private 合同为 4096 B；f7 自身及嵌套 f6 为 8192 B。f8 parent 2064 B 配合调用压栈的最深 offset 为 −10272；固定总 span 12288 B。
三个 CALL 的实际返回字、callee 参数/结果槽、volatile clobber、callee-saved、abort 不续行全部仍在模型中；不把 child-private memory 投影称逐字不变。
caller 具有已核 DAG；普通 frame 写仅 prologue [1,4]，LEAVE 紧邻 RET。低于当前 RSP 的读取被原内存模型拒绝。
## 收据和诚实边界
收据明列 immutable full text，并与 writable result 及完整 12288 B combined stack 分离；这是 caller/loader 未实测前提。
五份查询及独立 result 保留完整字节 SHA。SAT witness 仅为输入词和诊断打印，Z3 printer 可自己省略；manual_16384_character_truncation 不代表完整 valuation。
计数包括实际 Core processed blocks/ops、machine steps/states、summary attempts/completions、push/read/write、abort 和 frame 验证。
旧 callee queries 不重跑，child machine instructions 不执行；这些零计数不等于未来真实机器运行成本。
当前源码只构造条件化的完整 f8 Python 模型关系；不证明公共 caller 可达性、硬件 ISA、三个 affine buffer、原公共 lowering_refinement 或生产采用。
## 固定局部资源
每次 proof 总 60000 ms；五个 query 每个 1048576 B；复用 QueryFiles 的 40 文件/18874368 B 保留门。
Core 1024 processed blocks/8192 ops；machine 512 states/65536 steps；每对 reference/machine 共享累计 summary 1024，完整 decoder 至多 768 指令。
旧 33 件与新 f7 25 件只读，后者总量最多 32 MiB；最终 entry 已固定读写上限、完整文件集和 H 请求模板；只有真实 F7 metadata 与 H 绑定仍待 Root 提供。
当前没有执行 binding、解码、AST、SMT、Native 或模型，没有生成实际 f7/f8 PASS。
