# B 组：真实 q+ 端点、完整根目标与可执行薄入口（SOURCE ONLY）

1. prototype.execute(bindings, output, checkpoint) 直接消费原10个固定输入/三STEP600模型及原有受限Output；完整来源/runtime/真实Owner由随后冻结的正常入口负责，本函数不是绕过入口的运行授权。
2. 先只读原public x/id，再以明确“训练teacher”角色读取target/label；共11次NPZ opens、10个唯一原输入。标签从此可用于离线root目标/评分；从不作为树/actor/选择路径的输入。原512已重复曝光，不是新holdout；不消费USPS、不改旧负候选。
3. 每个seed从原STEP600开始，A只产一次bias候选，所有三候选均存档且完整评价，不依照参考方向符号、旧结果或第一seed门挑选。actor与全部其余权重/buffer不变。
4. 固定30条实际路径见证：三seed×两权重角色×STOP/T/TI/I/IT、input_index0、i0/j1；这是假定路线的有限执行接线见证，不叫自然采样覆盖。费用由原算子返回，不增加抽样流。
5. 然后两角色各执行全部512个原输入的原batch-one endpoint；所有p0/pt/pit、actor0/1/2及111图像、320叶均重新生成，141节点q+编表与独立Fraction参照核对。30见证与匹配端点逐位核图像/特征/logits/probability和结算费。
6. 全部独立原endpoint/row_ops/row_metrics/interval_math/BiasEdit源保持父82a5a6a41519e2356634ab5581c535e49716730f字节；不继承先前候选的概率、质量、梯度或下界。
7. root_acceptance 从每端点真实320个binary64 R与精确q+分子得到160bit向外指数矩区间。复用该行已计算的exp区间cache，并独立核对应CE区间相同；先对512矩平均，再取−log/5。禁止用512条件CE等权平均冒充根CE。
8. 每seed三道门：root_net_CE增益下端严格>0，mean质量精确差≥0，mean像素误差精确差≤0。三个seed各自决定，不以pooled救场。费用偏好保持binary64(5e−6)；质量和像素门不做费用折算。
9. 平均条件CE仍完整单列；所有逐输入负CE/质量/像素/正确率/费用项保留，均值门不称逐样本保证。输出atom-byte TV和history q+ TV保留，前者不作像素指标。
10. 每32输入写一完整NPZ和jsonl.gz，共48卷/1536pair行/3072端点/983040叶评分；没有删难例、只存成功行或重复旧端点。
11. Work只折叠每次真实attempt在finally送出的记录：reference1536、witness30、endpoint3072，共4638；前向Dense1202934、MAC2979094272，q+节点433254，reverse API4608。返回、验证、尝试数分别记录；反向MAC为null且完整wall/CPU包含它，不将前向MAC称完整训练耗费。
12. 所有模型/参数标志/linear绑定/原始输入数组与文件做首末身份检查；每seed完整BiasEdit角色copy2069次含最终恢复。复制次数描述实际实施成本，不折算成推理path特征。
13. 第一失败与恢复/日志失败全部保留；原配额错误不重试写入，能在原额度内保留PARTIAL_REFERENCE/ENDPOINT/VOLUME时只作一次。Output永久锁存IO失败。外层完整RESULT/manifest/wait/总IO门必须全部通过，科学通过与三提案接纳不同。
14. A的参考单行15个批量Dense调用与实际端点384个batch-one调用即使前向MAC相同也不声称F64位模式相同。真实验收只用后者全量重新生成，不从浮点梯度/方向界推导q+改进。
15. 本组源码、WORK_PLAN.proposed.json及其资源数是预声明候选，未作科学运行。具体新SourceFreeze、runtime/入口和publication仍待根复核；没有复用旧执行key，没有隐含运行任何旧任务。
