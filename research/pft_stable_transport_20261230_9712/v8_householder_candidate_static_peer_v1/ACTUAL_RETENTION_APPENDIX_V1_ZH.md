# V8 Householder 唯一实际结果：留存与一致性附录

本附录仅检查 Root 已完成的一次实际调用的原始记录，没有再次执行QR、F32转换、残差构造、模型、旧solver或资格。原静态peer结论在执行前交付，原两文件tree为 `e2c8663f5b268099308525f68c674165aeb1ad4e`。

## 固定对象与检查方法

实际tree `e9a5a6b9566d223ad7297e8063caeb8f9beecc4c` 非截断，恰8文件。三个原source/protocol/freeze成员与静态审阅tree的blob和bytes全部相同。新RESULTS、INVOCATION_RECEIPT、中文结果原文均已完整取回并做bytes/SHA检查。

RESULTS.private.json为21270 B，SHA256 `c6300f11f9f872d4a40f781ff69f9f2401ce094dd1d9fbde39be09221e0d5c35`，blob `4e59f7842316eb60babff23ec98ad671104bd3fb`。其完整228项残差、76项对角线、76项permutation以及两份输出hex均保留；没有以摘要替代原件。

两个二进制成员的直接Git读取受接口限制：通用fetch只接受UTF8，contents接口不能将未引用tree SHA当commit ref。本次没有为此建commit/ref。改用完整RESULTS中的hex只恢复原始字节，核其SHA256及Git blob内容地址，再对照tree和receipt。没有将任何字节解为F32/F64数值，也没有重新cast。两者都完全匹配：

| 文件 | bytes | SHA256 | Git blob |
|---|---:|---|---|
| HOUSEHOLDER_ROWS_F32_LE.private.bin | 1536 | 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7 | e66bb318c231279335696674966b1319963d38e2 |
| HOUSEHOLDER_ROWS_F64_LE.private.bin | 3072 | 83af2f54f4eb3dfb2b63bedd7603593acb4f64815c648b1543a86eaa7198a949 | 194c53f6da9f254d0a46fb3249a4b30c2967e544 |

这确认raw、receipt、tree绑定到同一完整字节对象；不宣称取得了被接口拒绝的二进制HTTP正文。

## 一致性结果

49项记录检查全部通过，另两输出字节身份全部匹配。这些是留存/字段检查，不是新增科学资格：

- receipt记载1次attempt、1次return、无自动重试、工具完成；原raw状态completed_equal_reference、errors为空。
- 384/384词相同，different_word_count=0，差异索引空；参考SHA与F32产物SHA相同。
- 76步Householder，QR、三RHS前代、Q作用、残差均各一批。
- 算术attempted/returned/validated各1941320；add643386、subtract324064、multiply966686、divide7108、sqrt76。与执行前静态循环推导完全一致。
- 输入F32词10112、目标F64词36、cast各计数384、参考比较1536字节。
- permutation完整覆盖0..75；76个对角记录有限且正；228项浮点残差完整有限，其报告max与所存列表的范围/达到值一致。未重算任何约束乘积。
- model/checkpoint/NPZ/old solver/SciPy计数均0；candidate_installed、native_validation、fresh_holdout、mathematical_new_exact_solve均false。

原记录观察：未存储Delta最大浮点残差1.9539925233402755e-14，half-energy0.48892823256387985。它们不是stored F32的严格残差或能量。字节相同仅支持复用既有固定存储门，不把原228条严格等式非零改写为零，不增加native或独立留出结论。

## 成本及证据范围

raw与receipt都记录Date.now入口差590 ms；receipt的外层工具wall约0.7 s。CPU/RSS仍null，whole-process timing不可得。它们不能与原精确求解的完整子进程计时求等口径速度比。

本peer直接检查上述raw和Root留存的invocation receipt，没有重新运行或恢复另一份未在8文件内的工具传输日志。因此“唯一调用/工具完成”的执行事件以该receipt为来源，不能把本附录称为第二次运行见证。没有改动原8文件、执行科学或移动任何ref。
