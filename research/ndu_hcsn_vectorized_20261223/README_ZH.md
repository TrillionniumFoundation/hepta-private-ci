# 固定 HCSN phase 的批量前向资格与计时

本目录把原 `83af33e9…` 桥接中的逐样本、逐神经元标量运算合并为 NumPy 数组运算。
物理字段、两层 sample-and-hold、RK4、初态映射及双 readout 保留。原训练和结果不修改。
后续已加入独立的批量 VJP 并完成第二次 Colab 资格与原数组核验，见
[VJP_RESULTS_ZH.md](VJP_RESULTS_ZH.md)；接入旧 trainer 仍需验证实际调用边界与完整训练。
54 对正式前向计时也已完成，见 [RESULTS_ZH.md](RESULTS_ZH.md)。以下保留最初前向资格的来源与范围。

`VectorizedPhaseBridge(reference).forward(weights, body, x, steps=4)` 接收 `[N,128]` 输入。
低层 `run(inputs, body, initial)` 接收 `[time,N,1]` 外部输入与 `[N,2,4,2]` 初态。
上层始终读取本 macro 刚完成的下层 endpoint `x-b`，不截断 margin；drive 在两次 RK4
substep 的全部 stage 中固定。默认物理 profile 之外、或 `_precision_fields=True`，明确报错。

| 完整 trace 字段 | 布局 |
|---|---|
| states | `[time+1,N,layer,cell,(x,v)]` |
| margins / drives | `[time,N,layer,cell]` |
| channels / channel_slopes | `[time,N,layer,cell,2]` |
| stage_states / stage_rhs | `[time,layer,substep,stage,N,cell,(x,v)]` |
| stage_x_slopes | `[time,layer,substep,stage,N,cell]` |
| messages | 两项 tuple，分别 `[time,N,1]`、`[time,N,4]` |

所有返回 trace、参数、输入快照和输出均采用不能重新启用写权限的 bytes-backed 数组。
稳定 one-minus-hitting、原 `j=2..10` 小差公式及边界常值延拓逐项保留。
原 `phase_forward_calls` 保持逐样本等价单位 N，实际批量调用另记 `batch_calls=1`。
原 raw 的 28 个 affine 槽位包含四个冻结 U0 槽位，真正可训练的 body 为 24 个参数。

资格协议在执行前公开于 `ce63ce6e619dda8efb192132e5844f83a88e188c`，SHA256
`73bbb0fb306533f41611148dbf82ec0bf87f4a529bcfc67f7aff7c3281c05976`。
固定三 seed、两个 phase 臂、epoch 0/4 共十二快照，同 seed 的重复初态明确披露并核对。
真实资格使用原 train 前 32 行；性能采用前 128 行的 1/32/128 嵌套前缀。
只解码 x/id，不解码目标、标签或 validation/test 数组。边界、nextafter、小差阈值、body
角点、全部 16 坐标和中间 stage 逐元素比较；容差预先固定，失败不调整样本或阈值。

## 首次本地资格与独立归档复核

完整候选与检查程序在执行前公开于 `6cf2ae2059c699c3a797fa520ad16f82a2fa5e5a`。
首次默认资格和原实现 profile 均通过；没有执行 `--benchmark`，没有改变样本、容差或源文件。

| 检查 | 实际结果 |
| --- | --- |
| 全部真实输入组合 | 12个固定快照×4种步数，共48组通过 |
| 合成边界与box角点 | 4种body×4种步数，共16组通过，包含64步 |
| 通道点 | 276点通过；边界常值和零斜率精确相同 |
| 非法输入 | 16类异常合同通过 |
| 真实输入全部字段最大绝对差 | 1.7763568394×10⁻¹⁵ |
| 合成完整轨迹最大绝对差 | 2.8421709430×10⁻¹⁴ |
| 最大逐元素容差利用率 | 约0.01257024，未改阈值 |
| 无损保留 | 66个逻辑case、910个唯一数组，重建38,598,624原始字节 |
| 完整原ZIP | 15,110,878字节，SHA256 `4eb94a99280be260c82d3c56e1e267a22a28d45411646116dba60e6934042181` |

根节点的 [独立读取器](audit_forward_artifact.py) 不导入候选、其存储模块或神经动力学，
另行核验全部源码、外层manifest、case与字段覆盖，逐字节重建所有数组并重算冻结容差。
首次独立结果也通过：[independent_audit.json](evidence/local_qualification/independent_audit.json)。
该检查不重新生成神经轨迹，也不复跑原异常测试、immutability操作或计时。

完整原ZIP按9 MiB和余数字节分卷公开于 `783ed1ede5dc4894707e2d49601cf0766ab2f161`，
没有重压缩或删case；见 [ARCHIVE_PARTS.json](evidence/local_qualification/ARCHIVE_PARTS.json)。
合并后校验原SHA即可读取全部中间轨迹，所有保存输出都在原包内：

```sh
python research/ndu_hcsn_vectorized_20261223/reassemble_archive.py \
  --parts-dir research/ndu_hcsn_vectorized_20261223/evidence/local_qualification \
  --output /path/to/vectorized_forward_local_results.zip

python research/ndu_hcsn_vectorized_20261223/audit_forward_artifact.py \
  --archive /path/to/vectorized_forward_local_results.zip \
  --sha256 4eb94a99280be260c82d3c56e1e267a22a28d45411646116dba60e6934042181 \
  --output /path/to/new_independent_audit.json
```

原标量实现的预定32行 profile 保存了所有记录，观察到9216次 `channels` 调用；嵌套
`_rhs` 与 `channels` 的累计时间不能相加。该 instrumentation 计时不构成批量加速测量。
后续正式配对计时使用单独的精确云入口和完整数值验收，结果另见上述报告。

## 运行入口与计时边界

root 审阅、公开源码冻结并给 GO 后，以下命令运行完整资格和原实现的预定 cProfile：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
python qualify_forward.py --training-archive /absolute/path/hcsn_three_arm_results.zip \
  --original-archive /absolute/path/confirmation_results.zip --output /absolute/path/new_directory
```

输出目录必须不存在。加 `--benchmark` 才执行 54 对正式计时和六对四行预热。
两边计时都包含校验、encoder、完整 trace 构建与冻结以及 decoder；比较和存盘放在计时外。
setup、首次 benchmark 预热和稳态分列，不声称清空 OS/BLAS 缓存。所有慢结果和失败保留。

`ARCHIVE_PROTOCOL.json` 固定无损存储。每个 case/字段都有索引，按 dtype/shape/原始字节
SHA 去重；candidate 的 XOR 残差是逐字节运算，可以完整恢复，不是浮点差值或精度压缩。
`ARRAYS.zip` 写完后逐对象逆变换核验。旁边的完整 ZIP 和 `.archive_receipt.json` 报告实际
包体积；超过资源上限时先解决资源，不能删 trace、失败例或慢臂。

执行结果以单独回执为准。固定例子的前向数值资格不证明全域 IEEE 等价、反向传播正确性、
训练收益或模型质量优势。
