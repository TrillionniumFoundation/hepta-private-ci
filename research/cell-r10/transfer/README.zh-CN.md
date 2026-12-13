# 从预算分配追到工具质量

## 结论

全调用、相同候选集下，以新打分器替换旧打分器，WikiQA 由 51/296 到 64/296，InsuranceQA 由 420/1997 到 485/1997。按文章或险种做 10,000 次成组重采样，百分点差的单项 95% 区间分别为 [1.01,7.80] 和 [1.27,4.41]。险种簇数很小，这两个区间仅作描述。支付相同次数时，两个新任务的正收益主要来自执行工具。训练出的三叶购买树仍未胜出。

| 验证组 | 策略 | 调用 | 命中 | 扣费后 |
|---|---|---:|---:|---:|
| WikiQA | 旧工具全用 | 296 | 51 | 45.08 |
| | 新工具全用 | 296 | 64 | 58.08 |
| | 新工具，训练单阈值 | 174 | 62 | 58.52 |
| | 新工具，7 特征收益树 | 131 | 60 | 57.38 |
| InsuranceQA | 旧工具全用 | 1,997 | 420 | 380.06 |
| | 新工具全用 | 1,997 | 485 | 445.06 |
| | 新工具，训练单阈值 | 1,843 | 484 | 447.14 |
| | 新工具，7 特征收益树 | 1,732 | 469 | 434.36 |

单阈值购买与全调用的费用盈亏平衡点为 2/122 和 1/154 次命中等价量。取单价 0.02，单阈值净多 0.44 和 2.08。对应的成组 95% 区间都含零，且原方案主比较是收益树。推荐保留新打分器和可替换控制，不能将最佳次要对照事后升级为确认性成功。

## 两轮口径

1. protocol.md 先固定，再看公开 test 的可答子集。候选内无正例的数量分别为 390、677、180。第三组再去掉 18 个单候选问题，只做路径弱信号。same 相对 gap 在三组的命中差均为 0。森林只在先前的 SQuAD 训练批拟合，二进制节点在 ../rank。scores.csv 给出全体政策及相对主方法的区间。每批只交换已有参考名额，原基线无须知道未来请求数。此轮是反事实轨迹，不将筛出“可答”的真值权限提供给部署控制器。
2. adapt.md 是在首轮之后固定的工具替换实验。以官方 train 内哈希拆分，前段训练 90 棵提升树，后段训练购买规则。test 用作开发，独立验证在 WikiQA dev 和 InsuranceQA valid，弃掉与 train 和 test 规整后同文的三条保险题。保留无正例题并收取全部调用费用，只给前 32 候选重排。每个请求均可见廉价词项相似度、前几位间距和长度。付费候选的 16 个特征见 training.py。两个域各自训练和建索引，验证考察域内迁移。不能据此主张同一权重零样本跨域。
3. execute.py 仅在真实购买之后才提取候选字符与匹配特征。索引、离线训练和编译在计时区间之外。HIA v8 原生函数处理单阈值及 90 棵树的内部比较，C 宿主保存树结构和双精度叶值。对 66,733 个验证候选逐项对照原模型，最大 logit 偏差为零。PocketFlow 实例执行带条件分支的同预算、全调用、旧分差、收益树四种工具调用图。全部按正逆两个顺序运行。相同策略的答案摘要一致。lazy.csv 按每次独立运行列出中位、p95、p99 和每题失败。错误包括无正例的请求。policy 相同且付费工具共享，只能推断调度一致。没有外部商用模型和自由规划循环。

## 复跑

Linux x86-64、Python 3、NumPy、SciPy、scikit-learn 1.8.0、cc 和 GNU ld。请在隔离副本运行，输出会写回本目录。脚本 data.py 中固定上游 Git 版本，数据无须上传，先核验内容再开始训练。InsuranceQA 仅作研究，原始文本没有随仓库再分发。引用 Feng、Xiang、Glass、Wang 和 Zhou 的 *Applying Deep Learning to Answer Selection: A Study and An Open Task*，以及 Yang、Yih 和 Meek 的 [WikiQA](https://aclanthology.org/D15-1237/)。路径标注见 [CodeSearchNet](https://github.com/github/CodeSearchNet/tree/106e827405c968597da938f6b373d30183918869)，调度库见 [PocketFlow](https://github.com/The-Pocket/PocketFlow/tree/f74d023f93607b8c3268133339a5e532a949898c)。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
D=$(mktemp -d)
python -B data.py "$D" fetch
python -B data.py "$D" test wiki code ins
python -B evaluate.py
python -B training.py "$D" wiki-train wiki-test ins-test ins-train
python -B learn.py "$D" test wiki ins
python -B training.py "$D" wiki-dev ins-valid
python -B learn.py "$D" validation wiki ins
python -B execute.py "$D"
python -B report.py
```

已有匿名验证数据时，直接运行 evaluate.py 和 report.py 即可重算第一轮路由和第二轮组间差值。utility.csv 每行是每个控制器每题的净分乘以 50，故 49 表示支付一次并命中。固定阈值 87556 与 122846 由训练分割最大化配对净分得到，等分取最少调用。
