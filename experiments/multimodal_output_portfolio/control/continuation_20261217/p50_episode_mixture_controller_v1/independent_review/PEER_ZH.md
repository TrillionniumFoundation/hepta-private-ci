# P50 回合级两列控制器：独立数学、保存数据与源码审阅

## 结论与冻结范围

绑定作者最终 DELIVERY `d410844402c218c1e50c505f9f4b9d0be7ef374e`，SOURCE `de75c9f9e154cbeb5fd8e97ad76beeebe0d4df6e`（666 行、38,369 B），INPUT `fa8b4d910cec132cc5a6c2b0392e17972ebc6b46`。完整初稿 655 行、到最终版的精确文本增量及最终 METHOD/CONTRACT/BUDGET/PROCESS/INPUT 均已读。在所声明的固定 677d、保存公共历史、外部均匀票概率接口内，未发现剩余数学或静态调用阻断；不要求改源码。

本审只执行独立保存数据 reader 与小的整数/Fraction 附核。未导入、AST 编译或执行候选控制器，未运行 RNG、模型、codec、LP、DP、exp/log、H/CI 或写 ref。没有实际熵源、部署或新机器 forward 结论。

## 独立保存数据闭合

1. `read_saved_data.py` 的 8,627 核均通过：原 failed59 XZ/ZIP 身份、八训练树、608 原媒体段 SHA、584 叶对应、完整公开 framing、64 public 与 40 feature 组均独立复核。原失败历史保留；没有重新 target 评分。
2. 全部 69 policy 列与 64 slack 列均核。每个列的 9×5 counts 是 D16 正整数表，和 16、单格≤10、全部有序 `2n_i+n_j≤22`，原 flow/minmass 与该域 alias 全成立。
3. 逐列重建完整 45 occupancy，并由原 chance 系数逐叶检查法则。列下根质量、第一层和第二层 chance 均只计一次；73 叶含零概率与 FAIL 记录没有剪去。
4. 最终正 policy 权重精确和为一；slack 不被当作采样列。两域支持数均为 `[1,2,2,2,1,1,1,1]`。完整 occupancy 混合与原证据逐词有理数相等，所有原 E/F 与每域 32 个 κ 全通过；同 c± 和全局先平均 cost 再翻译 CE 的口径相同。
5. 本 reader 复核保存 catalog/证据与已给指数区间的线性算术，不重证未保存全部列的 pricing 最优性、不重新证明 exp/log 包络。全局最优性范围沿作者所引用的先前完整 P50 与四-log 审阅，不能把本次 69 列遍历另称一次全局求解。

## 随机化、行为化与可观察性

6. 固定公开 root 先抽一次完整列 J、回合内保持 J，给 `P_mix(leaf)=Σ_j w_j P_j(leaf)`。子节点行为化必须用后验 `w_j reach_j(h)/reach_mix(h)`，不能在每节点按旧先验 w 重抽。保存全部后验与 occupancy 比率已核同。
7. 当前 feature 别名仅为同首动作的等 chance ± sibling；逐列 reach 相等且行 counts 相同，故后验也相同。public text± 同理。完整公共根/历史和 88 B actor 输入逐字构造，不把 context、目标、σ 或摘要作为额外决策 feature；跨根没有偷偷合并或拆分。
8. 这实现的是显式回合记忆的有限表扩展。行为化概率可能不在 D16 网格；不能据此称一个原 D16 表、原 115 参数 NN 或任意未来状态已实现该最优法则。
9. 每域 contexts 1/2/3 的第二成员各有一个原 floor 为负，而混合 floor 为零或正。故保证是固定公开 input 下对列随机性的条件期望，不是 seed/列条件、逐路径或每个成员的质量保证。

## 32 次有限拒绝的必要边界

10. 最终 source 与文稿已采纳 32 次（不是旧稿 64 次）和 65 B 位带上界。`begin(root,ticket)` 的票均匀于 `[0,D)` 是明确的外部概率前提；合成位带与票区间边界测试只检功能，不认证真实独立公平熵。
11. 原 8,627 核报告中的采样附录按旧稿 64 次保留历史；最终 `FINAL32_SAMPLING_ADDENDUM.json` 另以 112 个纯数据/身份核重算 32 次的精确概率，不重跑整个 reader 或控制器。
12. 对固定 root，满额独立公平位带下失败概率为 `f_c=((2^k-D_c)/2^k)^32`，成功条件下列分布精确。但筛全 cohort 成功样本后的 root 概率是 `(1-f_c)/Σ_i(1-f_i)`，实际两域均非 1/8。不能删掉 UNKNOWN 后沿用原全局 CE。
13. 六个非平凡 root 的 f_c 严格正。若 UNKNOWN 记成 text=0 的 FAIL，其无条件 text 均值 `1-f_c<κ_text=1`，因此不满足原饱和 floor；无 payoff 定义时完整 NDU 未定义。极小失败率不是精确 floor 的容差。最终 METHOD/CONTRACT 已准确保留此限制。
14. 只有外部均匀票假设，或固定 root 下成功条件 law，承接理想混合证明。固定有限公平位总是返回的映射不能精确实现这些非二次幂分母；未声称实际 bounded adapter 实现无条件原 LP。

## I/O 与运行边界

15. 最终七个作者文件逐字身份同 Git；11 输入 5,651,532 B，七输出 cap 合 2,916,352 B。单进程 CPU60/61、AS256 MiB、100s cooperative work、110s alarm，原 inherited limit 只收紧，无独立外部 watchdog/cgroup 声明。失败 prefix 或未完成出版不能被当成成功控制器。
16. 最终增量保 source/INPUT 末端重读、短写 UNKNOWN、32 次位带限制与真实 limit receipt；原数学和决策输入未改变。候选执行、实际 runtime、sampler 成功率及资源实测仍为 null。额外随机/查表/计算成本不在旧媒体 fee 中。

结论仅覆盖本冻结准备包与上述保存数据及概率前提；ROOT 可据完整审阅决定唯一正常数据/功能验证。任何 live controller 采用仍需相应 kernel、完整 law、资源、熵接口与质量/CE 门，本文不授予自动采用。
