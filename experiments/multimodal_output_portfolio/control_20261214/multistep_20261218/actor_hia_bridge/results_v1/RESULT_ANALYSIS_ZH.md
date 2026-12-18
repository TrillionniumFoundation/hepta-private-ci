# 六个已发布 actor 与实际 HIA 原生门：61,440 次动作一致

新接口实验完成且全部通过：从已发布的六个 actor 计算浮点概率，Python 将它们转成
精确序秩，再调用已发布的 HIA 共享 ELF。61,440 次原生返回与 Actor.infer 的
greedy_action_index 全部一致。没有新训练、DP、NDU质量评估或真实模态生成。

运行前从Git取回并逐字节核对了18份文件：本实验四份冻结源文件、九份actor文件、
两份原始环境源文件、三份原生证据文件。源码提交为
`d9b9246489c99e6418698a84a6150364d3eaebec`；actor固定于
`b6a6de490cbba6cf5597b6111b3aa0c30bb42b82`；原生ELF证据固定于
`ad38eb654d2dd0b3df7a3347f4dd8798fa5a524a`。这些身份在执行前已经发布。

## 覆盖与结果

全部六模型×128个固定context×16个quality_bits×5个remaining_steps；预算恒为h+1。
每个模型10,240次调用，总共61,440次。其中h=0的12,288次强制emit，正步49,152次由排序决定。

| 模型 | Emit | Text | Audio | Image | Video | 不一致 |
|---|---:|---:|---:|---:|---:|---:|
| exact_risk_adjoint_seed11 | 2048 | 2422 | 1887 | 2094 | 1789 | 0 |
| exact_risk_adjoint_seed29 | 2169 | 2115 | 1790 | 2091 | 2075 | 0 |
| exact_risk_adjoint_seed47 | 2181 | 2248 | 2035 | 1985 | 1791 | 0 |
| physical_occupancy_ablation_seed11 | 2048 | 1955 | 1748 | 2725 | 1764 | 0 |
| physical_occupancy_ablation_seed29 | 2100 | 2531 | 1684 | 2111 | 1814 | 0 |
| physical_occupancy_ablation_seed47 | 2048 | 2412 | 2004 | 1889 | 1887 | 0 |

除强制emit外，正步中还有306次actor主动选择emit。表格只说明实际动作覆盖，不能用于
比较两种训练方法的效用。每个模型2048个概率向量含相等元素，对应h=0时四个零；
这个统计是任意元素相等，不是最大动作并列次数。正步样本没有出现概率相等的向量。

## 为什么这个接口保持 greedy 动作

对于五个已表示出的有限浮点概率，计算 r_i=#{j:p_j<p_i}。若p_i<p_k，
严格小于p_i的元素也小于p_k，而p_i自身还使后一集合多出至少一个元素，因此r_i<r_k；
若两概率相同，其序秩相同。因此最早最大值索引保持不变。
在h>0时预算至少2，HIA门执行整数最早argmax；h=0/预算1时，actor和门都强制emit。

这个证明保持的是当前Actor浮点输出的顺序和平局，不是解析实数logit的精度。
概率的距离和随机策略分布没有被编码到整数门中。这只保持公开接口的greedy动作，
不能把原随机策略的NDU评价值直接归给greedy执行，也没有实现随机采样策略。

## 已保存的证据

- RESULTS.json记录全部模型、计数、身份、零差异和限定声明。
- observations.jsonl.gz保存每例11个整数：模型/context/h/state索引、五序秩、actor动作、native动作。
- PUBLICATION_VERIFIED.json保留18份已发布文件的实际逐字节核验身份。
- 概率按照同一执行顺序以五个小端float64编码，流哈希保留在结果中，原概率值不在JSONL逐行存储。

逐样本gzip为199526字节，SHA256为
`14415426b60bacf70eb924d217e0929246c6d8869388a38f6cc9671df8e8f2ba`；
解压后JSONL的SHA256为
`697f1c6b93fe2b508a93f274e0ee0488535960e71f89a720ffcc96423b19417b`。
有序概率流2457600字节，SHA256为
`1353e332045c8d4927f94000277726419f07f537fdc6fcd53292022f8db35aea`。
实际加载ELF的SHA256为
`f1ca847df38ff0ee546bd45dcdf5ee800758348e64f938fa317acba2f0860039`，
其精确hex和生成回执已保存在独立的hia_integer_gate/results_recovery_v3目录。

本次循环耗时25.91秒仅供复现估算，不构成速度对比。Python/NumPy执行MLP、tanh、softmax和序秩；
HIA只执行整数资源/动作门。这个接口障碍在固定域内已关闭，但完整MLP或NDU solver的HIA原生化、
随机采样器、真实encoder/生成器连接、策略质量与全模态大模型训练仍需各自独立的工作。
