# 第十五次固定快照回归

[快照 d59e8149](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d59e8149c0af447aa33f9c211b4599e8cd9c0de6/research/cell_utility)的研究子树为 476e4914065d8381589a9bd4899ceae365821664，共 6,807 个文件。原仓库树为 692665038a7b639971095eda750c7f2bcc9f4664。覆盖限于此子树中 unittest 发现的 1,117 个模块。新提交另行测试。

|环境|用例数|跳过|主环境跳过但在此成功|秒|
|---|---:|---:|---:|---:|
|主环境，29 组|3637|33|—|2574.990|
|SDK|116|0|32|45.811|
|固定原生表|2|0|1|1.904|
|HIA|8|0|0|3.772|
|Torch|128|0|0|3.995|

[逐名核对](coverage15.json)后没有未覆盖用例。各环境有重复，不能将用例数相加。上表第一行是各组测试输出时间之和。原单进程运行在 robust 重建阶段终止，没有计入这条成功记录。单独重跑该模块 7 项通过。随后按模块完整分组，29 组从 13:55:35 到 14:40:34 UTC 均成功。第一次 SDK 补测沿用旧清单的 107 项，遗漏 itinerary、outcome 和 quantity 各一个需要显式开启的用例，补齐整个模块后 116 项通过。

复验沿用[前次](COVERAGE14.md)各项环境。取本轮[分组程序](split.py)为 DRIVER，使用固定快照作为当前目录，在全新输出路径运行。HIA 与原生表沿用不同解释器进程。SDK 的原模块清单追加 generation.lexical.repair.handoff.cell.sdk.itinerary.test_itinerary、generation.lexical.repair.handoff.cell.sdk.outcome.test_outcome、generation.lexical.repair.handoff.cell.sdk.quantity.test_quantity。将日志交给本轮[核对程序](partition.py)，比较用例名称摘要、计数和补测名单，运行秒数会变化。

~~~sh
env -u COMPILER PYTHONPATH="$SYSTEM_PACKAGES:$TORCH_PACKAGES:$CORE4:$PWD" python -B "$DRIVER" "$out/batches"
"$TORCH_PYTHON" -B -m unittest discover -v -s neuron_write -t . >"$out/torch.log" 2>&1
(cd "$CHECKOUT_WITH_VERIFIER" && python -B -m recheck.partition "$out/batches" "$out/sdk.log" "$out/torch.log" "$out/hia.log" "$out/pinned.log")
~~~
