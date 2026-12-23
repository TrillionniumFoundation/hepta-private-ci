# 固定 241 世界的 X85 表示别名审计

## 结论

在既有 177 个开发世界与已曝光 64 个验证世界中，没有找到“同一实际 X85 与合法 mask 必须采取互斥最优动作”的反例。逐项检查精确 V*、合法 Q* 与 gap，所有重复输入类内也完全一致。当前数据不能支持把收益不足归因于已证实的 X85 信息遗漏。

这是有限、已曝光、learned/OwnTableLaw 数据上的反证搜索；不证明全局状态充分性、h48 隐藏表示或现有读出容量充分。新增 Actor、DP 求解、拟合、参数编辑、新世界均为 0。

## 实际结果

| 项目 | 数量 |
|---|---:|
| 固定世界 / 状态 | 241 / 105,400 |
| 原字不同的 X85 | 92,582 |
| 重复 X85 类 / 成员状态 | 11,934 / 24,752 |
| 跨世界重复类 | 0 |
| 同 X85 而 mask 不同的类 | 0 |
| 最优动作集合交为空 | 0 |
| E6 / R3 / max(E6,R3) floor 集合交为空 | 各 0 |
| 正的单位 all-state regret 下界 | 0 |
| 类内 V* / 合法 Q* / gap 有差异的类 | 各 0 |
| 必要标量最大绝对误差 range/2 下界 | 全为 0 |

所有重复类中发生变化的原始状态字段只有 `history`。这不意味着任意历史都可以忽略，只说明这些精确相同输入类在当前 learned law 下具有相同的保存最优值。真实 pending schema 只有 source_tick、due_tick；不能虚构独立 reliability / observation_tick 字段遗漏。

## 冻结方法

第一份协议在实际分组和冲突检查前冻结。X85 是保存的 85 个 little-endian F64 字，共 680 原字节。先按原字分组，再分别处理 world 与六动作合法 mask；没有近似距离聚类。完整成员和全部集合保存在 `output/DUPLICATE_CLASSES.jsonl.gz`。

C241 原始图必须与原 241 learned 图逐字一致。每个输入有 SHA、大小、case 轴与 world 身份检查。对 105,400 状态的 395,534 个合法 Q，独立验证不可变保存 V* 下的一步 Bellman 等式、gap、完整最优集合与 first-legal 选择。114,134 条 continuation edge 项使用 Fraction；没有逆序求解或更新 V*，因此新增 DP 为 0。

使用完整最优动作集合交，而非比较单 argmax。另检查 `{a:Q*(s,a)>=V_E6(s)}`、R3 与二者较大 floor 对应的交集。Q* 使用最优 continuation，这些 floor 条件是共同动作可达标的必要条件，不足以保证实际神经策略及其后续行为达标。协议还预置不同 mask 下全部 720 个共同严格动作排序的可行性检查；本次没有该类实际实例。

同 mask 类计算 `min_a sum_s[V*(s)-Q*(s,a)]`，权重为单位 all-state 权重。它不是 root/NDU 收益下界；没有使用策略占用概率，也没有随机策略 LP。

第一份完成后另行冻结补充协议，保持全部类成员不变，再检查 V*、每个合法 Q* 和 gap。标量误差下界用 range/2，最小平方误差用 `sum(x²)-sum(x)²/n` 的精确公式，无优化器或候选参数。完整逐类数值记录保存在 `value_output/CLASS_VALUE_VARIATION.jsonl.gz`。全部冲突、差异和 witness 为空，原冻结结果未修改。

## 成本与账本

| 阶段 | CPU 秒 | wall 秒 | 峰值 RSS KiB |
|---|---:|---:|---:|
| 动作集合与一步等式 | 6.919973 | 6.924575 | 194,796 |
| 精确 value/gap 补充 | 0.995801 | 0.997109 | 82,784 |

两次科学事件约 7.916 CPU 秒、7.922 wall 秒；RSS 不能相加。第一份审计读入 31,075,966 字节、3,140 次固定文件读。上述不含此前 Actor/DP 的既有成本、元数据查找或归档传输。

ROG 正式 job 为 `1a29a0d114d-d253-553c`、`1a29a186c8b-d253-5674`，均 exit 0 且 durable。前置纯元数据 job `1a29a02b794-d253-5467` 的 launch_unknown / job_dir absent 原样保留，未换 key 重跑，不承担科学结论。详细 stage、来源与统计在 RUN_LEDGER.json。

## 能得出与不能得出的判断

- 当前没有可直接修复的 X85 精确信息别名 witness，不能把“状态表示有问题”当作已证实原因。
- h48 未保存。不同 X85 可能在隐藏映射中合并，固定读出也可能容量不足；这些问题需要另行冻结诊断。
- learned law 相同值不排除 learned 与 independent law 的模型误差。跨世界不可识别和单世界信息遗漏是不同命题。
- E6 图任务不能代替 Pocket4 321M Laya 的实际 checkpoint 质量证据。
- 241 世界全部已曝光，这是保存输出审计，不是新的 fresh 验证或模型提升实验。

## 复现与依赖

完整保留两个协议、两个脚本、两次完整结果、类日志、launch freeze 与输出 manifest。按 INPUT_DEPENDENCIES.json 的固定 Library 包与 SHA 恢复输入，按 freeze 的 argv 重放；原科学事件不需要再次运行 Actor/DP。Git 发布小型报告、源码、协议、摘要、依赖与账本；完整私有日志保存在 Library 包，模型不重复上传。

解释采用本仓固定理论稿：
[Representation_Repairability_Bounds_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15083ba7bb3ada1b1353b2e0c4a5f3633aaeb9b4/research/wsp_action_support_ceiling_20261221_0b80/Representation_Repairability_Bounds_ZH.md)。
