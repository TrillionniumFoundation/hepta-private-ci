# 第十四次固定快照回归

[466eb6c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/466eb6ced79e4b16bd6893f7ef6950b250199d04/research/cell_utility) 的研究目录含 5,806 份文件。仓库树 c5256a387262fc27a22852567dbc6eb89b903d80，研究子树 2c77218db8285fc152300c733f5825b39cb7ce35。覆盖限于该树上通过 unittest 发现的用例。

|运行|用例数|跳过|补齐主运行|墙钟秒|
|---|---:|---:|---:|---:|
|主环境|3,197|30|—|3014.779|
|SDK|107|0|29|41.533|
|原生教师表|2|0|1|1.107|
|HIA|8|0|0|3.005|
|Torch|128|0|0|3.617|

[按完整名称对照](coverage14.json)后 3,197 项均有成功记录。补测相互重叠。这里不合计运行数，也不将后续新增测试计入。

首次主运行 2508.008 秒，两个 direct_flight_hia 用例找不到其需要的编译模块。第二次加入该实现后耗时 2358.656 秒，原生教师表因导入不同版本的同名包而报错一次。最终主运行使用 HIA 的版本并取消 COMPILER，原生教师表保留原先的编译器与依赖，在独立进程运行。没有删除用例或混用两份编译产物。此流程验证两种配置可分别使用，未证明它们能在同一解释器内替换。

沿用[上一轮环境](COVERAGE13.md)，补充三项 SDK 模块以及独立编译测试。CORE4 是 direct_flight_hia 所用源码根，固定 HEPTA 与 COMPILER 沿用原生教师表的版本。日志交给带第五个文件参数的 [suite.py](suite.py) 核对。

~~~sh
export HEPTA_MMS_TEST_REPO="$MINI_TREE"
env -u COMPILER PYTHONPATH="$SYSTEM_PACKAGES:$TORCH_PACKAGES:$CORE4:$PWD" python -B -m unittest discover -v >"$out/full.log" 2>&1
PYTHONPATH="$SYSTEM_PACKAGES:$TORCH_PACKAGES:$PWD" python -B -m unittest -v neuro_joint.student_teacher_table.test_native >"$out/pinned.log" 2>&1
PYTHONPATH="$CORE4:$PWD" python -B -m unittest -v neuro_joint.relay.direct_bitpack.test_kernel neuro_joint.relay.direct_bitpack.test_results neuro_joint.relay.direct_flight_hia.test_hia >"$out/hia.log" 2>&1
OPENAI_AGENTS_DISABLE_TRACING=1 TEST_LOCAL_AGENT_TYPES=1 HEPTA_MMS_SDK=1 PYTHONPATH="$SDK_PACKAGES:$TORCH_PACKAGES:$PWD" python -B -m unittest -v generation.lexical.repair.handoff.cell.sdk.test_sdk generation.lexical.repair.handoff.cell.sdk.resume.test_resume generation.lexical.repair.handoff.cell.sdk.accounting.test_accounting generation.lexical.repair.handoff.cell.sdk.filter.test_filter generation.lexical.repair.handoff.cell.sdk.retain.test_retain generation.lexical.repair.handoff.cell.sdk.marginal.test_marginal generation.lexical.repair.handoff.cell.sdk.subscription.test_subscription generation.lexical.repair.handoff.cell.sdk.observation.test_observation generation.lexical.repair.handoff.cell.sdk.cachebit.test_cachebit generation.lexical.repair.handoff.cell.sdk.transfer.test_transfer host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner host.adapter.test_live host.adapter.test_live_sdk host.native_cell.test_native host.native_cell.utility.test_utility host.native_cell.utility.pricing.test_pricing host.native_cell.utility.support.test_support host.native_cell.utility.balance.test_balance host.native_cell.utility.balance.dispersion.test_moments host.test_ties host.replies.test_memory host.replies.test_continuation host.replies.test_sdk host.replies.test_tools host.replies.test_tools_sdk neuro_joint.student_teacher_dual.test_sdk neuro_joint.student_teacher_shadow.test_sdk neuro_joint.student_teacher_shadow.test_bundle >"$out/sdk.log" 2>&1
python -B -m recheck.suite "$out/full.log" "$out/sdk.log" "$out/torch.log" "$out/hia.log" "$out/pinned.log" | cmp - recheck/coverage14.json
~~~
