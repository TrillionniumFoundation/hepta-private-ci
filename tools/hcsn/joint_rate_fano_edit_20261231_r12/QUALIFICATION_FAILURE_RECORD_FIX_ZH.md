# 资格失败检查表保留修正

历史资格源 fcff5840fee55b0c0566bb4ab1e48172c2693955 保留。source_model 只读审阅发现：旧 validate_edit 使用局部 checks，末尾 require(all(...)) 才返回，某项失败时外层无法收到已计算门及其 false 值。

本修订把外层 result["checks"] 传入 validate_edit，全部门逐项原位更新。异常时外层 finally 保存同一检查表，保留已完成和失败值；未运行门不被补写为通过。数学、目标、原小域、14 门定义、F64/F32 容差和20 solve上限均未改变。当前0新science/0ODE/0参数写入。
