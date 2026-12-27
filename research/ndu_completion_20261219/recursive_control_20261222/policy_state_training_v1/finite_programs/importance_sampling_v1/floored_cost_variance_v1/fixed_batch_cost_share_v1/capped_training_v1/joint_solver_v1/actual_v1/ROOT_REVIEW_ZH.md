# 首次执行：独立验算在求解前停止

固定源码：d5d82f4b2984aa226f4d9246b7b6be3cfc3d8835。
入口实际调用一次；solver 调用 0、九路径枚举 0、模型/H/旧 fixture 调用 0。
完整 RESULT.json 为 1283 bytes，SHA256 1b581d69a2c6a4d5a339e56dfd279addd605a95dc921e17b7b8c5467ff2ad151。

返回 verification_passed=false、complete=false，原因 verification_noncanonical_fraction。
9 条已返回断言为 true；错误发生在第3个 capped 梯度预期分数读取，尚未产生对应断言。
原预期 2926/4613 与 418/659 相等，但分子分母均含因子7，不满足独立读取器的规范分数合同。
这不是数学值不等，也不是求解器已运行后的收敛失败。首次结果不记为通过。
原数值来源文稿可使用等值分数，机器固定预期应使用规范形式。

原入口不重复执行。后续必须以单独冻结的 successor 修正预期文本；输出规范读取、原科学输入、预算及失败原字保留。
