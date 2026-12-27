# E2 固定两状态过滤：预先固定的精确检查

此源码是完整 E2 数学过滤接口的固定有理数样例。Root 已阅读全文 198 行、逐式核对正确值和错误替换对照，源文件与私人 Page 的可见代码及 JSON 回收副本完全一致。

计划调用 `Function(source)().runE2FilterExactV1()` 恰好一次，保留全部结果与失败前缀。预定 52 checks、两个正概率 observation 和一个零质量分支；最多 3 次 filter 调用、8,192 次计数二元整数运算、4,096 次 GCD 余数、64-bit 中间整数幅度、65,536 输出字符。逻辑运算计数不是硬件指令或训练 FLOPs。

本提交时实际入口调用数为 0。没有随机抽样、模型 forward、训练、数据读取或 H 调用。源码预固定页面：https://chatgpt.com/space/page_cc5b6c8636988191a509334f685fdf1d 。真实 encoder 与联合核识别仍未执行。
