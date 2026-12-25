# Regret outcome 独立验算：完成

## 结论

独立验证通过，唯一一次数据验算消耗 **15.704469468 CPU 秒**。主检查用时 1.482944781 秒；可选的 learned-law 路径、冻结教师价值与实际 regret 重放用时 14.169498257 秒。没有运行 Actor、拟合、新搜索或新 entropy，也没有修改原始实验目录。

**两套 law 下，8 个 endpoint/ray 对 E6 与 zero159 均不满足 calls 预算；四预算共同通过数均为 0/8。** 4 条 ray 的实际 F64 动作与既有 exact-ray 预期动作均为 **0/80425** 差异。无需把这个已经不满足 calls 的固定 family 送去消耗新的确认样本。

| law / baseline | mean 通过 | CVaR 通过 | calls 通过 | J 严格改善 | 四项共同通过 |
|---|---:|---:|---:|---:|---:|
| learned / E6 | 7/8 | 8/8 | 0/8 | 6/8 | 0/8 |
| learned / zero159 | 6/8 | 5/8 | 0/8 | 4/8 | 0/8 |
| independent / E6 | 7/8 | 8/8 | 0/8 | 6/8 | 0/8 |
| independent / zero159 | 5/8 | 6/8 | 0/8 | 4/8 | 0/8 |

## learned law 的独立聚合结果

| 固定 label | mean | CVaR95 | calls | J |
|---|---:|---:|---:|---:|
| e6 | 0.2041383001 | 1.2177112185 | 4.4358739611 | −0.1446482441 |
| zero159 | 0.2173274361 | 1.2013929745 | 4.5804070481 | −0.1288248780 |
| all_policy_occupancy_bound_adam__endpoint | 0.2185543844 | 1.2014578062 | 5.0023511431 | −0.1318335786 |
| all_policy_occupancy_bound_adam__ray | 0.2252444640 | 1.1937592306 | 4.6398065286 | −0.1195934089 |
| all_policy_occupancy_bound_direct__endpoint | 0.2190752954 | 1.1977370904 | 5.1048491838 | −0.1314074691 |
| all_policy_occupancy_bound_direct__ray | 0.2250926208 | 1.1944212407 | 4.6383924875 | −0.1198966142 |
| teacher_occupancy_adam__endpoint | 0.2095217925 | 1.2169343069 | 5.5980801942 | −0.1506925862 |
| teacher_occupancy_adam__ray | 0.2287062336 | 1.1991796970 | 5.0114893299 | −0.1212035839 |
| teacher_occupancy_direct__endpoint | 0.2007942812 | 1.2137591639 | 5.6894914924 | −0.1595404247 |
| teacher_occupancy_direct__ray | 0.2294288491 | 1.1975057284 | 4.7863173814 | −0.1178107568 |

完整两套 law、10 label、固定 eta、eta gap、CDF 身份与精确标量身份均在 `REGRET_RESULT_REVIEW.json`。表中小数仅用于阅读，全部判断来自精确分数。

## 主检查如何独立

验算器不导入原 `risk_summary` 或主实验函数。它从 177 个保存的 per-world PMF 读取精确分数，逐个验证质量归一、收益支持、重复原子、保存的 mean 与 calls 范围；随后按固定 1/177 权重聚合。

CVaR 使用完整 **loss-CDF**：找出满足 `mass_before < 19/20 <= mass_through` 的左分位点 v，再计算

\[
\operatorname{CVaR}_{0.95}(L)=v+20\mathbb E[(L-v)_+].
\]

这会正确处理分位点上的原子及恰好等于 0.95 的累计质量，不复制原程序按最差收益截取 1/20 质量的实现。公共分母整数累加避免反复扩张分母；CDF 全部原子都有编码 hash。三个独立小例子覆盖跨越分位点、恰好命中边界和退化分布，均通过。

20 组 mean、CVaR、calls、J、F_eta、eta_gap 共 **120 个精确标量身份**与主结果一致，两个 baseline 的所有预算布尔值一致。independent-law 的 calls 主检查是对保存的 per-world 期望调用数作精确聚合；本次没有重放 independent-law 的动作路径。learned-law 的完整 PMF 与 calls 则在可选阶段另外从原始固定 law 独立重建并逐世界核对。

参数与证据检查包括：8 个参数文件 hash、159 维有限值与精确半径；4 个 ray 参数逐元素重建为 `RN_F64(t * endpoint)`；四条 80425-byte 预期动作流与实际动作流的 hash／差异计数；177 世界的 case/prepared/world/features 对齐；以及约束档案身份、矩阵和向量形状。teacher-occupancy 有 2753 个有限正权重，all-policy 有 83084 个；权重检查覆盖保存数组身份与正值，没有逐行重编译 hinge 矩阵。

## 可选检查：实际动作 regret 上界也完成

对每个世界，按已经冻结的 teacher actions 逆序重放其价值，再核对它不低于任何合法 Q；没有生成新的 teacher 动作。随后独立构造 all-policy occupancy 上界 u，并对每个不同实际动作向量正向重放 learned-law 路径。得到的 PMF 与 calls 均与保存结果精确相同，且对全部 177 世界、10 label 验证

\[
F_\eta(\pi^*)-F_\eta(\pi)
=\sum_s d_\pi(s)g(s,\pi(s))
\le\sum_s u(s)g(s,\pi(s)).
\]

| label | 实际 fixed-eta gap = 访问 regret | 全策略实际动作 regret 上界 |
|---|---:|---:|
| e6 | 0.1154736076 | 9.5027601384 |
| zero159 | 0.0996502415 | 2.2581900780 |
| all_policy_occupancy_bound_adam__endpoint | 0.1026589420 | 1.7356681714 |
| all_policy_occupancy_bound_adam__ray | 0.0904777533 | 2.0612695782 |
| all_policy_occupancy_bound_direct__endpoint | 0.1022328326 | 1.7267622056 |
| all_policy_occupancy_bound_direct__ray | 0.0907244520 | 2.0809980028 |
| teacher_occupancy_adam__endpoint | 0.1222167710 | 1.9427998943 |
| teacher_occupancy_adam__ray | 0.0920289474 | 1.9407796031 |
| teacher_occupancy_direct__endpoint | 0.1309666133 | 2.0572856252 |
| teacher_occupancy_direct__ray | 0.0886361203 | 2.0174367857 |

这里直接验证的是**已冻结实际动作**的 Bellman regret，不依赖将浮点 hinge loss 解释成严格界。上界有效但偏松；它不推导总体性能或三个预算共同通过。

## 冻结、失败与公开边界

`REGRET_RESULT_REVIEW_PREFLIGHT.json` 在本侧读取 RESULT/PMF 内容前冻结了源码、INTENT、family 和方法。主线程在冻结前已透露运行成功、零 mismatch 与 calls 失败的概况；preflight 明确记录这种先行信息，未冒称盲审或新 holdout。

源码固定 SHA256：`b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d`。唯一一次数据验算成功，无重试。首次静态风格检查发现一个下划线单字母变量，改名后冻结；原草稿单独保留，未运行数据。其失败命令未输出 CPU，诊断命令为 0.179651179 秒，成功静态检查为 0.084987727 秒。另一次结果打包的工具脚本存在语法错误，在执行前失败，没有重跑验算；这些不冒充额外成功数据实验。

`DERIVED_REVIEW_INDEX.json` 为独立保存的私有复核索引，逐项保留原 manifest pin，并补充 `actions/` 或 `pmfs/` 解析路径。原 manifests、family、参数、RESULT 均未修改。`REGRET_RESULT_REVIEW_RAW.private.json` 保留唯一一次完整 stdout，`regret_result_review.draft_v0.private.py` 保留冻结前草稿；这些文件不进入公共发布白名单。

可公开：`regret_result_review.py`、`REGRET_RESULT_REVIEW_PREFLIGHT.json`、`REGRET_RESULT_REVIEW.json`、本报告及执行回执。代码只读输入并向 stdout 输出，CLI 需要 `--run`、`--reference`、`--preflight`；reference 可为原协议目录或便携路径描述 JSON。没有硬编码私有工作区路径，没有外部服务调用。
