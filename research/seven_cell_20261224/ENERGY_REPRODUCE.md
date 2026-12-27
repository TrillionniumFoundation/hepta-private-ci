# UCI 374 重建与冷恢复

[数据许可与官方档案](ENERGY_SOURCE.md)及[预先协议](READOUT_PROTOCOL.md)。原始压缩包与内层 CSV 的摘要见 [energy_views.json](energy_views.json)。最小复核只需在本目录执行 `python3 -B energy_verify.py energy_log.json | cmp - energy_score.json`。它从已公布的九路预测和阈值位重建全部反馈、选择、独立区间和冷恢复状态。

## 测试和执行身份

- [本次 Rust 示例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/30e891b82dfc580fed42ecf51589cabdfda0a66b/codex-rs/hepta-infer-worker-host/examples/site_reader.rs) 的 SHA-256 为 `00b3c38cf2443e76dffc618392c22487cba13031a7f28ab123381f5a414588c3`，新增 `Energy374` 作用域和归一化身份，缺省值沿用旧请求。以 [compiler_inputs.py](compiler_inputs.py) 的树算法核对共 10,561 文件，摘要 `15304d8bee1627bd0be9a3a511a0966c253563b4d837880a24a804dea4544a31`。
- ROG Linux 上按[原说明](SITE_REPRODUCE.md)相同的包命令构建及测试，197 通过，0 跳过，随后同样执行限定包 fix 与工作区 fmt，未再跑 Rust 测试。新示例前后字节一致。实验锁定测试时保留的 ELF `0a95d6990b28ae38ea4c676e5ef74f65e5ad153b9689d92e0877f48dfad2129b`。读出请求和返回另有各自的摘要，其他编译构建不必生成相同 ELF。
- Python 3.14，NumPy 2.3.5，SciPy 1.16.3。冻结的上游 A1 库及参考实现沿用前一地点的导出。新控制器使用 Python 子进程与 HIA 整数核。`trace_add` 的模式 0 累加两个概率的平方差，取第二个为 0 或 1 即得 Q44 损失。

## 完整命令

`TREE`、`HEPTA`、`OTHER`、`ZIP864`、`EXE` 如[原说明](SITE_REPRODUCE.md)，重新构建时使用本次带数据域的示例。`ZIP374` 为官方压缩包。工作目录为本文所在目录。原件、临时重建产物和派生结果分开保存。命令进行已知档案重放，不能补记新盲测。

```sh
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
T=$(mktemp -d)
python3 -B site_repeat.py export "$OTHER" "$T/abi"
python3 -B build_more.py linear "$HEPTA" "$T/linear" | cmp - linear_build.json
python3 -B build_more.py trace "$HEPTA" "$T/trace" | cmp - trace_build.json
python3 -B linear_native.py "$T/linear" | cmp - linear_edges.json
python3 -B energy_data.py "$ZIP374" "$T/views" | cmp - energy_views.json
python3 -B energy_fit.py fit "$T/views" "$T/abi" > "$T/train.json"
cmp "$T/train.json" energy_fit.json
python3 -B energy_fit.py select "$T/views" "$T/abi" "$T/linear" "$T/train.json" | cmp - energy_select.json
PIN=$(sha256sum "$EXE" | cut -d' ' -f1)
python3 -B energy_forecast.py "$T/views" "$T/abi" "$T/linear" "$EXE" "$PIN" "$T/out"
cmp "$T/out/energy_forecast.json" energy_forecast.json
cmp "$T/out/energy_streams.json" energy_streams.json
python3 -B energy_online.py freeze | cmp - energy_frozen.json
python3 -B energy_online.py "$ZIP374" "$T/trace/trace_add.so" "$T/ledger" | cmp - energy_log.json
python3 -B energy_verify.py energy_log.json | cmp - energy_score.json
python3 -B site_data.py "$ZIP864" "$T/old" > "$T/old-views.json"
python3 -B readout_previous.py "$T/old" "$ZIP864" "$T/abi" "$T/linear" | cmp - readout_previous.json
```

不同库或硬件可能产生不同的浮点奇异值和系数。逐字节匹配失败时应分别检查输入、训练、Q22 系数、物理输出和选择，保留两份结果。
