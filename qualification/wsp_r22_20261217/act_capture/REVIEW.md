# ACT 四态捕获：执行前只读审查

固定 LOCK：`b5752b7e4639c5ab6fd120f83a8085d4ada1b5f3bdfd9ca3a7f94b753b2cc141`。
最终待执行 capture.py：`fa6513323e9d2101f2cad5952280b2a6ce9e73e25d3abcfc08aad4c4ea17bba8`。

文献代理独立只读审阅初版 capture.py `ae217917fadef7cc334eddc8d97a8e348363136ff19e82f96c333767b6bc83c3` 和同一 LOCK，未运行模型、测试或读取输入正文。结论：hooks 只 clone/detach 并返回 None；未见改变模型返回、参数或浮点算子路径的阻塞缺陷。原 features/hidden/probabilities/snapshot4 的字节门均在 NPZ 发布前；ACT hidden→final input 与返回也核对。

审阅指出失败 forward 计数只在成功返回后增加，不能据此将一次已开始但抛错的 forward 称为未执行。最终版在调用前增加 attempted_model_forwards 并 flush forward_started，返回后单独增加 model_forward_count。并对实际 Python -c 源字节、原 closure receipt 原文 SHA/解析对象增加绑定检查。

首次轻量来源校验另发现本地守卫错误：原 manifest 的 120 个 Python 文件包含四个 scripts/ 文件，不能仅接受 learn/。在任何模型执行前，将路径条件改为原 manifest 中无绝对路径、无 .. 且首目录为 learn 或 scripts 的安全相对路径；所有 SHA 仍严格一致。保留原错误与 unknown/fence 回执，不删历史。

这些修正未改 hooks、数学运算、行集合、缓存容差（始终逐字节）或权重。最终版另完成 Python AST 语法检查及禁止训练/优化/compile 调用静态检查；未执行模型镜像测试。源码和原函数正文的身份是实际隔离捕获依据，完整模型的运行成功需等待独立正式回执，不能由此静态检查代替。
