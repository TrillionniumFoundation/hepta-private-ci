# 同一解析残差目标的降维优化：实测、负结果和适用边界

本研究接着上一份 [DeepAFL 对照](../deepafl_residual_20261205_f0372/README.md)推进一个具体计算问题：在不改变该残差子问题、模型、样本和正则化的条件下，能否少算无效的参数方向。它不是新的教师蒸馏效果实验，也没有推翻上一份同架构 BP 准确率更高的结果。

**结果：适合的矩阵尺寸下，完整解析 fit 得到等价预测，同时更快；小尺寸没有稳定收益，宽输出案例更慢。** 主实验 512 维配置的完整 fit 中位数比值为 2.16–2.21，1024 维为 2.78–2.92。追加四臂实验中，两边统一使用 Cholesky 头时，1024 维的比值仍为 2.864、3.055；12 组完整分区训练也复现原模型。这些是单线程 CPU、固定实现和数据上的观察，不是 BP 加速比。主实验与两个追加实验各自冻结并分别记录，不能混用它们的计时。

## 1. 算的仍是同一个问题

给定 \(F\in\mathbb R^{n\times r}\)、\(W\in\mathbb R^{d\times c}\)、残差 \(R\)，求解

\[
\min_\Omega\|R-F\Omega W\|_F^2+\gamma\|\Omega\|_F^2,\quad\gamma>0.
\]

若 \(W=U\Sigma V^\top\)，\(F^\top F=Q\operatorname{diag}(a)Q^\top\)，唯一最优解可写成

\[
\Omega^*=LU^\top,\qquad
L=Q\left[\frac{(Q^\top F^\top RV)\Sigma}{a\sigma^{2\top}+\gamma}\right].
\]

方括号表示逐元素除法。因为与 \(U\) 正交的更新分量只增加正则项，最优值为零。这给出 \(\operatorname{rank}\Omega^*\le\min(\operatorname{rank}F,\operatorname{rank}W)\)，省去读出侧的 \(d\times d\) eig。实际实现保留 economy SVD 的**全部** \(\min(d,c)\) 项，未用数值秩阈值删方向。完整证明、截断误差界、mask 反例、成本条件和推理公平性见 [THEORY.zh-CN.md](THEORY.zh-CN.md)。

## 2. 冻结协议与实际执行

[PROTOCOL.json](PROTOCOL.json) 和执行源码在本地 commit `c798c3a33c047616f68fba537f9cf9e0e7adfcd9` 中先于计时固定；这不是外部时间戳预注册。固定 10 个 kernel 尺寸、8 个 digits 模型配置，每个 profile 一个 warmup pair、8 个交替 AB/BA measured pairs。两个额外 kernel 案例专门覆盖因子存储变多和宽输出没有降维优势的情况。没有按结果替换种子或挑选尺寸。

全部使用 float64、单 BLAS 线程。`dense_update` 包含全部 Gram / cross / eig 与完整特征增量；`reduced_update` 包含全部 Gram / cross / SVD / 因子构造与特征增量。另设同样要求产出完整 \(\Omega\) 的 profile，将 reduced 的物化成本也计入。

完整 fit 包含初始特征、两层特征生成、三次 ridge 求解、两个完整残差求解和特征更新。数据加载、共同训练集标准化和固定 map 生成另列，不混入某一个 arm。八个模型沿用原来 1,077/360/360 分割、种子 17/43，以及先前选定的 \((\lambda,\gamma)=(10,100)/(10,1)\)，没有新的超参数选择。较宽模型只用于实现等价与成本比较；原 test 已在先前实验中用过，不是新的独立泛化发现。

完整主运行实际耗时 **33.109 wall 秒、33.035 CPU 秒**，exit 0。保留 324 个 pairs：36 个 warmup、288 个 measured；每对含两个 arm。它们是固定配置的重复计时，不是 288 个独立用户或训练任务。源码与协议在运行前后哈希一致。

## 3. 完整 fit 结果

下表是每个 arm 的八次完整 fit wall-time 中位数；比值为这两个中位数之比。每对原始计时及 paired ratio 都保留，不能把各子环节的中位数相加当作总中位数。

| d / r | 种子 | dense fit | reduced fit | 中位数比值 | 两者正确数 / 360 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 32 / 24 | 17 | 3.110 ms | 3.018 ms | 1.030× | 314 |
| 32 / 24 | 43 | 3.134 ms | 3.167 ms | 0.990× | 325 |
| 128 / 64 | 17 | 14.503 ms | 11.649 ms | 1.245× | 332 |
| 128 / 64 | 43 | 16.742 ms | 11.893 ms | 1.408× | 341 |
| 512 / 128 | 17 | 161.668 ms | 73.298 ms | 2.206× | 347 |
| 512 / 128 | 43 | 169.021 ms | 78.364 ms | 2.157× | 349 |
| 1024 / 256 | 17 | 823.285 ms | 296.024 ms | 2.781× | 344 |
| 1024 / 256 | 43 | 807.577 ms | 276.449 ms | 2.921× | 351 |

八个配置的所有测试预测都与对应 dense 模型一致，测试 score 最大绝对差为 `5.962e-14`。全部 measured 与 warmup 的冻结等价检查均通过；原 32 维配置也对齐前一份封存的 score。不同宽度的准确率不能被拿来与前一份较小 BP 模型作等容量比较。

1024 维 seed17 的两个残差求解与特征增量合计中位成本从约 565.9 ms 降至 29.5 ms，但三次 ridge 和共同特征生成仍存在，因此完整 fit 的收益远小于局部求解收益。

## 4. 存储、通信和推理的边界

1024 / 256、c=10 的两层残差从完整矩阵的 524,288 个数改为 25,600 个因子数，少 20.48 倍。这只计算残差参数，不包含最终 head、固定 map、工作区、训练特征状态或协议开销；最终仍需产生 \(n\times d\) hidden state。因子表示的获益条件是 \(\min(d,c)(r+d)<rd\)，并非对所有形状成立。

分布式充分统计量可以由 \(D_i=F_i^\top R_iW^\top\) 改为先聚合 \(G_i=F_i^\top R_i\)，再使用共同 \(W\)。主结果中的逻辑字节账本包含三次 ridge 和两层 residual；d=1024 时，每客户端上传从 30,654,464 降到 26,501,120 bytes，广播从 4,440,064 降到 450,560 bytes。它不包含 transport、secure aggregation、重试、初始共享 maps，也不是实际 WAN 传输结果。分区数值一致性由独立 follow-up 验证。

推理对照对两个 arm 使用同一个公平的两层 folded recurrence，系数由**最终重拟合 head**计算，编译单独计时。folded inference 的比值仅约 0.983–1.078，没有一致的速度优势。完整矩阵也可以提前折叠或事后因式化；不能把避免低效的 `(FΩ)W` 当作本方法独有的推理收益。

## 5. 保留的负结果和实际修复

- **宽输出更慢。** n=256、r=16、d=16、c=24 的 kernel profile 比值约 0.878×，因子数从 256 增至 512。另一个 d=32、r=16、c=16 案例因子数也从 512 增至 768。大词表头若 c≥d，这项读出侧降维可能没有收益。
- **极小奇异值不能随意删除。** 固定反例 W=diag(1,1e−18)、F=[1e20]、R=[0,1]、γ=1 中，保留方向的预测约为 `[0,0.99990001]`，原目标约 `9.999e-5`；直接沿用默认数值 rank 截断后，预测为零、目标为 1。拟用 solver 未执行这种截断。
- **病态条件下不能宣称浮点完全等价。** 独立保存的案例中，dense/reduced 参数相对差仍约 `3.47665e-4`。80/120 位精度的事后原始方程参考一致到约 `7.41e-73`；该案例的 dense 相对误差约 `3.47663e-4`、reduced 约 `2.55889e-9`。这不证明对所有病态输入都更稳定。小的归一化驻点残差不够；`residual/gamma` 也只是浮点计算诊断，非区间误差证书。
- **发现并修复中间溢出。** 初始实现面对有限 F=W=[[1e154]] 时接受错误零值，1e200 时接受 NaN。原源码快照、原始返回及 warnings 均保留。最终实现对非有限中间值/结果和浮点溢出显式拒绝；独立复核的四个 overflow arm 全部拒绝。没有用增大 γ 或替换输入掩盖问题。
- **约束不自动保留。** 本公式针对无约束 Frobenius ridge 子问题；坐标 mask、量化、裁剪和其他 retention 条件可能使原子空间结论失效，不能直接当作 Hepta 的所有 ModelUpdate 算子实现。

## 6. 更强头求解器的独立四臂对照

追加实验分别改变残差求解器和共同 ridge 头，四臂都使用同一 SciPy 数值库；全部 Gram 构造、LU/Cholesky 因子分解与前后代入均计入完整 fit。八个配置各一轮四臂预热和八轮平衡顺序测量，合计 288 次 fit，数值比较、26 项控制和源身份复核全部通过。[完整四臂表、原始计时和限制](head_solver_followup/README.zh-CN.md)

| d1024 / r256 | dense + LU | dense + Cholesky | reduced + LU | reduced + Cholesky | 同用 Cholesky 的降维比值 |
| --- | ---: | ---: | ---: | ---: | ---: |
| seed17 | 836.580 ms | 793.562 ms | 290.982 ms | 277.096 ms | 2.864× |
| seed43 | 843.145 ms | 860.864 ms | 296.280 ms | 281.763 ms | 3.055× |

仅替换 reduced 分支的 head，完整 fit 约快 5%，这部分不归给残差降维。小配置多数没有 head 替换收益，seed43 的大 dense 模型也变慢；这些记录完整保留。该追加运行消除了这里特定的“共同头基线是否偏弱”疑问，不意味着比较过所有最佳实现或取得跨硬件速度保证。

## 7. 全部层的分区等价与恶意声明边界

固定 d/r 为32/24、1024/256，两种子与1/4/16客户端，12组均执行三次全局ridge和两层残差，合计60个阶段、420个统计包。全局正则只加入一次，每层更新后客户端重新生成表示。所有最终分类一致，score 最大差 `6.845e-14`；上传 G 而非 D 的独立乘法结合检查最大差 `8.188e-15`。[协议、完整统计、模型与负例](federation_followup/README.zh-CN.md)

通信账本由实际数组字节数复核。d1024 时完整上传只减少13.55%，不能把单个 cross 矩阵102.4倍缩减说成整个协议的收益；三次大 Gram 仍存在。原全局 scaler 已是共享输入，其最初形成的通信不在本次上传口径内，metadata/setup 另外列出。未测量真实网络、安全聚合或重传。

混入一个客户端上一层特征时，可见版本不一致会被聚合入口拒绝；刻意绕过后，第二层 Ω 最大差0.03860、最终head差0.02111、score差0.011884，argmax却仍一致。分类相同不能证明模型等价。事后独立诊断还确认：旧A/G如果重新标成当前context并生成自描述hash，会被原校验器接受。因此这套本地版本门依赖诚实计算声明，不能当作Byzantine证明或来源鉴权；原始失败、绕过诊断和重新标记诊断均保留。

## 8. 完整材料与复核

- [results/report.json](results/report.json)、[observations.jsonl](results/observations.jsonl)：全部原始计时、每个 pair 的等价检查和结果。
- [results/controls.json](results/controls.json)：8 个 tiny direct-solve controls、10 类非法/溢出输入及 rank-cut 负例；两个 arm 都执行。
- [independent_review/README.md](independent_review/README.md)：独立 11-case 推导复核、高精度事后核对、原始错误行为和修复后结果。
- [results/run_lock.json](results/run_lock.json)、[execution.json](results/execution.json)：源码、协议、环境与实际退出记录。
- [results/cold_verification.json](results/cold_verification.json)：八个模型的独立冷解码，重建完整 Ω 后重新推理，预测全部一致，最大 score 差 `7.495e-16`。
- [head_solver_followup/MANIFEST.sha256.json](head_solver_followup/MANIFEST.sha256.json)、[federation_followup/PACKAGE_MANIFEST.json](federation_followup/PACKAGE_MANIFEST.json)：两个独立追加实验的完整证据身份。
- `*_reduced.npz` 保存每层原始 U/L、最终 head、scaler，以及带 hashes 的固定 PCG64 map recipe。它是配合公开 decoder 的因子包，不是省略任意映射信息后声称完整模型。

复核命令从本目录运行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 verify_artifacts.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 study.py --output NEW_OUTPUT_DIRECTORY
```

原输出目录不会被覆盖。重新计时的值可以变化，不能据此改写历史结果。代码、原始结果及压缩参数是研究资格，不授予生产训练、发布或采用权限。真实在线 agent 轨迹、用户规模规律、可训练 Circuit 的因果收益和 foundation model 仍需要分别验证。
