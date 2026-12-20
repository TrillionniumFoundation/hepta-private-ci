# 固定 J 纠正实验：完整 JSON 与逐参数安装记录独立补充核验

## 结论与范围

本补充核验通过。新读取的完整 core、三份 arm 对象、36 份 point 对象及 36 份逐参数安装明细，与先前保存的紧凑结果没有发现身份、覆盖、计数或汇总算术矛盾。原独立紧凑结果审阅 `INDEPENDENT_FROZEN_J_ACTUAL_REVIEW.{md,json}` 保持原样。

这里的“独立”指对已保存原始 JSON 字节和内部一致性的另行检查。本次没有运行模型、安装权重、求新导数或再次求解线性系统。38 份观察 NPZ 仍在 ROG，本地仅核其引用、字节数、记录的 SHA 和排除清单；没有下载或重新计算其文件 SHA。原 J 数组、参数原始词值和 buffer 数组也没有读取。运行时逐词读回和恢复记录是本次核对的证据对象，不应描述成本次重新生成了这些模型状态。

## 固定输入与可重现入口

| 输入 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 紧凑实际结果 `FROZEN_J_CORRECTION_RESULT.json` | 74,340 | `fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5` |
| 外层实际结果 `FROZEN_J_CORRECTION_OUTER_RESULT.json` | 12,315 | `a29b8fad67a2689aa69709d043d562b6aa16ee21598d9b1f374a06e7df7774d7` |
| 完整 `correction/CORRECTION_RESULT.json` | 145,040 | `84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e` |
| 原全参数实际结果 `FULL_PARAMETER_INVERSE_RESULT.json` | 1,338,443 | `ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d` |
| 完整 JSON ZIP | 818,709 | `33db063f491f84b7566a1c0c24daae3c3b37ad05029edabe273a73ed33354872` |

可重现检查源为 [verify_frozen_j_json_addendum.py](verify_frozen_j_json_addendum.py)，SHA-256 为 `99278ee391d3a2a7adf25271d72681bd61fee9b91bc75e7afe51d758619df902`。本次本地执行退出码 0，工具计时约 0.419 秒；它只运行标准库的文件和浮点算术检查，没有导入 ML 库。结果为 [FROZEN_J_FULL_JSON_AUDIT_ADDENDUM.json](FROZEN_J_FULL_JSON_AUDIT_ADDENDUM.json)，SHA-256 为 `0b494c94a2bf9d9ccfc1e2b27481dd4c6003e1bfdc479c8d66fd4e74b447fc9b`。

重放时请选择尚不存在的新输出文件，脚本以 create-only 方式写入：

```bash
python -B verify_frozen_j_json_addendum.py --audit /path/to/audit --output /path/to/new_addendum.json
```

## 核对内容

全部 95 个归档成员逐项匹配原 manifest 的 SHA 和大小，总成员字节数为 3,576,917。归档内紧凑结果与独立保存的紧凑结果逐字相同，ZIP 本身也匹配原身份。

完整 core 的三个 arm 与各自独立 JSON 对象完全相等，36 个 point 与独立 point JSON 完全相等。紧凑结果中对应的数值、状态、安装和观察引用也相等；仅按原 schema 处理了 `correction/` 路径前缀，未放宽数值比较。

36 份安装明细合计 2,736 个逐参数记录。每个点均有同一有序的 76 个参数名，参数元素数合计 14,067,712；这些名称、形状和元素数与原结果的 76 个 J block 元数据一致。J 文件与数组 SHA、dtype 和文件大小的元数据也一致；这一项没有重新读取原 J 数组。

每份安装记录都检查了数值变化元素数不超过存储词变化数，存储词变化数不超过参数元素数；三个记录的逐参数 SHA 均为有效格式。整数总数、变化 tensor 数、head/backbone 词变化数、最大安装误差与逐参数汇总精确一致。原运行的 `exact_word_readback_verified` 标志全部为真。

### 汇总浮点算术

范数平方三组字段——理想更新、实际安装更新和安装差——按保存的逐参数 JSON binary64 值使用 `math.fsum` 重算，与保存总数完全一致。对应平方根范数也完全一致。

线性变化的六组分量汇总与 `math.fsum` 存在正常的求和次序差异。理想和实际线性变化的最大绝对差为 `3.469446951953614e-17`；安装线性误差的最大绝对差为 `5.082197683525802e-21`。全部小于预先编码的 76 项顺序 F64 求和界 `gamma_75 * sum(abs(values)) + ulp(fsum(values))`，最大的界占比为 0.082604。

这里的求和界只适用于已经保存的 JSON 浮点项，不是对原 tensor 运算、J 点积、模型前向或真实解误差的保证。“实际线性变化 − 理想线性变化 − 安装线性误差”的保存值恒等式最大差为 `4.11954473897129e-17`，同样仅作为算术一致性记录。

## 恢复、观察与终态

37 条恢复记录覆盖 36 个安装点之后的恢复及最终 `finally` 恢复，全部无 errors、verified 为真，且指向同一父参数与 buffer 状态 SHA：

`05e0a519073cb098d09d86a130d6aa6f58d6fe1aef3551265a479c9af13017a2`

父状态开始/结束记录一致，保存的 inventory 为 76 个参数 tensor 和 1 个注册 buffer。36 个候选状态 SHA 与父状态合计 37 个不同身份。候选观察记录绑定各自的安装状态；前后父控制的两个 log probability 值与 NPZ SHA 记录完全相同。

完整日志共有 38 个普通前向阶段：36 个候选和两个父控制。逐阶段均记录一调用、两个 prompt、256 次输入 token 访问；汇总为 38 调用、76 prompt、9,728 次 token 访问，与紧凑结果一致。Loader probes 单列。36 次 section 线性求解和 36 次安装的完成计数一致，新 JVP 与新 reverse-autograd 次数均为零。

| 固定 epsilon | 观测点数 | 首点绝对残差 L2 | 第 12 点绝对残差 L2 | 终态 |
| ---: | ---: | ---: | ---: | --- |
| 0.001 | 12 | 8.7517248725e-5 | 7.7915837372e-5 | point_limit |
| 0.01 | 12 | 4.1808062672e-4 | 2.3241938577e-4 | point_limit |
| 0.05 | 12 | 5.9658286885e-4 | 9.6166723092e-5 | point_limit |

三个 arm 的全部点均未达到注册的绝对残差阈值 `1e-6`。外层退出码 2 对应已知的科学未达标终态，所拥有进程组已停止；不应把它改写成成功求解。协议完成、数据与恢复记录内部一致，不等于目标已求得、RN32 下收缩成立或获得训练速度/泛化提升。

