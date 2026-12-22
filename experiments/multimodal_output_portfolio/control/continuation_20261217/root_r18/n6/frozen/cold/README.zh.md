# N6 独立 cold：真实 warm 接受后才可绑定

已准备一个 cold runner、null INPUT 模板、小入口、纯 JavaScript 绑定器，以及由 ROOT 提供的真实 warm 资料生成的具体待审绑定。没有运行 Python/H/LP/VJP，没有改 warm 文件或 refs，也没有制造 cold 成功收据。

已正常读取的真实 warm 参考为 RESULT 02f9c23a3ef26d709088b52ee4293359e4853d3b 和 MANIFEST 666ce8f504dfaf8a17f36b047ce448677294ee79。warm 接受不替代独立 cold。模板的 warm_run 仍为 null；入口和 runner 都拒绝未绑定模板。若 warm 拒绝，绑定器也不生成请求。

## 不再优化，只复放同一端点

cold 只读已冻结 EVENT_SELECTION 和旧 LP RESULT 的17个δ，以原θF和原θ0重新执行同一F64加法→F32写入及精确半径核验，要求checkpoint/layout/edit逐字等于 warm。没有 choose_event、build_lp、linprog、VJP 或新步长/像素选择。

继而独立重放原baseline152 video head、candidate152探针、完整8树608head。原24完整early payload、128terminal整数SSE、584实际Q32、96原质量门、domain/合法状态/公共partition/law/fee和实际NDU严格区间全部重验。总head912、decode976，LP/新梯度/新proposal chart均0。

必须逐字比较16份重新生成的科学原件：checkpoint/layout/edit三份，八个完整ZIP，assessment/structure/endpoint三份，加两个完整actual guard。probe ZIP中的操作计数与warm不同，保留为本轮真实账本，不伪称其metadata逐字相同。所有16项通过才写 COMPLETE_COLD_RECEIPT 和已在warm前冻结的单候选选择记录；不自动adopt，不声称三臂优势或全局最优。

复用原 N6 core、warm runner 和21原源，均原位置只读。只有一个新cold模块。沿用原cold300CPU/420wall、发布320/460、H470，单CPU/2GiB/swap0/CPU5/nice15。独立fresh root，private TMP在首个子进程前创建；失败保留原件。硬终止可能阻止最终publication。

## ROOT 的精确绑定接口

用正常Git全文取得 INPUT_TEMPLATE.json、run_head_event_cold.py、COLD_BOOTSTRAP.py、BIND_COLD.js，以及实际原 warm INPUT/RESULT/MANIFEST。绑定器无tools、无文件写入、无原生执行：

```javascript
const bind = Function(binderText + ";return bindHeadEventCold;")();
const concrete = bind(
  templateText, coldRunnerText, bootstrapText,
  actualWarmInputText, actualWarmResultText, actualWarmManifestText,
  actualTerminalVerifiedByROOT, actualWarmRuntimeText
);
```

最后一个对象必须来自 ROOT 对原 H 身份与最终输出的真实核验，字段是：

- original_execution_verified_by_ROOT: true
- job_id、request_digest、contract_nonce、idempotency_key：原真实身份
- source_input_sha256：原 warm INPUT 的完整SHA256
- status: "succeeded"，exit_code: 0
- output_complete: true，output_durable: true
- log_truncated: false，cancelled: false，timed_out: false
- whole_cgroup_CPU_seconds、wall_seconds：只有原H确实暴露的最终观测才能填写数值，并分别核≤930、≤1260；未暴露时必须填 null。
- final_resource_unavailable_reason：只要上述任一字段为 null，就必须明确说明未暴露来源。不得用发布前RUNTIME或created→首次terminal观察间隔猜填。

这只是 ROOT 绑定真实provider evidence的元数据接口，不是作者或绑定器签发的原生证明。完整原RUNTIME作为单独actual artifact绑定；其49.03873890917748秒wall、45.509207秒全cgroup CPU明确为publication前观测。最终成本当前均为null，原H两个观察时间戳只作溯源，不当作精确最终cost。原资源限额和全部科学门不变。

绑定器从完整真实 manifest 提取 checkpoint、八ZIP、评估/结构/endpoint、event、旧LP、guard、operation ledger 的精确路径/bytes/SHA，不接受预测pins。它输出 input、bundle、process 三个完整文本及计算身份。ROOT须正常创建/全文读回具体结果再审 request；计算的Git对象身份不等于已创建对象。PROCESS.request已内嵌全部两文件，stdin<512KiB，不需另填大stage。source和预算均冻结，只有 warm_run 由实际证据填充。

作者已用完整真实warm INPUT/RESULT/MANIFEST加null terminal验证：绑定器在原H身份/成本门明确拒绝；没有使用合成成功终态。已用ROOT给出的原H身份/完整成功信息，以及正常Git全文RUNTIME，生成真实资料的具体绑定；没有合成成功终态。ROOT仍须对照其原H结果核验归一化terminal字段，再唯一执行。当前没有执行cold。
