# HIA 条件门资格化与独立原生证明

本目录保存真实执行证据，不把试验预算修正当作性能优化。

## 冻结任务与适用域

固定候选为 23 个操作、一个 block 的 v1 scalar 程序；输入四个 u64，输出 bool。
只接受 p 属于 {4,15,65} 且 lambda_q24=2097152（lambda=1/8）。
M=m_hi*2^64+m_lo。门限等价于 p*M <= 1000000*lambda_q24*2^24。
精确 floor 门限分别为 8796093022208000000、2345624805922133333、541298032135876923，
都小于 2^64，故固定程序以 m_hi=0 和 u64 比较完成。
这证明一个整数不等式，不验证 Gram 来源、SPD、训练收益、授权或奖励。
它不扩张为任意 lambda、f64 区间证书、一般 47-op 双字乘法的原生证明或整个 HIA 编译器证明。

原始一般 v1/v8 47-op 双字门已有独立 Python bigint/子集解释器核对：
每 schema 443 case，固定门 90 case，2730 个扩展边界检查。
这是这些实例的检查和手工算术推导；一般版本 MCP 未完成的请求继续保持 unknown。

## 实际完成的三层结果

1. 固定 attempt02 的 MCP core_admission + behavior_equivalence proved；encoding_check proved。
   encoding 使用同一实现重新发射并比对字节，明确不单独证明机器语义。
2. 相同最终 ELF 的 baseline/candidate 各实际执行固定 90 case，共 180 次 ctypes 调用。
   所有观测与独立 bigint 期望一致。是自比较，outcome=unchanged，adopted=false，
   不宣称速度提高或训练成本优势。
3. 同一 Core/object/ELF 在独立隔离进程调用原 validator，返回 smt_validated/complete。
   保留五个原始 SMT query 和每项结果：caller_contract_nonvacuous SAT，
   其余 memory bounds、SysV preservation、termination、Core-to-final-image return/abort/caller-bytes
   均 UNSAT。涉及全部 ABI 允许输入，结论相对于已声明的 Python Core/x86/ELF/loader 模型。
   此项是独立直接执行，tool_receipt=false，绝不是失败 MCP 作业的重新标记。

固定 Core SHA256 c82b465c3222c93dce6483b94c76ab9bbccd27ef1f27d0e8518c1b5769eb3901；
object 7335cc17ac6cca98a74dda6b49a4db4c14a213a812410fac111c1e0f90b1eaf2；
ELF b5e7cb44143b2d1fd175a1954cd11ae6683e8d5e9a7835c54b2bffca1491d033（13720 字节）。
独立模型解析 132 条指令、130 个符号步骤、1 条终止路径、观测 stack 376 字节。

## 失败身份与环境修正

原 combined MCP native verification 作业 1a24e4921f9-e37d-15c7c 保留 unknown/HIA_WORKER_TERMINATED。
实际原因是 z3-solver 4.15.4.0 的 Python 包缺失其 wheel 所带 libz3，
意外加载系统较旧库，缺少 Z3_solver_register_on_clause。完整 stderr 保留。

未改服务、原 venv、原 validator、生产配置。新隔离目录安装同一版本 z3-solver 4.15.4.0，
实际加载匹配库 SHA256 56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3。
Python 模块、实际 CDLL 路径与 SHA、全部 209 个未修改 validator 源文件均冻结。
首个预检因本研究探针误用已删除的 z3core._lib 属性失败，未调用 validator；
v2 探针采用 validator 自身的 CDLL 定位方法，旧探针与失败日志保留。

随后 process_start 作业 1a24e58fdcc-e37d-15dc1 返回 launch_unknown，
精确同身份重查仍不确定，远端目录/服务单元未发现。该身份保留。
经明确授权使用持久 PTY dpty-22c260bd653200025afc7a6887cc2167abe165f227e0817a8bcb8f1bd7fba824
执行同一带 O_EXCL 开始标记的 v2 runner，实际 exit 0。O_EXCL 防止旧作业迟到后重复证明。

第一次 fixed context 的 600000 ms 编排期限在 discovery 期间耗尽，保留 E_HIA_BUDGET。
attempt02 只把编排预算增至 7200000 ms；固定程序、90 case、validator/target 未变，
不得把此调整称作优化。u128、f64、foreign.call 在有效 attempt02 分别实际得到
E_HIA_TYPE、E_HIA_TYPE、E_HIA_OPCODE，没有修改语言 validator。

## 成本与未证明事项

独立 proof runner 内记录 269025639 ns（含调用前验证），validator 自报 0.16558268945664167 s；
5 个 solver query 的各自时间保留。环境创建/安装约 5.5688/10.5446 s，完整编排另计。
MCP native 两个子进程 wall 合计 208399056 ns，ctypes 调用 ns 不等同纯 native CPU 时间。
完整 cost ledger 的 external_costs_complete=false、full_search_cost_complete=false、
net_optimization_benefit_proved=false；含不能唯一归属此上下文的 discovery 调用，不作端到端总成本结论。

独立证明依赖 SysV caller/存活栈/loader/非返回 abort、可信 Python/SMT 模型等契约。
完整硬件 ISA refinement、Python checker soundness、全 HIA 语言、并发/信号/故障/侧信道、
真实数据来源、外部授权均未证明。原始结果的 assumptions/unproved_obligations 原样保留。

## 文件组织

retained/ 是完整服务端 artifact 原文，含全部 90 case 测量和 cost ledger；
raw/ 是请求、返回和失败日志，不删除失败尝试；
inputs/ 是预先冻结程序、工作负载与协议；
isolated-proof/ 是从 x230 原执行目录归档的独立证明源码、依赖指纹、query/result 和执行记录。
ARCHIVE_CHECK.json 与 MANIFEST.json 由 Mac 的独立字节回读生成。
