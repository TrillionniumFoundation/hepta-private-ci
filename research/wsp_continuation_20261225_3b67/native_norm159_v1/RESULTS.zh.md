# NORM159 固定数值资格与完整工件门

本报告只整理已经完成的原始记录，不执行新的 oracle、HIA、Core、native、模型或拟合。原数值 RESULT 保持 107,145 字节 / `5ed3f690dec720de3176d73f4e4f6fbe7d77d1f842e6e3181f466800954ddccc`。

## 实际结果

唯一固定 q1 通过：26 个独立 Fraction/lattice 参考输入，分别作为工具的 baseline/candidate 两角色运行，共 52 次 Core 与 52 次 native。两角色使用同一固定内核，不是两套独立算法，也不是 52 个不同输入。原始返回、缓冲区身份及拒绝输入的保持检查均与冻结预期相符。

| 返回状态 | 原输入数 | 含义 |
|---|---:|---|
| 0 | 16 | 输入合法；由单独输出字区分球内/球外 |
| 1 | 3 | 非有限输入拒绝 |
| 3 | 4 | 缓冲区 extent 拒绝 |
| 4 | 3 | 非正半径拒绝 |

全程没有模型 forward、backward 或 owned-slot 调用；本入口使用冻结的编译/评价路线。编译导入、Core 准入、native emit 与 encoding 重派生各一次，不能把准入本身写成数值执行。

## 成本与保存范围

原完整资格 wall=13.757940694 秒；coordinator CPU=1.702058911 秒，已结束子进程累计 CPU=11.498316 秒。coordinator 峰值 RSS=54172 KiB；这个值没有被改写为所有子进程的总峰值。

native 原日志中的 ctypes 调用计时包含 FFI 开销，缓冲区复位与完整哈希在该调用计时之外、在子进程 wall 内。它不能替代完整资格成本，也不能被用作与训练的端到端加速比。

最大已观察 Core 步数为 3,220,082，小于既有静态上界 3,220,827；最重案例是 dense_subnormal_carry。静态证明与此有限案例执行是不同证据。

独立元数据门在可信完成终态之后扫描完整 run_q1：77 个 regular 文件，共 4,179,254 字节，包含最终 RESULT，低于 32 MiB；每文件低于 8 MiB；双次文件集/内容/元数据相同，拒绝符号链接、硬链接与特殊文件。门结果为 30,204 字节 / `9bf649f6e0bf0e236b25b4e36b5765c09dcd732805a271fc994583a909c4f310`。这证明该已关闭目录的两次一致观察，不宣称阻止未来第三方写入或已经实施磁盘 quota。

## 范围

内核精确检查的是 159 个已存 binary64 delta 的平方和。对任意非零原权重，实数差 F(new)−F(old) 未必能装入一个 binary64；先舍入的减法不能冒充真实参数距离。本组件覆盖零父参数的加性 residual 表示，不能直接扩展为所有旧/新权重的精确距离。

本次没有完成完整 trust-region controller、模型端到端质量证明、Torch 对等或生产采用。状态 2 的内部错误不可达结论来自冻结算术界，不是用“本次没遇到”替代证明。

## 逐案例记录

| 序号 | 固定案例 | 返回状态 | 每角色 Core steps |
|---:|---|---:|---:|
| 0 | positive_zero | 0 | 63521 |
| 1 | signed_zero_min_radius | 0 | 82154 |
| 2 | min_subnormal_equal | 0 | 101896 |
| 3 | two_min_subnormals_outside | 0 | 121630 |
| 4 | max_subnormal_inside_min_normal | 0 | 101478 |
| 5 | min_normal_equal | 0 | 101896 |
| 6 | min_normal_next_outside | 0 | 101754 |
| 7 | source_radius_equal | 0 | 83122 |
| 8 | source_radius_previous_inside | 0 | 74148 |
| 9 | source_radius_next_outside | 0 | 74148 |
| 10 | pythagorean_boundary | 0 | 93473 |
| 11 | maximum_finite_equal | 0 | 64050 |
| 12 | two_maximum_finite_outside | 0 | 46783 |
| 13 | dense_subnormal_carry | 0 | 3220082 |
| 14 | shift30_inside | 0 | 101191 |
| 15 | wide_exponent_support | 0 | 150241 |
| 16 | input_short_precedes_nan | 3 | 16 |
| 17 | input_long | 3 | 16 |
| 18 | workspace_short | 3 | 16 |
| 19 | output_short_precedes_bad_source | 3 | 16 |
| 20 | nan_last_delta | 1 | 11782 |
| 21 | infinite_radius | 1 | 11856 |
| 22 | nonfinite_precedes_negative_radius | 1 | 90 |
| 23 | positive_zero_radius | 4 | 11929 |
| 24 | negative_zero_radius | 4 | 11929 |
| 25 | negative_finite_radius | 4 | 11929 |
