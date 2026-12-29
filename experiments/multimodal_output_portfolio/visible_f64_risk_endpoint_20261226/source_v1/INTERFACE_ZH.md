# 最小接口与采用边界

## 输入与输出

\`probability_words.decode_probability_word(word)\` 精确读16hex big-endian F64词，返回同一词与 Fraction。负零保持位串；科学计算只用数值0。

\`probability_words.upper_endpoint(p,q0,q1)\` 是纯有理低层函数。p为[0,1]，q为已经向上量化的整数子矩。返回n/256、原p下量化混合、上界混合和exact概率松弛。它不读取模型。

\`risk_upper_gate.prepare_upper_gate(request,check=...,retain=...)\` 返回新五u32请求与完整损失分解。字段严格为：

- p_word；
- probability_binding：kind、producer_source_sha256、owner_sha256、visible_history_sha256、return_artifact_sha256、field_path、action_id、event、word_be_hex、target_free；
- cost、child0、child1、parent：exact Fraction；
- exp_evidence：kind、producer_source_sha256、return_artifact_sha256、x、denominator、lower_numerator、upper_numerator。

event固定为 child1_visible_successor，word_be_hex必须等于p_word，x必须是4cost。所有哈希只是绑定字段，不能使调用者自报的target_free或kind成为真实证明。这个纯模块的所有答复都有 source_authentication_performed_here=false。真实调用方必须从已认证返回原件提取位串，核producer可见输入合同、owner/历史/动作、child bounds和parent promise，完整保留这些认证原件，再使用此算术结果。

\`interpret_abi_return(arguments,returned)\` 只校同一五字的整数不等式。它不重做exp，不load、不证明、不调用HIA。实际backend请求/返回和fresh proof/live绑定必须由另一个经过审阅的调用方负责。

## 操作顺序

外层先保存原请求 → check计算准入 → 格式/范围准入 → 保存意图 → exact word解码并保存 → 四次量化逐次保存 → 风险端点保存 → 完整门/损失结果保存 → final前缀。返回保存不因期限到达而跳过。retainer返回异常会使本次prepare失败；已经保存的answer仍不能冒称函数正常返回。

原p仍用于采样、Bayes、C0和计算图。p_safe仅出现在这个风险证据包；不要把整个request传给旧fee_budget_bridge.prepare并把n/256重新标为真实law。对原p可能而p_safe为0的分支，实际策略和风险上界后继继续有效。

## 记录器是新合同

risk_exact_records.py由旧 bridge_exact_records.py逐字派生，仅改文档、MAX_BITS512→4096、MAX_NODES20000→40000、decimal文本长度156→1235和对应错误文案。它不覆盖旧模块；原50/28的512bit合同不变。原始概率字段仍是16hex，超长分母只存在于exact解码后的typed Fraction。

qualification_cases.run(check=...,retain=...) 不含CLI自动执行。完成未来执行器冻结前，只能作为源码。外层须实际提供create-only原件保存、期限/CPU/AS与失败归档；不能用一个不持久lambda代替实际保全后声称资格通过。本片提供固定预算计划，没有自行启动任何任务。

## source-only 的直接使用示意

\`\`\`python
# request 和 check/retain 必须由经过审阅的实际外层提供。
prepared = prepare_upper_gate(request, check=deadline_check, retain=durable_retain)
# prepared["host_upper_gate_word"] 是纯整数计算结果，不是实际native返回。
# 对已认证真实返回才可：
comparison = interpret_abi_return(prepared["arguments"], original_backend_return)
\`\`\`

上例不构成任何当前执行授权。qualification fixtures的111…等哈希显式为合成标签，永不当作真实producer/source认证。

## 未来执行器的固定成功门

成功必须包括32组、60包装请求、40正常返回、20预期异常、14完整257格参考、325完整原件记录及所有实际terminal无封口错误。需要完整actual exit0，不能只见RESULT。0模型、0银行/eval、0exp、0SMT、0native是本次计划范围；任一意外调用均不属于此profile。

同一frozen源码唯一资格无自动重试；异常/超时保留实际已付前缀。原HIA v2/50/28完全独立，不以本片补写它的结果，也不为本片重跑它。
