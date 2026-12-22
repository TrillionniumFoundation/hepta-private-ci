# 完整策略改进与局部权重编辑

[THEORY.md](THEORY.md) 给出固定有限图上的真实父策略优势恒等式、两种改进条件、量化 margin 和明确的优化目标。一个3状态精确反例说明：每个状态的最优 C-gap 均不增（其中两个严格下降），完整策略仍可从9/10降到1/100；逐状态不退化约束也可能拒绝能整体改善1/10的协同更新。

这项推导接续真实 head196 负结果及保存 regret 分解，用于下一版 continuation/readout 目标设计。它没有产生或安装新 Hepta 策略。数学例子的12策略穷举与原305世界分开计数。

运行：

```sh
python3 verify.py --output /absolute/new/output_directory
```

输出目录必须不存在。RESULTS.json 保存 exact fractions 和有限检查数；拒绝使用显式异常，不依赖可被 -O 禁用的 assert。范围是有限 DAG、固定合法动作与同一回报/转移语义。期望收益结论不自动提供 CVaR/NDU 或未见任务资格。
