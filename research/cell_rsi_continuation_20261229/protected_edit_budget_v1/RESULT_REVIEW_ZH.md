# 唯一有界执行结果

**21 个 unittest 方法全部通过，0 failure、0 error、0 skip。** 原冻结六文件及 manifest 在运行前后保持一致。没有修改旧科研包、Rust 源或 Git refs，也没有启动 Torch、NumPy、模型、训练、GPU、云任务或 native mutation。

## 实际执行

- 命令：`python3 -I -B run_once.py --output local_v1`，工作目录为本包目录。
- 仅 1 个测试 worker，退出码 0；没有超时、重试或覆盖输出。
- Python 3.12.16，Linux。地址空间 hard/soft 均为 536,870,912 字节；CPU soft/hard 为 20/25 秒；worker 墙钟上限 25 秒。
- 含 worker 启动的实测墙钟 0.808087093 秒；child user CPU 0.484014 秒、system CPU 0.171183 秒；child peak RSS 16,908,288 字节。这些是微型执行成本，不包含编写、静态审阅和交付耗时。
- 完整测试日志记录 21 项实际执行，测试主体 0.192 秒。stdout 原件 70 字节、stderr 原件 0 字节。

81 次公开参考入口调用的记录为：16 个精确参数预算接受、4 个目标不相容、3 个参数预算拒绝、57 个 `InputRejected`、1 个未知 projector 参数 `TypeError`。这些是测试中的预期接受或拒绝，不是 81 次模型实验；不能加入旧科学训练臂数或 Rust 用例数。

在产生结果的公开调用中，最大记录为 7,721 次有理算术操作、101-bit 分子/分母。另有直接触及内部 guard 的单元用例，验证 100,000-operation 和 4096-bit 边界拒绝；它们不被错记为返回结果调用的最大位数。输入拒绝也包括超过 128-bit 的整数/分母。

## 关键能力与证据

每次调用由实际 F 重算 P，再由实际 X/Y 检查相容性并求唯一最小增量。调用方伪造 projector 无入口；修改 F 后再次调用会得到新身份和新结论。旧 head 同样必须满足严格类型/尺寸/位数条件并参与身份；它不会因为在最小增量公式中约掉而被跳过验证。

测试覆盖：满秩和零目标；尚有自由度但目标正交；近乎正交导致最小增量 32、预算 1/2 的明确拒绝；多目标相容与矛盾；全输出共享参数预算；增广 bias；空保护和重复列；微小非零精确方向；实际输入变更；Fraction 内部数据重新规范化；所有非有限/有限 float、bool、complex 和非法尺寸拒绝。独立解析解及其正交自由方向给出 Pythagorean 唯一最小范数验证。

`seven_cells_audit` 还独立只读核对了六文件身份、21 项声明、投影/相容性/最小解方向、退化分支、输入边界及 runner。该意见到达时唯一运行已完成，源码始终是同一冻结版本；此复核没有执行任何代码，不计为第二次测试。

## 原件身份

| 原件 | SHA-256 |
|---|---|
| SOURCE_FREEZE_V1.json | `0b021f1ca1585298b4e4dbdeb64f6cfeca321aedeec3d55a33a8b5bcf89ce2f6` |
| SOURCE_ARCHIVE_V1.zip | `aab78ee15e4254863b7ae52e6b8a36317405b7ce84b9cf2766e1f8a5be8759d9` |
| local_v1/result.json | `812a1d32e48b90482d035b36a745a780767b5f45a1c6c6bacfac6fe679074ee0` |
| local_v1/tests.json | `45b48b9e5c2526e326cfe8d1423012667ce3d893b0e0edfe73125869857ea4c9` |
| local_v1/test_log.txt | `e31cd347364d6f93d40e1162676a519a36b2481783b122beef794abe30e82cfc` |

失败/错误/skip 列表在 tests.json 中保留为空数组，STARTED、stdout、stderr、退出状态与所有源前后身份均在 local_v1 中。没有将失败记录替换为摘要或通过标签。

## 资格范围

本次闭合的是“小维度、全 head 可编辑、精确 Fraction 数据”的可执行最小参数编辑参考与拒绝边界。F 是否真的覆盖所有输入、动力学是否变化、F32/F64 最终存储后的有效增量、评价 owner、adoption、持久后继激活与新任务收益仍需各自证明。把数值闭包得到的浮点 F 转为 Fraction，只精确保留其位值，不能补授全部输入序列的精确保护。

结果不宣称生产采用已经完成，也不宣称 RSI 已闭合。
