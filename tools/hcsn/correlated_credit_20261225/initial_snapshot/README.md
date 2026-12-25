# 初次冻结科学源码快照

此 ZIP 保留初次执行的九份科学源码，包括当时的 conserved_write.py 4bce0d9e 及旧 check；后续修复没有覆盖它们。逐文件 SHA256 见 SOURCE_MANIFEST.json。该文件同时区分原完整 runner payload 的摘要和派生纯源码 ZIP 的摘要；两者不是同一制品。ZIP 无 broker 配置、账号、授权或私有端点。

在独立空目录解压后，可用 Python 3.12、NumPy 1.26.4、SciPy 1.13.1、Torch 2.5.1+cpu 复核。设置 OPENBLAS_NUM_THREADS=1、OMP_NUM_THREADS=1、MKL_NUM_THREADS=1、VECLIB_MAXIMUM_THREADS=1。

初次 Guard 命令为 python tools/hcsn/conserved_write_20261225/check.py legacy_guarded_write.py；它会保留当时发现的 argsort 兼容性失败。修后的有效版本及其验收单独记录。

相关压力实验在 tools/hcsn/correlated_credit_20261225 内依次运行 python check.py、python torch_check.py、python fit.py --out results。完整注册计划是 4 个种子、2 个相关度、2 个样本数、8 种方法，总计 128 fits；初次运行预算耗尽后的补齐沿用这些相同源码与计划。
