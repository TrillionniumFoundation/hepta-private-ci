# 向外区间参考：固定浮点 action/JVP 的总误差

这个小规模参考程序以精确 Fraction 输入、Taylor/几何余项指数界、`nextafter` 四则区间和有理截断尾，包围固定矩阵的指数作用及方向导数。它可给实际冻结 NumPy 核输出的总误差上界，包含舍入和截断，不使用高精度比较余量作为证明。

- [THEORY.zh-CN.md](THEORY.zh-CN.md)：完整推导、域、算术假设、FTZ/DAZ 拒绝守卫、实验及范围。
- `interval_oracle.py`：标准库实现的向外 oracle。
- `qualify_interval.py`：独立 Fraction 多项式、精确四则核对与高精度辅助诊断。
- `fixed_inputs.json`：七个固定问题的 binary64 hex 输入。
- `reward_uniformization.py`：被测冻结核的逐字节副本；不修改前两轮 worker。
- `results.local.json`、`validation.local.stdout.txt`：实际本地最终运行。
- `exploratory/initial_six_*`：初次六例与未出现预期 roundoff 见证的完整记录。
- `protocol.json`、`source_manifest.json`：七例云重算前冻结的协议、完整 hex 输入和科学源身份。
- `interval_cloud_task.py`：冻结内层 worker，SHA256 `3952d7d751587d9a103fc77b37a98a2f21705f95ef6d0bf35f564cfbfb487a10`，66,243 字节。
- `interval_package_task.py`：仅加 ZIP 运输的外层，逐字节保留内层；SHA256 `9486ad064b846558c7fa5a28675218697dd888de689ec2382d672a6f9d3e588b`，93,188 字节。

运行需要 Python 3.10+、NumPy、mpmath；oracle 本身只用 Python 标准库：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 qualify_interval.py --output results.json
```

10 状态 signed HCSN 转写案例的 reward 总误差上界约 $1.388\times10^{-15}$，reward 方向约 $9.507\times10^{-17}$。这针对冻结矩阵输入；没有把转写输入叫作原生 HCSN 模型回放。

七个最终问题包括 $N=0$、零时间、零 reward 但非零方向、原始多子步和一个数学上不可精确表示的目标。严格上界与高精度诊断分开记录。参考计算比单次核调用更慢；本目录没有声称生产性能提升。

外层输出三个非空 provider artifacts：`interval_package.zip`、`interval_package_manifest.json`、`interval_summary.json`。ZIP 保存全部展开科学源、协议、结果、原始日志、内外层源码。一次本地运输 smoke 已核对 16 个成员的长度和哈希；它只验证打包行为，不能替代真实云复算与回收。真实云请求及其恢复/回收状态由统一 runtime 证据单独记录。
