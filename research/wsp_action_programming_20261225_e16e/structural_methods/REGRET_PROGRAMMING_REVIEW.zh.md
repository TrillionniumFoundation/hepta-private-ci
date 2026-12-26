# Regret programming 只读审阅

## 结论

在本次读取的源码快照中，**Bellman regret、learned-law 全策略 occupancy 上界、平方 hinge 控制和向上舍入方向成立；未发现阻断候选生成的数学错误。**发现一个应在发布可复核证据前修复的文件 pin 路径缺陷。原 F64 策略的严格数值 regret 上界尚未构建，当前源码与 THEORY 已将数学保证限定为 real-affine 模型。

审阅开始时主线程告知实验尚未运行；本侧没有运行 teacher、拟合、ray、Actor、PMF 或新样本，没有改动 regret_programming 或其他主线程目录。源码在审阅期间由主线程更新过，下面行号对应回执中 `run.py` SHA256 `bebdbbb81cf5350aad3113b340be847f93067c658d846d08a38d2ad5dd2ac47a`，而非最初快照。

## 可确认的数学与实现

| 项目 | 核对结论 | 源码位置 |
|---|---|---|
| Bellman regret 单位 | `risk_graph.teacher` 的每个合法 Q 都等于 `baseline−COST+scale*score`，所以 `scale*(teacher_score−competitor_score)` 正是未归一化的 V*−Q*；当前调用成本在差值中消去，没有漏乘 scale 或重复扣费。 | `constraints.py` 第 43、51、53、57 行；`risk_graph.py` 第 92、100、101、108 行 |
| 轨迹恒等式 | 对选中动作，`V*−Vpi = g + P(V*−Vpi)`；终止动作的后续项为零。沿有限 DAG 展开即为访问概率加权的 regret 总和。累计费用已包含在状态中；固定 eta 的常数不影响策略价值差。 | `THEORY.zh.md` 第 7、10 行；`risk_graph.py` 第 79、116 行 |
| 全策略 occupancy | 根质量为 1；对子状态累加所有合法 continuation 动作只会扩大质量。归纳得到 d_pi≤累计上界，DAG 状态每条轨迹最多访问一次，故 `min(1,·)` 仍为上界。代码在所有前驱处理完后截断，再向后传播，顺序正确。 | `constraints.py` 第 6、11、12、16、17 行 |
| hinge 与 ties | 若竞争动作被 argmax 选中，则教师对它的优势 m≤0，包括 first-index tie。因此 `[kappa−m]_+²/kappa²≥1`。其他项非负，exact-zero regret 可省略；不需要逼迫策略复现无损 tie 的教师动作。 | `constraints.py` 第 54、57、60、68、73 行 |
| 单向舍入与固定项 | RHS 是 `kappa+base_comp−base_teacher`，由两个 F64 word 分别精确转分数后相减。RHS 和正权重上包络都会增大目标。矩阵行只复制或变号一个特征块，两个动作占不同块，没有额外浮点相减误差。不可调 pairs 保留精确常数。 | `constraints.py` 第 24、63、68、76、77、80 行 |

全策略上界只针对当前固定 learned 转移规律；它不自动覆盖 independent law。`teacher_occupancy` 使用 d_teacher，只是预声明消融，不能控制离开教师轨迹的新策略。代码已经正确分开这两种解释。

## 一个实际证据问题

**R1：嵌套文件的 manifest pin 丢失目录。** `run.py` 第 38 行返回 `file=str(path.name)`。第 53 行写入 `actions/<name>.json.gz`、第 83 行写入 `pmfs/<name>.json.gz`，但第 56、84 行的根目录 manifests 只保存 `<name>.json.gz`。按标准 `output_root / entry['file']` 解析会找错文件；两种不同 artifact 还具有相同 basename。

这不改变本进程在内存里计算的指标，也不改变第 162 行显式拼接 `actions/` 的 mismatch 读取；它影响通用回放与证据闭合。主线程随后报告本次源码已冻结并正在运行，因此不应改动运行中的源码或原始输出。可在运行结束后另存派生复核索引：保留原 pin 和文件 bytes/SHA256，明确补充 `actions/`、`pmfs/` 解析目录。未来代码版本再修正 save 的相对路径。本侧没有代改。

## 必须保留的数值与声明边界

1. **solver 的 `loss` 不含 fixed constant。** 固定项在 `constraints.py` 第 80、91 行保存，`run.py` 第 127 行附入 fit 记录；若报告完整 regret surrogate，必须合并同一 scope 的 fixed constant。`fit_actions.objective` 返回的 F64 数值及 numerical dual gap 都不能直接充当严格上界。当前 THEORY 第 28 行已有正确限制。
2. **真实 F64 策略需要另行连接。** 向上 RHS/weight 证明的是对精确 real-affine 内积的单调性；它不控制 BLAS dot、加法、平方或归约的实际误差。第 164 行记录的是 ray 预期动作与原 F64 动作的差异，完成标志不会要求差异为零。即使某 ray 为零 mismatch，也不应把另一个点的浮点 loss 视为已经严格认证的 regret 上界。当前实际 F64 PMF 验收仍是结果依据。
3. **固定 eta 保证不等于三个硬预算。** 在 177 世界等权下，`teacher_F_eta = average(V*)−eta/4` 正确。若未来能给出有效上界 U，才有 `F_eta(pi)≥F_eta(teacher)−U`，再由 `J(pi)≥F_eta(pi)` 推出相应结论；较低 surrogate 本身不证明 mean、CVaR、calls 三预算同时通过。

审阅末尾看到主线程已补入 independent-law child/fee 结构核对、显式传递协议中的 direct/Adam 迭代上限，以及 `test_regret.py`。测试源码覆盖 288 个合成策略的 Bellman/occupancy、729 组 score/tie 的 hinge、5 个有符号与下溢舍入值；**本侧只读了测试源码，没有重跑或据此声称新的测试通过结果**。当前仍未看到针对 `compile_constraints` 的小型集成 oracle；这不是已证实的公式错误。

后续状态：主线程明确报告上述 288-policy 与 729-score 检查已经通过，并启动固定实验。本侧只读取执行 INTENT，确认五份 regret 源码及已审相关依赖的身份与回执一致；没有读取运行中数组、重跑测试或更改本次运行。测试通过属于主线程报告，运行最终成功与否尚不在本审阅结论内。

## 已完成的次级统计报告

`FRESH_SECONDARY_REPORT.zh.md` 与 `FRESH_SECONDARY_RESULT.json` 已完成并保持原身份。96 项下界全部变紧，mean 正下界 0/48、calls 8/48，没有新增阳性；分析明确标记 secondary，原预注册 Hoeffding 输出保持不变。本次 regret 审阅没有重跑该分析。
