# 第十次固定研究目录的逐名核验

[研究分支 893fb7b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/893fb7b3aa1fbdc2ac259f87e7e934e042f941d7/research/cell_utility)，仓库树 53fad6dc5d3de1e4c27c3e20de80295238485322，研究子树 532fafd3054b12421a6d993827546fa11c0b7ef2。用固定版本导出的工作副本跑完整发现，Git 对象保留给需要重建历史输入的测试。之后的新增实现与本次核账工具另行测试。

[名称和摘要](coverage10.json)包含 2,530 个不重复的测试名。主环境成功 2,510，跳过 20，墙钟 2,799.874 秒。SDK 环境 69 项全过，覆盖其中 19 个。Torch 环境 107 项全过，与主环境已执行部分有重叠。HIA 另测六项全过，补上最后一个原生调用。四组的名字不能相加当作独立测试数。[核对器](suite.py)拒绝同一日志内重名、补测自身有跳过、失败结尾或漏补。另用[两项合成检查](test_suite.py)确认三组和四组接口。

第九次的两个工作区试跑出现问题，2,365 项及 2,385 项各有一项断言和三项错误。前一次缺 Torch 且有工作区与提交版不一致。后一次优先导入了 SciPy 1.18.1，四项冻结复算在恢复 1.17.0 后通过。本次从固定快照重新开始，主环境以系统包 1.17.0 为先，再引入含 Torch 2.9.1+cpu 的路径。HIA 补测初次配置了不同的 Hepta 版本，原工具链检查拒绝了该次调用。改用[规定的 4c1b7b8 及构建布局](../hia_online/rn64/ldl/README.md)后通过。未放宽原始断言、工件标识或工具链要求。

按[依赖](README.md)准备各环境，主测试还需设置 HEPTA_MIXTURE_REPO 指向可访问所需 Git 对象的检出。用三个环境加原生构建，详细选择以本次记录中的补测名字和各模块说明为准。以下最后一条要使用含新版核对器的研究目录。

~~~sh
python -B -m unittest discover -v > "$out/full.log" 2>&1
"$TORCH" -B -m unittest discover -v -s neuron_write -t . > "$out/torch.log" 2>&1
PYTHONPATH="$STAGED:$PWD" python -B -m unittest -v neuro_joint.relay.direct_bitpack.test_kernel neuro_joint.relay.direct_bitpack.test_results > "$out/hia.log" 2>&1
python -B -m recheck.suite "$out/full.log" "$out/sdk.log" "$out/torch.log" "$out/hia.log" | cmp - recheck/coverage10.json
~~~

SDK 日志在设置 OPENAI_AGENTS_DISABLE_TRACING=1 和 TEST_LOCAL_AGENT_TYPES=1 后用下列集合生成。

~~~sh
"$SDK" -B -m unittest -v host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner host.adapter.test_live host.adapter.test_live_sdk host.native_cell.test_native host.native_cell.utility.test_utility host.native_cell.utility.pricing.test_pricing host.native_cell.utility.support.test_support host.native_cell.utility.balance.test_balance host.native_cell.utility.balance.dispersion.test_moments host.test_ties host.replies.test_memory host.replies.test_continuation host.replies.test_sdk host.replies.test_tools host.replies.test_tools_sdk neuro_joint.student_teacher_dual.test_sdk neuro_joint.student_teacher_shadow.test_sdk neuro_joint.student_teacher_shadow.test_bundle > "$out/sdk.log" 2>&1
~~~

该覆盖范围只含这一次发现的研究目录，不等同于上游全仓 CI，也没有执行真实用户流量。
