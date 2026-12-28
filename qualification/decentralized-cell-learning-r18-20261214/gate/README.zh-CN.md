# R18：预缓存残差列范数的保守门

## 已完成的结果

本包把两范数充分条件接在冻结的 R17 精确证书之前：每个不可变 witness 只建立一次列平方范数；足以证明的行直接接受，其余行完整调用原 `ResidualWitness.decide`。原 action、proposed、reason、拒绝、zero_rhs 和 first-index tie 行为逐项保留。

一次冻结后的正确性资格验证已完成，外层记录完整 child CPU **54.520452 秒**、wall **55.978157372 秒**。该执行包含额外的 shadow 原实现核验、Fraction oracle、状态重建和文件写入，**这些时间不构成性能比较**。没有启用 r18_sparse，没有碰 HIA 的原 UNKNOWN 操作。

- 512 个种子固定的合成快照加 9 个边界快照：29,605 个查询、60,517 个 pair 蕴含核验、零 Decision 分歧。
- 原冻结 108 组 Fraction 系统：2,996 个决定，其中 2,806 个接受、190 个拒绝、零错误接受。包括 8 组故意返回零候选的故障场景。
- 四条完整历史插入/撤回流：124,877 个逐 witness shadow 决定全部一致；额外的 21 次决定来自原 RLS 的求解回退。
- 独立归档分析实际读取 12 个数组、374,568 个元素，逐项与原冻结预测、提案、状态一致；4×88 次原状态重建检查全部保留。结果见 [analysis.json](analysis.json)。

| 完整流 | 最终决定数 | 原拒绝数，保持不变 | 粗门接受 / 被粗门检查 | 交回原 decide 的行 |
| --- | ---: | ---: | ---: | ---: |
| RLS，batch8 | 31,214 | 15 | 31,182 / 31,216 | 34 |
| Direct，batch8 | 31,214 | 15 | 31,182 / 31,201 | 19 |
| RLS，batch256 | 31,214 | 6 | 30,841 / 30,855 | 14 |
| Direct，batch256 | 31,214 | 6 | 30,841 / 30,849 | 8 |

粗门的分母按实际 witness 调用计数，排除提前委托的 zero_rhs 行；RLS 包含原求解回退的额外决定，不应把这些数当成额外独立样本。表中高覆盖率说明原开发面板上多数行能通过充分门，不能直接换算成速度优势。

## 为什么行为不变

令 u_j=||R_j||²、h=||x||²、m=s_a-s_b>0。平方三角界给出：

```text
||R_a-R_b||² <= 2(u_a+u_b)
lambda² m² > 2h(u_a+u_b)  =>  lambda² m² > h||R_a-R_b||²
```

因此新门接受的每个正间隔 pair 都通过原精确门。只在所有竞争类通过时直接返回同一个 `residual_certified` Decision；任何粗门失败都调用原方法，而不是输出新的拒绝。粗门不会接受非自身的零间隔，所以所有 tie 都保留原政策。zero_rhs 在建范数和应用粗门前委托给原方法。更松的界会增加回退工作，但不会改变原输出。

缓存直接由同一 base witness 的真实只读 residual 建立，与其 Q、ridge、denominator 和 version 同寿命，不跨更新、候选或状态复用。远端 norm 可信性不由这个本地缓存解决。完整证明见 [PROOF.md](PROOF.md)。

## 精确算术和范围

本包覆盖原 Engine A 的整个 Q24 域：width≤128、outputs≤64、ridge≤1,000,000、|Q_ij|≤8×2^24。每个 score 幅度≤2^34，gap 幅度≤2^35；没有错误复用 HIA 小核的更窄 m≤2^28 或 ridge16 约束。

只有 d×max_abs(R)²≤i64MAX 时，列平方和才用 int64；否则用 Python 任意精度整数。后者只有在所有实际结果都能容纳时才精确转回 int64。

向量粗门先以 Python 整数证明 B=4×max(1,h_max)×max(u)≤i64MAX。设 t=floor(isqrt(B)/ridge)：m>t 无需平方就足以通过；剩余正 m≤t 保证 m×ridge≤isqrt(B)，平方安全。B 超界时使用同一任意精度判据。没有浮点 norm、epsilon、剪裁或把浮点求解当真值。

这次四条流的新增单个缓存 Python/NumPy 存储估计最大为 416 字节，其中范数数据区为 27×8=216 字节。416 是最大**单个**缓存的估计，包含 wrapper、数组和标量对象；不是同时存活的多个缓存或整个进程 RSS。特别是 RLS 原求解回退期间可同时保留不止一个 witness。

## 成本与实验身份

[PROTOCOL.md](PROTOCOL.md) 先于实现和任何新资格运行冻结，SHA-256 为 `f78f29881f059df31ada3dd9295e7d0cb77e96f8b21b98c74d89b5ba0980ba9d`。六源在运行前由 `FROZEN_QUALIFICATION.json` 固定，manifest SHA-256 为 `8f1237c32404e76726b672715e160d778829e38e5f3a88384ff12bd0026649c3`。R17 七源和 Direct 四源哈希在加载时验证；原 R16 单 LF 恢复规则明确沿用，原仓库文件不改。

norm 构造、转换和分配位于 witness 时钟内；查询验证、分数、粗门、未通过行的完整原 decide、重复分数计算和回退建立全部位于 decision 时钟内。shadow 原实现核验也是额外工作，包含在本次在线时钟中。详细子计时嵌套于原阶段计时，不能再次相加。完整子进程成本包含不在线时钟内的 Fraction、重建、序列化和最终结果写入；这些成本没有被按零处理。

[qualification_results/execution.json](qualification_results/execution.json) 绑定原进程结果及 9 份原输出；完整流报告、全部四份 NPZ、synthetic/Fraction 结果与原 stdout/stderr 均保留。独立 [analyze_results.py](analyze_results.py) 仅回读和核验，不重新执行实验。

## 复现已有材料

在此目录运行，按仓库布局显式提供原结果路径：

```bash
python analyze_results.py --expected ../../decentralized-cell-learning-r16-20261213/residual/results --output /tmp/r18-gate-analysis.json
```

如要进行新的正确性复现，必须使用新的空输出目录，保留原件：

```bash
python run_qualification.py --fast ../../decentralized-cell-learning-r17-20261214/fast --direct ../../decentralized-cell-learning-r17-20261214/direct --output /tmp/r18-gate-reproduction
```

源默认路径也兼容当前隔离工作目录的 r17_fast/r17_direct；没有复制一大套历史源码进本交付。

## 尚未主张的部分

净性能尚需新的独立云端预登记比较。范数建立和 fallback 的额外开销可能抵消一部分收益；影子核验内的时间、旧主机数字和粗门覆盖率都不能证明提速。r18_sparse 的未来组合必须作为独立 arm 验证，不自动归入本包。

这是同一历史开发面板上的精确实现等价结果，未增加新的泛化数据，没有证明跨不可信 cell 的 norm 认证、实际 useful-work 效能、Neural Circuit 自发形成或 foundation model 优势。
