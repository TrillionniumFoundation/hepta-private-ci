# 第十七次固定快照回归

[快照 f5d28088](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f5d28088c10e17c9edfa25c333a82d63627a8f9e/research/cell_utility) 仓库树 e04ac993b763cb5368fc05b7e4c9ec43f53d7add，研究子树 b42c6d3384b1b873d31a1cfad518fbe6c1e1fb83。7,964 个文件，unittest 在 1,307 个模块中发现 4,105 项。[逐名核对结果](coverage17.json)未覆盖数为 0。仅报告锁定子树该版本，未计后续提交。

|环境|运行数|跳过|补齐原组|成功批次秒数|
|---|---:|---:|---:|---:|
|主清单 32 组，含第 3 组单独重跑|4105|33|—|2770.703|
|SDK|116|0|32|35.425|
|原生固定表|2|0|1|1.945|
|HIA|8|0|0|2.755|
|Torch|128|0|0|3.671|

补测环境有重叠。耗时按每组最终成功日志相加，不含失败、重试和环境准备。第 3 组先后遇到缺 agents、隔离子进程找不到 openai-agents 元数据、主进程缺 threadpoolctl。保留失败日志后，以 SDK 虚拟环境解释器开始整组，补全外层依赖。最后一轮 128 项通过，没有跳过。测试与断言未改。

复核参照[第十六次](COVERAGE16.md)和[第十五次](COVERAGE15.md)固定依赖，在本轮快照使用 split.py 和 partition.py。HEPTA_MIXTURE_REPO 取实际含固定对象的原仓库绝对路径。第 3 组以 SDK 0.28.0 虚拟环境的 python -B -m unittest -v 启动，PYTHONPATH 依序含其 site-packages、Torch site-packages、core4、研究子树和主程序 site-packages。设 SWITCH_SYNTHETIC_TEST=1 和 OPENAI_AGENTS_DISABLE_TRACING=1，仅合成离线回放。清单摘要 6bc9f20275b40ad67f7e6ce8485ba41a5922773708444ea52e84b6b4e3c2433c。
