# 最新 WSP 研究分支的补充审阅

本次在八个 HCSN 近支和原始音频来源之外，又读取四个 2026-12-05 的 WSP 分支。固定公开文档及 Git blob 身份保存在 `WSP_ADDITIONAL_SOURCES.json` 与 `wsp_sources/`。以下为源与结果审阅，没有重新执行其历史研究，也没有恢复已从公开目录移走的私有实验数据。

| 固定分支头 | 具体已有成果 | 对本题的准确意义 |
|---|---|---|
| `e4231860a463119430ea9420d5d9ff9e64308053` CoreWSP | 三个作者程序、18 次构造、21 批前向；290 个网络权重/偏置和 4,499 个 development logits 与作者保存值逐 float64 word 相同；另有 179 个预处理数值 | 有真实无梯度的监督统计规则编译，不应把 WSP 全部描述成只会改输出 bias；这是已选 development fixtures 重放，没有复现原代理搜索、outer test 或 BP 对照 |
| `afba28864f32e1613626a05fe9d83e05a17fc987` Weights2Fix | 原始 CRACK500，5,888 次真实前向；低光 test Dice 58.115394→62.564660，clean 68.022130→61.916243 | 实际隐藏权重修复有效于目标域，同时存在约 6.11pp 旧域损失；325 个原有 float32 words 改变并新增六个 bias，因此不是纯原结构保持；0.026688 秒执行不包括作者约 44.2 分钟搜索 |
| `b693b3436e23a7d17a6cf5b6b299fa35ceccd572` joint Q91 blind256 | 同一个 4,324-word 网络、147 个可编辑坐标；直接 Q91/Q79 与 50,000-step FISTA/Adam 的固定候选比较；新 128 IID 与 128 OOD schedules、1,152 次 native 调用 | 有真实新批次与同坐标基线；四候选均未满足新域 all-state retention，全部 28 个同时总体区间跨零，不能把有限训练集证书外推为总体安全改进 |
| `f7d31263b1d65623d68c60de18ec072e1cac404e` cost-aware ReLU | 有限 DAG、非负费用、区间概率与单纯形条件下，用精确有理数构造连续分段仿射 Bellman envelopes，再编译为有限 ReLU 网络 | 是具有已知目标函数和丰富 state/cost 表征的真实构造定理；不能自动编辑原冻结 affine readout，也没有从终端标签反演任意全网权重 |

## 有限构造与总体学习的区别

cost-aware 构造的关键是目标曲线已经可由已知有限决策图计算。排序、分段交点、概率单纯形极值和 action maxima 都能用精确有理数处理；再通过 hinge 表示把整段函数写入网络。这与 HCSN 从给定风险/边界/源项编译局部参数的路线相通。

需要保留两个条件：状态身份和 cost 是构造明确加入的输入；局部区间不确定性如果不具有相应 rectangularity，并不等于一个任意全局耦合不确定律的精确最优值。它没有解决一般多模态任务如何提供这些精确中间目标。

CoreWSP 和 Weights2Fix 说明“无 BP 写出有用神经计算”已经存在具体实证。因此本题不能停留在泛泛质疑这种可能性。Q91 新样本和 Weights2Fix 旧域结果又说明，目标改进、局部证书、一般化和保留能力必须分别验证。本轮真实音频配对与无标签 transport 实验正是沿这些尚未闭合的问题继续推进。

## 公开范围

仓库名包含 private，实际 GitHub visibility 为 public；已读取 cost-aware 分支当前公开范围纠正文档。本补充只复制当前允许公开的通用 theorem/README，并保留公开 source links。没有把该分支此前移出的原始观测、operator 细节或私有 evidence capsule 重新写入本次交付。
