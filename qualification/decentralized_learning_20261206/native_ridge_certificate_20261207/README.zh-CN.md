# 一般浮点 ridge：保留原生求解次序的区间资格实验

## 已观察结果

冻结提交 **f56509103ceeaeedc40b7ad45046d6ae41653693** 的原生实验和精确有理数核对均完成，原始日志、源码身份和七份实际 trace 全部保留。没有改 Hepta 产品入口、训练授权或 Chain 资格状态。

1296 个预先指定算例的成功/拒绝与旧求解器一致，成功结果的系数 IEEE binary64 bits **零差异**。其中 756 个由新证书确认，540 个回退到未经修改的旧求解器；240 个算例由两条路径一致拒绝。因此回退中有 300 个旧资格可接受而保守证书不予确认的算例，不能写成“所有输入都成功加速”。

这些是三个宽度、三个行数、三个种子、两种 Q24 粒度、两个行序和十二个 lambda 的数值组合，包含大量配对与重复底层行。它们不是 1296 个独立用户任务、真实教师轨迹或泛化样本。lambda 范围覆盖最小 subnormal、最小 normal、极小常数、0.1、1/3、PI 和 1e6 等，测试的是通用参数适配及拒绝一致性。

七个预定 trace 共含 488 个 RHS residual 分量。独立 Python Fraction 检查实际重建源行、精确 Gram、原生矩阵转换和归一化，逐项核对扰动、范数上下界、逆范数推导和 residual 包络，全部通过。它没有重新求逆，也不声称证明完整 checker 或所有可能浮点输入。另有[独立数学与源码审查](INDEPENDENT_REVIEW_20261207.zh-CN.md)，核对明确的源 SHA 和实际 oracle 记录；这次审查没有另行重复执行 oracle。

## 数学对象与新 profile

详细推导见 [PROOF.zh-CN.md](PROOF.zh-CN.md)。私有整数数据矩保证精确参考 B 正定；实际原生送入 Cholesky 的浮点点矩阵为 A。对包括归一化在内的全部 E=A-B 用向外区间包络，结合 Neumann 扰动界控制 A 的条件数；实际 A、h、w 的 residual 也以向外区间核对。

这次资格针对实际舍入后的 A/h。它不把该结果改称为未舍入原始 ridge 目标的精确解。后者还需 RHS 构造误差及 E*w 的包络。

新路径不求完整逆，因此不执行旧的 inverse-residual 诊断；它使用明确不同的数学证书。不能证明时调用原版 solver，并在实际结果中计数。旧 solver 的完整源文件保持原 blob 908c1139c2ea63806400596bea9eb122740a37ca。保留其归一化、Cholesky 和三角回代次序，避免引入另一种求解器造成的系数漂移；有限算例的 bitwise 结果不能扩大为全部输入等价性定理。

## 完整数值调用耗时

以下均为同一实际运行的 7 个记录批次中位数；每批 64 次调用，两个 warmup 批次不计。两模式交替先后，均包括从同一已积累数据矩构造浮点输入、分配、求解和对应资格检查。

| 含 bias 宽度 p | 数据行 n | 原 solver，64 次 | 新证书路径，64 次 | 原/新 |
| --- | ---: | ---: | ---: | ---: |
| 4 | 16 | 0.039209 ms | 0.036166 ms | 1.084 |
| 15 | 256 | 0.358542 ms | 0.339708 ms | 1.055 |
| 65 | 256 | 13.247084 ms | 6.701584 ms | 1.977 |

小规模差异接近微基准噪声，不能宣称可靠的显著提速。p65 观察到约 1.98 倍，但没有独占硬件控制或统计显著性结论。它与前一轮 QR 的 3.98 倍不是同一算法、同一批计量边界，也不能把跨轮绝对耗时直接比较。

这里不包括数据矩积累、用户轨迹收集、特征编码、CURRENT/权限检查、journal、fsync、网络或任务效用。实际连续训练的这些阶段明显更重，本次不声称端到端训练提速。

## 运行身份和完整结果

- 原生 Mac job：1a24e444bb3-e37d-15c21；编译 0.371394 s、原生资格及计时 1.162578 s、Fraction 核对进程 0.243051 s，均 exit 0。
- Rust 1.96.0，aarch64-apple-darwin，edition 2024，opt-level=3；完整版本与实际二进制 SHA 见 [运行后身份](results_attempt01/POST_RUN_IDENTITY.json)。
- 编译保留一个原版 RidgeSolution.condition_estimate 在此对照程序中未读取的 dead_code warning。没有修改原版源码来消除该警告；没有声称通过 strict Clippy。
- [机器可读结果](results_attempt01/OBSERVED.json)、[精确核对](results_attempt01/ORACLE_RESULT.json)、[全部原始计时](results_attempt01/run.stdout.log)、[源码清单](results_attempt01/SOURCE_MANIFEST.json)、[trace 清单](results_attempt01/TRACE_MANIFEST.json)。
- [编译 stderr](results_attempt01/compile.stderr.log)、[原生 command](results_attempt01/run.command.json)、[oracle command](results_attempt01/oracle.command.json)。
- 附加控制覆盖 lambda 非法、空行、形状/范围/容量、NaN/Inf/最大有限权重、被扰动的解、错误矩阵、真零列、p65/k17/n256 与最大输入/先验范围。

## 重放与剩余产品工作

在一个新目录复制本目录源码与 protocol，使用相应已核对的 Rust 编译器路径；先写入来源提交 FROZEN_SOURCE_COMMIT.txt。run.py 拒绝覆盖已经启动过的 attempt。其编译器绝对路径是这次实际 Mac 路径，换主机必须显式记录执行配置，不得把改后的程序称为同一次运行。

只重放独立 oracle 时，在新目录放 oracle.py，并将 results_attempt01 的七个 .json.gz 解压到该目录的 trace-p*-n*.json。oracle 接受这些实际 trace，输出新观察；不要覆盖已提交的原始结果。TRACE_MANIFEST.json 中 base64_parts 是传输过程文件名，仓库保留的是已核对完整 gzip 文件，不需要这些临时分片。

要集成原生产品，仍须由现有私有 MomentView 绑定同一数据矩、父代和 objective，给新资格 profile 一个明确身份，完整计入 payload/工作量上界与失败回退成本，并跑真实 crate/API 和边界回归。当前实验完成了数学与数值适配，不等于这个产品步骤已经完成。
