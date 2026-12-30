# 历史工作流、源码附件与文档的边界

W 批以冻结清册中 Git 对象排序后的零基序号定位 176 份 HCSN 工作流源码，不按分支名重复计数。本次经 Git 字节校验 725,587 字节。全部有触发器、任务、运行器和脚本执行字段的文本特征。172 份含 Python 命令特征，105 份含制品上传或下载动作，94 份出现测试命令特征，91 份出现 CPU 参数特征，14 份出现加速器词，3 份出现检查点词。上述类别可重叠。这些都是过滤后的内容线索，未执行 CI，未解析完整 YAML 语义，也没有据此宣布训练发生、测试通过或权重已保存。

U 批另有 75 份对象，共 619,791 字节。30 份 Python 附件、2 份 Rust 附件、21 份依赖清单、11 份 TOML 与 11 份 PDF。对文本按 UTF-8 检查并汇总语法和数值测试特征。PDF 均确认头、尾、交叉引用位置和表标记，每份各见一个 Page 标志。未解释 PDF 内容流或重证其中实验。没有下载工作流提到的其他资料，没有调用脚本、访问设备或输出个人环境信息。

按索引补足方法，P 与 R 仍按原队列编号，C、T、W、U 按冻结清册 Git 对象排序后的零基序号。各轮计数按 Git 对象合并，旧结果不重复计入。需前批 history_probe.mjs、索引所需摘要、本地冻结清册与按 Git blob ID 命名的缓存。入口已验 Node 语法，静态计算使用同一 V8 函数。

~~~sh
python3 -I -B history_workflow_index.py "$LEDGER" history_batches_9366.json --output /tmp/workflow-map.json
node history_workflow.mjs /tmp/workflow-map.json "$CACHE" /tmp/workflow-replay.json
python3 -I -B history_ancillary_index.py "$LEDGER" history_batches_9366.json --output /tmp/ancillary-map.json
node history_ancillary.mjs /tmp/ancillary-map.json "$CACHE" /tmp/ancillary-replay.json
~~~
