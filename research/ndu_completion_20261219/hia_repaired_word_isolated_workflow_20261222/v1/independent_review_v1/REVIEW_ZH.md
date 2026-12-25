# 隔离 HIA 真实 12＋4：保存原件独立复核及 NDU 接线缺口

## 结论

原 H1a2a6d41e46-d253-19274 已实际 succeeded/exit0、完整持久确认、193 B stdout/0 B stderr 双 EOF。本次独立读取同一 H 的 status/read，以及完整 RESULT、OUTPUT_MANIFEST、STORE_OBSERVATION 和下列关键原件。未发现其 12 字值案例、4 ABI 拒绝、5 SMT 查询、6 构建与完整输出判定之间的矛盾。
这是已执行的普通隔离 worker / Core / Native / SMT 链。它关闭了先前 negative_u64 在 reference 子进程才故障的这一修复验证缺口；原 installed x230 那次 completed/incorrect 记录没有改变，也没有恢复其旧流程或 UNKNOWN 请求。
本次复核仅解析保存字节、重新计算 SHA 和比较原始整数文本，没有再次执行 HIA、Native、solver、模型、原检查器或任何测试；SAVED_VALUE_REVIEW.json 的一致性条目不增加原科学案例数。

## 原始证据

|对象|位置|字节 / SHA256|
|---|---|---|
|原 RESULT|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/run_v1/RESULT.json|138811 / f4f013745d67542cce123aa11651b9a026b445cb49285564b78b536809265967|
|原最终库存|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/run_v1/OUTPUT_MANIFEST.json|69067 / 2bdcd8dbeb19dbdbf3d70f03a305325e664a5859a57661563083b3f15c7cd928|
|原关闭账本投影|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/run_v1/STORE_OBSERVATION.json|78730 / fe52a6e0bb444c739db0ab9beebd6329d5bd4221b42ebafc8e5183dcb7f9ee62|
|实际 ADMISSION|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/ADMISSION.json|1159 / fa684211147c0655db1a4c4de3aec71fd6c1eb8e873e9f9d7ba6374902748993|
|实际依赖 probe|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/dependency_probe_v1/RESULT.json|10830 / 7a0c57a78581146d4a8d1bfd9a014c99866a94103e83628b0355de7b50094ca5|
|实际 installation|/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1/run_v1/INSTALLATION.json|253 / 5d09f98e9030ad0848e39285254464c8eb20602c293058f83c470e4b336b9251|

超过64 KiB的三件原 JSON 通过版本绑定分块完整读取，再对重构 UTF-8 原字节独立 SHA核同。其余关键 JSON、query 和 raw stream 全文读回并核同；完整读取身份列于 READ_IDENTITIES.json。RESULT/manifest 末次 file_info 身份没有改变。
原 OUTPUT_MANIFEST 列498个 payload，共2757596 B，排除 manifest 自身；把69067 B库存自身计入则499件/2826663 B。这是读取原清单的合计，本次没有重复逐文件读取全部498件。Root 的完整归档另行保存。
原 H stdout SHA c0de21a2765f72dc4ef66a3af05f47086b955d76f819914a5a6ee2ce8177372c；stderr为空的SHA e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855。ACTUAL_H_PUBLIC.json 只保留必要执行字段，不包含 launch nonce/会话字段。

## 12 个 ABI 合法字值案例

真实函数仍是 ndu_f64_word_proposal_v1：三个 u64 输入、一个 u64 输出。它处理 binary64 编码的有限性和旧字相等条件，不执行浮点算术。
为避免 JavaScript Number 把大于2^53的 u64 舍入，本复核在 JSON 词法层保存大整数原十进制串，再逐项比较原 WORD_CASES.json、paired observation、两 reference report 和两 Native report；没有先转 binary64 再比较。

|序号|冻结案例|预期返回 u64 十六进制|两 reference＋两 Native|
|---:|---|---|---|
|1|ordinary|0x4000000000000000|4/4 精确一致|
|2|negative_zero|0x8000000000000000|4/4 精确一致|
|3|subnormal|0x0000000000000001|4/4 精确一致|
|4|largest_finite|0x7fefffffffffffff|4/4 精确一致|
|5|negative_largest|0xffefffffffffffff|4/4 精确一致|
|6|wrong_old|0x7ff0000000000000|4/4 精确一致|
|7|old_infinity|0x7ff0000000000000|4/4 精确一致|
|8|new_negative_infinity|0x7ff0000000000000|4/4 精确一致|
|9|new_quiet_nan|0x7ff0000000000000|4/4 精确一致|
|10|old_signalling_nan|0x7ff0000000000000|4/4 精确一致|
|11|signed_zero_mismatch|0x7ff0000000000000|4/4 精确一致|
|12|negative_to_positive_zero|0x0000000000000000|4/4 精确一致|

六个案例返回所提议的有限字；另六个返回固定拒绝哨兵 0x7ff0000000000000。哨兵在 u64 ABI 内是一个精确整数编码，不等于运行了浮点 infinity 运算。
baseline 与 candidate 实际指向相同程序/同一最终 ELF，outcome=unchanged。两 reference batches 各12 observations；两 Native batches 各12 measured_calls，warmup0、repetitions1、没有 trap、全部 mismatch=false。这里实际是24个 reference observations与24次 Native调用，不是24次模型 forward。

## 四个 service admission 拒绝

negative_u64、above_u64_max、floating_number、boolean_as_integer 四次 evaluate 都返回 status=rejected，error.code=E_HIA_ARGUMENTS、phase=admission、message 精确为原冻结文本，retry_action=correct_input、details_artifact=null，且没有 result。
原关闭账本的四个负例 context used_native_ns 均为字符串0，owner均已清空。结合原固定 admission 源码，它们在该次 evaluate 启动 reference/native 前被拒绝。四条上下文之前按固定流程完成了 Core检查和 emit/link，不能把这一点写成整个35步完全没有 Native相关准备成本。
这是新的隔离修复版本真实结果；它不追认旧 x230 negative_u64 的 completed/incorrect 为通过，也不修改原测量。

## 五个实际 SMT 查询与机器证据范围

|序号|义务|保存结果|query字节|query SHA256|
|---:|---|---|---:|---|
|0|caller_contract_nonvacuous|sat|237|088dbc8f1c236bb887dccc6f0ce750250570e9b8aee9c29ead77080eeb59fb6f|
|1|machine_memory_access_bounds|unsat|243|6bd7adeec0b1bcdc7f8ac2641aa29cf8a0eb17f54f6e6b110cf88f2e2a200e83|
|2|sysv_stack_alignment_and_preservation|unsat|1928|d100c7dd03e6338df6b5da81d426da193d68a41aca97b5e88ea2049861eff199|
|3|all_inputs_reach_a_terminal_model_outcome|unsat|971|02ff1996bb8bd956b303bf789f6d4851abf11dbcd2a29a56ec6cd7ebfab9ebf3|
|4|core_to_final_image_return_abort_and_caller_bytes|unsat|1685|8b77cae54c08bb69b689bdd879b7079f3105f9e13e7a6ebf94d711eda28cde14|

五份完整 query 原文已经读回，各 SHA 同时等于 issued artifact、保存 query 行和 obligation 行；一项 sat / 四项 unsat 均等于各自 expected，reason_unknown=null。没有重放任何 solver 查询。
实际 solver 为 Z3 4.15.4；binding SHA47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61、实际 libz3 SHA56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3，均与原独立依赖 probe 相同。
proof 是 independent_supplied_bytes / independent_safe_core_machine_validation。绑定 Core ad153491aab647dd864dac38609ea444f5cb4c46854fbdcb263cbae2910277e5、object fbbd7c43e787c7565241a2c747f1ac6c254d75e22f505bb806f4fb9c5e91e632、最终 ELF1fee966958990f0331a89307382ebf0a42d81eaf092e0e8c89c9d10bc8a4cc6b。原 encoding check 的完整重发射字节与 object 身份均相等；本复核另读 object1248 B与 ELF13728 B的完整文件SHA。
证明只覆盖这个无环 unsigned scalar、无 borrowed/foreign entry 的有限 Safe Core 域：在明确调用者/loader/可信Python模型和solver假设下，核 all-input return/abort refinement、模型内存边界、SysV保存状态和模型终止。
原回执明确 machine_checked_isa_refinement_proved=false、python_checker_soundness_proved=false、whole_language_soundness_proved=false，且不证明并发、信号、硬件故障、时序、侧信道，也不授予执行/adopt权限。不能把这份证明改写成完整 x86 或一般 HIA/NDU证明。

## 六次构建、八路原流及收尾

五次 emit 加一次 complete native rederivation，合计六份 native build；每份两条真实命令（GNU ld --version与shared link）都 returncode0/status completed，完整 stdout/stderr，parent-death guard成立。链接器为实际 /usr/bin/x86_64-linux-gnu-ld.bfd，GNU Binutils 2.46，SHA0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad，与 probe相同。没有以 API status 代替这些原命令回执。
四个 execution child 的 scope、context、baseline/candidate身份和ordinal均相符：reference baseline0、reference candidate1、Native baseline2、Native candidate3。四个子进程均 actual0/termination_confirmed、pipes_drained/group_absence_observed，retention_errors为空。
两 reference stdout 各10687 B且原字节相同；两 Native stdout各1458 B、时间字段不同；四路stderr均为空。因此8个语义流只有4份不同内容，不应误要求8个不同文件。每份 stdout完整JSON与 measurements内嵌 report一致，完整流 bytes/SHA/EOF已核。
外层66个实际 worker命令均 return0、wait已返回、waitpid_ECHILD、process_group_absent、双EOF、first_error/cleanup_error为空。保存的关闭账本有65个 tool成本行、36个完成请求、5 context、0 slot/version/lease。
运行报告的4453文件源树前后摘要都为a83ae2c901f38e8b100076f611e7ca99c077213f108669ea985a5ca171827449，且 all_source_and_runtime_pins_unchanged=true。本次核原运行记录与关键原件，没有另一次全树科学资格。

## 费用解释

原 RESULT elapsed_ns_before_result=32411121736，是最终RESULT/manifest写入前窗口；不把它冒充完整 H墙钟。最终 H0与完整原流另有实际证据。
24次 Native call 的两批计时分别8767ns和9257ns；它们包含 ctypes/FFI调用开销，重置/hash在调用计时外但在子进程墙钟内。相同程序的一次测量不证明性能优化，更不构成NDU质量/成本收益。
实际 prefix cost ledger 明示 full_search_cost_complete=false、external_costs_complete=false、net_optimization_benefit_proved=false。后续关闭store补齐本次所有tool行，也不能据此把未知模型/训练/将来执行费用写成已闭合。Linear_MAC_applicable=false、planned_linear_MACs=null与model_calls=0保持。

## HIA 映射 NDU 尚缺的具体实现

1. **真实模型 snapshot事务。** 本次没有 slot、lease、version或权重写入。已有64-word owner草案仍须接真实 SnapshotOwner/受支持lease协议：整批父版本和512 B偏置、完整模型其他参数身份核对；持久 intent在外部效果前写入；将返回字仅当作条件更新提案，在host持锁的真实状态上提交。逐字u64成功不是跨64字原子CAS。失败/中断须沿同一operation和parent/candidate digest恢复，逆向字恢复及整模型身份验证都要实际观察。
2. **连续值端口。** 当前函数没有F64加乘、exp/log或Bellman备份。须由已存在的真实F64 continuation/联合动作表接口提供值与适用误差说明，HIA字层只承载有限F64编码；不能把字值通过称为continuation求值通过。数值误差未知时保留unknown，不伪造None界或0界。
3. **联合律与可执行菜单接线。** 将真实checkpoint、当前信息、合法完成mask、模态顺序、完整联合即时回报/后继律及同一continuation身份送入现存 JointEntropicActionTableV1/JointPortfolioHost接口。固定合成菜单/冻结oracle不能代替真实条件模型；原S/T/I研究顺序与生产enum的转换需显式实现并绑定。
4. **选择到真实效果的确认。** owner选择只产生执行意图；还需把实际模型operation ID、模型/输入身份、真实终态、产物及观测费用绑定到原 pending action，再通过原严格confirm。STOP/Emit须按实际合同结算；UNKNOWN保留占用与未决费用，不能重发、推断成功或免费退款。Native state互操作和本次标量函数不能代替这一backend接线。
5. **统一目标下的真实接受。** 将模型候选的完整整数q+端点、root净CE、独立quality/pixel、Armijo和路径MAC门的既有真实保存判断绑定到同一parent/candidate。当前相同程序 unchanged没有提供任一模型候选的这些值；提案/有限代理梯度也不是接受证明。采用前需实际验证并保留所有负项。
6. **真实费用边界。** 连接已有逐Linear真实调用/MAC账本和跨调用reserved/settled/uncertain状态；训练、规划/证明/归档费用与部署选中路径费用分别登记。Native纳秒、模型MAC、质量损失不是同一计量单位；不得用word层计时替代模型或费用模型。
7. **全局结论边界。** 当前独立模型内的机器refinement不证明共享参数全局最优、连续控制HJB/BSDE近似误差或整个NDU系统收益。那些目标需自己的完整状态/可实现策略族、数值/模型/离散化误差和真实执行接口；不由本次5个SMT义务继承。

最小下一项应是把已有host owner草案接到本次已证固定字函数，闭合一个固定模型snapshot的真实64-word事务/恢复与账本，而不是再次制造相同12＋4 runner。其实际 effects 仍须另有Root冻结请求与唯一派发；本审阅未实施这些动作。
