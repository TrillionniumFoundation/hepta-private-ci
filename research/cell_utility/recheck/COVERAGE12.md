# 第十二次固定研究快照核验

从[固定提交 27c4ecf](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/27c4ecf8983707b1b96ccfa43973aac1859822d7/research/cell_utility)导出 5,193 份研究文件，仓库树 2dc38a08843834c76decfc50d5c7e5ab3d852d8a，研究子树 5b5ab48b35642c4724f628f7952c860c1adc761c。测试仅覆盖该提交的研究目录，不包括后续推送或上游全部产品。

| 过程 | 发现数 | 跳过 | 补齐主环境的用例数 | 墙钟秒 |
| --- | ---: | ---: | ---: | ---: |
| 主环境 | 2,940 | 25 | — | 2358.823 |
| SDK | 85 | 0 | 24 | 24.138 |
| HIA | 6 | 0 | 1 | 1.811 |
| Torch | 128 | 0 | 0 | 2.741 |

[按测试全名核对](coverage12.json)后未覆盖为零。首次 SDK 补测的 72 项全部通过，但与主环境比对发现未选中三个新模块内的用例。增加 accounting、filter、retain 三个模块后重跑，使用上述 85 项结果。主环境没有重跑或累计计数。

沿用[上次环境](COVERAGE11.md)。主环境与 Torch 均在模块搜索路径中保留研究根目录，主环境的系统 SciPy 优先。SDK 按下列顺序设置依赖，补测与核对用以下命令。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1 TEST_LOCAL_AGENT_TYPES=1 HEPTA_MMS_SDK=1
PYTHONPATH="$SDK_PACKAGES:$TORCH_PACKAGES:$PWD" python -B -m unittest -v generation.lexical.repair.handoff.cell.sdk.test_sdk generation.lexical.repair.handoff.cell.sdk.resume.test_resume generation.lexical.repair.handoff.cell.sdk.accounting.test_accounting generation.lexical.repair.handoff.cell.sdk.filter.test_filter generation.lexical.repair.handoff.cell.sdk.retain.test_retain host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner host.adapter.test_live host.adapter.test_live_sdk host.native_cell.test_native host.native_cell.utility.test_utility host.native_cell.utility.pricing.test_pricing host.native_cell.utility.support.test_support host.native_cell.utility.balance.test_balance host.native_cell.utility.balance.dispersion.test_moments host.test_ties host.replies.test_memory host.replies.test_continuation host.replies.test_sdk host.replies.test_tools host.replies.test_tools_sdk neuro_joint.student_teacher_dual.test_sdk neuro_joint.student_teacher_shadow.test_sdk neuro_joint.student_teacher_shadow.test_bundle >"$out/sdk.log" 2>&1
python -B -m recheck.suite "$out/full.log" "$out/sdk.log" "$out/torch.log" "$out/hia.log" | cmp - recheck/coverage12.json
~~~
