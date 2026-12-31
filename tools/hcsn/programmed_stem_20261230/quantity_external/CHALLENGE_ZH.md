# 独立竞赛压力测登记

由 [OpenBMB 官方说明](https://github.com/OpenBMB/OlympiadBench) 指定的 [Hothan/OlympiadBench 固定数据卡](https://huggingface.co/datasets/Hothan/OlympiadBench/blob/91184b52131e7fc9455fef848035173aea8cc01a/README.md) 提供，项目团队 He 等，ACL 2024，[论文](https://arxiv.org/abs/2402.14008)。数据卡标注 [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0)。按 [SOURCES.json](SOURCES.json) 的固定版本只用 OE_TO_maths_zh_COMP 这个开放题、纯文本、中文数学竞赛配置。排除全部 CEE 高考、外语、证明和多模态配置。元数据计 408 件，源文件 305,096 字节，托管分区标为 train。可以相对本项目形成未见诊断，不能称为该数据集的官方独立测试集。仅作隔离本地评测，不发原题、解答或逐项结果。

本轮只诊断，独立清单 CHALLENGE.sha256，不并入主门，不做替代验收。沿用 [主方案](PLAN_ZH.md) 的各个模型、文本筛选、计分和隔离约束，额外对全部 307 道台湾备选题干去重，无论该题在主测是否入选。先独立登记主测题面和压力题面，再运行两个冻结标签不可见的批任务。在两份预测发布前均不打开任一评分键。若某组有文件或结构异常，须保留失败证据并明确隔离情况，不能用另一组冒充。

- 只读 Parquet 的 question 和 context 两列。非空字符串上下文以换行连接，原文保留。其他非空异常结构拒绝。所有合格题进入全量压力分母，无资格通过查看答案内容决定。读取器为官方 PyPI pyarrow 20.0.0 隔离 wheel，公开 SHA-256 见来源清单，未在系统范围安装。
- 预测已封存后，另行读取 final_answer、error 和 is_multiple_answer。多解标志为真、要求非零容差、缺省目标或不能整段转成单一精确有理数均属不可直接核对。只认唯一字符串或整数以及其单元素列表。禁止把解法、误差容限、选项或其他数值字段提供给模型。
- 严格全量口径对不可核对的非空输出计 −4，对空答计 0。再单独报告可核对的精确有理数子集，不改变全量首报。题型覆盖和非有理数比例的限制要明确。此组不代替台湾题池或其他已经失败的测评。
