# 原生停止阈值入口：独立只读审查

结论：在下述限定范围内未发现阻断。此次只有源码、既有接口和冻结元数据阅读；没有执行 CASES、REFERENCE、HIA、编译、Core、native、阈值或模型计算，也没有修改冻结源。精确审阅身份见 SOURCE_PINS.json。

## 算术与控制流

- `e∈[0,1020]`、`|u|,|b|≤2^e`、`T∈[0,1]` 先于正常搜索成立。`K=(e+1026)<<52` 表示 `8·2^e`，最大编码仍小于 `2^63`。在该域，`b−t` 与外层加法的幅度界分别由 `9·2^e`、`10·2^e` 控制；最高 e 仍不会达到 binary64 溢出阈值。不能把该结论扩展到任意有限 u、b。
- 两次原 RN64 加法分别单调，非负有限 binary64 的无符号码序与实数序相同。K 的结果严格小于零，因此覆盖 T=0 且 strict=1 的端点。负非零结果与带符号零分别处理，T 的负零按实数零比较。该论证支持首个满足参数的 unsigned lower_bound，不声称闭式常数时间反解。
- `lo≤hi≤K<2^63` 使 `lo+hi<2^64`，中点和 `mid+1` 的算术有界；宽度按二分收缩，最多63次中点查询加一次K查询。query count 写入第二个输出字，驱动要求其与独立阈值及整数路径记账一致。
- 输入40B/输出16B，先 extent，再前三字非有限，再 strict/e/幅度/T 域。正常拒绝1/3/4均在任何输出写入之前返回；成功仅写完整16B。不把这些源码顺序门表述为进程被异步中断时的原子写入保证。状态2只保留为内部不变量失败，合法菜单不期待它。

## 资格与来源绑定

- QUALIFY 的 `validate_compile_binding` 同时核固定路径、compile协议与真实结果、Core/native SHA与ELF原字、固定安装身份、compile与独立闭目录门的可信 job/nonce/终态；compile保持0 oracle/Core/native，不能拿编译成功替代数值资格。
- 原始 RN/reference 模块按 rn64_reference → threshold_inverse → REFERENCE 的固定顺序从已核原字加载。数学 oracle 的阈值算法独立于 HIA 二分，但共有的 RN数学定义/此前资格不构成第二个独立浮点后端；现有范围说明没有偷换这一点。
- 60个原包分区为40正常、6非有限、4extent、10域拒绝；two-buffer实际 ABI 与 `max_buffer_bytes=41` 覆盖40B正常输入和41B extent反例。两完整 pass 要求120 Core、120 native以及每个输入/输出整字节一致。错误输出 sentinel、输入保持、query count均在实际观测投影中，而不是仅检查返回状态。
- 继承的完整工件门仅适配 schema/固定路径/操作key，仍要求已完成可信生产者、完整目录包含RESULT、每件≤8MiB/总量≤32MiB、稳定文件集与身份、无符号链接/特殊文件，收据写在测量目录之外。它是可信闭目录的事后验收，不是运行时磁盘配额或故障后的自动重跑。
- 116927 的静态步骤界与原1e7 Core每案例预算绑定。该计数是源码控制流上界，不能据此声称完整资格必在CPU60/65、alarm90或外部105秒内结束；正式协议也明确 wall_completion_proved=false。失败时保存已完成 oracle 前缀，不把中断中的RN内部工作计为零。

## 非阻断文档勘误

QUALIFY.py 开头docstring仍写“thirty-two frozen exact-distance”，这是继承文案残留；实际代码、case axis、协议和状态分区均要求60个 stopping-threshold 包。建议另立说明或下一次文档修订更正，不在本次审查擅改已冻结源。此审查不代表已运行数值资格、完整策略/质量通过或生产采用。
