# 小步窗 v3：独立增量静审

日期：2027-01-01（America/New_York）。**结论：未发现阻断本固定 v3 实验执行的源码问题。** 本报告仅审阅源码增量、身份与最坏计费，不预填实际接受数、validation 分支结果或自然数据质量。

## 唯一冻结身份

- v3 SOURCE_FREEZE.json：8,696 字节，SHA256 `1c21825d36cdb94c9f5705b5f00901d298a83433157fe91a962feeefe3807e4b`。
- 34 个源文件，共 217,833 字节；独立逐文件读取全部源码，字节数与 SHA256 均匹配冻结清单。
- 派生基准为已经实际完成的 fcc783be 版本，完整摘要 `fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`。其 [原独立静审](../INDEPENDENT_STATIC_REVIEW_ZH.md) 与 [真实零接受读回](../ACTUAL_READBACK.json) 保持独立。

相对该基准，实际逐字 diff 仅涉及五个文件：

| 文件 | 唯一变化 |
| --- | --- |
| qualify_training.py | bootstrap failure schema 标识从 v2 改为 v3 |
| training_environment.py | 接受的 source-freeze schema 从 v2 改为 v3 |
| training_experiment.py | result schema 从 v2 改为 v3 |
| training_runner.py | 最多三步改为两步，候选数声明 6 改为 9，更新相应说明 |
| training_updates.py | `range(6)` 改为 `range(9)`，`2**(-6-j)` 改为 `2**(-12-j)` |

其余 29 源逐字相同。检查确认实际循环与报告声明一致：j=0,…,8，eta 从 2^-12 到 2^-20，每臂最多两次更新。原梯度方向、F 及其 `8e−12` 绝对增益裕量、逐模态 train/validation 门、ATOL/RTOL、初始参考、精确拒绝回滚、零更新完成路径、test 隔离、所有 Meter 调用与压缩完成事件均未改。

## 独立预算核对

每臂最坏完整分布前向为 `4+2*(1+1+9+9)=44`，四臂共 176 次，每次 16 个 B8 预测。沿已核的逐例模型报价独立求和：

| 项目 | v3 最坏值 | 保留的原上限 |
| --- | ---: | ---: |
| B8 预测尝试/完成 | 2,816 | 3,328 |
| dense forward MAC | 14,481,358,848 | 17,114,333,184 |
| block events | 2,072,576 | 2,449,408 |
| decoder output bytes | 439,746,560 | 519,700,480 |
| 模型 backward 尝试/完成 | 128 | 384 |
| 标量根 | 119 | 207 |
| 标量 backward | 12 | 28 |

根数为 `4+7+24+2+2+8*(1+9)=119`，标量 backward 为 `4+8=12`。新增 validation 接受检查仍只有实际前向 MSE，额外根数为 0。总候选上界仍为 72；完成事件引用至多九个 trial 索引，完整 trial 继续存独立事件及 ARM/RESULT，未恢复此前接近单行容量的重复嵌入方式。原时间、内存、计费和证据上限未扩大。

## 推导依据与科学边界

[LOCAL_DESCENT_ANALYSIS_ZH.md](../LOCAL_DESCENT_ANALYSIS_ZH.md) 已证明：beta=0、两模态参数独立、可微且梯度正确时，当前方向满足 `dL_m/deta=−S_m/w_m`；非零模态梯度具有足够小的 train 下降步。原 RESULT 的两个 mean 臂方向导数、末两点 MSE 变化与余项已从公开原值独立重算，逐值符合已保存诊断。

这项局部结论不保证本有限九点网格命中可接受步。特别是固定 `8e−12` 裕量使“所有足够小步均通过现有 Armijo 门”的说法不成立。约 210/236 的观测余项差商不是曲率上界；validation 梯度符号、beta=.1 下普通模态 MSE 的方向符号及最终静音基线胜出也未由该推导证明。

本次审阅没有重新执行 v2、v3 候选、模型前向/反向、求根或私有梯度读取，也没有改候选或远端源码。v3 是根据已观测 train 方向和拒绝证据另行冻结的方法实验；原 v2 的 0 接受、24 个 train 拒绝与 0 次候选 validation 调用继续保留。新结果只能由该唯一冻结版本的实际执行回执填入。
