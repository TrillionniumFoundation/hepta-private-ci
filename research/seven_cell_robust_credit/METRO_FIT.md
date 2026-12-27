# 纽约五站的拟合与行动程序冻结

[方案](METRO_PLAN.md) · [100 份原始响应摘要](metro_ab.json) · [五十个模型与逐年选择](metro_fitted.json) · [独立重建](metro_review.py) · [核对](metro_review.json) · [模拟输入结果](metro_dry.json)

**还未请求 C 计数。** 所有 A、B 通过。两台主机分别下载和解析，100 个文件合计 1,156,337 行，状态 0 和 4 分别有 1,147,055 和 9,282 行。比完整刻度网格缺 11,503 个 15 分钟窗口，没有重复刻度。共有 289,074 个完整小时、271,635 个缓存及当前值都有效的任务，269,189 项两端全为原始状态。五站各十年。原选择有 25 个站年八个槽均关闭。C 时共享额度按各日各站原选择加总，遇到空站按登记处理。

B 的训练位置共 138,549 个。按各自 B 拟合 50 个提升回归器。两个 GEPA 0.1.4 起点均按全年训练日历搜索。以 M8 开始的十年都返回 M8。以 R 开始时，2018、2020、2022、2023 返回 R，2016、2021、2025 返回 T，其余返回 M8。对照结果相同的年份不能算 R 严格获胜。按[决定程序](metro_apply.py)逐行计算各方法的 C 读取位置并承诺完整摘要之后，才允许[评分](metro_grade.py)。

| B 上的计量 | 评价段次 | 计分位置 | 计入的模拟读取 | ROG 墙钟 / CPU 毫秒 | Pocket4 墙钟 / CPU 毫秒 |
|---|---:|---:|---:|---:|---:|
| M8 起点 | 656 | 901,233 | 146,058 | 70.72 / 70.73 | 85.93 / 85.94 |
| R 起点 | 732 | 1,008,219 | 161,706 | 78.19 / 78.18 | 93.00 / 92.98 |

两路使用已计算好的候选位置，只重算每段的损失。共享候选准备按两机顺序分别约 1,281、1,463 毫秒。解析、缓存和先验统计约 5,940、7,207 毫秒，拟合提升树和核对训练输出约 2,321、2,849 毫秒。[ROG](metro_train_rog.json)与[Pocket4](metro_train_pocket.json)分别保留每个计时区间的墙钟和进程 CPU 纳秒。独立重建采用完整刻度网格，重算槽、位置、每个模型训练预测、段损失、候选顺序、接受记录和计费。模型重训仍用同一版本的 scikit-learn。模拟数据复核含零额度、满额和缺站。

~~~bash
set -euo pipefail
python3 -B -S metro_source.py test | cmp - metro_source_test.json
python3 -B metro_dry.py "$HOUR_NATIVE" "$GEPA" | cmp - metro_dry.json
python3 -B -S metro_source.py "$AB" AB | cmp - metro_ab.json
python3 -B metro_fit.py "$AB" "$HOUR_NATIVE" "$GEPA" "$NEW/train" | cmp - metro_fitted.json
python3 -B metro_review.py "$AB" | cmp - metro_review.json
~~~

使用冻结的依赖版本和上次的 HIA 编译方法。读取 C 要等本次冻结文件远端回读一致。训练和评分进程使用同一操作者和文件系统，不能据此声称第三方隔离。
