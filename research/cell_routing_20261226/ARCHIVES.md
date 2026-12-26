# 从上游真实运行档案核对决策与消费边界

[原生验收目录](../../qualification/cell_circuit_route_20261208) · [档案复核](archive_receipts.py) · [存储与结果](archive_receipts.json) · [当前输入转换](native_dispatch.py) · [公开前缀再算](native_dispatch.json)

在所有 Rust 源码中找到了工作区包之外的 [原生独立驱动](../../qualification/cell_circuit_route_20261208/native_driver.rs)。它调用实际 AutomationStore，先提交选择，再由另一进程恢复父图并执行被选子图。故已经有数值路由与进程恢复的历史原生证据。这些是验收用本地运行。驱动的[资源引用](../../qualification/cell_circuit_route_20261208/native_graph.rs)明确使用本地样例，不代表生产资源授予。

## 独立重算历史结果

| 固定档案 | 调用 | 图定义 | 激活 | 结果 |
|---|---:|---:|---:|---|
| NATIVE_INFERENCE_PORT_V1 | 6 | 18 | 25 | 2 个建议，路由、子头、并列各弃权一次，另一次数值拒绝 |
| SEMANTIC_ROUTER_DEVELOPMENT_V1 | 96 | 288 | 480 | 96 个建议 |

先匹配两份归档的完整字节摘要。每次从输入按代次、头权重、动作顺序和共享特征重算候选、策略、Q24、路由选择、子头结果与动作标签。核对独立进程退出码和重开记录。逐次将固定数据库与存在的 WAL 复制到临时目录，以只读模式复核 SQLite、图定义规范字节、父子连接、选择和返回摘要。无效子头的恢复进程以 1 退出，父子运行仍处于 running，未产生成功输出。整套校验不执行档案中的程序、命令或数据库脚本。上述调用不等于独立任务，更不是 98 份终局收益证据。

## 当前实现与历史记录的差别

[先前简化日志](JOURNAL.md)直接用变换节点代替了父图中的 OrganCall 与独立子图。内部字段 model_receipt_digest 在该简化记录中存放决策摘要。原生接口把这个字段用于路由头的数值动作摘要，另由外层 receipt_digest 绑定决策摘要，固定选择概率为1（以百万分数记为 1,000,000）。[转换层](archive_receipts.py)已分开重建，旧日志不能直接作为原生收据提交。

历史端口档案单独保存标签顺序，有些输出类型仍为旧式名称。当前[端口代码](../../qualification/cell_circuit_route_20261208/native_inference_port.py)要求结构化输出模式。为本轮四个路由器构造顺序动作、首个最高分分支、子头唯一最高分和不确定性弃权的 V2 输入。每份最多 256 行，共 52 份临时输入。12,598 个决策在严格子头规则下均无弃权，命中数与原[分工评分](DISPATCH.md)一致。未发布权重、特征、数据库或逐次轨迹。

这里使用当前主线的 Python 模式构造与严格动作函数，独立实现数值复核。没有把这些新输入交给编译后的 Rust 二进制，不将历史进程结果移用到新模型。

## 复算

HEPTA 为固定主线 da9e4800954dba524804a4e5ad93ca60c29af66e 的干净工作树。先按[分工实验](DISPATCH.md)生成临时权重。

~~~sh
python3 -B -m unittest test_archive_receipts
python3 -B archive_receipts.py "$HEPTA/qualification/cell_circuit_route_20261208/native" | cmp - archive_receipts.json
python3 -B native_dispatch.py "$TAU" "$work/dispatch" "$HEPTA" | cmp - native_dispatch.json
~~~
