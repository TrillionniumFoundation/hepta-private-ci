# Pocket4：消费层容量与已有更新资格的整合

本记录只整合已完成的参数证明、接口执行及历史原件审查。完整 72 个新增文件已随 HeptaTrader 提交 b939d5139a3b5c8c34b765a19d71f6abc019b6ba 发布；该研究目录共 195 个逐字核对文件。源码与原始 manifest 以该固定提交为准，不在本仓重复建立另一套可漂移的副本。

## 目标必须与可达集合对应

[完整容量和 planner 包](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/capacity_planner_v1/README_ZH.md)绑定 child 原 PRICE profile 和独立 parent 训练期比较器。理想输出为 q=(a+wp)/s，a=prior−w·mean，s=sum(a)+w，p 属于七维闭单纯形。不能把保存的二进制常数无条件替换成 s=1。

若希望第 j 类成为最大值，必要条件是每个 k 都有 w(1−mean_j+mean_k)≥prior_k−prior_j。闭单纯形中的顶点仅给理想概率像的条件，不证明有限 softmax、首索引并列规则、实际网络或编辑预算可达。原浮点程序的排除界另有数值误差分析。

child 的七个必要 w 下界为 0.2893385725653128、0.09880173090674708、0.02702843836483114、0、0.11070794216189615、0.14148246278211712、0.2150503284342039。其原 cap=0.09029649466914888；独立 parent 比较器 cap=0.09012180778832085。保持先验和中心化统计固定，即便放宽至 cap，0、1、4、5、6 仍被排除。这些比率不是建议的新参数，也不授权放宽 consumer 合同。

[接口源码](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/capacity_planner_v1/frozen_consumer_planner.py)按 profile 身份和 goal_kind 返回：
- 五个被排除的 PRICE_ARGMAX_CLASS：拒绝仅靠上游权重搜索的计划。
- 类别 2/3：NOT_RULED_OUT，不等于可达。
- Brier、概率校准、NDU：不在这份 argmax 证明范围内，不拒绝相应优化。

实际有界执行为 21 次合法接口、8 次非法输入拒绝、84 个两两必要条件及各 14 个 cap 界/比率；supervisor 0.128843374 秒，真实 exit 0、child 已回收。新增模型、consumer、85 行读数、保存 logits、拟合及候选参数选择全为 0。[实际独审](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/capacity_planner_v1/PLANNER_INDEPENDENT_ACTUAL_REVIEW.json)通过，未重算约束或重放接口。

此限制说明特定目标不可实现，不能单凭它认定收缩校准是错误设计。弱特征下强先验可能提高概率质量；是否应改消费层仍需训练集分析和未暴露数据验证。

## 实际模型结构与历史资格

[分层审查](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/original32_layered_review_v2/A7_A10_LAYERED_LIMITATIONS_ZH.md)确认实际网络对七个选项使用同一个 LayerNorm → 768×768 Linear → erf-GELU → 768×1 Linear scorer。PRICE 的 RowLoRA 参数并不是七行独立分类头。冻结 encoder 与缓存表征下的 merged 权重限制，不能直接搬成任意未合并 F32 因子执行的保证。

A7/A10 在原 32 行开发缓存和原预算下给必要界：31 个错误均仍被原预算排除；要让至少一个错误不再被联合界排除，预算倍率须超过约 3.2532；逐个不再被排除须超过约 6.7105。后者不代表同一修改可同时修复全部错误，也不是放宽预算的建议。原 F64 推导没有向外舍入，A8 的因子分解数值反例仍保留。

[A14/A15 原件补充审查](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/original32_layered_review_v2/A14_A15_SUPPLEMENT_ZH.md)绑定同一 base/parent/child 与 RowLoRA 源：
- A14：146 次历史完整 encoder 调用，72 对 PRICE/ACT logits 字一致；两次故障恢复完整重放一致。worker 100.4533 秒，owner 104.8567 秒。此前 lease 忙导致 0 前向、exit 1 的失败记录保留。
- A15：20 次真实参数容器上的固定合成 Adam 事务，加 8 次参考 optimizer 调用；六因子、梯度、generation、参数组和 Adam 状态恢复。worker 4.9176 秒，wrapper 5.4970 秒。没有数据行、forward 或目标学习步骤。

这些既有资格消除了“从未验证完整 encoder 一致性”和“从未验证实际因子/Adam 回滚”的错误 blocker 描述。它们没有消除真实目标、前瞻质量、全输入误差及生产 owner 问题。原 32+40 行与本轮 85 行不是新的独立样本。

## 当前状态与保存

[22:02–22:07 EST 快照](https://github.com/TrillionniumFoundation/heptatrader/blob/b939d5139a3b5c8c34b765a19d71f6abc019b6ba/docs/research/wsp_checkpoint_20261231_bd719/current_metadata_v4/REPORT_ZH.md)仍为 114 completed、2 failed、0 running/admitted，等待新成熟标签；没有新 checkpoint。服务活跃与科学训练正在运行须区分。该快照仅对 base 做 stat，19,560 B 小型身份文件被哈希，未再次读取 base 张量。

匹配消费层后的 child Brier=0.7990015836492066，parent 独立比较器=0.7989988058030377，两者均 16/85，child 未胜出。85 个 ACT 建议均 ESCALATE_RESEARCH_ONLY，不是金融 Call/Put。quality_admission=false，生产采用和下单为 0。

旧原始归档恢复的精确文件清单已保全，但新的 Pocket 打包提交未得到 job_id，随后只读观察报错，状态保持 UNKNOWN；ROG 打包未派发。没有把新生成的归档冒充缺失旧原件，也没有重放状态不明任务。三个本轮公开交付 ZIP 已在共享工作区完成逐成员校验，Library 更新单独记录。
