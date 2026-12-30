# 统一锚点对照、跨机参数与精确预算

本批净增 20 个 Git 载荷，共 4,364,368 字节。复用两份已读原生输出和十份报告。六个原生 ELF 只验证文件格式及内容身份。以下结果均来自静态数值核对，没有加载外来可执行文件、SQLite 或 pickle，没有执行训练、外部请求或操作设备。

## 读回训练权重和预测表

[主训练](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training) 的五份归档与 [追加对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/matched_anchor_controls) 一起，按来源给出的 SHA-256 定位了 21 份选定权重和 21 份开发预测。首个归档的科学成功标志为假。恢复版本和旧版本的预测在不同目录内存在同名异物，按 basename 解包有误取风险。

从 P8833、P8834 中取种子 271 的 QVI 锚点输出。两个同名版本相对已核验的原生输出分别有 0 和 126 行首选项不同。按 R12181 指定的 e0efe95b… 版本定位，锚点和原始两版的最大单项误差分别为 0.0001210438408669745 和 0.000020798746762640263。核实了上一包原先只能引用的 Torch 到原生误差界，两版首选项都无变化。此过程只读取数值 logits，未读取标签数组或官方独立测试。

QVI 每份模型的七个可训练参数数组共 166 个数。锚点版还有归一化尺度和锚点等辅助量，三组尺度均严格为正。下表的正确数使用原开发报告，分歧行数来自本轮独立比较的预测。每组 1,495 个样本，三个种子复用同一批样本。

| 结构 | 271 | 577 | 911 | 三组正确率均值 |
|---|---:|---:|---:|---:|
| QVI | 1,135 | 1,193 | 1,273 | 80.290% |
| QVI 加锚点 | 1,357 | 1,385 | 1,368 | 91.639% |
| 固定局部定价 | 1,146 | 1,193 | 1,274 | 80.557% |
| 固定局部定价加锚点 | 1,357 | 1,381 | 1,371 | 91.616% |
| 记忆模型 | 1,140 | 1,151 | 1,213 | 78.127% |
| 记忆模型加锚点 | 1,346 | 1,363 | 1,354 | 90.591% |
| 172 参数 MLP | 1,398 | 1,400 | 1,409 | 93.802% |

QVI 加锚点比原版多对 509 个种子样本对。但同样给固定局部定价臂增加锚点，QVI 的净优势就只剩 1 个。两者按种子分别有 11、24、10 项首选分歧。记忆加锚点与 QVI 加锚点有 74、120、56 项分歧。MLP 比 QVI 加锚点多对 97 个。固定局部定价对照仍保留其他递推和可训练参数。追加对照在部分早期结果可见之后设计。这里支持继续核查训练条件与坐标选择，无法据此证明动态定价是准确率提升的必要原因。

## 异机传输的究竟是哪一部分

[传输包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/r2/knowledge/portability/artifact_provider) P8857 长 194,846 字节，包摘要与 R605 对应。包内 artifact.json 与 R12843 逐字节相等，R12841、R12842、R12848 记载的参数身份和发布身份与它相同。上游两侧的采用和回滚报告均声明保留物理状态、还原参数字节，汇总记录有 6 次事件和 1 次实际资源偏差。当前复核没有重跑这六次事件。接口注明未接入稠密主干，也没有外部执行授权。

独立从参数重建二状态生成元的转移。令 $u,v$ 为双向速率，$s=(1-\exp(-(u+v)d))/(u+v)$，则非对角转移概率为 $us,vs$。令 $M_{ao}(i,j)=T_a(i,j)P(o\mid j)$。重建的 16 个事件权重与实物最大绝对差为 $5.56\times10^{-17}$ 以下。令 $r_a$ 为两状态当期净效用，每条策略的两种观测分支为 $l,r$，复算

$$\alpha=r_a+\exp(-\rho d)\big(M_{a0}\alpha_l+M_{a1}\alpha_r\big),\qquad C=c_a+\max(C_l,C_r).$$

每级对子节点组合逐项去重并检查数量。固定长度各级为 1、2、8、128，允许停止时为 1、3、19、723。全部 885 条二状态价值向量相对归档的最大绝对差约 $2.22\times10^{-16}$。全部 746 条允许停止的最坏分支成本按物化价格的二进制有理数精确重算，相等。这里只覆盖深度不超过三、给定速率和标价轮廓的有限策略。输入价格变化、未知资源消耗及实际授权仍应单独校验。

按 Q24 先舍入时长，再乘功率，复得两项成本 0.019999998807907107 与 0.3499999988079071。若改成先求能量再舍入，第二项变为 0.34999999868869786。对深度三以内全部十种动作总数组合，两个版本从整刻度新预算出发的最低可行刻度碰巧一致。这个有限检验不足以保证含历史支出、改价和任意精确余额时的预算等价。

## 未恢复的对象

[权重研究清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/weight_research/PUBLICATION_MANIFEST.json) 有 364 条。目录元数据返回 P1239 长 9,392,158 字节，但文件传输中断，按 Git 身份读取也未取得可验证的原始字节。未把这件计入已核查对象。

~~~sh
python3 -I -B history_portable_index.py ledger.jsonl history_batches_9366.json --output portable_map.json --inventory portable_gaps.json
OPENBLAS_NUM_THREADS=1 python3 -I -B history_portable.py portable_map.json cache
~~~
