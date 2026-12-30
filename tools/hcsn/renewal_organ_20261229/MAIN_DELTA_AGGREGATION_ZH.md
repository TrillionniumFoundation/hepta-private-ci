# 主线后续 26 个提交的 HIA、剪枝与受控合并

从[上次目录复核](MAIN_DELTA_CATALOG_ZH.md)的 15ddd0fd611c925e8f027e2fabd78149a80aca33 到 ea65d299f50bd84cd75d0a80c7385edaaef4072e。GitHub 比较给出 115 个新增路径，110 个不同对象，去重后 1,612,140 字节。另一主机按原字节验 Git 身份，115 个 UTF-8、80 个 JSON、7 个 Python 语法树均通过，另含 24 个文档、3 个补丁和 1 个 hepta 文件。见[清单及结果](main_delta_aggregation.json)。在配有两次提交历史的仓库用 `python3 main_delta_aggregation.py REPO` 复核。此次由 GitHub 比较端点给范围，ROG 仅调用其中 inspect 复核内容，离线 git diff 是另一个核对途径。

上游路径均位于该提交的 research/ndu_portfolio_continuation_20261229。按研究问题拆分如下。

- hia_generation_admission_v1 的六个 u64 标量检查请求掩码、可用性、费用和版号。保留旧任务预算耗尽。新任务基线与候选共用同一产物，各 16 次 native、16 次 VM，四路相等，均 13,720 字节，原结论 unchanged。通过谓词不代表对预算的原子消费，更不能授权生产动作。这里没有重跑上游的 native。
- natural_inputs/shared_capture_copy_pruning_v1 的条件支配证明固定共同输入、费用、视频前缀和可行性，给定已付 query 时只保留五个 copy 计划。尚无这一版剪枝器的真实计算费用。编码生成新内容或有独立重用价值时须重新证明支配。
- compute_choice_ndu_theory_v1 V2 将八层生成与外层 setup 分开。若计划终态净回报上界 U、额外 setup 费用下界 f、合法基线回报下界 L 对当前信息可测且覆盖全部允许后继，那么 U−f≤L 可作停止充分条件。不能用单个成功样本把未知费用设为零。原四项同输出比较即便额外计算 W 为零仍有 setup 200000 与末槽 100000 差。
- controlled_lumping_ndu_theory_v1 V2 的逐动作精确合并要求真实可行性、执行语义、运行项与到各目标类的聚合率相等，类内概率要并入自环。连续误差与策略损失界使用有界终值。若手机草稿未确认、可用版号、预算或参数不同，单凭同一次输出相等就合并会丢掉下一步可行性。上游未给出本分支操作系统状态的真实率。

后三项是理论与设计档案。新的审阅记录不改变已发生的负收益，也不增加独立留出样本数。
