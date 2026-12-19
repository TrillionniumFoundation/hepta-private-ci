# HIA Q32 U/Z 首次实际结果与输入形状错误

Core 43bb6ff5b2cb49fa4f6348d141b04a8a8c694b95 的两有界 i64 导出经正常工具完成 admission、同 canonical Core identity、直接机器码生成和 encoding_check。四 profile 的 (w_minus,w_plus,D) 为 (1,1,2)、(31,33,64)、(32,32,65)、(31,33,65)；U 为加权右端净值的定向 floor/ceil 再减左端费用，Z=4(x_plus−x_minus)。Δ=1/64、W=±1/8；严格边界、负余数和中间溢出推导见 prepared/CONTRACT_AND_BOUNDS.md。这不覆盖一般非线性 g 或全模态张量网络。

正常 baseline/candidate 输出同一13,800B ELF64 shared image，SHA256 8d0fc7d9d68659a2d60d661d7cdf1218df3c98fce19d09d659335a38ad1d4dc0；object3,792B/SHA58a6f3ad42c7b877fd4c2f4521279390cf43345b9958dcb8598d98d5e4c7a220。二进制均通过 hia_read 全字接收并校验。直接 HIA 生成，无 LLVM、C/Rust codegen 或 external assembler；GNU ld 仅链接 shared。Core identity 仅证明两个相同 Core 的关系，encoding 为同实现重推一致性；unsigned 单函数的独立 refinement profile 不覆盖本 signed 两函数模块。

原评测 job x230/1a28fad6f44-774e-96e4 外层 succeeded/exit0，仅表示完整工具回执已出版。回执 outcome=incorrect、planned_workload_complete=false、report_complete=true、termination_confirmed=true、adopted=false。baseline reference started=true/status=faulted/returncode1/reportnull；stdout空，stderr仅SHA0406b3134c60450b9536479c37e8f65aab9bc3ef5f12b2bd2ff2076b46cb3dcb，wall5,006,463,847ns。原生案例数0；参考VM末尾才一次出版，所以此前实际执行过多少VM cases未知。

完整复核确定原WORKLOAD_512（705465c5faf54c4958562835b425197c3a851314）零基452/453的affine_u_q32仅5参数：[0,-1099511627777,0,0,false/true]，漏了profile=0。六形参要求五个i64和一个bool；这两项同时缺参数且把bool放进profile槽。已只读的旧VM在调用前抛HIAProgramRejected，_vm_observation未捕获此类，构成确定的输入阻断，与原exit1相容。原stderr正文不可恢复，未将此宣称为唯一实测根因。

ROOT原BigInt核只检查算式/外界，遗漏arity。ROOT_PRIOR_NUMERICAL_CHECK保留原输出，ROOT_ABI_FAILURE_AND_SCOPE_CORRECTION明确更正：all_expected_bigint_exact不意味着512个合法调用通过。其余510合法例的静态预期为472 returned/38 bounds traps；不是首次实际VM/native通过数。12个大i64原词一直原样保存，未经JS Number重写。

后继只在两行补profile=0并修对应oracle；Core、全部512案例、顺序、预期trap、费用和资源不变。完整签名/类型与精确数值静审后，使用新的不可变workload/context执行；旧失败不改判，不删除困难例或扩大资源。新结果独立目录保存。

catalog61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；backend929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe；worker7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。每context原预算：候选1、总900000ms、native120000ms、256MiB、modeltokens0。全部请求和原工具text保留，含正常读取的SSH失败及一次错job读请求。external成本仍incomplete/null，未把全球未归属历史ledger算成本任务。

没有采用候选、生产slot或模型权重变化，没有性能提升或全局最优结论。objective为artifact_bytes，相同产物不构成加速实验。本次是有限算子的实际编译和失败诊断，不是20小时计算任务，也不替代全模态大模型训练。
