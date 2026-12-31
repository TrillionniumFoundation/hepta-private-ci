# SAIL GRID 地图预测封存

按 415afb9d02ae3dfcc61207b3c4f60834a939099e 的 sail_protocol_zh.md 原样运行。源仓库 lil-lab/navi 的版本为 275e90c1243e81f6fe9ed8f11c20928eec45e2e6。读取 resources/data/test.chen/grid.settrc 与 resources/maps/map-grid.xml。处理全部 224 条路线，保留原始顺序、分句和地图。源文件和金标仅用于本地分离，不分发原文或轨迹。

固定程序 sail_source.cjs 将首姿态、环境和文本与标签分开。sail_predict.cjs 只读前者，已生成全部九组预测。本次未调用该地图的参考评分。封存后才允许运行 sail_score.cjs。实际 HIA 另由 sail_hia.py 核验。

同名前缀 JSON 的 source.raw 和 source.xml 为原始 UTF-8 字节 SHA-256，blobs 为上游 Git blob 标识。input 为盲输入紧凑 JSON 不含末换行的 SHA-256。prediction 为预测紧凑 JSON 加单一 LF 的 SHA-256，等于命令行 sail_predict.cjs 输出。
