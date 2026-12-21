# 组件诊断事后复算：独立复核

## 结论

**PASS_SCOPED_REVIEW。** 对保存的完整分量数组、原模型、原 alpha 和评分结果进行独立只读复算后，未发现改变当前诊断结论的键遗漏、重复聚合、重新校准或数值错误。新任务 reg_jacobi 在沿用原 full-model alpha 时，full 的平均 NLL 为 **0.646859826789342**，联合训练所得 MEM 单分支为 **0.6394932073043165**；full−MEM 的作者 seed 配对均值为 **+0.007366619485025552，8/8 个 seed 为正**。NLL 越低越好，所以这组保留数据中增加该已训练 PRED 残差没有改善这个指标。

这一结果只描述已看过结果后的组件移除诊断，不能直接据此选择产品架构、永久移除 PRED 或宣称独立确认。特别是 MEM 本身来自联合训练，而非单独训练；所有分量仍使用原 full-model 的 alpha。

## 固定来源

| 对象 | SHA256 / Git 标识 |
| --- | --- |
| 新写的 COMPONENT_REPLAY.py | `491f0f6366921ae0e478253ecf9a1909e9bc9911c778634b220d635d97fc36e9` |
| 诊断 output_v1/RESULT.json | `321e416f3054beaccd5eb377e22d730da488ed439ebd35cb45b46bf2bfa5212b` |
| 上游 141 文件 source manifest | `5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331` |
| 上游 ROG FIT_SEAL | `11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0` |
| 上游 ROG CALIBRATION_SEAL | `840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3` |
| 上游 ROG RESULT | `28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546` |
| 已发布组件证据 commit | `2506bb3bb0062a48456731714cf85abd50f2b990` |
| 独立 REVIEW_RESULT.json | `f62f7d143653d80cb16eca767731394a9de8e73b1a670bce4a3a8b1a71b35df4` |

本组件脚本是原脚本不可用之后明确新写的事后复算；没有把它描述为恢复了原脚本或原工件字节。上游本身也是已知原结果后的固定协议复现，不能据此增加独立科学确认次数。

## 核验方法与覆盖

独立 CHECK.py 不导入诊断作者代码，不调用 fitter、calibrator 或 native 模块。它重新从保留 episodes 显式构造 11 个公共特征，读回联合 checkpoint 的 MEM 参数，并核验所有保存分量。另以标量乘加和 math.fsum 复核 MEM 点积；NLL/Brier 使用独立标量稳定 softplus/logistic 和 fsum，避免直接复用作者的向量化 logaddexp/exp/mean 及归约路径。

核验涵盖：

- 原 1,165 个输入文件与 INPUTS 清单逐文件一致；141 个冻结源文件逐字节匹配。
- fit、calibration、confirmation 三阶段各 24 个 case 的完整 registry、INDEX 与文件指纹，共 72 个 case index。
- 全部 2,304 个唯一评分键：8 seeds × 3 rho × 2 tasks × 2 families × 4 arms × 3 components × 2 profiles。
- 全部 1,152 条原始分量向量，每条 64 个 margin；full、MEM、full−MEM 均与保存数组逐元素完全相等。
- 全部 2,304 行的 alpha 都与原封存 profile 相等，且 profile 的 model identity、source pin、fit pin 与具体 checkpoint 对应。
- 全部 384 个 seed 组，每组均由 3 rho × 2 families 的六个 panel 等权聚合；全部 48 个 grand mean 由八个 seed 等权聚合。
- 全部 16 个 full−MEM 对照的八个逐 seed 差值、均值及正负号计数。
- 每层 NLL、Brier、accuracy、second moment、panel RMS，以及 grand pooled RMS。

`panel_rms` 是各 panel RMS 的均值；`pooled_rms` 才是 pooled second moment 的平方根，代码与措辞区分正确。

## 关键实测结果及数值差异

| 新任务 reg_jacobi | raw NLL | 原 full-model alpha 下 NLL |
| --- | ---: | ---: |
| full | 0.6611299406171142 | 0.646859826789342 |
| jointly trained memory_only | 0.6493753524028173 | 0.6394932073043165 |
| prediction_residual | 0.6957431207747544 | 0.6948164582232057 |

三个 calibrated grand NLL 的独立值与作者值相同。独立 scalar/fSum 归约的 calibrated full−MEM 均值是 0.0073666194850255245，与作者值相差约 2.8e−17；8/8 为正的判断完全一致。不同合法浮点归约顺序造成的末位差异已原样保留，没有覆盖作者结果或强制改成同一字节。

独立 MEM 标量点积与矩阵路径最大绝对差为 1.78e−15；panel NLL 最大差 4.44e−16；seed NLL 最大差 8.88e−16；逐 seed 对照最大差 4.44e−16。second moment 最大绝对差为 1.42e−14。审阅用的有限比较阈值为 3e−12 × max(1, |保存值|)，它是本次核验容差，不是通用 libm 误差定理。所有 exact 保存 margin 比较仍要求逐元素相等。

## 成本与统计单位

| 计数 | 独立核对值 | 解释 |
| --- | ---: | --- |
| 原唯一观测 | 6,144 | 24 case × 2 task × 2 family × 64 |
| 重复评分行数 | 147,456 | 每条观测经 4 arm × 3 component × 2 profile 共 24 次评分 |
| MEM matmul MAC | 540,672 | 6,144 × 4 × 11 × 2 |
| 公共特征标量乘法 | 36,864 | 6,144 × 6，另列于 MAC 之外 |
| 新生成样本 / fit / calibration / native calls | 全部 0 | 从脚本和结果核验 |
| 输入文件 | 1,165 | 审阅前后及作者记录均相同 |

独立分析单位仍为 seed，384 是跨任务、arm、component、profile 展开的统计组数，不是 384 个独立 seed。诊断作者 wall_ns=415249363 包括评分、指纹和 I/O 等；MEM MAC 计数没有宣称涵盖全部成本。独立审阅另耗时约 0.556 秒，属于既有工件验证成本，不并入原科学运行。

## 解释边界与后续使用

1. `prediction_residual = saved full − recomputed MEM` 包含保存/重算浮点路径及减法舍入，不能称精确恢复了独立 PRED 输出；代码与结果文字已经说明。
2. 组件移除是联合 checkpoint 的事后诊断；它不能回答“独立训练 MEM 是否更好”或“换任务后 PRED 是否有用”。
3. 原 full-model alpha 并非各分量各自最优 alpha；此诊断刻意保留该条件，不能表述成各组件重新校准后的公平最优比较。
4. 8/8 seed 的方向一致是这组已用数据上的描述统计。它不增加独立确认次数，不构成新预注册检验，不支持自动 adoption。
5. 合理下一步是将“什么任务条件下时序残差提供增益”写成独立可证伪假设，并另行预先封存设计；本次审阅没有扩展实验或调参。

审阅结束时上游、组件输出与作者脚本指纹全部保持不变。三份交付为本说明、独立 CHECK.py 和完整 REVIEW_RESULT.json。
