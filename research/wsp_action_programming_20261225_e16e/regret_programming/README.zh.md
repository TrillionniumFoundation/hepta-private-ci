# 轨迹遗憾编辑：理论成立，调用预算仍失败

这是在第一轮fresh512显示direct-ray父策略CVaR回归之后设计的第二轮方法实验。只使用原177个开发世界、同一159维编辑域及原半径，没有把第一轮确认样本重新称作holdout。

## 新推导与预定消融

固定eta教师的Bellman regret为 `g(s,a)=V*(s)-Q*(s,a)`。对于同一有限DAG中任意策略，教师与策略的价值差等于 `sum d_pi(s) g(s,pi(s))`。对所有合法continuation入边累加并按拓扑顺序截到1得到u(s)，可上界任意策略访问概率。平方hinge用 `u(s)g(s,a)/kappa²` 加权，得到real-affine模型中有效的凸regret上界。另以教师实际占用概率替换u，作为不具有该全策略保证的启发式消融。

完整推导见 `THEORY.zh.md`，源码独立审阅见相邻 `structural_methods/REGRET_PROGRAMMING_REVIEW.zh.md`。288个小DAG策略、729组包含等分的score行和5个向上舍入边界检查通过。没有把这些小例子当作真实市场实验。

`kappa=1/64`，两种occupancy各比较活动集球约束直接求解与4096步Adam，学习率0.01。直接法使用凸surrogate的显式导数和二次子问题，没有原模型反向传播；它不等同于禁止任何标签拟合的严格WeightCode主协议。所有不可调score pairs保留独立常数项，零regret才省略。

## 已执行结果

| 目标 | adjustable pairs | 直接法可调项loss | Adam可调项loss | 直接法CPU秒 | Adam CPU秒 |
|---|---:|---:|---:|---:|---:|
| teacher occupancy | 2753 | 2.6603452565 | 5.0757484257 | 0.040002420 | 1.202912333 |
| all-policy occupancy bound | 83084 | 72.4893768303 | 94.1690307003 | 1.254493062 | 183.023541791 |

完整surrogate须分别加固定常数0.0000569441559873与0.0038530263201732。两个直接法numerical dual gap分别约8.88e−16与4.26e−14，projected-gradient fallback均为0；这些数值gap不是实际F64策略的严格价值界。

随后对四方向沿原完整轨迹进行精确ray搜索，共321700个状态方向组合、64577个状态切换事件、58182个open cells、1021次受影响世界重算。四个写入F64的ray在全部80425状态上与搜索动作逐项一致。保留四端点与四ray共8标签，并以原单状态前向计算643400次residual、3444次去重完整PMF。

**全部8标签在两种law、两个基线下都不满足calls预算。四条完整ray的可安装代表中，也没有E6-budget或zero159-budget可行点。** 这不是优化器未收敛；直接法已把对应surrogate求到数值最优，目标与调用预算仍然错位。

总CPU327.955244917秒、wall331.832340571秒。其中约束编译18.510883743秒，最终前向与PMF21.669886183秒；四ray搜索分别28.331544323、26.776974949、17.987142952、17.888223603秒。没有新世界或生产权重修改。

## 独立重放

独立验算以完整loss-CDF重算20组分布的120项精确指标身份及全部预算，与原结果一致。进一步独立重放177个世界的learned-law真实动作路径，逐世界验证完整PMF、calls以及

`F_eta(teacher) - F_eta(policy) = sum d_pi*g <= sum u*g`。

例如teacher-occupancy direct ray的实际fixed-eta gap为0.0886361203，上界为2.0174367857：界有效但松。all-policy direct endpoint的gap为0.1022328326，上界为1.7267622056。严格上界本身不能保证三个硬预算同时满足。

这次独立验算用15.704469468 CPU秒，没有Actor、拟合、新teacher动作生成或新entropy。完整结果、源码及失败记录见相邻 `structural_methods/REGRET_RESULT_REVIEW*`。independent-law的calls仅独立聚合保存期望，未再次重放其路径。

## 来源与复现

```sh
python -B run.py --reference "${FROZEN_RISK159_REFERENCE:?set source-bound reference}" --output "${NEW_PRIVATE_OUTPUT:?set a new directory}"
```

原运行的动作与PMF manifest丢失了子目录，只保存basename。该问题不影响原内存计算及显式路径的动作验证。独立审阅另存派生索引，保留原文件和hash并补上actions/与pmfs/解析目录；未修改原始运行。这一已知历史问题及原源字节一并保留，不能将通用相对路径重放宣称为原实现已经支持。

`PROTOCOL.json` SHA256为 `26a7f98d1d37a8f0dd23c8a20b924f2b97181557c168551161adb9a8dca2b5d1`。原运行源码、完整聚合结果、约束计数和阶段成本公开；原始世界、矩阵、权重及逐世界PMF只在私有证据中保存。

本轮明确失败于调用预算，故未执行为该8标签草拟的新世界确认。后续方法转向三路Continuation Q的共同负偏置，直接控制路径长度；这是新的冻结协议，不改写本轮失败。
