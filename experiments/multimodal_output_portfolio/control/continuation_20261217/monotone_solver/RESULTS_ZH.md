# 有限行单调参考器：首次本地验证结果

两个 API 与验证器合计 432 行。唯一实际命令 `python3 -I -B verify_finite_monotone.py` 已完成，退出码 0。
工作目录为本文件所在 monotone_solver；源码、完整命令和真实返回分别保存于 SOURCE_MANIFEST.json、COMMAND.txt、EXECUTION_RECEIPT.json。
SOURCE_MANIFEST.json 是运行前冻结记录，其中 run_already_executed=false 描述冻结时点，不是当前运行状态。

## 实际结果

6 组全部通过；18 次成功 backup 求值和 43 个指定异常原因全部保留。
完整 run_01/verification.json 为 29,409 B，SHA256 b37785c3498758d5d09e6a3c7b4eb10a76a47bbb00c1c01e4a13a8ab2f995d3a。
源码前后哈希完全相同，规范仍为 df91464393bbbe3b173a7a5a8552f408ea32b26f532b5462e5b81a32aa354081。

| 检查 | 实际观测 | 可以支持的结论 |
| --- | --- | --- |
| 负权 Euler 反例 | 旧值精确 −1/2；新值 0.017986209962091555 | 该有限行的新正倾斜保持正性，且没有冒称等于原 Euler |
| 平移、保序、敏感度 | 全部固定解析比较通过 | 固定有限案例与声明公式相符；非零 a 的平移为 t/κ |
| 小 eta | eta=10^-12 的对称两点案例通过 | expm1/log1p 路径避免该案例的基准抵消 |
| 同时组合与彩票 | 同时组合 0；彩票 −0.4337808304830272 | 反相关同时对冲与随机选一个输出不同 |
| 有限面片与完整对偶 | 两面片 −0.6067761335170362；加入 0 面片 −0.5 | 同 g(z)=abs(z) 的精确有限表示仍可能给不同有限步值 |
| 零概率与拒绝 | 位置保留；43 个拒绝全部命中指定原因 | 未静默丢弃正概率下溢，未归一化不合法输入 |

固定 absolute/relative 容差均为 2e−13，只有上述解析案例使用；不是全域 F64 精度保证。
本轮没有泛化 Fenchel 搜索、连续 Gaussian 积分、真实生成或采样。

## 资源原件

Python 3.12.16；本地单个 stdlib Python 进程，无子进程、模型 import、训练、RNG、网络、H 或 Git。
实际 self user CPU 0.241911 秒，system CPU 0.086078 秒，合计 0.327989 秒。
从 verifier main 开始到报告发布前的 wall 为 0.2211975860000166 秒；tool 的进程 wall 为 0.625243588 秒。
CPU 是进程生命周期 RUSAGE_SELF，包括 main 之前的解释器启动，因此不能将两种 wall 混成同一测量区间。
Linux ru_maxrss 换算为 14,155,776 B。实际 CPU RLIMIT 5/6 秒、AS 268,435,456 B、CORE 0。
AS 限额不冒称 RSS/cgroup 限额；进程内 alarm 不冒称硬实时操作系统返回。

## 当前实现仍未解决的范围

所有求值输出保留 accepted=false、rigorous_interval=false、operator_error_bound=null。
提供的是有限行/有限目标的浮点参考值和近似敏感权重，没有对真实 law、统计、连续化或舍入误差给统一数值上界。
若浮点选择的面片不是真实活动面片，q/κ 只是该分支的导数近似；成为真实 max 的次梯度须另有活动性依据。
概率域刻意要求输入机器字的有理和恰为 1；不把 `[0.1,0.9]` 或 count/N 的随意 float 转换当作原精确 law。
生产 joint rows 的 owner、continuation、真实 innovation、clock、STOP/decoder、budget 与费用合同仍由外部提供。
本轮没有接入旧风险中性表、实际 actor、策略训练或生产权重编辑，也不证明任何自然任务收益。
