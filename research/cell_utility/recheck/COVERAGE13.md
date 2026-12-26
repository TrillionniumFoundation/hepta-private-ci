# 第十三次固定研究快照核验

从[固定提交 9adf7ce](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9adf7ced4496b6ceb7db5abe0885ac78ba0a30e7/research/cell_utility)导出 5,468 个文件。仓库树 a19b374387f6e85f64c28977680f5e55fe5febc0，研究子树 d0c80bbb4b671bea72cffe443180a2fa8b62f43b。只覆盖这一研究快照，之后的提交单独验证。

|环境|发现数|跳过|补齐主环境用例|墙钟秒|
|---|---:|---:|---:|---:|
|主环境|3,059|28|—|2407.796|
|SDK|95|0|27|21.820|
|HIA|6|0|1|2.111|
|Torch|128|0|0|3.480|

[完整测试名核对](coverage13.json)显示所有主环境用例至少成功过一次。补测有重叠，不做加法。首次 SDK 配置未提供公开模拟仓库，补上 HEPTA_MMS_TEST_REPO 后的结果列于表中。主环境优先使用系统 SciPy，研究根目录保留在模块搜索路径。沿用[上轮](COVERAGE12.md)的环境和日志流程，新增边际价值和订阅用例。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1 TEST_LOCAL_AGENT_TYPES=1 HEPTA_MMS_SDK=1
export HEPTA_MMS_TEST_REPO="$MINI_TREE"
PYTHONPATH="$SDK_PACKAGES:$TORCH_PACKAGES:$PWD" python -B -m unittest -v generation.lexical.repair.handoff.cell.sdk.test_sdk generation.lexical.repair.handoff.cell.sdk.resume.test_resume generation.lexical.repair.handoff.cell.sdk.accounting.test_accounting generation.lexical.repair.handoff.cell.sdk.filter.test_filter generation.lexical.repair.handoff.cell.sdk.retain.test_retain generation.lexical.repair.handoff.cell.sdk.marginal.test_marginal generation.lexical.repair.handoff.cell.sdk.subscription.test_subscription host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner host.adapter.test_live host.adapter.test_live_sdk host.native_cell.test_native host.native_cell.utility.test_utility host.native_cell.utility.pricing.test_pricing host.native_cell.utility.support.test_support host.native_cell.utility.balance.test_balance host.native_cell.utility.balance.dispersion.test_moments host.test_ties host.replies.test_memory host.replies.test_continuation host.replies.test_sdk host.replies.test_tools host.replies.test_tools_sdk neuro_joint.student_teacher_dual.test_sdk neuro_joint.student_teacher_shadow.test_sdk neuro_joint.student_teacher_shadow.test_bundle >"$out/sdk.log" 2>&1
python -B -m recheck.suite "$out/full.log" "$out/sdk.log" "$out/torch.log" "$out/hia.log" | cmp - recheck/coverage13.json
~~~
