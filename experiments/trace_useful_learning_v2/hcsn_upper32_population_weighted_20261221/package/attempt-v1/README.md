# 全 round 0：人口加权与带符号传播，只读冻结稿

本目录在分析执行前冻结。原生观测已经由另一唯一任务完成；本分析尚未启动，不再调用任何 native forward/law。

- [PROTOCOL.md](PROTOCOL.md)：固定全部8候选×32样本，区分路径后验 forcing/有序符号重构和 reference-only residual majorant。
- [analyze_population_v1.py](analyze_population_v1.py)：具体完整程序；read-only 输入、create-only 输出；逐候选保存完整 signed reconstruction、三种界和逐步指标。
- [FREEZE.json](FREEZE.json)：源码与全部实际输入 pins。

输出最多8份 candidate NPZ、1份 reference coefficients，以及完整逐例/汇总/检查/成本记录。不复制原生57MB人口。实际新增工作预计419,840次48维分析转移作用、92,160组B3系数、245,760个majorant cell update；训练、native law、模型调用、target、regression、CE均为0。固定32行head/softmax另计。

本分析的 ν 是 binary64 分析算子的可观测残差，不能替代 root 在固定sample0上独立做的精确有理数检查。后者的 `sum ||ν||` 严格界对应其已定义的 e−s；也不是完整 feedback 或 CE 保证。两者证据范围分别保留。

唯一启动命令：`python3 analyze_population_v1.py --run-frozen-once`。须在冻结稿独立审阅后执行，现有 `execution-v1` 会拒绝再次开始。
