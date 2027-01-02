# Pending 信息树：一次实际有限数值对照

**8 个预先固定案例全部通过。** 完整 observer 树和 pending 消元两条路径，在本次 80 位 Decimal 运算中给出逐案例相同的根值；另核了根式锚点与风险中性费用路径和。此结果验证有限模型的构图／信息／费用一致性，**没有执行异步生产 owner，也没有取得自然条件律或模型质量证据**。

## 输入、一次运行与原件

- 科学源：`qualify_pending_clock.py`，12,446 字节，SHA256 `5815b0e511dd28e2f07bf8e08325337b46fa8cecdaa5578dc15513900eb7a481`。
- 事前合同：`PENDING_NUMERIC_PRE_RUN.json`，SHA256 `28017bb3ca132321eca1a7415fbb7d8d6f10c1b6fd44f51ed7e347671ef3042d`。八个全部案例、参数、联合原子和费用固定在科学源中，并在结果原样保存。
- 实际结果：`PENDING_NUMERIC_RESULT.json`，12,990 字节，SHA256 `36eac7b004d92e74098e8e57af895e939d870acb82aa11ef8884f396f3b40805`。
- 原执行记录：`PENDING_NUMERIC_RUN.json` 与 `PENDING_NUMERIC.stdout.log`、`PENDING_NUMERIC.stderr.log`。科学调用一次，无重试；退出码 0，stderr 为空，源前后身份相同。

使用当前共享工作区的 Python 3.12.16 标准库，实际单 CPU affinity `[0]`、进程地址空间 256 MiB；事前外层 40 秒、内部 30 秒。科学用时 5.349440277 秒，包装器观察 5.587493584 秒。这里是小型本地数学诊断，不冒称 Colab／Kaggle 或完整控制实验。

## 对照覆盖

| 固定案例 | 具体覆盖 | 结果 |
|---|---|---|
| `radical_anchor` | 两个时长与终值相关；`-sqrt(17)/32`；单次聚合和延迟揭示的严格非等价排序 | 通过 |
| `three_times_joint_fees` | 三个完成时长、不同 receipt 费、等待费、完成后尾槽费、setup 费；非线性 H | 通过 |
| `hidden_future_shared_receipt` | 同一可见 receipt 内含不同隐藏未来结果，直到末槽才揭示 | 通过 |
| `zero_middle_completion_mass` | 中间槽无完成质量但有 survival 质量，原时间层不能省略 | 通过 |
| `same_time_content_receipt` | 完成时长相同，receipt 内容与费用不同，各 receipt 内仍有未知未来 | 通过 |
| `all_return_early_hidden_future` | 全部早完成；不为不可达后续 pending 历史计算 `0/0`；保留尾槽风险 | 通过 |
| `risk_neutral_fee_anchor` | 另用直接逐路径折扣费用和核验，包含 setup、运行、receipt 与尾槽费用 | 通过 |
| `deterministic_last_receipt` | 单原子、末槽才返回、有实际模型中声明的费用和非线性 H | 通过 |

两条路径共实际执行 82 次 `Phi`、82 次 inverse、16,548 次 H 评价、112 个条件概率项；82 次 backup 与事前源码推导一致。最大全部标量方程残差为 `6.99E-78`，固定通过阈值为 `1E-55`。两路径根值差均为本次精度下的零；这不是任意输入精确机器相等的证明。

完整树按**已观察前史**递归分组，pending 消元按同一原子的条件质量与独立构造的 receipt 继续值计算。五个已完成 receipt 分组仍保留多个未揭示 terminal 值，未把模拟器持有的未来评分提前变为控制信息。两个路径共享 `Phi/H` 标量运算；因此相同根值主要检验结构和费用位置，不能声称二者是独立算术实现。

## 结论边界

这次结果补足正文式 (8) 的有限有费用实例，并验证原信息时钟不可任意压成一次风险聚合。Decimal bisection 与小残差仍是高精度数值诊断，**没有向外舍入区间认证**。域与精确等价由数学稿给出的条件证明负责，不能反过来由八个案例推出一般定理。

神经调用、native 调用、owner 操作均为 0。案例中的 `charged_failure` 是具名有限模型原子，不是本次发生的真实设备失败。当前同步 `PaidQuery` 的生产能力边界保持；新的异步 observer、计时/费用校准、真实恢复、内容后验与动态输出质量都没有被此结果标为完成。
