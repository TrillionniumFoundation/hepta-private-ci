# 原 owner 投影重放：独立统计与区间复核

日期：2027-01-02。范围为本目录 contracts.py、replay.py、test_replay.py 的研究接口及 REPLAY_RESULT.json。复核者未编写这些文件；不将 Python 投影称为经认证的 Rust 回执、生产采用或 NextUse。

## 1. 结论

修复下述观测终点问题后，未发现本次读取版本的配对方向、效用尺度、区间传播、R2 调用或数值错误预算存在缺陷。该结论以原任务/费用语义和统计假设真实成立为前提；输入投影校验没有证明它们。

输出固定保留 input_authentication_verified=false、production_profile_available=false、authorizes_adoption=false、selection_eligible=false、next_use_verified=false。这些状态与当前研究范围相符。研究序列化摘要只做一致性绑定，不承担原 owner 认证。

## 2. 本次发现并修复的具体问题

初稿的 correction 链只检查每一行自己的 observed_at≤latest_observable_at，没有把 latest_observable_at 绑定到原任务终点。

独立构造的反例为：原 Pending 行的 latest_observable_at=10；随后用同一 episode、同一 profile、正确 predecessor 提交 Terminal(observed_at=11, latest_observable_at=11, finalized_at=14)。初稿接受并得到数值越界。这里换了观测窗，不能自动解释为同一固定结果的延迟恢复；它可能改变估计目标。

作者在 PairPosition 加入候选和基线各自冻结的 latest_observable_at，并要求所有根行及修正行与该值精确一致。复核者执行了三个定向检查：

| 检查 | 修复后结果 |
|---|---|
| Pending 截止10，修正改成 observed=11 / latest=11 | ORIGINAL_ENDPOINT_CHANGED |
| 第一条根记录把冻结截止10改成11 | ORIGINAL_ENDPOINT_CHANGED |
| observed=5仍在原截止10内，仅 finalized=14晚到 | 接受；数值结果等于原完整前缀；样本数仍24 |

这样同时阻止端点扩张并保留合法迟到恢复。冻结端点的来源、clock/时区语义和原 episode 合同真实性仍须由未来原 owner exporter 认证；当前研究 pin 本身没有该权限。

## 3. 数值与恢复语义

每个终结的单侧效用为 Q32 整数除以 2^32，范围 [−1,1]。Higher 使用 (candidate−baseline)/2，Lower 使用相反差，所以 R2 得分均在 [−1,1]。阈值必须属于这个已除以2的尺度；若业务阈值指原始效用差，应在冻结合同中先相应转换。

pending、censored 或缺失的一侧使用 [−1,1]；Higher 差区间为 `[(candidate_low - baseline_high) / 2, (candidate_high - baseline_low) / 2]`，Lower 差区间为 `[(baseline_low - candidate_high) / 2, (baseline_high - candidate_low) / 2]`。这是正确的逐路径保守区间，不要求缺失随机。原位重放全部注册位置，故恢复、重复查询和增加 correction 记录不会增加样本数。

已终结值发生变化时抛出 FINALIZED_VALUE_CORRECTION_REQUIRES_INVALIDATION 是正确边界：原点区间若已不包含真实结果，原 R1/R2 支配证明不能继续沿用。数值相同的修正不改变结果。重新计算 R2 前缀而不是接受调用方任意 sticky 状态，也符合原证明。

本实现验证唯一 ID、原位置和若干一致性，但不验证新任务独立性或条件均值。多个不同 episode ID 仍可能来自同一个相关学习问题。统计单位应由真实 unit_profile 与实验设计保证，参见[四格协议](../vision_20270102/FACTORIAL_METAIMPROVEMENT_PROTOCOL_ZH.md)。

## 4. 错误预算的准确范围

令 family_alpha_ppm=A、冻结比较数K。实现选择

\[
D=\lceil 10^6K/A\rceil,\qquad K/D\le A/10^6.
\]

向上取整方向正确。示例 A=60000、K=2 得 D=34、family 上界1/17；D=33则超过所留预算。R2 数值域不支持的 D 被拒绝。完整原 journal 的消费和、余额、anchor、head 及计划一致性是必要的账本投影检查。

这个 family 界成立还要求：每个注册比较满足 R2 条件原假设及合法区间条件；该预算是为这整组声明保留的；其他比较/轮次的全部预算仍计入原全局账。不能把已经用于旧 gate 的同一份预算，再用于新增 R2 的另一组选择，却不计增加的多重性。

fold_count 在当前重放中不是额外的数值检验分组；若生产计划将不同 fold、evidence kind 或保持判据作为分别可选择的声明，必须在正式合同里明确其预算与K，不能依靠一个字段存在推定已覆盖。当前新 evidence kind 没有现行 Rust exporter/采用通路，这些义务仍待生产接线。

## 5. 冻结身份、作者证据与独立检查

本次读取的 REPLAY_RESULT.json 记录作者的32类故障拒绝及原位恢复。复核者未重跑完整测试套件，只执行了问题发现和修复后上述三个定向案例；检查了最终代码的端点绑定与有序 artifact pair pin。

| 文件 | SHA-256 |
|---|---|
| contracts.py | e2b8d222a7134bc7aa93e65868d512c901772ae8922839fcb2e561ca08656f67 |
| replay.py | 452c70607edfe6ec0abf9173850b8a64c2ad6f3f9b1c5e9841cb7a66adcd317a |
| test_replay.py | 62a8850e8c2ba92b5290269104553b9be8c64b047153aef29180a171f0041c74 |
| REPLAY_RESULT.json | 60d5b63a2bf7d85c051548e748d1a8468222e4f51ca2f6e34069bd84d383db48 |

CI 命名修复复核：Codespell 2.4.3 报告临时上下界变量命名问题后，作者仅将四个局部标识符扩展为 candidate_low、candidate_high、baseline_low、baseline_high。本复核对修复前源码应用该标识符映射后，其抽象语法树与新源码完全相同，且原程序没有按字符串读取这些局部变量的路径。计算与重放语义保持；本次只做静态等价核对，未再次运行测试套件。上表已更新源码及作者新输出的摘要，修复前运行证据仍由作者保留；没有增加拼写豁免。

冻结 R2 reference 的摘要校验存在，未改其数值实现。实际 source receipt 认证、全费用聚合、可预测抽样、原风险计划登记、原子持久化与下一任务消费仍需在原 owner 中落实。这里关闭的是研究重放中的观测终点可被改写问题，没有关闭真实 RSI 或生产采用的全部义务。

