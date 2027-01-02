# 表示运输研究模块：功能核验交付

新增模块仅处理完全重复中心；冻结 Gaussian 基模块和 QR 模块均未改变。
规格在首次运行前写定；独立静态审阅修正已注明，随后首次功能运行四组全部通过。

## 可复核结果

{
  "status": "passed",
  "tests": 4,
  "svd_calls": 11,
  "wall_seconds": 0.13641340599860996,
  "cpu_seconds": 0.13641194299999992,
  "rational_correct": 0.3571428571428571,
  "rational_naive": 0.5,
  "parent_field_max_abs": 4.440892098500626e-16,
  "fitted_field_max_abs": 4.440892098500626e-16,
  "direct_lift_max_abs": 6.661338147750939e-16,
  "weighted_stationarity": 7.090649051947941e-17,
  "protection_residual": 3.0226853423964016e-17,
  "protected_stationarity": 1.186862207825483e-16,
  "full_free_dimension": 0,
  "full_readout_svd": 0,
  "base_sha256": "a05882d54866e318cada0afe3ab0c662af36a8d5eb4707c8f672093ce89d78ad",
  "qr_sha256": "372ceaeab08287a6345c9b6733603398c019880ca2d2951b4a61d59322db1183"
}

## 包内文件与复核方式

源码、测试、规格、guarded runner、原始回执及冻结基模块随 ZIP 提供。
run_checks.py 默认使用包内 frozen_dependency；原工作目录则使用相邻 private_ci 冻结来源。
RUN_STARTED.json 防止覆盖旧执行记录。需要独立复核时，将四个 .py 文件（含依赖）、规格复制到新的空目录布局；不复制旧 RUN_STARTED.json 或 CHECKS 回执，再运行 python run_checks.py。
测试仅为小型合成数值案例；没有访问 digits 标签、评估新模型质量或声明多机加速。
保护秩阈值沿用原 basis 的尺寸因子；浮点秩临界点仍可能因分解舍入出现差异。
组质量溢出、正条件质量下溢以及不可表示的样本权重均明确拒绝。
本模块不定义唯一全局函数身份，不自动赋予 PoN credit，也不改变既有实验归档。

## 仓库入口

- 可导入实现：../gaussian_representation_transport.py。
- 必要功能测试：../test_gaussian_representation_transport.py。
- 独立复现的原始目录布局、冻结依赖和 runner 均在本目录 ZIP 内。
- 数学证明见 [hepta-papers](https://github.com/TrillionniumFoundation/hepta-papers/blob/d19856d7af13b24df97cfc37b545f9290a073078/research/pft_fbsde_hepta/shared_gaussian_field_20270102/INVERSE_BOUNDARY_AND_STANDARDIZATION_ZH.md)。
