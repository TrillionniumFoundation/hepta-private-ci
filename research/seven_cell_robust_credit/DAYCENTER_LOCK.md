# 使用未来目标前核对分组权重

[方案](DAYCENTER_PLAN.md) · [两机共同的策略及全部评价](daycenter_lock.json) · [ROG 资源记录](daycenter_ab_rog.json) · [Pocket4 资源记录](daycenter_ab_pocket4.json)

两个起点共 24 个年度的所有记录，两个主机各做四轮配对运行，输出 50010 字节完全相同，SHA-256 为 `6bd89cf40936c438d8d16a3e215ef187557d61c692fb2f123e3ddf4a3117a9b7`。每次包含全部十二年的搜索，每一规则在 gap 和 auto 起点分别用了 248384、256280 次原生调用。下列变化数是 48 个工作日和周末小时组中，有多少最终 W 与 E 不同。

|年|gap 起点 E|H 十次重选|变化数|auto 起点 E|H 十次重选|变化数|
|---|---|---|---:|---|---|---:|
|2016|half|half×10|0|half|half×10|0|
|2017|gap|gap×10|0|quarter|gap×5、quarter×5|48|
|2018|gap|quarter×3、eighth×7|48|eighth|quarter×3、eighth×7|48|
|2019|half|quarter×3、half×7|48|auto|quarter×3、half×7|48|
|2020|eighth|eighth×4、quarter×6|48|auto|auto×10|0|
|2021|quarter|quarter×10|0|quarter|quarter×10|0|
|2022|half|half×9、eighth×1|48|quarter|half×9、eighth×1|48|
|2023|eighth|eighth×10|0|quarter|quarter×6、eighth×4|48|
|2024|half|half×10|0|half|half×10|0|

后九年 gap 起点共 664 个 B 块调用，含重复 184008 次标签评价、920040 单位模拟刷新费。auto 起点依次为 672、186264、931320。W 完全相同意味着固定清单和排序规则下决策逐项相同。改变 W 不保证改变决策。两个起点的严格胜年数至多为 4、5，均达不到预设七年。继续记录原来的评分和额外的固定候选比较。
