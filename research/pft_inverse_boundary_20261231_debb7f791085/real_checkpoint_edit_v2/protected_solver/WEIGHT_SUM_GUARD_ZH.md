# 全局样本权重总和的有限性修正

## 问题与最小修正

并发源码审查指出：两个独立有限的 F64 权重 `1e308`、`1e308`，在特征与残差全部为零时，局部 `S`、`g`、`residual_square` 都是有限的零，但 `weights.sum()` 仍溢出为正无穷。原先对输入权重和三类中间量的检查没有覆盖返回的 `weight_sum`。

`protected_row.py / local_statistics` 现在只多做一项检查：计算原权重总和，要求 `math.isfinite(weight_sum)`，否则抛出 `ValueError("Nonfinite global weight sum")`。求和的溢出警告在局部 `np.errstate` 中转为显式拒绝。输入权重仍保留其全局样本权重含义，没有裁剪、按分片归一化或重标定；求解、聚合、先验、保护和接受条件均未改动。

通过把本次指定的新增检查与返回变量替换逆向移除，重建源文件 SHA256 与修改前记录完全一致。独立检查器按同样方法核对后也只有说明文字和描述性 `scope` 标签变化；其运算未变。

## F.linear 计数说明

`torch_port_check` 的 `before_k`、`after_k`、`after_h` 每条行路径均包含 base linear、A linear、B linear，共 3 次 `F.linear`；函数全部完成时总计 9 次。已更正函数说明及返回的范围标签。该数字来自源码静态计数，本次没有导入 torch、执行此函数或加载真实模型，不能把说明修正表述为实际执行从 0 次增加到 9 次。

## 本次仅执行的两项验证

1. 新增 `test_weight_sum_guard.WeightSumGuardTests.test_finite_weights_with_overflowing_sum_are_rejected`：上述有限权重、全零特征与残差必须明确拒绝，并核对原权重数组没有被修改。
2. 既有 `test_protected_row.ProtectedRowTests.test_weighted_shard_merge_matches_raw_augmented_least_squares`：保留非正交基、非零 prior、不同样本数及原全局权重的既有独立增广最小二乘比较和拒绝检查。

实际结果：2 项通过，0 failures，0 errors，0 skipped；NumPy 2.3.5。测试体 wall 0.039078301 秒、CPU 0.041766005 秒；这些数字不包括进程启动和依赖导入，也不是模型方法成本。机器可读结果、源哈希和完整 unittest 日志见 `WEIGHT_SUM_GUARD_CHECK_RESULTS.json`。未执行真实模型、torch 行路径或物理多节点。

## 源身份与历史结果

| 文件 | 修改前 SHA256 | 本次 SHA256 |
|---|---|---|
| protected_row.py | bdf1c7e3d61cc0d34e9987dbf49621e738b4178a6dd22eb8f6ea352f23085efc | 5c760078a732361f7d7ad1dd0c8fb40d1c4939ba2134da52d9fe3d4abde7d933 |
| independent_checks.py | 530b4f4d7751ce8b2bb0edf006bc10a36840287d1690a5e5cc439475e22293ef | fb2c80172a061c16d786d12af36a0c16b1a12360a782cac699ac700f7690753a |

原 11 项报告 `NUMERICAL_CHECK_RESULTS.json` 的 SHA256 仍为 `73785a6531d18051f9e4f62176d1dc8e8073773a82a74e3fb5d347294f1c38ff`，原测试模块的 SHA256 仍为 `7904865a963b2ac51a2cdda6a9def74e2561be33d59d3cba58f3db265db860a3`；两者均逐字节未改。本次没有重新执行全套 11 项，旧报告只归属于修正前的源版本。当前版本的声明严格限于上述两项。`MANIFEST.json` 分别记录历史报告的来源身份和本次范围。
