# 有用长记忆增量：新书确认的实际负结果

## 固定范围与结论

固定提交为 `ca1dab3c37ad70819bdeceb4022058b27b016a24`，范围为 `research/ndu_portfolio_continuation_20261229/useful_memory/` 的19个文件及7个既有依赖。已读取全部26个固定Git文本对象，核对18项发布manifest、12项scientific source及13项准备身份（含freeze）。字节／SHA与Git blob全部匹配。详细身份、12组指标和本轮检查范围见 [USEFUL_MEMORY_INCREMENT.json](USEFUL_MEMORY_INCREMENT.json)。

**已有比“保留lag256状态影响”更直接的预测效用试验，结果是预设目标失败。** 3 seeds × 4 arms，共12次训练和新书确认已执行；混合快慢通道在三个种子上的整书损失退化门与长lag收益门均失败。下一轮研发应解决信息的可辨识性、读取与信用，而非仅继续减小时间步或增加慢通道。

本审计没有执行训练、推理、资格程序或原review脚本；未读取私有原书、checkpoint张量或2.30 MB完整RESULT。本轮重算的是公开摘要与既有独立review之间的算术关系。原review核对28份私有产物、6144条窗口差值及零聚合误差的结论，仍归属于该原回执。[原运行摘要][actual]、[原review][review]。

## 数据与实际训练

训练仍用固定Alice：章节I–VIII训练、IX–X选择checkpoint；旧XI–XII不在本次评估。确认书是同作者的Through the Looking-Glass，固定原件196534字节、SHA `e40a38f5da841f9fb6acc557355c447b7c2ccb56a208caf5fcf2b05081f14d42`。源码先训练并封存全部12份checkpoint／配置，再打开确认正文；包装器在此之前只stat该文件。该顺序约束模型评分和选择，并非对所有既往人员／进程是否见过正文的完整证明。[协议][protocol]、[训练程序][run]。

| 项目 | 固定实现及实际记录 |
|---|---|
| seeds | 2963、2965、2967 |
| HCSN arms | fast_baseline、duration_spectrum、hybrid_fast_slow；width32、2层、25088参数 |
| GRU对照 | width29、2层、25544参数，比HCSN多约1.82% |
| 混合初始化 | 每层16个普通快通道、16个16至256慢尺度通道；层间轮转17；慢时间权重初始为0，所有参数继续训练 |
| 优化 | 每臂100步，batch8、length256，204800目标更新；AdamW lr.003、weight decay.001、clip5 |
| 选模 | step0/25/50/75/100按验证平均NLL，严格较小才替换；12个实际均选择step100 |
| 训练信息 | 每个seed的四arm窗口stream SHA相同；参数数目接近，未配平wall time |
| 整书确认 | 每臂173278个目标byte，682个含短尾的块；每256输入重置state |
| 前缀确认 | 445个不重叠候选中固定hash排序取128个385-byte窗口；64-byte前缀、320个共同后续输入，评分lag0/32/128/256各64目标 |

错误前缀来自同一排序列表的循环前一个窗口；absent使用普通初态。固定配对不是条件独立抽样。已有结果记录完整385-byte窗口与训练章节的精确匹配数为0、相同前缀配对数为0；此项不排除短片段或语义重复。全部确认数据现已可见，应作为开发数据，后续选择后的独立确认需要新的固定材料。[确认实现][confirm]。

训练预算与旧400×64组虽具有相同目标更新总数，但更新次数、序列长度及重置方式不同，不能解释成旧模型的直接续训或同一实验的重复。整书NLL按byte加权；entropic/P90指标按块且包含短尾的等权统计，口径不同。

## 保存结果与复算

| 模型 | seed2963 NLL | seed2965 NLL | seed2967 NLL |
|---|---:|---:|---:|
| fast_baseline | 2.4260950053 | 2.4148296761 | 2.3939009969 |
| duration_spectrum | 2.5544725295 | 2.4880870069 | 2.4748498210 |
| hybrid_fast_slow | 2.4842297470 | 2.4339181674 | 2.4184172905 |
| gru29 | 3.1836453401 | 3.3047695755 | 3.3052301699 |

单位为nats/byte，越低越好；train-only bigram为 **2.3372016123**，优于本轮全部12个神经模型。当前配置的GRU较差，不能据此推出成熟GRU／SSM的一般能力上界。[公开数值摘要][summary]。

三个hybrid相对fast的损失差为 **+0.05813474、+0.01908849、+0.02451629**，均超过预设+0.01门。lag256的六个慢模型（两arm×三seed）在wrong−correct及absent−correct两项均为负：正确前缀的描述性平均损失更高。lag128存在不同方向的组合，原正／负／零统计保留。

源码的 `long_lag_mean_benefit_positive` 仅检查wrong−correct在128和256同时为正；absent−correct另行报告，不能把这个布尔解释为两种对照都通过。本批所有hybrid布尔均false，而且lag256对两对照均负，故这一字段范围没有隐藏本批目标失败。

本轮逐项核对12组checkpoint标识、选中step、训练目标数、整书目标／块计数与原review的一致性；48个model-lag汇总的均值、正负零总数及三个hybrid差值一致。完整6144条私有窗口记录没有在root重新聚合，不能把这些摘要核对写成6144个新测试或独立样本。

## 为什么状态保留可以没有预测收益

原METHOD给出的条件对数评分分解是正确的。设S为前缀编码状态，C为共同可见上下文，Y为目标，在相关熵与交叉熵有限的条件下，

\[
R(q_0)-R(q_1)=I(Y;S\mid C)
+\mathbb E_C\mathrm{KL}(p(Y\mid C)\Vert q_0)
-\mathbb E_{C,S}\mathrm{KL}(p(Y\mid C,S)\Vert q_1).
\]

分别加减真实条件负对数概率即可得到该式。状态相关信息的非负互信息项可以被较差的有状态预测校准抵消；非零state／logit差不能单独决定收益方向。本实验不估计互信息，也没有证明两个预测器准确校准。错误前缀循环替换的差值同样不是该互信息的无偏估计。[原数学说明][method]。

由此得到下一项有辨别力的研究设计：先冻结动力学，仅比较readout能否从正确／错误／无前缀状态中读出与目标有关的信息，再独立改变记忆写入和延迟信用；保留完全相同的未来输入、合法可见信息和资源口径。另设明确依赖远期信息的任务，将一般短块预测损失与延迟召回分开。快慢混合初始化已经有失败记录，不能继续仅作为尚未试验的建议。

## 执行与产物边界

原ROG job `1a2c12f36bd-49c7-142cc` 的保存回执为exit0、未超时；scientific program **42.909614739秒**，含启动child **44.861610370秒**，peak RSS **430092 KiB**。Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5，2 CPU affinity、线程变量2、2 GiB地址空间和900秒硬期限。期限是上限，非已运行时长；ROG后备不记成Colab。公开材料表述此前云资源无合格空闲，未附此批完整router原始记录，本审不补造云端失败原因。[原运行回执][receipt]。

原科学freeze `545b2234906ebfb2ba8ebf2c8fa475076a459fdcb10e676642f8e9b71300a531` 的 `training_executed:false` 是执行前状态，后来实际回执已记录12次完成；两者各自保留。原完整RESULT为2298011字节、SHA `d972b5651e0d903506e00fd7dab2df0f83c9810c6ec35c7aa551c22518e0dbbc`，私有位置及身份清单已存。协议最初拟公开逐窗口数值，最终小型发布保留汇总并明确将完整原件留在ROG；公共树的独立复现能力因此有该材料边界。[保留原件清单][private]。

这一增量更新MEM/PRED/LEARN的研究判断：真实训练和多seed新书确认存在，有用长记忆目标仍失败。共享多模态、生产Cell的HCSN kernel、实际学习采用和一般RSI仍需要各自证据；本批新增Rust／HIA资格为0。

[actual]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/README_ACTUAL_ZH.md
[review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/results_rog_v1/INDEPENDENT_REVIEW.json
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/PRE_RUN_PROTOCOL.md
[run]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/run.py
[confirm]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/confirm.py
[summary]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/results_rog_v1/RESULT_SUMMARY.json
[method]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/METHOD_ZH.md
[receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/results_rog_v1/RUN_RECEIPT.json
[private]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca1dab3c37ad70819bdeceb4022058b27b016a24/research/ndu_portfolio_continuation_20261229/useful_memory/results_rog_v1/RETAINED_PRIVATE_ARTIFACTS.json
