# 原保存数据中的 batch feature 差异定位

本诊断只读取已经保留的 ordered-rank-one v2 行、完整状态字节和源码，不执行 encoder、模型、BP 或任何求解器。输入是完整 `../ordered_rankone_v2/results/CLOUD_EVIDENCE.tar.xz`，SHA-256 为 `d84e85217fc4332332991633b0fa546546c7767e9c252d6f29fb29910fabbe27`。一次 inspector 执行及全部输入成员身份见 `PROTOCOL.json`、`EXECUTION_RECEIPT.json` 和 `RESULT.json`。

## 实际观察：最早第一步，只有 risk 通道不同

四行输入、boundary、dt、targets 均按对应原 row ID 逐位相同。28 个 feature 坐标中，只有每行 index 3 的 `risk` 不同，另外 24 个坐标逐位相同。两域差异从 step 0 就已出现，并非只在统计合并之后出现。

| 原 row | step | baseline 减 partition 的 risk | FP64 有序表示距离 |
| --- | ---: | ---: | ---: |
| batch-row-0 / observation-0 | 0 | 约 `-1.153573588106964e-12` | 170,237,414 |
| batch-row-1 / observation-0 | 0 | 约 `-1.0830547545500994e-12` | 159,830,671 |
| batch-row-0 / observation-1 | 1 | 约 `-1.3010426069826053e-18` | 3 |
| batch-row-1 / observation-1 | 1 | 约 `-2.861898451512676e-11` | 527,927,083 |

完整 row ID、双方 FP64 bits、精确有理数差和原 active prediction 差异都在 `RESULT.json`。上表的显示值经过十进制舍入。这个 feature 差异与原 producer 因 Gram 两对元素相差 1 ULP 而拒绝的失败属于不同阶段，不能混称为同一个 1 ULP 问题。

另外，对两条 episode 的 `initial`、`observe-0`、`observe-1` 完整保存状态，逐一比较对应 baseline batch slice 和 batch 1 分片。六组各 21 个 density 元素全部逐位相同，共 126 个状态元素比较；boundary、integer clock、配置、所有冻结参数也相同。这里没有把含不同统计量、请求身份与成本的完整文件冒称为同一文件，只比较报告中明确列出的状态字段。

## 静态源码：本实际 profile 全部为 FP64

原归档中的 `batched_flow.py` SHA-256 为 `6910d146a9138ae5a109285a5c68102c870a248b1f69fe93f0b55c7789348495`，repaired `backend.py` 为 `7bbaf5d43efaf7e73bb559e79915f481246295abd23c7950b0b091af187e9122`，harness 为 `3d0ebfd3bd7390d67fd24e2035a322ea5909a0c373cc5c3c1b4856288a261bb2`。这些完整源均在原归档中，诊断没有重新获取别的版本。

| 实际路径 | 源码约束与运算 |
| --- | --- |
| drive / writer | `BatchedFlow.__init__` 显式构造 FP64 `Linear(2,1)` 与 `Linear(2,2)`；step 调用 Linear、tanh |
| 输入 | harness 的 `decode_tensor` 构造 CPU FP64；`step` 要求 input 与 drive 参数 dtype 相同 |
| StreamingRidge | 构造器拒绝任何非 CPU FP64 的 flow/readout 参数，并重建 FP64 flow 与 readout |
| transport | 本配置 `transport_precision=float64`；geometry、density、generator、矩阵运算均使用 FP64 |
| 输出/readout | `features.to(inputs)` 在本例仍为 FP64；readout 为 FP64 `Linear(7,1)` |

通用 BatchedFlow 文档确实描述支持 FP32 trainable layers 配合 FP64 transport 的另一种 mixed-precision 使用方式；本次 StreamingRidge profile 的实际构造与检查没有走该方式。因此，现有证据不支持“本次 FP32 层转换导致差异”这一解释。

## 可以定位的源码路径与尚未证明的原因

`_transport` 中有两条分开的矩阵指数路径：

- augmented generator 的 `torch.matrix_exp` 产生 density、event/content 与 occupation 的传播；本配置矩阵为 9×9。
- spatial generator 的另一次 `torch.matrix_exp` 产生 `first_hit`；本配置矩阵为 6×6。`risk` 随后由 `jump[:,0] + (alive_for_risk * first_hit).sum(-1)` 计算。

其余路径还包含 `_remap` 的 batched `@`、drive/writer/readout 的 Linear，以及 `continuation_value` 内的 `torch.linalg.solve`。保存状态逐位相同、其他 feature 逐位相同且只有 risk 不同，将本例的可见差异缩小到了 first-hit/risk 路径。但 `drift`、`spatial`、`first_hit` 和实际底层 kernel dispatch 并没有保存在原执行原件中。仅凭这些终态和静态源码，仍不能证明某一个具体矩阵指数 kernel、算法分支或 reduction 是唯一原因。

后续若要作因果定位，应另行冻结带这些中间 tensor 的受限诊断输入与计数，再比较同一输入的两种 batch 形状；本目录没有执行这项新实验，也没有将它列为已完成。

原 producer 报告中的三次 propose 加一次 merged solve 是 **ridge 读出求解**计数。它不是全部数值线性代数调用数：编码器本身还调用矩阵指数和 continuation solve，非空统计量的严格快照／merge 检查还会调用 `torch.linalg.cholesky_ex`；已有 wall / CPU 原件包含这些计算。没有 BP 不能被写成没有数值求解成本。本次只读 inspector 增加的模型、encoder、求解器和训练样本计数均为零。

原 `1e-10` 参数诊断门仍为 FAILED。这里的定位不改变原门，不证明分片在任意运行中数值等价，也不授权当前生产 consumer 接纳新 profile。
