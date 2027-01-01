# 首次常数资格的原字归档

此处两份 Python 文件与 `RESULTS.local.v1.json` 内的 SHA256 一致。
首次 130/130 项资格通过，所有等待包络积分与低通数值保持有效。
当时 raw 诊断先以 F64 求 `weights/rates`，再进入高精度计算；因此
它对应先舍入后的系数模型，而不是原始权重与速率的精确比值。

当前入口增加 `coefficient_profile='raw'`，从保留的原始权重、速率
直接在声明精度下作该转换。`RAW_CONVERSION_PROTOCOL.json` 和
`RESULTS.raw_conversion.v2.json` 单独保存 19 项定向修正，未重跑
18 组等待时间积分。结果文件和第一版入口均未覆盖。

归档脚本依赖正式目录的相对位置。复现 v1 应在隔离 checkout 中把这两份
文件放回本模块的正式层级，配合同一 `PROTOCOL.json` 和固定源 memory.py，
并使用不存在结果文件的副本。不要直接从本归档层级执行。
