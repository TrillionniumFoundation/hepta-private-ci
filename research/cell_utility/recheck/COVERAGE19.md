# 第十九次固定快照回归

[快照 d4bdac29](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d4bdac291f723eac5c0f23f8a55ab126df670a2d/research/cell_utility) 仓库树 e1ea80854670223b8d08180fefacb126781ccc09，研究子树 6da23ade975c2a5af39a77b813d1a7abb11be2bc。8,715 个文件，1,416 个测试模块，[4,410 个不同测试名](coverage19.json)。主清单 35 组一次通过，显式跳过的 33 项均在专门环境按测试名补齐。只覆盖此版本的研究子树。

|环境|运行数|跳过|补齐原组|成功批次秒数|
|---|---:|---:|---:|---:|
|主清单|4410|33|—|3204.382|
|SDK|116|0|32|28.927|
|原生固定表|2|0|1|1.097|
|HIA|8|0|0|2.133|
|Torch|128|0|0|2.484|

主清单 19:04:20 至 20:00:13 UTC。补测与主清单按测试名取并集。合计秒数不包括准备阶段，可能有重叠。沿用[上一轮](COVERAGE18.md)的依赖和分组，明确指定 TAU_REPO、HEPTA_MMS_TEST_REPO 以及固定的 HEPTA_ACTIVE_HEAD、HEPTA_CROSS_HEAD 与本轮构建的 HEPTA_DELIVERY_HEAD。合成服务显式关闭外部追踪。测试名摘要 3676f93848a7ffb1bdc916b4958f3e38deb43895844654298f05619bf52ca5cb。
