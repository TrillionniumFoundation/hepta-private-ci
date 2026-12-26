# 新增完整策略与有限样本评价的核对

[前一版](MAIN22_ZH.md)至 [36b599a2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/36b599a28267b8eb28e9e2cd496474c9be3b307f)共 67 条路径，65 个新增、2 个修改，均位于 WSP 研究目录。重新读取 64 个不同文件对象共 769,317 字节，逐一重算 Git 对象标识。除[发布清单本身](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/MILESTONE_23_PUBLICATION.json)外，其余 66 项的路径、大小、对象和 SHA256 均符合清单。入口索引开头仍引用第 22 节，以完整研究报告第 23 节及各项回执为准。

[完整 E6 Actor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/e6_full_actor_bias_equivalence_v1/RESULTS.zh.md)完成合成资格。[分布复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/e6_selected_actor_distribution/RESULTS.zh.md)的 12 个构造请求正常返回 4 个、拒绝 8 个。[正式三偏置往返](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/native_bias3_owned_roundtrip/RESULTS.zh.md)仅准备来源检查和执行程序。以上三项都没有新增真实候选质量。原 Colab 阈值任务后来进入远端已不存在的终态，原释放调用的效果仍未知。这些是主线存档状态，不与本分支的 HIA 实测或云作业合并计数。

## 如何用于多输出过程

[硬动作几何](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/HARD_POLICY_NDU_GEOMETRY.zh.md)的关键前提是外部环境给定动作的转移和收益不随编辑改变。在正概率可达状态上保持同一动作，按历史长度归纳即可保持完整结果分布。共同降低三个继续偏置，另证赢家顺序不变后，只能提前终止。于是按离散阈值事件和真实存储字的半径枚举即可穷尽该编辑族。

多模态系统要额外核对内容。即使采购顺序和停止时刻一样，读出权重变化也可能改变图片或声音。把终端动作扩展为实际文件和付费记录后，分布不变才足以推出本研究 J 不变。若只验证控制器动作，不能据此推断内容或效用相等。[本分支的字节验证](../continuation/memory/hybrid/native/RESULTS_ZH.md)就覆盖了控制之外的内容交付。

[新世界确认方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36b599a28267b8eb28e9e2cd496474c9be3b307f/research/wsp_continuation_20261225_3b67/FRESH_WORLD_NDU_CONFIDENCE.zh.md)采用总体混合后的 CVaR，同一个阈值作用于全部世界。对 3,030 个坐标的有限样本界须保持独立世界对及组内相关项。这里按演员重抽时也要先保留其整组请求和同一人两道问题，再重建每个条件格的均值和两层非线性价值。两个研究的目标和样本单位不同，不能照搬 CVaR 参数、样本数或置信下界。
