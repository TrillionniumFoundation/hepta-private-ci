# 条件完成动作核：第一次真实运行在环境导入阶段失败

固定四源已发布于 `a22f772fd89e29d03d4e64f2ea8d9c12fe3dc23f` 并全文回读。ROG 实际作业 `1a2a07610d4-d253-e064` 权威终态 failed/exit1，无超时或取消；实际 child wait=1。工具 stdout3008字节、stderr0字节，完整且持久，已取得结束后的双 EOF；child stdout34字节、stderr0字节，原件另外保存。

失败发生在 `check_cardinality.py` 导入 Torch 时：`libtorch_global_deps.so` 不存在。还没有导入候选动作核、调用 Fraction 参考、采样、forward 或更新任何权重。因此预声明63配置、963动作和5175坐标都不能填写为通过。

首次无科学导入的环境读取确认 Python3.14.4、Torch2.14.0+cpu、NumPy2.3.5 的版本与入口文件存在；这些元数据没有保证 native 依赖完整。此次失败实测补足了该信息，完整 traceback 保留，不归类为数学反例或已通过的单元资格。

子进程启动至 wait 完成为0.113958283秒，内部至捕获导入失败为0.043837951秒，窗口重叠、不能相加。源码/冻结和声明的解释器、package入口身份首末一致。版本信息不被称为全部动态链接库的内容绑定。

修复方向是在新的隔离目录恢复所需 CPU 运行库，保持原共享环境和本次失败原件；修复后以清楚标识的新运行绑定同一数学源码，真实结果另行记录。原失败没有被重新提交为成功，也没有改变资格阈值。

`execution_v1/` 保存原准入、实际退出、artifact manifest、child双stream、内部失败结果和 traceback。`run_cardinality_once.py` 是实际执行的外层源码，`SOURCE_FREEZE.json` 对应此次固定四源。没有运行普通全仓测试来替代这次尚未完成的数学资格。
原始 `PACKAGE.json` 也逐字回收，其中嵌入本次全部源码和环境绑定；执行时 ARTIFACTS 中的 `source/` 成员对应包内 `files` 字段以及上级目录的同名冻结源码，可按原 SHA 恢复。
