# 每类示范量固定时的解析更新

[输入构造](pooled_source.py) · [类内与全局协方差](pooled_edit.py) · [对照更新](contrast_edit.py) · [开发选择](pooled_choice.json) · [对照选择](contrast_choice.json) · [分块撤回复核](test_pooled_edit.py)

[前次试验](WIDE_RESULTS.md)中，C 每类有十个标注且 BP 优势明显，A、B 的模拟反馈则只确认了部分标签。为把支持数从题目来源中分离，这次同一套参数依次接受每类 2、5、10 条公开标注。先提交方案、配置和源代码，再计算新评测向量。前次评测请求不进入本次对比。

## 输入

* C 使用前次固定版本 [BANKING77](WIDE_PLAN.md)。保留原十条每类的 770 条作为候选示范，只从其他 9,233 条官方训练题取评测行。官方测试题已经使用，此轮不打分。此次候选示范相关结果已经见过，属于更换评测请求的复核。
* D 使用 [Sonos 归档的 Snips 七意图数据](https://github.com/sonos/nlu-benchmark/tree/b86ac7f1577868c42158d0dec77db50956046696/2017-06-custom-intent-engines)，[CC0 1.0](https://github.com/sonos/nlu-benchmark/blob/b86ac7f1577868c42158d0dec77db50956046696/LICENSE)。只读各类 300 条训练及 100 条验证，不读完整大训练集或其他模型记录。按原顺序拼接各片文本，不输入槽位名。意图名按大小写断词。各类用固定摘要顺序取 10 条组成示范池，全部 700 条验证题作为评测行。未在 D 搜索配置。
* 资料引用为 Alice Coucke, Alaa Saade, Adrien Ball, Théodore Bluche, Alexandre Caulier, David Leroy, Clément Doumouro, Thibault Gisselbrecht, Francesco Caltagirone, Thibaut Lavril, Maël Primet and Joseph Dureau. 2018. [Snips Voice Platform: an embedded Spoken Language Understanding system for private-by-design voice interfaces](https://arxiv.org/abs/1805.10190). Privacy in Machine Learning and Artificial Intelligence, ICML 2018 workshop.
* 每个支持数按示范池内同类顺序嵌套取前缀。用本档实际示范的原始 E5 均值做中心，在同一个中心下把所有向量单位化。无额外未标注先验。另报剔除规范化后文字出现在 A、B、C 的示范和原测试、D 的训练及另一任务评测行的结果。批内重复数量单列。两项只是公开短意图分类，不是在线用户或自主生成测试。

## 计算

U 为单位示范矩阵，Y 为独热标签，P 为动作名方向。每个 Cell 只需提供 G = UᵀU、H = YᵀU 和各类数量 n。加和后取 S = G − Hᵀ diag(1/max(n,1)) H。这是以各类自身均值为中心的散布矩阵，由展开各类平方和得到。先在每个 Cell 内中心化再相加会漏掉分片间均值偏差。对每类以 h 表示 H 行向量加 β 倍相应名称方向。求解最小化 wᵀ(S+λI)w/2 − hw 的严格凸二次式，得到 (S+λI)⁻¹hᵀ，再归一化以比较方向。这样对类内变化大的方向降权，保留类间差异。另用 S = G 消融。

这些矩阵可加可减，但前提是同一编码器、坐标原点、类别顺序和真实子集。若撤回改变了中心，必须从剩余示范重新编码或重算坐标。只减一个分块无法证明彻底遗忘。没有保护私人向量的承诺，也没有把聚合统计视作真实授权。

对照单独求解 R = Y − softmax(t UPᵀ)，得到残差方向 (1+λ)RᵀU(G+λI)⁻¹，再加 αP。各算法各搜索 48 项，同[先前选择](wide_choice.json)统一按 A3、B3 开发正确率之和以及相同的次序规则选定。A3 和 B3 分别单独调节时主方案正确数为 334、2621。统一参数为类内、λ=1、β=0.5，正确数为 334、2598。残差对照选中 t=0、λ=0.5、α=1，正确数为 300、2408。对照二次编辑和 BP 沿用前轮相同选法，分别为 0.5、0.5、0 及 0、16、16。

## 检验

六个任务与支持数组合每个都要在全量和去重请求中胜 BP，按意图聚类的单侧符号尾概率均不大于 1/120，并且总正确数不低于名称先验、纯线性固定中心和前轮二次编辑。去重与全量取交集。条件相同可同时报告它们的联合通过率。D 只有 7 个意图，此阈值要求 7 胜 0 负。可比性依赖意图符号独立等假设，不能外推到其他标签系统或解释为整个研究的错误率界。另报两种消融和残差对照，不允许结果出来后换主候选。

每组把示范按位置轮流分到四个模拟单元，同一固定坐标下检查合并、撤去一块和批量重算相符。单线程从读出输入开始，两次预热、交替 31 次计时，比较中位拟合和拟合加前 256 行预测，沿用原速度条件。中心化、编码、网络、收集及选参不计入。只有质量通过且两项中位数均下降才报告加速。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
python3 -B -m unittest test_pooled_edit
python3 -B contrast_edit.py "$dev" feedback_frozen.json wide_choice.json | cmp - contrast_choice.json
python3 -B pooled_edit.py "$dev" feedback_frozen.json wide_choice.json | cmp - pooled_choice.json
python3 -B pooled_source.py "$archive" "$clinc" "$bank" "$snips" "$e5" "$new_folder"
~~~
