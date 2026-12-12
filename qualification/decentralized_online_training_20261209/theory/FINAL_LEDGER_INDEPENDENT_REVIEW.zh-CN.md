# Clustered net-usefulness V2 独立审查

日期：2026-12-09。审查者与补丁作者分开工作；本审查没有直接修改被审查仓库代码。

## 结论

最终三个文件在已声明的**本地、条件统计研究组件**范围内通过本次独立审查。初次审查重现了一个合法并发读取错误和一个子进程测试路径错误，作者已修复；最终原 V1 与新 V2 合计 **27 项测试实际全部通过，耗时 9.290 秒**。另外的独立故障注入确认了跨表更新原子性和修复后的读取快照一致性。

本次没有发现阻断这个本地研究补丁的剩余正确性问题。该结论不扩展成真实用户抽样、跨机器风险份额唯一性、权限授予、生产部署或链上奖励成功。

## 被审查的精确文件

| 文件 | SHA-256 |
|---|---|
| `scripts/dev_clustered_usefulness.py` | `264d9268b13783e9ee3ad4e3d66ed309f84121b4a954988ed2692e001d4db40c` |
| `scripts/test_dev_clustered_usefulness_v2.py` | `6a1ccded380916a7851bd950573d4ef3621a8545ef97ecc6f18a54e569819564` |
| `docs/development/CLUSTERED_NET_USEFULNESS_V2.md` | `ee8ff0e2d9b6dc8f5fd87cc574f0a5868ed82100ed5a7925cfe16f4780ea72fc` |

审查前实际执行 `bash scripts/project-preflight.sh`，返回 PASS、26 packages、当前分支 `fix/chain-usefulness-mixture-20261209-0910`。本审查仅覆盖这三个文件及其复用的 V1 账本语义，不代替整个仓库的 Cargo、Clippy 或其他发布验证。

## 1. 已发现并闭合的问题

### F1：两个自提交查询可能读到不同版本的账本

初版 `observation()` 先读取 `trials`，随后在 V2 的 `retained_state()` 中读取 `mixture_state`。两次 SELECT 之间，另一个合法连接可以提交一个完整 cluster。旧的 trial count 和新的 mixture count 随后触发 `MIXTURE_STATE_COUNT`，即使数据库状态始终合法。

独立审查用确定性交错重现了该问题。它造成有效状态的假拒绝，是读取可用性与一致性问题；没有据此声称可伪造 useful-work 授权。

最终代码在 `read_snapshot()` 中建立同一个 deferred read transaction；如果已经处于完成操作的 write transaction，则复用它。`observation()` 的全部跨表读取都在这个快照内。独立 WAL 时序复核确认：首次读返回一致旧状态 `closed=0`；另一连接在其中完成提交；下一次读返回一致新状态 `closed=1`。没有混合两种状态，也没有再触发假拒绝。

### F2：直接运行测试时，崩溃子进程没有模块路径

初版 V2 测试从仓库根目录执行 `python scripts/test_dev_clustered_usefulness_v2.py` 时，父进程可以导入 scripts 内的模块，子进程 `python -c` 却没有相同路径。实际运行 13 项测试、1 项失败，报 `ModuleNotFoundError: No module named 'dev_clustered_usefulness'`。

最终版本显式为子进程加入被测 scripts 路径。真实进程退出测试因此运行到了预设 `os._exit(77)`，随后完成冷恢复检查，而非提前在 import 阶段结束。

两项原始失败和初始源码 SHA 保留在 `INITIAL_LEDGER_REVIEW_FINDINGS.json` 与 `ledger_independent_review_probe.json`。最终成功输出另存在 `ledger_review_after_fix.json`，没有覆盖原失败。

## 2. 交易原子性、恢复和重放

### 原子完成

`complete_cluster()` 在同一个 `BEGIN IMMEDIATE` 事务中验证顺序、核算完整 measurement、更新八个资本和 score sum、写 cluster 完成状态、写总资本与首次越界状态。V2 的 `advance_wealth()` 在外层事务内执行，没有独立提交。

独立进程故障试验在 `mixture_state` 更新之后、cluster 和 trial 完成提交之前调用 `os._exit(78)`。冷重开后，所有资本、count、score sum 恢复为先前值，已提交的 membership intent 仍为 pending。随后正常完成只累计一次，重复完全相同的 completion 返回相同结果。

作者增加的 SQL trigger 在 trial 更新时主动 ABORT，同样使前面的 mixture 与 cluster 更新整体回滚。该测试与真实进程退出覆盖不同失败点。

### 原子保留风险份额

`reserve()` 先插入 trial，再调用 V2 的初始化钩子，再增加全局 trial ordinal；三者同属一个事务。独立检查在初始化钩子完成后抛出异常，确认 trial、mixture row 与 ordinal 一起回滚，所有相关表行数仍为零。

这与“已保留风险份额不退款”一致：只有 reserve 已提交后才能暴露本次评估样本；成功保留的份额不会因 exhaustion 或后续崩溃退还。未提交 reserve 的失败不能被当作已授权进行样本暴露。

### 幂等与不利样本处理

已完成 cluster 只有 measurement 完全一致才接受重放；变更结果被拒绝。未完整提交全部预声明成员不会推进资本。已有 pending cluster 不能被跳过而继续同一候选的后续 cluster。全局 members 表阻止在同一账本中按相同身份重用已暴露成员。

这不能判断两个不同字符串是否其实代表同一用户、同一数据或同一试验，源码与输出也没有作这种声称。

## 3. 风险预算、停止规则与混合资本

### 单候选统计有效性

七个固定 bet 为 \(2^{-1},\ldots,2^{-7}\)，第八个只根据过去已完成 cluster 的精确 score sum 与 count 计算。全部 bet 都在 \([0,1/2]\)，每个因子至少为 \(1/2\)。八个分量权重各为 \(1/8\)，严格和为 1；实现比较的是混合均值，不是事后挑出的最大分量。

只要在包含所有并发已暴露信息的历史 \(\mathcal F_{t-1}\) 下，真实净增益满足条件 null，且输入区间真的包含完整损失与成本，保守 score 有 \(\mathbb E[X_t\mid\mathcal F_{t-1}]\le0\)。各资本与其固定混合因此是非负 supermartingale。Ville 不等式支持任意观察时刻的首次越界门，不需要为了该有效性假设每轮 i.i.d.。

最少观察数、最多观察数以及第一次越界即停止，只是缩小这个越界事件，不破坏上界。反复清零资本、对失败候选退风险份额，或选择最高资本分量后仍用原阈值，会破坏这一推导；现有方法均未这样做。

### 终身风险份额

第 \(j\) 个候选获得 \(\beta/[j(j+1)]\)，保留顺序在本地事务内递增。其总和不超过 \(\beta\)。V1 与 V2 使用不同 schema 和不同数据库；V2 不是对旧资本和旧风险序号的“迁移重开”。

多个版本或 owner 需要事前由外部风险 owner 分配互斥份额 \(\beta_i\)，且 \(\sum_i\beta_i\le\alpha_{total}\)。文档与测试明确说明，创建两个都配置完整 \(\alpha_{total}\) 的本地数据库不会自动共享一个全局预算。这个外部唯一性问题仍是系统集成要求，不能由本地表结构的测试宣布解决。

### 一致性与有限功效

另一个严格条件下的结论是：若实际观测的保守 score i.i.d.、均值 \(\mu>0\)，且没有行政截断，那么可预测 bet 收敛到 \(\mu/2\)，第八分量的平均 log 增长至少 \(\mu^2/4\)。混合资本至少为它的 \(1/8\)，故最终检测概率趋于 1。证明逐式核验通过，详见 `MIXTURE_PROOF_REVIEW.zh-CN.md`。

实际代码的 4,096 个 cluster 上限仍可给出 inconclusive。真实效用均值为正但测量区间太宽，可能使保守 score 均值非正；一致性结论也不覆盖这种情况。条件均值 null 不能偷换成选择性、变化分布下的一个边际平均数。

## 4. 功效计算的独立检查

检查了 `chain_audit/study_mixture_power.py` 的边界递推与首次越界 DP。固定正 bet 的资本只依赖时间和正号数量；混合的阈值边界每一步只能保持或加一，故脚本的整数递推成立。DP 在首次越界时吸收路径，并保持“吸收质量+存活质量=总质量”，没有把最终时点尾概率当作首次越界概率。

自适应分量的资本依赖整个先前顺序，不能直接压缩成正号数量。脚本正确地只计算七个固定分量、保留它们实际的 \(1/8\) 权重。因为省略的第八分量非负，该 DP 是**完整混合检测概率的下界**，不是完整混合的精确概率，也不是 false-positive 上界。

在人工独立正负一模型、正号概率 \(11/20\)、真实保守均值 \(1/10\)、阈值 40、最少 20 个和最多 4,096 个观察的设置下：旧 V1 检测概率约为 0.085666547；新完整 V2 至少为 0.999553870。较短时域存在资本分摊代价，文档保留了初期新下界更低的结果，没有声称普遍支配。

历史原版 fixed bet \(1/2\) 在该正均值环境有负的期望 log 增长。文档进一步利用平方根资本的 supermartingale 给出无限时域命中概率上界 \(1/\sqrt{40}<1\)，因此不一致性的论证成立，不能只靠“资本趋于零”推断永远未曾越界。

公开固定序列上的 SQLite 811 越界/4,096 耗尽是可重放的控制实验，不能当作实际随机检测功效或真实用户 NDU 结果。

## 5. 统计效用与真实系统价值

V2 改善的是对**所输入的保守净增益序列**的统计检测能力。它不自动修复这些增益的定义、来源或因果归因。例如复制完全相同的 Cell 会稀释逐参数 ridge 正则，造成真实测试误差下降；更强的检验可以确认下降，却不能把它解释为新增功能或独立用户贡献。评估仍需同功能正则强基线、当前共同父版本、去重和完整成本。

输入的 loss/cost 数值是否真实、任务抽样是否新鲜、区间是否包含真实值以及不同身份是否独立，均为外部前提。最终输出的 authenticity、useful-work、adoption 和 settlement 标志保持 false。没有新增支付、权限或生产部署方法。

## 6. 实际执行的核验

| 核验 | 结果 |
|---|---|
| 仓库 project preflight | PASS |
| 初始 V2 从根目录直接运行 | 13 项，1 项失败；原始记录保留 |
| 初始合法并发 interleaving | 重现 `MIXTURE_STATE_COUNT` 假拒绝 |
| 最终 V1+V2 目标测试 | 27/27，通过，9.290 秒 |
| 独立 WAL 快照 interleaving | 旧快照与后继新状态各自一致 |
| 独立 mid-update 真进程退出 | 未提交完成整体回滚，intent 保留 |
| 独立 reserve 钩子异常 | trial、分量状态、risk ordinal 全部回滚 |
| 数学证明逐式审阅 | conditional validity 与限定一致性通过 |
| power-study 实现读审 | first-passage 整数 DP 与下界解释一致 |

这些核验解决了本次发现的具体风险；没有以额外重复测试替代真实轨迹接入和系统收益的下一步实验。
