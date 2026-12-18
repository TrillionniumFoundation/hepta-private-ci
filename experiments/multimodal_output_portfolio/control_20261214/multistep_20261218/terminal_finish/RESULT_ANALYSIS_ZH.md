# 真实 FINISH：完整执行、独立重算与方法修正

本轮实际完成了冻结图像特征decoder上的48个显式终点动作，随后用独立读者重算全部保存指标。机制与成本核对通过；简单的“细网格前缀加一次大终跳”在当前固定数据上出现明确劣势。后续优化应把步长、积分方法和终止方式一起纳入控制动作。

## 1. 实际生成及独立核对

生成源码冻结于 [5a5f5233](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5a5f5233ede3fd57b75df5cc5a190e46d9804f19/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish)，HeptaRuntime desktop任务1a28892714e-774e-4e42权威状态succeeded、exit0，stdout2049字节和空stderr完整持久化。48个候选来自3个固定噪声种子×mean/sampled posterior×matched/cyclic条件×四个停止位置。原始14件结果/执行文件逐字节保存于 [ORIGINAL_RESULTS.zip](ORIGINAL_RESULTS.zip)，包SHA256为8b32290a174f4800b7bc436cb152d8197e9a2214adfe7dac8c6ec959521317a2。

原始OUTPUTS.npz共3,534,609字节，54次固定version分块读取后在本地验证完整SHA256：8eb236b805c8eb2eeddf9c00600f03663fa4261a6fe8a12cd98bda3cbb9bd8e8。连接中断仅导致只读分块重取，没有重新执行模型。包内保留完整费用账本、模型绑定、源绑定、进度、结果、权威退出与传输记录。

独立读者冻结于 [97f64ce1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/97f64ce1f620acba5a364fab660ddca21735e671/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/independent_review)，完整四文件从发布commit取回逐字节核对，静态复核后执行一次。它使用标量math.fsum、独立gallery点积与稳定排序，不导入producer、Torch或原metrics函数。结果见 [独立RESULT.json](independent_review/results_v1/RESULT.json) 和 [CASES.jsonl](independent_review/results_v1/CASES.jsonl)。

| 实际核对 | 结果 |
|---|---:|
| 指标数组重新计算 | 672 |
| 生成数组身份 | 48 |
| 摘要字段重新计算 | 528 |
| 数组/摘要比较 | 1,248/1,248通过 |
| 最大数值差 | 1.4210854715202004e-14 |
| 历史终点逐字节相同 | 24 |
| 真实调用trace字段相同 | 72×6=432 |
| 独立核对Linear层 | 37 |
| 保存的前后权重hash记录相同 | 75 |

这是保存数据和算术的独立核对，权重payload未在读者中重新加载，也没有独立重放模型。reader实际于2026-12-18 10:38:06.995–10:38:09.466 UTC运行，外层wall2.471629秒；body wall1.516434秒、CPU1.479789秒，峰RSS55,348KiB。外层exit0、source_unchanged=true，完整回执在 [execution_v1](independent_review/execution_v1)。读者时间不能作为模型推理延迟。

## 2. 动作与真实费用

原25步网格上的k<25前缀不是最终输出。本轮FINISH从该状态调用原FlowSampler.step，一次Euler更新到原模型终点u=1；k=25直接交付原终点。模型v预测、CFG4、noise_scale1及precision保持原冻结定义。k<25新增两次真实decoder调用，k=25新增0次。

| 停止位置k | 继承前缀NFE | FINISH新增NFE | 单路径总NFE |
|---:|---:|---:|---:|
| 0 | 0 | 2 | 2 |
| 1 | 2 | 2 | 4 |
| 7 | 14 | 2 | 16 |
| 25 | 50 | 0 | 50 |

全部48候选实际新增72 batch NFE、576 sample NFE、39,522,926,592个decoder Linear MAC。条件分支每次执行37层，无条件分支跳过两层context_proj；实际是35×72+2×36=2,592次Linear调用，不能直接用37×72。独立读者按每层实际调用数及绑定的矩阵形状重新计算MAC。

共享prefix采集已付600 batch NFE，因此这两个采集阶段合计672；旧Natural36完整基线另已付792。这些采集总费用不能混同某一条部署路径的2/4/16/50。encoder、CLIP、传输和服务开销未计入这些decoder费用。原生成body最终wall59.648258秒、CPU28.834449秒；每个动作的计时排除了cursor构建、恢复和质量评价，不能直接宣称端到端加速。

8个预算不足/重复消费记录全部拒绝且新增调用为0。当前消费保护仅属于同一个TerminalAction实例；重新包裹同一cursor的跨对象预算所有权尚需独立控制层实现。全部权重和生成RNG状态未改变，没有训练、noise redraw或新encoder/CLIP调用。

## 3. 同源完整网格必须进入比较

下表为matched条件下的6个cohort均值，即同八图、三固定噪声及两posterior方式。MSE越低越好，目标余弦越高越好。旧完整网格同样由独立读者从原始数组重算。

| 路径 | batch NFE | 特征MSE | 目标余弦 |
|---|---:|---:|---:|
| 完整均匀1步，等同FINISH0 | 2 | 7.514122933 | 0.816412601 |
| 前缀1步后FINISH | 4 | 7.792401116 | 0.814410173 |
| 完整均匀7步 | 14 | 1.068381409 | 0.884328005 |
| 前缀7步后FINISH | 16 | 1.499548559 | 0.836451931 |
| 完整均匀25步，等同FINISH25 | 50 | 0.990548720 | 0.884423286 |

前缀1后FINISH相对完整1步多花2 NFE，matched均值MSE增加0.278278183、余弦下降0.002002428。前缀7后FINISH相对完整7步同样多花2 NFE，MSE增加0.431167150、余弦下降0.047876074。在全部12个matched/cyclic配对cohort中，这两种新提前FINISH各自都同时花更多NFE、MSE更高且目标余弦更低。这是cohort均值上的实际支配关系，不能据此声称每个单独图像都有同样顺序。

![固定八图条件下的实际调用费用与质量](QUALITY_VS_NFE.png)

图由已核对的RESULT.json直接生成；[SVG矢量版](QUALITY_VS_NFE.svg)与[绘图源](plot_quality.py)一并保留。

cyclic条件下，完整7步与前缀7后FINISH的MSE分别3.338475589和3.566376380，目标余弦分别0.500930290和0.492483038。全部负例、逐图字段与posterior分层结果保留在独立RESULT中。

零标准化向量的MSE为1.029228218、余弦0.717248036；它比完整7步的MSE略低，但语义余弦低很多。单一MSE并不能替代完整任务效用。输入identity基线MSE=0、余弦约1：当前任务是同一图像特征的重建，不能据此声称形成了优于输入或现有基础模型的新生成能力。

## 4. 对方法的实际修正

新增机制解决了“prefix如何转成合法终点、实际花多少调用”的问题，但其简单Euler终跳没有取得成本—质量收益。原25步路径在k=7仅到u=0.28，剩余0.72被一次更新跨过；完整均匀7步已经用同一初值覆盖整个[0,1]。这解释了为什么控制动作不能只有固定细网格上的停止位置，还应包含模型时间步长与终点估计方式；解释本身不是新方法优越性的证明。

下一轮已针对这个缺陷设计同16 NFE的uniform8 Euler、uniform4 Heun与现有prefix7+FINISH比较，仍保留更便宜的完整7步及完整25步。Heun每步需要两个真实向量场评价，每个评价的CFG都收费；predictor点的第二次速度不能当成corrector接受点的下一步缓存。任何额外探测或拒绝也必须计费。

积分误差指标只能先作为可观察量，不能当作任务质量标签。新的步长策略改变了生成轨迹，旧固定网格数据不能提供其反事实结果，必须实际运行。旧八图上的新轮属于方法探索；真正内容泛化需要按独立内容组重新冻结训练/验证/测试数据与预算。

## 5. 已闭合与仍需实作的连接

真实终点动作、预算边界记录、实际调用/MAC和保存数据的独立重算已完成。已有HIA动态费用门对应固定0/1/7/25路径的增量费用和FINISH预留，但整数排序分数并不是已训练的NDU Q。

实际NDU策略仍需要满足整批8的动作单位、可观察状态与评分数据分离、跨对象预算所有权和同源实际rollout。当前12个cohort复用同八图，cyclic条件又建立内容依赖，不能按噪声或cohort拆成独立内容测试集。全模态decoder、未知law校准和联合参数学习也未由本轮图像特征实验覆盖。
