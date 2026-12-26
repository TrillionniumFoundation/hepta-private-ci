# 三批冻结 action / ray 评估的独立复核

日期：2026-12-25。全部复核通过，未新增拟合、世界、模型 forward、ray sweep 或候选选择。三个实验分别保留，后续 ray 正结果不覆盖第一批原始 direct 的负结果。

## 核心结论

- 原始六个拟合臂：仅 `teacher_support_adam` 在两种 law 下通过 E6 四预算；六臂均未同时通过实际父策略 `zero159` 的四预算。三个原始 direct 臂的 mean/J 失败保留，完整表见 `REPORT.public.md`。
- direct rays：保留全部 10 个程序标签和 3 个控制。10 个标签对应 3 组不同权重；其中 teacher-support 与 no-extra 两组、共 8 个标签，在两种 law、两个基线下均通过四预算。root 的 2 个标签通过 zero159 比较，但不通过 E6 调用数预算。
- 配对 Adam rays：保留全部 8 个程序标签和 3 个控制。8 个标签对应 4 组不同权重；teacher-support 一组的 4 个标签在两种 law、两个基线下均通过四预算。root 在 E6 calls 与 zero159 CVaR 上失败；no-extra 的 E6-budget 程序在 zero159 CVaR 上失败，另 2 个标签在 E6 calls 上失败。
- 两批 rays 的所有冻结程序，保存的实际 F64 动作与搜索阶段冻结的 real-affine 动作均为 **0/80,425** 差异。这是对两套保存动作字节的独立比较，不是本分支重新执行模型 forward。

## 完整核对计数

| 项目 | 原始六臂及控制 | direct rays | 配对 Adam rays |
|---|---:|---:|---:|
| 标签 × law | 12 × 2 | 13 × 2 | 11 × 2 |
| 已保存局部 PMF | 4,248 | 4,602 | 3,894 |
| 聚合分布精确质量 1 | 24/24 | 26/26 | 22/22 |
| 原报告精确指标哈希 | 144/144 | 156/156 | 132/132 |
| 原报告预算布尔值 | E6 96/96 | 两基线 208/208 | 两基线 176/176 |
| 新增实际父策略预算 | zero159 96 项 | 已包含 | 已包含 |
| 与冻结 learned 搜索指标的哈希 | 不适用 | 60/60 | 48/48 |
| 三个控制与第一批的指标身份 | 不适用 | 36/36 | 36/36 |
| 独立复核 CPU 秒 | 2.684334 | 2.950186 | 2.045722 |
| 单批 CPU 硬上限 | 25 | 25 | 25 |

每一批均先验证结果 `completed:true`，再读取 PMF。所有标签都保留，包括重复权重标签、失败和控制；没有从复核结果重新选择程序。

## 算法与身份

每个世界等权 1/177，先合成完整 loss 分布，再按完整 CDF 求含原子并列的左 95% 分位点 t，以精确 `Fraction` 计算 `t + 20 E[max(loss-t,0)]`。同时检查 CDF 与变分次梯度的原子边界条件；使用公分母整数加速，未用原来的排序截取尾质量算法。

核对 mean、CVaR95、calls、J、F_eta、eta_gap 的精确有理数身份 SHA-256，并检查显示值与包围区间。所有判断使用有理数，表中小数只用于展示。预算标记 P/F 顺序固定为 **mean 不降 / CVaR 不升 / calls 不升 / J 严格升**；`J = mean - CVaR95/4 - calls/100`。

原始复核代码及结果已在 `FIRST_REVIEW_FREEZE.json` 冻结；direct-ray 复核在 `DIRECT_RAY_REVIEW_FREEZE.json` 冻结。Adam 适配器只改变标签/协议及 wrapper 来源绑定，复用完全相同、未修改的独立数值内核。各结果保存 reviewer 源码 pin 和输入集合 digest。

## 公平成本校准：原始 fit 与包含搜索/评估的成本分开

以下为原始冻结执行记录中的 CPU 秒；本分支没有重跑计时。

| 已计时计算段 | direct 三方向 | Adam 三方向 |
|---|---:|---:|
| 三臂原始 fit 循环合计 | 0.063159 | 2.570040 |
| 同一 full-path NDU ray 搜索算法 | 113.355500 | 88.535287 |
| 各自实际 F64 + 全 PMF 评估 | 27.027083 | 32.515814 |
| 上述分支计算段相加 | **140.445742** | **123.621141** |

原始 fit 循环的比值只属于该行，**不能写成整个方法或工作流约 40 倍更快**。加入 ray 搜索和各自实际评估后，本次记录中 direct 计算段合计反而较大。两个方向族虽然使用同一搜索算法，实际分支数、断点、保留程序数与唯一参数数不同；不能据此给出一般性能排序。

上述合计不是完整工程端到端墙时：未分摊共同的数据准备/约束编译、fit 主进程循环外开销、共同原始 12 标签评估（37.252546 CPU 秒）、此前云端失败/准备、后续 native admission/fresh confirmation，也不含独立复核开销。CPU 与 wall 不混加。可检查的逐阶段数值及来源 hash 在 `STAGE_COSTS.public.json`。

原始 fit 两法都没有神经网络反传，但 Adam 有 surrogate 梯度步骤，direct 使用解析 surrogate 导数；原始 direct 的实际 projected-gradient fallback 为 0。两类 ray 搜索本身沿已冻结方向做动作分区和目标计算，不新增梯度步骤。搜索的穷举边界只覆盖指定三条 real-affine rays，并非全部 159 维权重、全部 F64 程序或未来任务。

## direct ray：learned law，全 13 标签

| 标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.204138300136 | 1.21771121855 | 4.43587396107 | -0.144648244112 | PPPF | FFPF |
| zero159 | 0.217327436111 | 1.20139297446 | 4.58040704806 | -0.128824877984 | PPFP | PPPF |
| root_direct__maximum_NDU | 0.223534144720 | 1.20132938724 | 4.56039145658 | -0.122402116657 | PPFP | PPPP |
| root_direct__zero159_parent_budgets | 0.223534144720 | 1.20132938724 | 4.56039145658 | -0.122402116657 | PPFP | PPPP |
| teacher_support_direct__E6_budgets | 0.228977267548 | 1.19932411894 | 4.20370955162 | -0.112890857704 | PPPP | PPPP |
| teacher_support_direct__both_budgets | 0.228977267548 | 1.19932411894 | 4.20370955162 | -0.112890857704 | PPPP | PPPP |
| teacher_support_direct__maximum_NDU | 0.228977267548 | 1.19932411894 | 4.20370955162 | -0.112890857704 | PPPP | PPPP |
| teacher_support_direct__zero159_parent_budgets | 0.228977267548 | 1.19932411894 | 4.20370955162 | -0.112890857704 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__E6_budgets | 0.226797188361 | 1.19798416557 | 4.18957520096 | -0.114594605042 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__both_budgets | 0.226797188361 | 1.19798416557 | 4.18957520096 | -0.114594605042 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__maximum_NDU | 0.226797188361 | 1.19798416557 | 4.18957520096 | -0.114594605042 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__zero159_parent_budgets | 0.226797188361 | 1.19798416557 | 4.18957520096 | -0.114594605042 | PPPP | PPPP |
| teacher_support_adam | 0.210875041349 | 1.19162036402 | 3.81770066546 | -0.125207056309 | PPPP | FPPP |

## direct ray：independent law，全 13 标签

| 标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.212457411494 | 1.21700043438 | 4.43578327769 | -0.136150529877 | PPPF | FFPF |
| zero159 | 0.230422790266 | 1.20042828352 | 4.58066853529 | -0.115490965967 | PPFP | PPPF |
| root_direct__maximum_NDU | 0.236532105563 | 1.19998793608 | 4.56053529749 | -0.109070231431 | PPFP | PPPP |
| root_direct__zero159_parent_budgets | 0.236532105563 | 1.19998793608 | 4.56053529749 | -0.109070231431 | PPFP | PPPP |
| teacher_support_direct__E6_budgets | 0.241976029127 | 1.19825379482 | 4.20374765467 | -0.0996248961252 | PPPP | PPPP |
| teacher_support_direct__both_budgets | 0.241976029127 | 1.19825379482 | 4.20374765467 | -0.0996248961252 | PPPP | PPPP |
| teacher_support_direct__maximum_NDU | 0.241976029127 | 1.19825379482 | 4.20374765467 | -0.0996248961252 | PPPP | PPPP |
| teacher_support_direct__zero159_parent_budgets | 0.241976029127 | 1.19825379482 | 4.20374765467 | -0.0996248961252 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__E6_budgets | 0.240331048193 | 1.19699368527 | 4.18962075142 | -0.100813580640 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__both_budgets | 0.240331048193 | 1.19699368527 | 4.18962075142 | -0.100813580640 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__maximum_NDU | 0.240331048193 | 1.19699368527 | 4.18962075142 | -0.100813580640 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__zero159_parent_budgets | 0.240331048193 | 1.19699368527 | 4.18962075142 | -0.100813580640 | PPPP | PPPP |
| teacher_support_adam | 0.224787256695 | 1.19065802468 | 3.81779655160 | -0.111055214991 | PPPP | FPPP |

## 配对 Adam ray：learned law，全 11 标签

| 标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.204138300136 | 1.21771121855 | 4.43587396107 | -0.144648244112 | PPPF | FFPF |
| zero159 | 0.217327436111 | 1.20139297446 | 4.58040704806 | -0.128824877984 | PPFP | PPPF |
| root_adam__maximum_NDU | 0.218581993872 | 1.20304379435 | 4.56483913144 | -0.127827346030 | PPFP | PFPP |
| teacher_support_adam__E6_budgets | 0.224719655630 | 1.19672042216 | 4.18781575813 | -0.116338607492 | PPPP | PPPP |
| teacher_support_adam__both_budgets | 0.224719655630 | 1.19672042216 | 4.18781575813 | -0.116338607492 | PPPP | PPPP |
| teacher_support_adam__maximum_NDU | 0.224719655630 | 1.19672042216 | 4.18781575813 | -0.116338607492 | PPPP | PPPP |
| teacher_support_adam__zero159_parent_budgets | 0.224719655630 | 1.19672042216 | 4.18781575813 | -0.116338607492 | PPPP | PPPP |
| teacher_support_no_extra_features_adam__E6_budgets | 0.218801139690 | 1.20366838244 | 4.24037692189 | -0.124519725139 | PPPP | PFPP |
| teacher_support_no_extra_features_adam__maximum_NDU | 0.221792384452 | 1.20090386183 | 4.54520485685 | -0.123885629574 | PPFP | PPPP |
| teacher_support_no_extra_features_adam__zero159_parent_budgets | 0.221792384452 | 1.20090386183 | 4.54520485685 | -0.123885629574 | PPFP | PPPP |
| teacher_support_adam | 0.210875041349 | 1.19162036402 | 3.81770066546 | -0.125207056309 | PPPP | FPPP |

## 配对 Adam ray：independent law，全 11 标签

| 标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.212457411494 | 1.21700043438 | 4.43578327769 | -0.136150529877 | PPPF | FFPF |
| zero159 | 0.230422790266 | 1.20042828352 | 4.58066853529 | -0.115490965967 | PPFP | PPPF |
| root_adam__maximum_NDU | 0.231564873826 | 1.20173763920 | 4.56499069327 | -0.114519442907 | PPFP | PFPP |
| teacher_support_adam__E6_budgets | 0.238172278772 | 1.19569486388 | 4.18791974284 | -0.102630634626 | PPPP | PPPP |
| teacher_support_adam__both_budgets | 0.238172278772 | 1.19569486388 | 4.18791974284 | -0.102630634626 | PPPP | PPPP |
| teacher_support_adam__maximum_NDU | 0.238172278772 | 1.19569486388 | 4.18791974284 | -0.102630634626 | PPPP | PPPP |
| teacher_support_adam__zero159_parent_budgets | 0.238172278772 | 1.19569486388 | 4.18791974284 | -0.102630634626 | PPPP | PPPP |
| teacher_support_no_extra_features_adam__E6_budgets | 0.232927871437 | 1.20247480289 | 4.24069059042 | -0.110097735189 | PPPP | PFPP |
| teacher_support_no_extra_features_adam__maximum_NDU | 0.234875570641 | 1.19974987175 | 4.54531658808 | -0.110515063176 | PPFP | PPPP |
| teacher_support_no_extra_features_adam__zero159_parent_budgets | 0.234875570641 | 1.19974987175 | 4.54531658808 | -0.110515063176 | PPFP | PPPP |
| teacher_support_adam | 0.224787256695 | 1.19065802468 | 3.81779655160 | -0.111055214991 | PPPP | FPPP |

## 精确边界与发布范围

参数/source/archive/protocol pins、prepared/world/feature 身份、177/80,425 计数、完整动作 pin、合法性、参数精确半径、ray F64 舍入字节及冻结预期动作都已检查。三控制的保存动作与第一批逐世界相同，其 36 个聚合标量身份也一致。

calls 是各世界已保存期望调用数的独立精确聚合；payoff-only PMF 不能独立恢复调用轨迹。fees/completion 仅做范围检查与保存期望的聚合。此次没有重写或重跑完整状态图/PMF 引擎，也没有再次执行模型 forward。F64 动作对照结论限于已保存且已 pin 的动作与预期字节。

原始各评估未单独事前冻结 PMF 文件 hash。本复核记录读取时的有序 PMF digest，并与原结果全部精确标量 hash 对照；不把这个 digest 冒称原始事前 pin。声明与 source 结构也不等于运行时读取时序证明。第一批 evaluator helper 的单独来源绑定限制仍在原始复核报告中保留。

两种 law 都属于已经暴露的有限 development177；“independent law”不是新 holdout 数据。没有统计总体保证，没有选择候选、native admission 或生产采纳，也没有处理后续 fresh512。自写源码与聚合结果可以供 owner 审阅；本文件不授予底层私有材料、模型或父项目的新许可。

## 可复核文件

- `AGGREGATE.public.json`：原始六臂及控制，全部 24 组。
- `RAY_AGGREGATE.public.json`：direct ray，全部 26 组。
- `ADAM_RAY_AGGREGATE.public.json`：配对 Adam ray，全部 22 组。
- `verify_pmfs.py`、`verify_ray_pmfs.py`、`verify_adam_ray_pmfs.py`：自写复核器；Python 标准库，无安装、模型调用或训练。
- 三套 `*_PINS.json` 与 `*_FREEZE.json`：输入快照及完成后源码/结果身份。

所有 public 聚合与本报告不含逐世界/逐状态私有数据行或私有输入路径；只输出标签级指标、显示数值、hash 和边界。
