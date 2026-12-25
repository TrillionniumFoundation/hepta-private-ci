# 一个连续时间参数的局部学习实验

[预案](ELIGIBILITY_PLAN.md) · [错误与修正](ROUNDING.md) · [CPU 和 CUDA 核对](eligibility_checks.json) · [整数误差](rounding.json) · [独立时间段评分](eligibility_scores.json) · [事后上限](time_family.json)

**结论分两层。** 对这个只有一个可调时间常数的低通模型，在线维护两个标量即可计算与完整时间反传相同的连续代理梯度。按这项梯度走一步，在本轮独立时间段的平均损失小于父代，仍高于直接用七档参数在 B 选择的结果。在多数来源，即使能预知未来，也无法只调整这一参数就超过全部强对照。

## 梯度什么时候可以局部计算

令 $u_t$ 为已量化后视作实数的输入，$x_1=u_1$，$a=\sigma(\eta)$，预测第 t 次观测时只能使用 $x_{t-1}$。若未来输入与参数无关，则

$$
x_t=a x_{t-1}+(1-a)u_t,\qquad
e_t=\partial_\eta x_t=a e_{t-1}+a(1-a)(x_{t-1}-u_t).
$$

每步在读取 $u_t$ 后累加 $(x_{t-1}-u_t)e_{t-1}$，再推进两份状态。归纳可得它等于所有半平方损失对同一冻结参数的全导数。反向参照以零终点开始，按逆序累加 $\lambda_t a(1-a)(x_{t-1}-u_t)$，然后更新 $\lambda_{t-1}=x_{t-1}-u_t+a\lambda_t$。二者在实数模型上相等。参数固定、一维状态、一步预测、无行动反馈是这里的前提。若学习期间不断改写参数，或数据依赖策略，不能沿用这一证明。

两种算法时间均线性于序列长度。只求给定参数的流式平均梯度时，前向资格迹每条流跨步保留 $x,e$ 和标量累计量。普通反向实现存储随时间增长的计算图，分段重算可改变内存与算力的平衡。实验还并行存储核对矩阵与反向参照，不能把局部递推的空间界说成整个实验进程的峰值。多参数耦合网络的一般前向敏感度矩阵可能很大。这里没有训练加速、全面替代反传或对取整函数求真梯度的结论。

### 三条独立的连续计算路径

CPU 上的前向、完整逆向与中心差分独立实现。[第二次 Colab T4](eligibility_device.json)只收到 A 段，对 10 个来源 × 961 个时间权重建立双精度 PyTorch 计算图并执行 `torch.autograd.grad`，收回 153,888 字节矩阵后释放资源。十个来源来自公开历史数据，数据时段与评分代码分离，不具备第三方盲评条件。

| 对比 | 9,610 组中最大绝对差 |
|---|---:|
| 前向资格迹与 CPU 全反传 | 4.17 × 10⁻¹⁷ 以下 |
| 前向资格迹与 GPU 自动微分 | 4.17 × 10⁻¹⁷ 以下 |
| 前向资格迹与中心差分 | 2.24 × 10⁻¹¹ 以下 |
| 两次取整 HIA 与连续梯度 | 1.15815 × 10⁻⁷ 以下 |
| 单次取整 HIA 与连续梯度 | 1.19105 × 10⁻⁷ 以下 |

仅保留最近一步导数项的截断参照有 1,632 个网格点的符号与完整计算不同。这些网格点共享十个来源，应按来源解读相关性。

### 保留失败并修复实现

初始方案在 [7d0c97b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7d0c97b324f4ee26917da1ea2e191e7991466564) 固定。A 上找到反例，于 [71bc90f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/71bc90fc5b2fb4332eec373f73c742cd94891581) 记录初始选择与新推导，随后在 [be828be](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/be828be879d64d976240fbddc3f71b641aaec5ac) 冻结修复和计算结果，最后才运行 C。

486,266 个逐步状态中，旧资格迹界有 16,938 个违反项。第一次出现在 CO2，m=32，t=8（从零计）。修正后的双取整界和新的[单次取整 HIA 核](eligibility_q24.hepta)均满足逐步检查。后者还逐项检查了 47,089 个边界组合和 7 个非法输入。可确定方向的参数组合由 9,603 个增至 9,604 个，其他点按界拒绝判向。调用从每步三次下降到两次。单次取整的理论误差界更紧，但平均梯度的最大实测偏差略大。两项事实可以同时成立。

### 一次更新是否值得

A 的初始 m=768。双取整、单取整、CPU 完整反向三者在 10 个来源提案相同，B 都采用 7 次、保留 3 次。C 共 393 个未来时点。相对父代 6 个来源改善，3 个持平，1 个恶化。原判据要求逐来源同时超过父代、七档 B 选和上一值，结果 **0/10**。

| 方法 | 十来源等权归一化半平方损失，越小越好 |
|---|---:|
| 上一值 | 0.176619725 |
| 冻结父代 | 0.123124764 |
| 局部资格迹或完整反传 | 0.117369311 |
| 只保留最近一步导数 | 0.116352654 |
| B 上直接选择七档之一 | **0.105807661** |

截断参照在 lh 上保持父代，避开一次恶化，其余来源 C 的实际决策和完整梯度一致。导数更精确与样本外改进是两个不同目标。

## 为什么继续增大同一参数的搜索量帮助有限

在 C 已可见后，逐一枚举 961 个整数 m。对每个来源，把父代、B 选和上一值中的最小损失定为门槛。只有 Nile、UKgas、discoveries 可以严格超过，分别有 94、15、286 个可行参数。其余七项无解。该结论限定为整段使用一个固定时间常数，无法排除动态控制、改变预测形式或逐时混合。

另作一个事后机制对照。若 $z_t=z_{t-1}+w_t$ 且 $u_t=z_t+\epsilon_t$，两类噪声相互独立且各自为零均值白噪声，方差分别为 $Q_w,R$，稳态一步误差方差为

$$
V(a)=\frac{Q_w}{1-a^2}+\frac{2R}{1+a}.
$$

这是把状态误差 $x_t-z_t$ 的递推方差求和，再加下一步新噪声得到的。内点最优参数满足 $aQ_w=R(1-a)^2$。增量的二阶矩及一阶滞后交叉矩分别为 $Q_w+2R,-R$。用 A 的样本矩将 $R$ 裁在 $[0,\hat c_0/2]$，再定 $Q_w=\hat c_0-2R$。以有理数比较网格中点求最近的 m，B 未改善则保持。得到 **0.112202792**，优于这次单步梯度，仍落后于直接 B 选。报告为回顾分析。真实趋势、季节项和相关噪声会破坏该模型假设。

## 复算

沿用[构建说明](REPRODUCE.md)中的 `work` 和 `lab` 变量。取 [固定镜像](https://github.com/vincentarelbundock/Rdatasets/tree/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/csv/datasets) 的十个文件。镜像把 Mauna Loa 的 co2 历史序列保存为大写 CO2.csv，头部为 rownames,time,value，日期从 1959 至 1997。与 timeSeriesDataSets/co2_ts.csv 是同一 Git 对象，未替换数据来源。

```sh
git clone --filter=blob:none --no-checkout https://github.com/vincentarelbundock/Rdatasets.git "$work/Rdatasets"
git -C "$work/Rdatasets" checkout 1dcc2bf5f955cc1224a3e1307256e1fe86b68dae -- \
  csv/datasets/LakeHuron.csv csv/datasets/lynx.csv csv/datasets/Nile.csv \
  csv/datasets/UKgas.csv csv/datasets/USAccDeaths.csv csv/datasets/WWWusage.csv \
  csv/datasets/austres.csv csv/datasets/discoveries.csv csv/datasets/lh.csv csv/datasets/CO2.csv
rdata="$work/Rdatasets/csv/datasets"
python3 -B "$lab/replay_eligibility.py" "$work/Hepta" "$rdata" "$work/eligibility"
python3 -B "$lab/time_family.py" "$rdata" "$work/eligibility/temporal.so" > "$work/family.json"
cmp "$work/family.json" "$lab/time_family.json"
```

带 CUDA 的机器可给复算命令追加 `--run-cuda` 并换空目录。也可传 `--cuda-output` 加原执行生成的 derivatives.npy。缺少这两项时明确跳过 GPU 核验。原二进制输出未入库，重建脚本只拼接 A 段，生成源码的摘要须与 [输入锁](eligibility_sources.json) 相符。
