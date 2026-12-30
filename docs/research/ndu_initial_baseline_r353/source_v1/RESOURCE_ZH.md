# 固定资源和调用计数

| 项目 | 事前固定值/拒绝界限 |
|---|---:|
| seed、公共context | 2、每seed4 |
| 原提案身份接合 | 16×80初态words |
| 新独立初态准入 | 2 |
| 新完整区间NN / saved-forward | 8 / 8 |
| 新residual-centered根包围 | 40 |
| 原R350区间case只读接合 | 64 |
| context gain / 等权split gain | 64 / 32 |
| 原Work实例 / 每块hit / 总hit | 2 / 2,000,000 / 4,000,000 |
| P精度 / 单整数参数bit | 160 / 4,096 |
| 新径向归一化 / 控制求解 / root search | 0 / 0 / 0 |
| 旧NN重放 / Torch F/B / 训练/采样 | 0 / 0 / 0 |
| NN线性乘积 / bias加法 | 528 / 112 |
| trunk tanh节点 / sigmoid节点 | 48 / 64 |
| 原数据归档 / R350结果归档 | 3,499,785 / 921,536 B |
| 两归档完整成员 / 原字 | 294 / 25,349,274 B |
| 两gzip展开tar流帽 | 22MiB + 5MiB |
| 两输入逻辑读帽 | 96MiB + 32MiB |
| 单结果 / 总raw写入 / 文件数 | 2MiB / 32MiB / 512 |
| trace / evidence回读 / archive输入回读 | 1MiB / 64MiB / 64MiB |
| archive roundtrip展开 / 唯一archive | 40MiB / <4MiB |
| 源部署原字 / 单私有输入 / 三输入总计 | 1,536KiB / <4MiB / <8MiB |
| 公开launcher源码 | ≤262,144 B |
| 内地址空间 / CPU soft,hard | 1GiB / 550,560s |
| 科学 / 收口 / alarm / 父wall | 480 / 580 / 590 / 600s |

NN 计数来自原3×6和两组6×4线性层；每次66乘积、14bias、6个trunk tanh及8个sigmoid。sigmoid内部仍使用原tanh包围，不能把表中的48误说成所有底层tanh调用数。级数/根/平方根等实际次数由原Work报告；这些表格计数不是声称其均为常数成本。

静态文件长度计算：原菜单三文件86,915B；16组proposal+endpoint为303,046B，在preflight和正式admission各读一次；8anchor完整case+solve为2,591,846B；64个旧R350case为2,234,020B。含两遍物理归档、完整gzip流上帽、成员admission/postcheck及全部消费，旧输入最多75,289,509B <96MiB，R350归档最多18,399,458B <32MiB，合计93,688,967B。详见 `audit/BYTE_BUDGET_STATIC.json`。这是保存文件字节计数，不是新的模型计算。

字节帽和1GiB地址空间是拒绝条件，不声称Python分配/全部bigint指令已逐条计费，也不预断未来能完成。新RESULT大小与archive压缩比不以试算选择；一旦超帽保存首错并停止，不删负结果、不重试改预算。

所有未来科学次数目前为0。本包只做原字/metadata/AST/差分检查，尚无新初态数值或gain。
