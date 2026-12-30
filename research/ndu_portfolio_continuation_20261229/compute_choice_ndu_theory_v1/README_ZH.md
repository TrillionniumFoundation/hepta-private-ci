# 计算选择、完整费用与停止条件

阅读入口为 [COMPUTE_CHOICE_NDU_THEOREM_V2_ZH.md](COMPUTE_CHOICE_NDU_THEOREM_V2_ZH.md)。V2 已通过独立增量审阅和 ROOT 全文复核，给出逐层确定费用传播界，以及把计算本身纳入合法候选时的保守停止充分条件。本包为 SOURCE_ONLY，没有实现或运行新控制器。

## 费用证明与原观察

论文分别保留八个 generation 槽与一个 setup 层。比较要求共同终端 law、偏好、时钟和真实可行性；逆映射的上下因子沿费用实际发生的位置传播，不能把不同槽费全部挪到 setup，或为求解暗加时间层。

原 Copy15 四个开发请求都选择 copy_video4，每对 NDU/direct 最终输出完全相同。NDU setup 多付 200000 + W ticks，最后 generation 槽另多 100000 ticks。四个已知成功 W 为 166846、167296、162716、165480；失败 W 保持未知。setup 差经过一次反演，末槽差经过八次 generation 加一次 setup，分别出现一次与九次因子。

只要共同输出和上述费用保持，即使 W 为零，完整净值仍严格不利于 NDU。减少组数既不保证实际 W 或 host 工作减少，也不能单独证明完整收益占优。ticks 是原声明计价单位；本包没有重算四个负结果或把其它真实工作视为免费。

## 停止充分条件的边界

计算动作全部允许终态的 generation continuation 为 R，新增 setup 费用为 F。上界 U、费用下界 f、基线下界 L 和共同 setup 必须是当前信息可测的有限量，覆盖给定当前信息的整个允许终态条件律，而不只是一次成功样本。

在原文明确声明的净量风险目标中，U − f ≤ L 足以保证停止并执行合法基线不劣于计算动作。严格余量通过 setup 逆映射给出严格下界。失败、后续搜索、重启或允许的模型更新必须纳入所声称的覆盖集合；仅核下一轮不能推出无限期最优停止。

获取新世界信息或扩大计划族时必须重新给后继界。概率事件须属于当前信息且覆盖完整条件律；筛选报告门不能免费继承无条件置信水平。真实完整输入条件律、未知 W 和未知完整 setup 值仍保持未知。

## V1 历史与 V2 修正

V1、原独审和反例位于 history/v1 与 reviews/v1。V2 修正“更少组数必然省工作”的表述，并补足信息可测性、完整条件律覆盖和费用位置要求；十三个 display 数学块与原费用指数未改。[精确版本差异](history/COMPUTE_CHOICE_V1_TO_V2.patch) 由两份冻结文本生成，不覆盖原稿。

V2 末节原文 SOURCE_PINS_V1.json 的追溯路径为 [SOURCE_PINS_V2.json](SOURCE_PINS_V2.json) → [history/v1/SOURCE_PINS_V1.json](history/v1/SOURCE_PINS_V1.json)。旧索引绑定十二份实际原件；绝对来源字符串保留，不表示本次重建这些原件。

## 审阅与出版

原审见 [reviews/v1/INDEPENDENT_REVIEW_V1.json](reviews/v1/INDEPENDENT_REVIEW_V1.json)，七项差异检查见 [reviews/v2/COMPUTE_CHOICE_DELTA_REVIEW_V2.json](reviews/v2/COMPUTE_CHOICE_DELTA_REVIEW_V2.json)。共同 [ROOT 门](../theory_reviews/compute_choice_and_controlled_lumping_v2/ROOT_PUBLICATION_GATE_V2.json) 与 [审阅读报](../theory_reviews/compute_choice_and_controlled_lumping_v2/READOUT_ZH.md) 保留形成时状态。

两稿共用 [PUBLICATION_MANIFEST_V2.json](../theory_reviews/compute_choice_and_controlled_lumping_v2/PUBLICATION_MANIFEST_V2.json)，逐件绑定来源、字节、SHA256、Git blob 和分组。没有新增模型、native、求根、媒体、训练或数值实验，也没有已部署性能主张。
