# 第十一次固定研究快照核验

[99e4a65 的 4,908 份研究文件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/99e4a65ffb2130573b4d619374db6a64bc8454d4/research/cell_utility)，仓库树 87a85adf482b64ef9f4176738445e310e853bf41，研究子树 c3be01e8ba910b54a9385fc98b34d9ed875c012d。从固定提交导出，提供只用于读取的 Git 历史对象。

[按名称核验](coverage11.json)覆盖 2,824 项，主环境 2,802 项成功，22 项跳过。主测试墙钟 2,289.216 秒。独立 SDK 过程 72 项成功，补上其中 21 项。HIA 过程六项成功，补上最后一项。Torch 过程 126 项成功，属于重复验证。各运行的通过数量不能相加计算覆盖。这里没有测试上游整库或本次冻结后的新增代码。

首次 SDK 试跑因无法导入 torch 导致 test_sdk 与 test_resume 两个模块导入错误。在保留 SDK 包优先级的同时把 Torch 依赖加入路径，重新跑全部指定模块，72 项通过。主环境仍采用系统 SciPy 1.17.0 在前的次序。补测依次耗时 20.646、3.153、5.050 秒。按[前次的环境与三个非 SDK 命令](COVERAGE10.md)设置，以下替换 SDK 和比对步骤。两个路径变量分别为已装对应依赖的 Python 3.12 site-packages 目录。

~~~sh
export OPENAI_AGENTS_DISABLE_TRACING=1 TEST_LOCAL_AGENT_TYPES=1 HEPTA_MMS_SDK=1
PYTHONPATH="$SDK_PACKAGES:$TORCH_PACKAGES:$PWD" python -B -m unittest -v generation.lexical.repair.handoff.cell.sdk.test_sdk generation.lexical.repair.handoff.cell.sdk.resume.test_resume host.adapter.test_adapter.AdapterTests.test_installed_sdk_types host.adapter.test_offline_runner host.adapter.test_live host.adapter.test_live_sdk host.native_cell.test_native host.native_cell.utility.test_utility host.native_cell.utility.pricing.test_pricing host.native_cell.utility.support.test_support host.native_cell.utility.balance.test_balance host.native_cell.utility.balance.dispersion.test_moments host.test_ties host.replies.test_memory host.replies.test_continuation host.replies.test_sdk host.replies.test_tools host.replies.test_tools_sdk neuro_joint.student_teacher_dual.test_sdk neuro_joint.student_teacher_shadow.test_sdk neuro_joint.student_teacher_shadow.test_bundle >"$out/sdk.log" 2>&1
python -B -m recheck.suite "$out/full.log" "$out/sdk.log" "$out/torch.log" "$out/hia.log" | cmp - recheck/coverage11.json
~~~
