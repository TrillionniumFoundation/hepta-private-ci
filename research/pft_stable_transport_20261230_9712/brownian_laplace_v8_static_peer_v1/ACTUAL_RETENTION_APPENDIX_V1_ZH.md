# Laplace V8 R2唯一实际：留存与字段一致性附录

本附录只读Root已完成的actual tree `cf840d9bd9afbe8bf5b9126ef9e72ecd91347aec` 三份原件，未重新计算生产核、独立oracle、参数盒或包含不等式。静态peer保持原件，实际后审不倒写源或资格历史。

RESULTS.private.json完整93556 B，SHA256 `9e44f141a236c02b187cdba458a29560fb0d3b3db0c22c71c14a4b0a023ec683`，blob `e77ed38d44ac498b6f5564c7d31794c91f5899a4`。INVOCATION_RECEIPT为1940 B，blob `6bcd171d0d6080d29c9fd2d5b3cbdba2391c99e1`；中文原结果3522 B，blob `2ec82a60d67aecae52b5d8b9a4cb9ab55230aefe`。三者均全文取回、核bytes/SHA且与tree吻合。

## 留存检查

共188项元数据/结构/字段一致性检查通过，不是188项新科学资格。确认：

- 原件状态completed_passed，errors为空；9个case按原顺序均passed，78/78 assertions。
- 5个正常返回均有完整core_result；3 enclosed保留known/q/root/mu/variance/sigma及全部scope，2 not_established保留null enclosure、原因和与trace一致的partial。
- 4个拒绝保留InputRejected的固定类型/原因及完整core_trace，没有伪造core_result。
- 每案保留arithmetic及helper_steps、各级attempted/returned/completed、log见证和已有部分结果；主要工作、分项之和及bit门元数据相符。
- 3份完整独立参考盒均存在；前两份完整ln2/ln3包围存在，第9明确引用缓存ln2且terms=0，不含新log series。30个已保存包含布尔均true。这里只核存档内容及字段，不再次求这些有理不等式。
- 第9生产mu上端是规范负分子/正分母，明确严格为负；没有使用浮点转换来判断符号。
- receipt的production/checker/requests/freeze四项bytes/SHA，匹配已审9f6785…生产及8ec4ec…R2源。

## 每案与总输出上限

按checker同一compact ASCII JSON加LF口径，字节为：

| 案例 | 字节 | cap |
|---|---:|---:|
| analytic_ln2 | 26102 | 65536 |
| analytic_ln3 | 30175 | 65536 |
| same_root_not_established | 4424 | 16384 |
| box_contains_valid_law | 4462 | 16384 |
| conditional_contract_rejected | 936 | 4096 |
| zero_q_rejected | 963 | 4096 |
| noncanonical_rational_rejected | 937 | 4096 |
| input_129_bits_rejected | 872 | 4096 |
| negative_drift_ln2 | 23606 | 65536 |

非case元数据1069 B≤8192；完整compact结果恰93556 B，与原raw逐口径相同，低于262144。没有case cap或total cap的删节失败投影。本附录不替代Root对完整source/回执/结果等总524288 B的最终留存清单核对。

## 已观察计数与成本

主要Work总19800，25个series、2400项、20范围缩减、6 isqrt；独立参照有理操作6192，log级数2次共2048项，参照调用3次。存档中的core helper总29721，oracle gcd余数总2380354；checker另有8889次gcd余数、30次比较。后三者只是对已保存整数计数的汇总，不是新运行或CPU估计，也不能与主要Work混成一个机器指令数。

receipt记2次源码编译、2次factory、1次qualification进入/返回及无自动重试；这些执行事件以Root原receipt为来源，本peer没有第二次调用验证。Date.now两原值相差802 ms，工具完成墙钟约1.0 s；它不是CPU，CPU/RSS仍null，wait4和OS限制不可用。三文件中没有另一份完整工具传输日志，不把本附录称为该传输的独立重放见证。

Python仍未执行，模型/采样/科学数组/网络/旧资格计数均0。结果只验证固定无条件连续首达常系数合同；不构造统计置信、不宣称一般参数场或LLM权重可识别。本人0核心/oracle执行、0ref更新。
