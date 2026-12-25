# 实际 single-path 算术的有限完整 law：第一批可运行核

状态：source-only。没有执行候选、Torch、资格或 H。旧真实 30 路径仍为 30/30 结构相等、8/30 全字段逐字相等；本包不修改该结论。
这是独立数值 profile：canonical-single-path-law.v1。它构造 frozen single_path_generate.py 的 law，不把旧批量 tree 的训练或 3234 行 saved-law 重新标为此 law 的证据。

## 1. 最小接口

加载原已准入的 model、training_shape、positive_midpoint、single_path_support、single_path_generate，再加载本包 single_law_graph、single_law_complete。
调用 enumerate_law(policies, public_input, policy, work=new_law_work(), deadline=...)。
policies 仍按 initial_baseline、mean600、full_root600 排序；模型、18 参数、3 buffer、输入字值和数值 Epoch 必须由原外层在本次首末核实。
本核没有文件访问、安装、训练、反向、完整批量 tree、随机抽样、exp/log/CE 或 LP。
每个正质量叶的输出来自一次真实 generate；模型输入是同一公开 (1,128) CPU float64 Tensor。
根票使用被分析策略的退化 Q32 分区，票为零，只分解条件策略 law，不认证根随机源或实际 dispatcher。

## 2. 调用形状及归约次序

本包直接调用未改的 generate，不另抄一份神经算子，也不先调用 tree 后选叶。
因此每次网络执行与实际 selected-path 具有同一 Python 算子顺序、同一张量 rank 和同一单行线性层调用：
- encoder/head 输入为 (1,128)/(1,16)，原 encoder 双 tanh 保留。
- 初始/图像后 context 为 (1,1,90)，文本后 context 为 (1,1,1,90)。
- a0/ai 的 feature 为 (1,1,96)，at 为 (1,1,1,96)；原 mean/scale、sort、gather、mask、softmax 顺序不改。
- I 的 image_refiner 输入为 (1,1,90)，TI 为 (1,1,1,90)。不因数学表达相同就合并这两种实际调用。
- a0 使用 p0/i，at 使用 pt_i/j，ai 仍使用 p0/i；未用 pit 反填 ai。
这里消除的是“两套不同形状求值器”之间的定义混用，不宣称 Torch/libm 正确舍入，也不宣称不同 rank/批大小结果相同。
第一版不缓存网络值；相同前缀会重新计算并逐字核对。后继共享前缀优化必须另证 shape/stride/dtype/输入/算子顺序/epoch 相同并另计费用。

## 3. 正质量前沿算法与覆盖证明

节点 key 是完整已选内部 outcomes tuple，node_spec 还严格绑定 route/node 类型。不是 token 或压缩 encoder 的任意粗 key。
首次以四张零 uint52 票走一条完整路径；原 select_cell 在有效 Q52 分区下跳过零宽 cell。
每个首次观察的节点把所有 count>0 的子边加入固定 FIFO 前沿。已走过的边只跳过，不再次生成同叶。
要访问某未走正边，使用此前已观察的每个父节点 cell 中点构造前缀票，后缀票补零。
本次沿此前前缀必须复现相同 probability hex、整数 counts 和全部 96 actor feature hex；不一致即失败并保存 partial。
在该条件下中点强制经过指定新边。因此所得叶此前未访问；不存在一个已访问叶包含未走边。
树最多 141 内部节点、460 子边、320 叶。根加边的队列至多 461 项；生成次数至多 320。
退出时必须严格验证 queued = 全部已见正边 ∪ {根} 且 traversed = 全部已见正边。只看质量和或调用数不够。
对完整 320 个静态叶，从根沿 counts 相乘；遇零 count 立即得到零质量，不伪造未计算的输出。
每个正叶必须有实际 image 输出；每个零叶的 image=null、output_evaluated=false。
把深度 2/3/4 的概率提升到统一分母 Q52^4=2^208，整数分子求和必须恰为 2^208。
这些检查在有限冻结算子确定性的条件下给出完整所选路径 law；它们不是 encoder 的一般 Markov 充分性证明。

## 4. 费用与失败

每次 generate 前预约原 CAPS 全向量；原内部 Ledger 继续逐算子前置收费。失败调用保留 attempted/returned、原 first_error 和 active work。
成功调用保存原工作向量、事件数、票、route/leaf、编译整数操作；汇总等于所有调用实际向量之和。
额外图管理使用明示的 reservation 单位，不冒称 Python CPU 指令数；操作数/图规模/整数位数/截止时间同时受帽。
异常不触发新模型调用、自动重试或回滚。保留已完成节点/图像、当前原 work、队列进度及第一次错误。
每 law 最坏预约 linear MAC 为 320×14496=4,638,720；全支持恰为：
10×6080 + 100×9568 + 100×14496 + 10×11296 + 100×14496 = 4,029,760。
六固定 law 全支持 24,178,560 MAC；最坏预约 27,832,320。
每 law 额外导出 320×64=20,480 个 image words；原 generate 导出和 Q52 编译全部另在旧向量中计入。
这是离线完整 law 诊断成本，不能当成一次上线生成成本。一次上线仍只执行其所选路径；其额外 controller、ticket、decoder 和资源单位定价未闭合。

## 5. 固定六组与旧 30 路径比较

只用已冻结的三个策略及原公开输入行 0/1（ID 1059/205）。这是已看过训练域诊断，不是新 holdout，也不是最坏像素 ID 446。
全节点枚举不借 label/target 选择路径。target/label 仅可在后续确定评分阶段按原定义消费。
用完整新 law 投影原五条路径，和已保存的“旧 selected 端”与“旧批量 tree 端”分别逐字比较；不再付费调用旧 tree。
比较消费者不得更改原 8/30 判定；新 law 自身闭合、复现旧 selected、等于旧 batch 三者必须分列。
若旧固定叶在新 law 为零质量，必须明确不可达/无输出，不能补造 image 或换一条叶。
第一批仅交两个可直接调用核及计划；薄外层继续复用原 checked/put/Reader/Epoch，最终 I/O 账和 H request 尚未封存，不可据本包直接派发。

## 6. 对旧训练和 saved-law 解释的影响

训练参数与训练记录不变；旧训练使用其原批量 float64 图和 soft 概率，旧 3234 行结论使用其原保存词及 Q52 折叠。
本新 law 使用单路径 rank/归约下的节点词和实际叶图像。真实 30 路径已表明不能默认两者相同。
故旧约 2e−13 像素余量、约 45 linear-MAC 余量、旧 moment 和 LP 权重可行证书均不直接转移。
新 profile 必须同时重算 baseline 与候选，再沿同一 P1078/C512、同一 μ 顶点、原符号和原阈值验收；当前两输入不足以作该宣称。
旧 110 reward-key 消去/共图像折叠也不得直接照搬：I/TI 的数值图像可能不同，只有实际词相同且对应质量已核时才可合并 key。
完整 320 叶不同 reward key 的认证 exp 上界应按最多 320/输入/策略重新计费，不能沿用旧 110 或历史 exp 数。
物理费用先保留多维单位账；没有确定单位映射时不能把未知新增费用设零或用旧 linear-MAC 差覆盖。
