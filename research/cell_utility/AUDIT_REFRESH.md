# 两仓分支进展复核

[主线审计](AUDIT.md) · [两轮引用变更](recheck/heads_1802.json) · [差分程序](recheck/branches.py) · [单元检查](recheck/test_branches.py)

2026-12-24 UTC 11:48 和 18:02 分别枚举两仓所有公开给当前账户的分支头。Hepta 为 5,901 → 5,905，Chain 为 239 → 241。两轮之间 Hepta 有 12 条新增或移动，Chain 有 5 条，均无分支在终点消失。其中包括两个默认分支和两个本次研究分支。其余 13 条变化逐一读取尖端提交。中间曾出现又删除的引用不在比较中。只发布分支总表的排序摘要和有变化的条目。大合并或档案提交的文件列表可被服务在 300 项截断。本页不作全分支逐行审计或执行认证。

第二轮两个 main 与[已扫描目录](inventory.json)锁定提交一致。研究分支上的数值和候选不能加到 main 的可执行能力。下列均为对独立开发线的原始提交、源码或作者实验记录的核对，未经本轮在其宿主上重跑。

## 实际学习、状态与采纳

| 观察 | 对本轮研究的约束 |
|---|---|
| [MEM 调用](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089)与[执行记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f306261003a8daa5fb63c5041c59c1d090b150f/research/cell_system_audit_20261223/mem_conditional_credit_v1/accepted_prefix_public_v1/README_ZH.md)使用一个已保留的前缀、人工结果 0、一次原生 BEGIN 和 RETURN。偏置从 8,388,608 改为 7,864,320。精确损失从 1/64 到 225/16384 | 差为 −31/16384。旧参数、执行者状态与 21 次预算未变。测试后另有格式和局部代码整理。既无独立未来任务，也没有新采用记录 |
| [七谱系设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7f306261003a8daa5fb63c5041c59c1d090b150f/research/cell_system_audit_20261223/HIA_SEVEN_LINEAGE_IMPLEMENTATION_PLAN_ZH.md)划分感知、记忆、预测、控制、验证、动作、学习职责，共用身份与恢复约束 | 实例数可以变化。设计的四种核家族没有全部实现。角色接口和机器数量分开统计 |
| [两代 112 次选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9c07c4d5bbec648e036b6b40bb6fb8a9abb5c35/research/seven_cell_20261224/TRANSFER112_ZH.md)全部保留原模型。96 个变化候选的未调整结果均更差。特定固定盒内读出的 Brier 下界约 0.23677 | 同一研究的[条件分化](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a9c07c4d5bbec648e036b6b40bb6fb8a9abb5c35/research/seven_cell_20261224/NICHE_ZH.md)全分组为 0.19099，递归混合 0.20222，趋势回归 0.19458。应检验表示和条件划分，单改优化器受固定函数类限制 |
| [语音折叠选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4abc9f3ff9ea552fc48bc7dc154ba548c4138320/tools/hcsn/hx_strip_20261224/voice_rule.json)的默认和所选准确率约 65.60% 和 68.56%。[带误差反馈](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aa55b7e6aced94174868de1d169de5f11c8afc13/experiments/multimodal_output_portfolio/joint_feedback_20261224/NOISE_ZH.md)在回答独立随机且费用为正时的四个模型都直接停止 | 五折选择不能视为新说话人终验。反馈误差和先验错配都应计入有用性 |
| [端点独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/13a05d62b890f0d782cd66a90f7795fe3ca4cad7/research/ndu_completion_20261219/e96_reference_projection_20261222/numeric_endpoint_state_qualification_v1/independent_review/REVIEW_ZH.md)限制在十项端点资格程序，未执行真实端点或模型 | 数值程序可审阅与 NDU 实际收益需要不同证据 |

## 宿主与链

* Hepta 的[分词器分阶段诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c9603ea36f9b67fdf19d69672e4c5358a9dafa0)限定七种原始载荷。[诊断发布候选](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9a6673c4d05cc985df642cba4a23e771b3f77567/docs/public-diagnostic-artifact-boundary-v1.md)缩小两条流程七处上传范围。本研究只交付聚合值和可复算程序，保持原始消息、网络参数及可逆局部文本表不外发。
* [Source100 集成](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8366f8693acfcd5392e82d95241af55909fad3cb)保留主线历史与脱敏，不能把旧二进制的成绩移到新合并树。[Row657 合并候选](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/11ef31d616f62660ba0169cc513dabb442c92ed6)恢复 JSON 传输预算和输入处理，不能替代端到端训练检验。
* Chain 的[原生 HIA 观测](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/838730c7859569cd116378aeee9060f521efb1ac)覆盖独立版本的提供者、运行时及性能。[Worker 管道借用约束](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3abe0e31bfd8ec4e59f4533bcf03c056447bea00/hia/platform/worker_pipe_borrowed_v1/CONTRACT.md)给出了有界尝试和共享输出预算，保留原调用者的超时、退出清理等责任，尚未通过完整 Worker 资格。没有据此推断原生 Cell 的吞吐。
* [Chain 发布材料修订](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/15c4387d64e333a66e4d4b801c19f940bdd7002f)记录 4,337 项上游脱敏和 67 个不恢复的退役路径。它保留归档校验所需的固定材料，未改变运行时或激活。不得将归档既有的重复回放当成新挑战。

分支快照程序按名称排序，把各行规范化为分支名、制表符、完整提交、换行。对 UTF-8 总表取 SHA-256，仅作重读一致性比较。输入为分别保存的两组 git ls-remote 输出。后续分支继续变化，使用更新的快照需单独保留时间范围。

~~~bash
python3 -B -m recheck.branches "$SNAPSHOT_DIR" .refs .1802
python3 -B -m unittest recheck.test_branches
~~~
