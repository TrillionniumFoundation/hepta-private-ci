# HIA dyadic 三操作终值核：真实返回的独立接收审阅

结论：已落盘的18件原输入／返回在本次只读核对中一致。
冻结22项各自的 baseline native、candidate native、baseline VM、candidate VM均符合原手推期望。
这是实际返回的接收核对，不是重新运行Core、VM、native、SMT、编译器或模型；没有H或ref操作。
正式独立机器验证报告为proved，但其域、可信假设与本次未收到的二进制内容边界必须同时保留。

## 1. 原件与此次操作

原件目录：/workspace/hepta-ndu-research/publication_queue/hia_dyadic_terminal_v1/。
已全文阅读原Core、22期望、转换workload、objective/cost policy、资格计划、dyadic证明，以及5件actual与6件raw返回。
80,619B measurements由stdlib JSON完整解析；22行四臂值和原嵌套execution report逐项交叉核对。
整数使用Python任意精度JSON解析；没有把u64数字经过binary64或JavaScript Number。
read_only_crosscheck_v2.json保留18件完整SHA256/Git内容身份、22行精确十进制结果、五义务及未读项。
其原字节：15,146B，SHA256 c083edb966d5b466de408939b82f7ed7a5d9507fb5b80ca324f72f2ad4256912。
全部选定输入在检查前后逐字相同；root后来新增其他原件不属于这次18件检查范围。

| 原件 | 实际SHA256 |
|---|---|
| context | df3d11481c17724181310198bd99e37fa10c9a575d041786f6bc3997afed222d |
| build receipt | 42e2ff51661bdebca72be4bf9eba56cb9d73eeaadaa50c6d210855cf8e8a3e7c |
| evaluation receipt | 66eb8ef2d4d9e4fcc4a893e4e1363b8b436b487700696134c9729211cd5bdee6 |
| measurements | 4ab8f2001f68eb86e23cd071350d402bb16bb83d698950f488f5e78602e16040 |
| independent native evidence | e7d9630283f5b780e7cb9216575f8d7491218b689a3d0d10f075977525f79f29 |

## 2. 全部22项与终态

22项的原参数、原顺序、function和转换expected完全相同；warmup=0、repetitions=1。
每臂16项正常返回、6项trap；两份native正常组均returncode0、complete=true、16/16，两个VM进程均22/22且returncode0。
所有12个单项native trap进程均started=true、returncode−6、status=trapped、termination_confirmed=true。
全部四臂的16个整word返回与原manual值一致，包含18446744073709551615和18446744073709551614。
两个VM对全部6项均报告overflow；第一add手推越界的两例steps=2，末add越界的四例steps=4，正常返回steps=5。
这些VM步数与手推操作顺序相容；native的−6只观测到abort，不能从中声称精确SSA trap位置或区分trap code。
每个VM ledger均绑定同一canonical Core、word_bits64、source_used=false；已记录资源字段全0，符合这次纯scalar记录。
evaluation的planned_workload_complete/report_complete/termination_confirmed均true；三个正式raw操作均status=completed。
这不覆盖另外一个canonical Core管理读取job的终态。

## 3. 对象身份与五项机器义务

原漂亮排版Core文件：1329B，SHA256 3bda058c97028a12fcb96b8a4509593afcef1a5b5c82a9d34ada0530efd13d88。
正式回执中的canonical Core：1f9fff89a22bdd58f12824ce700cb470ecfb6a3edc5985f1fadc76d394b3a50c。
保留object：90b29258faa31adb6fc5974a7991fda75fefe18b3bda4df713bbffdc78e6b676。
final shared ELF：bea724b4d5256613a21468899694364336f5f100602de7700588a2d77d36375e，报告13728B。
build/verify/measurement/evaluation的这些身份逐字段一致，baseline和candidate就是同一artifact。
canonical Core／object／ELF／SMT query原字节没有出现在本次目录；本次核的是回执绑定，不冒称再次对这些文件散列或解码。
尤其本地原Core与canonical Core的内容规范化等价关系仍由ROOT单独收口；不能仅因两hash不同就判错误，也不能跳过关系核验。

| independent validation义务 | 期望及实际结果 |
|---|---|
| caller_contract_nonvacuous | sat / sat |
| machine_memory_access_bounds | unsat / unsat |
| sysv_stack_alignment_and_preservation | unsat / unsat |
| all_inputs_reach_a_terminal_model_outcome | unsat / unsat |
| core_to_final_image_return_abort_and_caller_bytes | unsat / unsat |

五项query名字与digest和artifact指针一致；没有重求解其SMT。
validation完整且deadline_met，Z3 4.15.4；模型记54条decoded instructions、3条Core终态、5条machine终态、68 symbolic steps。
适用域是exact retained final ELF的单个unsigned scalar acyclic Safe Core函数及空foreign manifest。
它报告在显式SysV caller/活stack/loader/abort解析/独立模型与solver可信条件下的all-input return/abort、模型内存界和保存状态。
它不证明完整HIA语言、全部x86硬件、任意FFI caller、并发/信号、真实资源成本或side-channel。
encoding_check是同实现reemission相等；与独立Safe Core验证的角色不同，不把前者单独说成独立语义证明。
execution_authority_granted、global_safety_proved、adopted均false，回执不授予执行或生产接管权限。

## 4. 收益、成本与未闭合管理操作

objective为artifact_bytes，两臂均13728，improvement_ratio=0、outcome=unchanged。
16次正常FFI调用的记录合计分别40704ns和39436ns；同artifact、顺序测量、一次重复，不能解释为优化加速。
net_optimization_benefit_proved=false；这是未证明净收益，不是外部成本已知为0。
cost policy的模型tokens、模型wall、discovery成本为null，external_costs_complete=false。
full_cost_ledger只收到引用：SHA256 82185221c60f14c93ee201d1a26cbae1d355275b1448b36e9532b89fe085a55a；
截至本次检查未有其本地原字节，故完整成本账不在本审阅读范围，不能填补为0。

canonical读取job1a2890a0eee-774e-5363的原request仍为同一身份，observe明确unknown。
normal cancel返回cancel_unknown、status_authoritative=false、termination_confirmed=false。
本审没有重分配read、再次调用H、推断远端历史已终止，或声称canonical内容已取回。
数学资格和22冻结执行可以分别描述已完成；该管理操作不能因它们完成而被自动关闭。

## 5. 只读核对器自身记录

第一版reader exit1，是把raw proof wrapper和内部proof_binding要求整字典相等，漏掉wrapper独有的assumptions_artifact引用。
实际逐字段差分只有evidence_artifact和assumptions_artifact两项引用，共有语义内容无差异。
第二版明确要求新增key集合恰为这两项，再核其余完整字段相等；evidence_artifact的SHA另与本地原件核对。
原第一版源码与完整失败trace保留，没有覆盖或把它标成成功；这属于文件schema核对器修正，不是重跑HIA。
第二版reader exit0、0.202022秒工具观察wall；报告SHA见§1。两次命令、原工具结果和源码均保存在本审目录。
本三操作核仍不实现risk filter、argmin、encoder、一般NDU训练、tensor/GPU或多模态模型。
