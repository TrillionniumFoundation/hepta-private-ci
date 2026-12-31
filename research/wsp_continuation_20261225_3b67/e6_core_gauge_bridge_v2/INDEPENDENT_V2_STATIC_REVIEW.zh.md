# E6 probe v2：独立小差分静审

已完整阅读 SOURCE_REVISION.diff，并程序比较 v1/v2 协议来源。未执行 PROBE/loader/模型/梯度/矩阵指数/资格。未发现阻断。

本次绑定 PROBE.py 22125 B / d410fd3571e8b73eb44e7b4ab0d8c4d0291b470c8ee661ee91171586e1142910；PROTOCOL.json 5570 B / 9ef37696976bf15ce21f396753223900c4cf813391ae12bc47e925c0906404fd；SOURCE_REVISION.diff 4710 B / 51fc85e15c1534867f5c86331cab5a7bbcf3d5f6be9275f5b8c3eea81bfcc622。

新增 completed_counts 精确对应原计划52 batch、1370 rows、272 matrix_exp、24差分比较、48扰动、1显式backward、1JVP和2scale；attempt/return门针对真实计数。未改变原菜单或把内部JVP reverse计为零。

parameter_bytes/initial_parameter_pin初始化消除了早期异常后的未绑定变量路径；finally先恢复全部参数，再要求完整原字身份相同，恢复异常使passed=false。matrix_exp原函数在嵌套finally恢复，输入和环境after门继续执行。旧v1保持未运行原件。

除 PROBE 身份及版本/来源元数据外，全部科学输入、阈值、算法与资源一致；本审不授权执行，也不将未来点态数值资格扩成全域gauge证明。
