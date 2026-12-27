# V2/V3 原始数组的完整归档与独立复算

旧实验的8份指定原始 NPZ 共79,936,225字节已完整保全：6个原始单一 Git blob，以及两个 case03 原件各35个原字节分片。两个 case03 的全文件分别为18,281,921和18,281,947字节，完整SHA256、逐片身份与重建身份均吻合。它们没有被记作已上传的单一原始blob。

## 一次已登记的独立复算

程序和期望结果先在 d2a4e9d88d22cda129e281dce501a0a3d3b52650 发布。六份 candidate 完整SHA256匹配后，执行一次：150/150一致性检查通过，wall为1.4769166189998941秒，模型调用0、solver调用0。这里的“检查通过”表示重算与原记录一致，保留的模型验收结果如下。

| 版本 / 案例 | 重算实际路径概率 | 保护logits最大变化 | 原概率门 | 原保护门 |
|---|---:|---:|---|---|
| v2 / case_01 | 0.9499976517262869 | 0.0009919404983520508 | 失败 | 失败 |
| v2 / case_02 | 0.9499918159241193 | 0.00095367431640625 | 失败 | 失败 |
| v2 / case_03 | 0.9499949947842513 | 0.0014657974243164062 | 失败 | 失败 |
| v3 / case_01 | 0.9500005878882184 | 0.00000667572021484375 | 通过 | 通过 |
| v3 / case_02 | 0.9500006131984158 | 0.000008106231689453125 | 通过 | 通过 |
| v3 / case_03 | 0.9500000275039752 | 0.00000858306884765625 | 通过 | 通过 |

严格概率门始终为ρ=.95；保护max-logit≤1e-5、max-NLL≤2e-5、top1不变。用于核对已保存浮点数的1e-11误差阈值没有加入模型质量门，也没有把低于.95的值改判通过。

独立复算从完整词表实际 logits 重算逐token/总路径概率及16行保护NLL、KL、top1，并核对所有F32安装字、原能量、设计保护和非可写logits。它未加载模型或重新执行greedy。旧64行观察logits没有保存在这些六份候选NPZ里，因此不把这项复算扩展为旧观察质量的原数组重建。

## 原件与运行身份

原科学代码SHA256为2200aebfd7c872a85c32c48e36a408390b29663af07e0af17101263859cb16bc，原manifest为97f8d96ded8dc57227b738ff351a5339fc7df5e08d3f601e50f0eb22780f19c2。原暂存副本比Git发布件多一个末尾LF；启动前已核对差异只在最后空行，保留暂存副本并从Git建立单独的精确源码副本执行。没有在发现差异之前运行数值程序，也没有修订科学逻辑。

归档包含全部4次CLI操作失败、16MiB请求体限制、8件源前后不变证明和完整传输回执。早先运行环境重置前92个成功读取批次的耗时没有保存，回执将其明确标为未测量；不据此编造总耗时。字节传输、重建和数组复算成本与原模型运行分别记账。

## 在仓库副本中复算

使用原记录环境的Python3.12、NumPy2.3.5、SciPy1.17.0、threadpoolctl3.6.0。先重建两个case03，再生成只改变本地路径的manifest，并使用未修改的原程序：

```bash
study=research/pft_boundary_solver_20261214/continuation_20261220
python "$study/path_probability_actual_v2/actual_runs_v1/case_03_run_v1/case_03_path_probability_candidate.npz.parts/RECONSTRUCT.py"
python "$study/path_probability_actual_v3_fresh_features/actual_runs_v1/case_03_run_v1/case_03_path_probability_candidate.npz.parts/RECONSTRUCT.py"
python "$study/npz_transfer/root_offline_review/prepare_local_manifest.py" --output /tmp/pft-archived-review/manifest.json
python "$study/npz_transfer/root_offline_review/verify_archived_metrics.py" --manifest /tmp/pft-archived-review/manifest.json --output /tmp/pft-archived-review/results
```

输出目录和manifest必须是新的；程序不会覆盖不同的原文件或已有复算输出。prepare_local_manifest.py只校验和映射位置；原阈值、预期数值、输入/候选哈希全部保留。上述可移植入口已做静态语法审阅，根代理本轮没有用它重新执行第二次数值复算。
