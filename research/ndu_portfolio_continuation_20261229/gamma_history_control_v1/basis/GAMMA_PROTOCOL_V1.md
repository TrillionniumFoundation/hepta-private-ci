# gamma-phase-belief-v1 冻结协议

在首次候选/面板运行前写入。修改算法或阈值须新版本并保留失败原件。
目标是有限连续时间 Gamma 参数不确定性及截断外包，不是收益排名或权重学习。

## 固定规格

- Gamma shape=2、rate=2 秒；段内 r 恒定；初相位均匀且与 r 独立。
- 时间外生；每轨迹 12 个单传感器离散 ±1 观测；发射给定相位后独立且不含 r。
- weights_source.json 逐字节等于原 authored_weights.json，SHA256 为 e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b。
- 三路传感器顺序 coarse、medium、precise。第 c 条轨迹、第 j 次观测的间隔为 ticks[(j+c)%3]/8 秒，ticks=(1,2,4)；传感器为 sensors[(j+c)%3]，索引从 0 起。
- 六条 sign string 依次为 ++++++++++++、------------、+-+-+-+-+-+-、++++----++++、+++++++++---、+-++--+--++-。
- 主上限 M=256；末尾分别 forecast 2/8 秒、8/8 秒。
- 无随机 seed、标签抽样、先验拟合、阈值调优、外部模型或 GPU。
- Python 不导入 __future__；不改旧 Phase 源码、协议或结果。

## 独立对照

1. 候选用 F64 outward 正项 NB 递推，区分累计首次越界 C 与当前遗漏 evidence D。
2. Fraction oracle 独立用直接 binomial/幂公式，不能调用候选 transition/NB/tail。
3. Fraction 检查 c=0,2,3，M=4,12,24；逐次观测和末尾 2/8 秒 forecast。
4. Fraction 用精确 1-有限 PMF 和计算新越界量；它无浮点消去问题。
5. 一维 Gamma 积分不使用 NB 混合；固定 r 时用 SciPy expm 的 4×4 generator。
6. 六轨迹都积分 r in [0,32]，同时给 evidence 与两个 forecast 的正类 joint mass。
7. 积分外尾记为 exp(-64)*(1+64)：离散 likelihood/事件概率均不超过 1。
8. quad_vec epsabs=1e-18、epsrel=1e-11；自带误差是估计，不称严格积分界。

## 验收门分别判定

- 所有候选界非负、有限、有序；保留 evidence 下界正。
- Fraction 中间权重逐项被外包；C 精确值在 C 区间内；D 精确递推下/上界分别被向外覆盖。
- C 两界不减；D 不要求单调；forecast 不修改原状态。
- Fraction 每次预测满足保留 evidence 加新越界量精确守恒。
- 所有积分概率到候选区间的距离 <= max(1e-9,8*(quad_error+prior_integral_tail)/evidence)。
- M=256 完整概率宽度 <=1e-7；失败不改 M/阈值重报同版本通过。
- 小 M 只报告宽度，不套用 M=256 的宽度门。
- 分开记录数学截断预算、Fraction 有限模型检查、F64 外包资格与积分近似。

## 产物

model.py、oracles.py、qualify.py；原始 records_v1.jsonl、results_v1.json、state_bounds_v1.npz。
冻结清单记录理论、协议、发射、候选与 oracle SHA256；结果先落原件，报告另写。
失败写 gate=false；异常另写 failure_v1.json；不得覆盖失败原件再冒称首次运行。
本次只用 CPU，新增六条确定性轨迹，不计入历史 12000 条已知 rate 实验。
