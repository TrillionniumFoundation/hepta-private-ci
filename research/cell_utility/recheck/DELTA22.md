# 第 22 次固定版本增量回归

从[上一版](DELTA21.md) fa3fa4295e532d6102e703c6a7e5de3ea8b2cd88 到[当前版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/aadb8549df6fc99dedd48de3f6de197b81771dbd/research/cell_utility)，研究目录有 334 个新增文件，另改 README.md 和 ticket/stream.py。整仓树 9d86676c1b37060a537cb260e6ca91b4721dbe97，研究树 c78617864cbd7917ae102fec1119d85f0386b58f 共 10,126 个条目。用关闭重命名的差异生成 45 个变化的 test*.py 模块名。以下计的是本次增量，未重跑全库历史。

|组|模块|通过|跳过|秒|名称 SHA256|
|---|---:|---:|---:|---:|---|
|非 host|38|102|0|7.960|dd37f25c3f9e3587e0e58a811ce35f48f6b9f0ecafe81de0eba1a51447431937|
|host|7|32|0|7.226|75358b428047478a5c3e29cd5f48c55d1f3afefb6be6937a6abfe02a16cf3341|

普通测试在 Git 导出的独立工作区运行，主机组在另一设备的 SDK 解释器和原生 Cell 程序环境执行。按导入关系收集代码。第一次遗漏 inputs.json，导入中止。补齐后将 278 个文件放在独立临时区，按[前次](DELTA21.md)的 tempfile 预初始化命令运行。环境禁用跟踪。两个日志均由 recheck.suite.parse 核对，完整名称排序后以换行拼接，末尾无换行。没有复用前次通过的测试计数。

这份快照包含最初的三个新工具试验，单元测试未覆盖全路径计时序列化。后来完整运行发现混合键不能排序，见[后续修复及新集成测试](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/42e15f6f1afc9ff03f84435e8ea75dd5aeb9745d)。后续不计入此表。
