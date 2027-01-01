# Teacher条件迁移 V1 调用协议

状态：source-only，0编译/0factory/0check/0新资格。原基本dot-bound实际已完成并固定，本模块不重跑它。

## 固定接口

joint76_teacher_margin_transfer.js仅声明createJoint76TeacherTransferV8()，factory返回{version,limits,check}。check(packet,emptyTrace)的packet恰含：

|字段|完整原件|
|---|---|
|affine_input_json|AFFINE_INPUT_V1.json，86463B/1493473a…|
|old_results_json|原KL RESULTS.json，509760B/6738b18e…|
|bound_json|基本界RESULTS.private.json，62901B/03965178…|
|bound_receipt_json|基本界INVOCATION_RECEIPT.json，1247B/de9c18d6…|

全文UTF8 SHA与bytes均先验；四份JSON总660371B，输入字符cap700000。源码与manifest给完整SHA/blob。基本界receipt须绑定27766B/b00f99e0…源及一次返回结果。旧source_before/after和原四生产模块身份也必须一致。输入不容许换parent、候选、目标D、margin来源或顺序。

AFFINE与旧construction.wanted_delta_f64逐对象相同；ROWS固定0,2502,4797；teacher65..76、free109..120。只读原44条constraint metadata中的后12项，与teacher/free24个所选forward记录连线。四链目标固定为已封存的3-token序列。完整152记录catalog只核call_id顺序，不重放任何调用。旧capsule base64完全不decode。

## 数学与完成门

b取基本界3×76分子矩阵的teacher列32..43，共36项，分母131071·2^298。D/q/m精确转换到2^-298。每个c分子=N+131071|D_units−q_units|，margin下界分子=131071m_units−c_target−max另外两项c。

分别报告严格>0和≥共同分母的两道门。只采用teacher自身72个防overflow bool及noDAZ输入门，不要求基本192保护充分门已过。未过不自动说明native失败；保护旧结果不改。

返回{result,trace}完整JSON，最大65536B。全部BigInt转canonical signed hex，无近似decimal。12个prefix的D/q/b/c、margin、parent/hidden/logits来源、两种bool均保留。四chain条件EOS结果独立列出；external_execution_conditions_verified_here、new_native_generation_executed、actual_original_scientific_gates_verified始终false。

## 固定账本与边界

48旧dyadic、36F64 hex、36bound hex转换；major146/cap512；integer1024bits、common-unit563、bound581。conversion、hash/JSON、metadata、比较和主要算术分别计数；major不是全部机器操作。main包括2常量、108个c步骤、36个margin步骤。普通异常保留部分trace，输出cap失败不扩cap、不重跑。内存耗尽/杀进程/无法写回不承诺完整回执。

无I/O、base64/F32解码、dot、旧margin重算、RNE、solver、model、NPZ。输入由Root传入；源/输入读取和输出保全成本应外层另记。纯V8无OS硬cap或wait4，CPU/RSS null，Date.now只允许作为观察wall。调用对象必须为同进程可信普通object，不能外部并发改写；不是安全沙箱。

数学合同还要求未来新candidate在这些实际prefix具有同hidden/对应状态、共同父锚、同outside原生分数、合法FP32路径、无额外processor、三步正常完成及EOS0同规则。固定旧记录不能验证这些未来条件。Root静态终审后才执行唯一小实例；本交付仅未引用Git tree，不修改分支。
