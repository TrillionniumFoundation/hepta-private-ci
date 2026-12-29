# 固定 hard-codec 质量下界终端（未执行）

本片解决已运行MM4 joint/Direct训练中一个具体目标缺口：原连续SSE/四标签概率/normalized softmin的提高不自动涉及原硬目标。新终端对原固定extent文本与整数RGB/PCM/video给逐输出下界，保留原 mean/min joint、原费用、原完整新11块反传和原1/16更新。

已实现的源码是 `lower_math.py`、`lower_terminal.py`、`lower_binding.py` 和 `lower_live_port.py`。它们不另造C0、CE、参数优化器或生成模型。**当前只有source/AST资格，没有数学或模型实际运行。** 不替代原SSE实验，也不更新N7或未来holdout。

- 数学与范围：THEORY_ZH.md。
- 原接口和精确需要改的包装位置：INTERFACE_ZH.md。
- 根可唯一执行的合成8组/33请求资格及后续两臂设计：PROTOCOL_ZH.md、PROTOCOL.json。
- 源引用/原字身份：DEPENDENCIES.json、READ_LIST.json。
- 本轮真实静态记录：STATIC_CHECK.json。
- 完整新payload清单：SOURCE_MANIFEST.json；冻结handoff单列，不把它自循环写进MF。

ordinary导数不成立时，provider仍完整返回下界/分支/选择bars，但使用原终端入口不接受的kind。原记录器必须先持久保全返回，然后拒绝VJP，不能悄悄选一个方向继续。文本自由长度/EOS、visible错配或非ASCII missing目标同样拒绝本窄profile。

下一直接可执行入口只运行标准库纯数学：

```
python ROOT/source/run_once.py ROOT EXPECTED_SOURCE_MF ABSOLUTE_NEW_OUTPUT
```

它要求实际磁盘/CPU/AS准入并由根唯一启动。Live callable已写好，但新的两臂outer/target-export/source-normal/总retention预算还必须独立封口；不能直接拿旧normal key套进新的loss。没有实际公共域coverage、hard before/after完整输出与同law/fee比较时，本包不给真实策略gain或部署接受结论。
