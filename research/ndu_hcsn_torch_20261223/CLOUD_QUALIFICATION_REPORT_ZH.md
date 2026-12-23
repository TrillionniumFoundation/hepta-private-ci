# Hepta Neuron Torch 接口：首次实际资格与独立原件核验

2026-12-23。固定的 22 文件科学资格运行已经完成，原件完整收取，首次执行预先固定的独立读取器通过全部 493 个案例。实际资格环境已导出，供下一阶段自然四模态 pilot 的同版本导入检查使用。

## 实际执行与保留

本次使用 HeptaRuntime 的 Colab CPU 路线，科学执行 ordinal 为 1。前一 transport 请求因没有任务拥有的 runtime 被拒，原生 runtime/kernel submit 都为 0；该拒绝及原回执保留。在确认前一请求没有派发后，第二个 transport 请求执行同一固定科学入口一次。两次 transport 准入不能记为两次科学实验。

| 项目 | 实际结果 |
| --- | --- |
| 入口 | 101,853 B，SHA `498d02449ea38b8e1b4c8ff87fefb7119cfdccffc5f8263570065b255072dec7` |
| 科学源码清单 | `16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5` |
| 独立读取器清单 | `8782f890bfe93f414b9845d8d58a88784bf98d71acd3f7c33e35bf2de7fb8c3f` |
| 科学 runner wall | 112.657802645 s |
| 包含外层 ZIP 的 wrapper wall | 115.355918294 s；截至最后状态文件写入前 |
| 完整外层 ZIP | 8,840,229 B，`de213aff6d30a60116413ae0ad5fa522f28ee473b5cb5b61ded37aed48a10862` |
| 完整内层科学 ZIP | 8,834,570 B，`ac505f283ec94795ec737ada52db84a4a09420c6ba501187bbeaf5ffcc70c7a1` |
| 原始声明文件总大小 | 8,851,094 B，低于原 32 MiB 额度 |
| provider stdout / stderr | 8,819 B / 0 B，完整保留 |
| runner stdout / stderr | 312 B / 0 B，完整保留 |
| 收件与释放 | COLLECTED；本次拥有的 runtime/kernel 已释放，release 一次 |

完整原包的外层 37、内层 536 个成员均通过 CRC、完整清单及字节身份核验。ordinary collect 前，ROG 已有两份 fsync 后全 SHA 验证的完整外层副本。收件过程没有重新执行科学计算。后续本地缓存丢失不会把唯一原件一并丢失。

公开原件、执行／收件／传输回执、原 precollect 验证和原日志均位于 `evidence/cloud_qualification/`。外包含内包原字节，不另外重压缩或重写科学 ZIP。

## 独立检查结果

读取器使用标准库解析全部 NPZ／NPY 字段，不导入 Torch 或生产者，不重跑 forward/backward。首次完整读取的计数为：

| 类别 | 数量及结果 |
| --- | --- |
| 浮点数值比较 | 96 组：float32、float64 各 48；全部通过 |
| 有限差分基点 | 6 组 |
| 有限差分方向 | 336 个；每个 4 个 stencil，共独立重算 1,344 个目标内积 |
| 结构案例 | 20 个；保存数组算术核验与仅记录行为分别标注 |
| 非法输入案例 | 35 个；保存输入前提核验，实际拒绝行为属于生产者记录 |
| 完整逻辑案例 | 493 个 |
| 数组字段 | 23,321 个，其中 3,366 个是真正的零维字段 |
| 标准化原数组字节 | 9,989,216 B |

float32 核验字段的最大绝对差为 0；参考值按原协议从实际 F32 参数提升至 scalar F64 计算后回写 F32，不能据此宣称任意平台或任意网络都逐位相同。float64 最大绝对差为 \(1.7763568394002505\times10^{-15}\)，占既定逐坐标容差的最大比例为 \(2.651196761063994\times10^{-6}\)。

中心有限差分最大 scaled error 为 \(1.0660106917412687\times10^{-10}\)，Richardson 最大 scaled error 为 \(1.459807780181569\times10^{-10}\)，低于事先固定的 \(2\times10^{-6}\) 与 \(5\times10^{-7}\) 门槛。独立目标内积最大绝对差为 \(8.881784197001252\times10^{-16}\)；所用舍入预算在结果读取前已经固定，没有根据结果调整。

完整独立 `summary.json` 为 898,817 B，SHA `6eb4b352b99911778515aee571048817fab65552d075967b91a2d8194fab7462`；493 行案例 CSV 为 23,140 B，SHA `bb079c60c28ea45a6a99ddaff43dd8666b55712cdf543ad5a5f659a7c9c2e3e9`。两份原字节保存在 `INDEPENDENT_AUDIT_ORIGINALS.zip`，简要派生汇总为 `ROOT_INDEPENDENT_AUDIT_SUMMARY.json`。

## 对下一阶段的作用

实际运行环境为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，Torch intra/inter-op 均为 1。导入前后记录与四个实际模块入口文件 SHA 一致。固定 exporter 再核完整科学原件及独立审计后生成 `QUALIFIED_ENVIRONMENT.json`，908 B，SHA `cec4220e8c556678fb1d5fc6a253e0571bdb03dedbb67f8d88b0d6ec8fa6e97c`。

这份结果闭合了将当前 phase 初态算子接入 Torch 的实际数值资格与原件保留环节。自然原型将固定同一环境，用真实四模态 encoder bank 比较普通生成器、固定 phase、可训 phase 三臂；完整自然读取器已在结果前另行固定。

本次没有训练新模型，也没有测量训练吞吐。实际 autograd 图复用、版本计数拒绝、二阶拒绝、设备行为和运行环境是保留的执行记录，独立读取器没有重新执行这些引擎行为。梯度数值通过本身不说明自然任务收益为正；此前 digits 三臂实验中，可训 phase 相对 fixed 改善，但平均仍低于普通 MLP，这一结果保持原样。自然三臂比较也必须保留负结果。

## 来源

- [完整原件与首次独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9837e53c545f610e059013cf04498bbadd83af27/research/ndu_hcsn_torch_20261223/evidence/cloud_qualification)
- [执行、原日志、收件和资源释放](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dd4969db86758ea379f9db582521019f419b0c43/research/ndu_hcsn_torch_20261223/evidence/cloud_qualification)
- [原 precollect 完整验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4c0e208a62fa861c06052be1b5f1a02daec1204/research/ndu_hcsn_torch_20261223/evidence/cloud_qualification/PRECOLLECT_VERIFICATION.json)
- [结果前固定的完整自然读取器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0a2bae444bd73fe6a9f128db12e07f86e7d8de47/research/ndu_natural_phase_20261223/audit_v1)
