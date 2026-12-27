# 留出整个来源来学习何时调用

[预案](NESTED_PLAN.md) · [训练和回放](nested_fit.py) · [核心](nested.py) · [冻结](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5eb78f3fba97054294a75c4df87db31046f33fab) · [计时](nested_fit_ns.json) · [验收](nested_eval.py) · [结果](nested_eval.json)

继续用[固定组合模型](STACK.md)，只调一个调用门槛。8,034 段训练中每次留出一个完整来源，其他七个来源分别用其余六端产生第二层输入。留出的来源用七端的第一层统计和第二层解，计算正确前缀上非空动作最高分减空动作分。选择在全部折上保留最多完整对话的一个共同门槛，其求法是[区间交集](THRESHOLD.md)的单参数版本。逐折回送自己的动作核对可达。第一折重现上次删掉 0 的重建参数。所有原始分数和动作都先独立核对。未用 dev，旧 test 只作开发比较。

|惩罚|训练所选门槛|折内全对 / 8034|测试全对 / 1004|真调用 / 2694|误发 / 3971|逐位 / 6665|
|---|---:|---:|---:|---:|---:|---:|
|8 主法|−0.295127|1809|196|1435|555|4851|
|1|−0.299428|1845|197|1439|566|4844|
|64|−0.243610|1770|194|1415|502|4884|
|8，错误捷径|−0.284912|1805|195|1431|546|4856|

主法相对不调门槛多 8 段，真调用多 118，误发多 213，逐位少 95。与八遍 BP 的联合验收仍然失败。若仅减去留出来源自己的第二层方程，其他方程包含对该来源的依赖。八折读出最大元素差在 0.090 至 0.126 间。捷径仅作反例。

## 内部载荷

统计一次上行 2,366,000 B，折内第一层下行 42,523,520 B，第二层上行 77,620,032 B。这只是受信计算内部的模拟项，未计折内留出评分、最终拟合、网络、授权或审核。各折单独求解，没有跨端原始事件传输。即使消息都是汇总，同一接收者拿到这些留一和留二的结果也不能保证分不清其他各端的贡献。[公开端](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a57eb72b9c811b165c6eff633b5d5830f9f564fe/qualification/trajectory-useful-learning/cohort_release.md)用源集合单独检验此性质。本实验没有向设备下发这些统计。

沿用前面临时目录，先完成 stack.json。锁使用时间独立的确定性结果。随后检查[全部门槛](FRONTIER.md)。

~~~sh
python -B -m unittest action_transfer.test_nested
python -B -m action_transfer.nested_fit
python -B -m action_transfer.nested_eval ea8dd9ef725e7bdeca43892d6e04e68d6a885dc9c2c7feef558e8b08c990bd4b
~~~
