# v2：使用固定目标 Python 3.11 生成 AST 身份

v1 源码与完整 freeze、源包及 ROG stage 都保留。v1 未运行 tiny 或数据入口；静态自查先发现兼容性阻断，不把它写成一次已发生的数值失败。本地 Python 3.12 的 `ast.dump(FunctionDef)` 含 `type_params=[]`，原目标 Python 3.11.15 的 AST 没有该字段，所以原 v1 的 constructor AST 字符串不能用于目标解释器的精确身份门。

本版没有忽略字段、放宽 AST 比较或更换数值环境。独立准备作业 `1a2b0da4f8e-d253-2ca11` 使用原固定 Python 3.11.15 的命令路径及完整可执行文件 SHA，只读原 `joint_deploy.py` 和 v1 AST 文档，以标准库生成新文档。该作业可信 succeeded/exit0、日志完整持久，执行了 0 个 fixture、0 次 NumPy/Torch 导入、0 次矩阵/加法/模型、0 次浮点控制 API、0 次 TRAIN/TEST 读取、0 次 capsule compile/exec。

新 AST 文档仅两个字段改变：`original_init_ast` 和 `capturing_module_AST_sha256`。原完整 head 表达式 AST 保持相等，原 `joint_deploy.py` 仍为 4445 B / `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26`。新文档 5698 B / `9c79e0a5be6c0e58dc2b81a6b324dd0a1d229add810c120b557224811696ba90`。

全部数值模块、13 类手算测试及其预期、1386 行完整范围、资源上限都未改。ENTRY 只把两个未来操作 key 改为明确的 v2 key；输出目录、请求和协议绑定随版本更新。数据入口仍先核原 Python/NumPy profile，然后才构造 capsule，不允许调用者自己声称 AST 或数值环境合格。

`SOURCE_DIFF.v1_to_v2.patch` 保存上述两文件的完整差异。`target_ast_preparation/` 保存生成源码、原始工具响应、实际 stdout/stderr、结果和原可信终态。`reference/V1_*` 与原源包身份保留 v1 来源；本版仍须新的源码审查和分别授权的 tiny/data 资格，准备作业不是资格通过。
