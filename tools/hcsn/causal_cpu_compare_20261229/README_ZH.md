# 三档权重在同一 x86-64 主机上的数值对照

同一组 63 × 15 个实测历史位置，相同的 NumPy 2.3.5、相同三档权重、同一 CPU、每轮新进程且每个 BLAS 限一个线程。每次重算前对照完整展开清单，用原 panel.npz 模型值作参照。另逐档对照三条九步、每步 28 个输出的已提交消费样例。样例与面板相交，不增加独立样本。记录中的 features 来自 NumPy。Haswell 仅表示设置了 OpenBLAS 的环境变量，未单独确认库实际选择的内核。禁用项的完整列表在 cross.py，其他向量特性仍可能为真。

| NumPy 设置 | BLAS 请求 | 0.1B 位值不同 | 0.5B 位值不同 | 1B 位值不同 |
|---|---|---:|---:|---:|
| 默认 | 默认 | 0 | 0 | 0 |
| 限制 AVX512 | 默认 | 586 | 593 | 675 |
| 默认 | Haswell | 627 | 614 | 539 |
| 限制 AVX512 | Haswell | 571 | 618 | 545 |

每格分母 945。两条告警规则在该面板全部相同。两项设置均能在本机改变浮点结果，故单靠 CPU 型号或 NumPy 版号不能确定复现身份。没有保证阈值附近的新输入仍会保留原决定。跨机比较须同时报告逐位差异、最大误差和实际决策。出于这个原因盲表实验锁定预报原字节。

## 复现

在研究目录 tools/hcsn 下启动。使用安装了 NumPy 2.3.5 的 Linux Python 3.12 环境。执行前核验相邻 causal_blend_consumer_20261229 及其依赖。需要可用临时磁盘与展开权重的内存。每个子进程有 650 秒限时，超时没有完整计分。

```bash
here="$PWD"
work=$(mktemp -d)
cp causal_cpu_compare_20261229/cross.py "$work/"
cp -R causal_blend_consumer_20261229/frames "$work/"
cd "$work"
PYTHONPATH="$here/causal_blend_consumer_20261229:$here/../.." python3 -B cross.py
```

不同主机应保留各自的 CROSS.json，并检查 features、逐点差异统计及样例摘要，不能覆盖已发布的实验值。
