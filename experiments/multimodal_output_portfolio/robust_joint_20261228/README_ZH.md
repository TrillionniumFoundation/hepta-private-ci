# C2 / C2b：联合经验律的不确定性、风险代价与部署准入

本目录接续 native_joint_20261223；源码审计基线为 dcf21de7635ae7f295f87748bee040bc49f62bd5。
所有数值实验均为显式有限支持的合成数据。ROG 与 HeptaRuntime Colab 已实际执行，源码身份和结果分别保留。
本增量不把未知自然输出支持、一般 NDU 或全模态基础模型训练标记为闭合。

## 数学和代码交付

| 内容 | 范围与文件 |
|---|---|
| C2 anytime TV 置信集合 | 固定完整有限联合支持，可预测自适应访问；THEORY_ZH.md、robust_joint.py |
| TV 球精确实数 entropic 极值 | 支持包含零次观察的合法坏原子；80 个随机问题、上下两方向与独立 SciPy LP oracle 核验 |
| C2b Beta-mixture 置信序列 | 严格两个预先声明的联合原子；MIXTURE_THEORY_ZH.md、binary_mixture.py |
| 固定风险阈值与信息量 | risk_threshold.py、risk_threshold_results.json；C2b 文档第 6 节给出证明 |
| actor 训练与净效用准入 | TRAINING_AND_ADMISSION_ZH.md；固定 kernel 内全 law 事件支持数据依赖候选 |
| 可证伪实验 | experiment.py、mixture_experiment.py；保留稳健方法机会成本与实际覆盖失败 |

C2 对同一完整 law 的事件覆盖所有 continuation，因此可以处理同数据训练的 continuation。
这不允许改变 generator 后继续沿用旧条件 law。C2b 是更窄 profile，不作为一般多原子实现。
两套置信集合分别使用其名义预算；未经联合预算安排，不能相交或选择后宣称仍有原来的覆盖率。
两个核心原语合计约 230 行，不依赖训练框架。

## 实际 Colab 结果

主要结果为 results_colab.json 和 mixture_results_colab.json。
c2_results_qualification.json / c2b_results_qualification.json 记录冻结源 SHA、runner SHA 及真实命令退出码；
c2_results_tests.log / c2b_results_tests.log 保留 5 项和 4 项测试全部通过的日志。
冻结 runner 中重复嵌入的源码没有再复制进本目录。

C2 的 256 条序列、每条 2048 次自适应 row 访问中，观察到 0 条覆盖失败序列。
C2b 的 256 条序列、每条 4096 次访问中，观察到 1 条覆盖失败序列。
alpha=.05 是每条序列全 row/全时刻的失败预算，不是所有模拟重复合并后的 .05；
有限模拟既不证明也不否定相应概率定理。

下表来自同数据的 C2b 比较，payoff=(-8,1.5)、eta=1、SAFE=.4：

| n | 真坏概率 | 经验策略 root CE | TV root CE | mixture root CE |
|---:|---:|---:|---:|---:|
| 256 | .0005 | -.455517 | .4 | .4 |
| 65536 | 0 | 1.5 | .4 | 1.5 |
| 262144 | .0001 | .648267 | .4 | .402175 |
| 1048576 | .0001 | .651614 | .4 | .525767 |

TV 在 C2 的 15 个条件中全部选择 SAFE：真坏概率零时损失 1.1；真坏概率 .0001 时损失 .251614。
mixture 在部分大样本条件减少了这种保守代价，仍非一致优于经验策略。
每个点有 512 次训练计数重复；root CE 是训练策略经验混合与真实 outcome law 的 entropic 聚合。
它不同于平均 conditional regret，也没有精确积分所有可能训练数据。
训练计数直接按 binomial 充分统计量抽样，没有实际执行数百万次生成推理。

![已回收 Colab 二原子实验的 root CE](rare_event_root_ce.png)

rare_event_root_ce.png 和 rare_event_root_ce.svg 由 plot_results.py 从未改动的 Colab 结果生成。
图中只展示 p=0、.0001、.0005 三个条件；完整五个概率条件在结果 JSON 内。
图是合成风险权衡诊断，不是自然多模态质量或速度基准。

## 阈值解释：风险模型本身需要信息

本例效用切换概率 p*=.00015002672406597608。
在固定 n 次观察后，如果规则在全 good 样本上必定继续，且要求对每个 p>p* 的误选率均不超过 .05，
必要整数样本数为 19967。该结果不适用于任意随机选择或任意停止规则。

当前 M=1、Beta(.5,.5) all-time mixture 在零坏样本路径上首次继续的 n 为 60472。
n=60471 的 lower CE=.3999917478，n=60472 时为 .4000021712。
独立求和恒等式核验了 lgamma 边界；这些 F64 计算没有有向舍入保证。
二者约 3.0286 倍的差距包含具体 mixture 构造的保守性，不是已证明的 anytime 最优代价。

## 跨环境复现身份

results_rog.json 与 mixture_results_rog.json 是 ROG 原始结果。
cloud_comparison_v2.json 对 ROG 与 Colab 做逐字段比较：除 runtime 和 elapsed_seconds，科学字段全部相同。
比较文件记录的原工作目录名字 mixture_results.json 对应本目录的 mixture_results_rog.json；内容 SHA 不变。
v2 保留原 JSON 文件字符串，避免 JavaScript 数字规范化造成 0.0 与 0 的传输伪差异。
运行环境和耗时保留各自记录，不据此宣称性能加速。

ARTIFACTS_SHA256.json 是本目录显式交付白名单及大小/哈希；不把旧本地草稿、缓存或嵌入式 runner 包含在内。
原始 Colab 首次 argv 入口故障与后续成功的调度回执由本轮仓库审计报告独立保留，不重记为一次成功运行。

## 复现命令

需要 Python 3、NumPy、SciPy；重画图还需 Matplotlib。

    python -m unittest -v test_robust_joint.py test_binary_mixture.py
    python experiment.py --output results_reproduced.json
    python mixture_experiment.py
    python risk_threshold.py
    python plot_results.py

mixture_experiment.py 输出 mixture_results.json，不覆盖保留的 Colab/ROG 参考结果。
risk_threshold.py 会重算 risk_threshold_results.json；plot_results.py 重画 PNG/SVG。
重算后文件时间或绘图元数据可能变化，应另存复现身份，不冒充原回执字节未变。

## 能力边界

完整支持和固定条件 kernel 都是外部假设，版本字段不是其证明。
观察到支持越界、模型/decoder/量化器/状态抽象变化、静默漂移、选择性保留样本或不充分状态时，
必须停止沿用旧置信区间，开始合格新 epoch 或另证可复用的参数统一覆盖。
固定生成世界内的 actor 路由学习与改变生成 law 的 theta 更新必须区分。

本目录未将 Python 参考值自动写成 native population_error_bound。
未知尾部、连续自然输出、HCSN 边界敏感度、自然 decoder、端到端 law-changing 训练、
HIA 数值后端和生产 owner 各需要自己的证据。
