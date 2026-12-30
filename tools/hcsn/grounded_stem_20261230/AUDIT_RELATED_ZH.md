# 复查 140 个主题分支，补上被截断的比较

**截至这组固定提交，主仓累计核对 16,438 个不同的相关代码或 Markdown 对象。** 本轮给上次比较被截断的 103 个分支，以及同一清单的另 37 个分支补做完整树扫描。这个数字是对象去重数，不是独立架构或独立复现实验数。[最初 41 仓盘点](AUDIT_ZH.md)和[分支增量](AUDIT_REFRESH_ZH.md)的范围说明仍适用。

## 复核了哪些数据

以同一 [4a7ab4e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4a7ab4e339eb57cb34ab05e382aa68b0bb58290f) 主线作对照，按[原分支清单](audit/other.tsv)逐个锁定 140 个头。直接读取每个快照，按目录对象共享枚举。141 个根下遇到 397 种不同的一级子树。其中 221 种直接递归，另外 176 种先展开一层，再核对 1,824 种不同的子树。所有递归调用均获得完整结果。完整快照与只看从共同祖先改动的文件是不同口径。

| 量 | 结果 |
|---|---:|
| 不含对照主线，140 个快照中的文件出现次数 | 2,377,873 |
| 命中的路径出现次数 | 62,869 |
| 有 HCSN 名称路径且扩展名符合的分支 | 76 |
| 其中上轮比较到达 300 条截断上限 | 67 |
| 相对对照主线有主题文件增加或替换的分支 | 94 |
| 计入主线后的不同主题对象 | 5,872 |
| 既有 12,134 个对象中已覆盖 | 1,568 |
| 新读入且核对 Git 标识、UTF-8 长度的对象 | 4,304 |
| 新对象中有 HCSN 名称路径 | 2,169 |
| 新对象中的 Markdown / 代码 | 1,427 / 2,877 |
| 新读入的字节数 | 39,556,273 |

范围限于 .md、.py、.rs、.hia、.hepta。主题选择包括 HCSN、theta、parameter 加一个分隔字符加 field、独立 PFT、weight 加分隔字符加 edit 和 self 加分隔字符加 edit。大小写忽略，细节见 [verify_related.py](verify_related.py)。表中新增按路径与当前对照主线直接核对，不能用于还原每一分支自己的开发历史。取回正文是机械核对与主题筛选，下列重点材料另作实质审阅。没有逐段人工解释每个文件，亦未遍历未列入清单的数千个其他分支或已删除历史。

[逐头表](audit/related_heads.tsv)的 id 0 是主线。audit 目录中的 related_00.tsv 至 related_17.tsv 各列出新对象的一处样本。markers 依次标记正文是否提及 HCSN、theta 或 θ、参数场或 PFT、HIA、权重编辑或自编辑、Transformer 和 RSI 或递归自改进。七项分别命中 1,587、289、1,038、312、43、252 和 21 个对象。字面命中仅用于定位材料。

## 改变选型或验收的证据

| 固定材料 | 审阅结论 |
|---|---|
| [固定生成元的半群对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/proposals/hcsn_semigroup_v1/README.md)和[适应性群体算子](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/qualification/hcsn_adaptive/README.md) | 有限网格重复投影不必满足半群律。显式生成元可在模型给定的人工边界上保证半群。群体算子每次观测写一次内容，额外观测改变写入次数。基座必须分别记录外部时钟、内部演化和观测次数。 |
| [可微连续概率 HCSN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/qualification/hcsn_differentiable/README.md)和[历史 PLIF 诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/qualification/hcsn-plif-zero-moment-20261108/README.md) | 前者记录了 75 项原生测试和 18 次模型接口运行，未给出完整效果优胜证据。后者的 3,534 个零矩标量对应 38 个通道，在另一批端点输入仍有 19 个通道激活。权重变化、训练矩、实际激活与任务收益须分开核对。 |
| [视听付费检索](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/qualification/hcsn_qvi_retrieval/RESULTS.md)和[独立干预价值](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/qualification/hcsn_intervention_value/RESULTS.md) | 51 个模型实例均未通过视听联合门槛，最高效用 0.4491，立即使用音频为 0.5000。另一批分组中，知道正确答案后允许购买视频有正的机会价值，11 族实际策略相对其无读取对照的改善上界却均低于零。高成本感知分支先比较无需追加感知的基线。 |
| [参数场与 Hepta 集成](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261220/PFT_NEURON_INTEGRATION_ZH.md)和[二阶矩保护头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9c6a95edc220021af828db888ba555263b9cc29f/research/pft_boundary_solver_20261214/continuation_20261222/shared_field_generalization_0bf8_v1/theory/COVARIANCE_WEIGHTED_PROTECTED_HEAD_ZH.md) | 输入输出约束通常只能确定解族。最小能量在固定保护空间内选一组权重。若要约束经验 logit 扰动，应保留未中心化二阶矩。把这一准则用于未知环境还需独立的未来样本，已有推导本身没有提供其泛化证明。 |
| [有限事件核编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d4f39b84b20ced50b879513126ae8fd2bfb87f85/research/wsp_weight_edit_20261230_9b72/event_kernel_editor/INDEPENDENT_REVIEW_ZH.md)和[不可变检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3433e4683d16df421d8a1f3c6046bdedcc20f527/proposals/hcsn_persistence_v1/README.md) | 改一行事件核后需用更新后的均值求二阶混合项。严格行次随机是已测范围。单次内存回滚无法证明突然中断后状态可恢复，历史发布建议独立写入、校验、持久化和原子提交。不能把新试验用作旧中断记录缺项的补证。 |

本轮继续将外生刺激下的双状态闭式核作为首个事件执行器，按任务增加可撤销的关系行、显式记忆与 HIA 接口。需要精确空间分布、再生等待或干预时保留群体和价值对照。没有可把以上架构统一排成一个全任务最优次序的共同实验。

## 复核

在本目录运行 `python verify_related.py` 核对本地清单、前后去重、覆盖和标记统计。若本地 Git 仓含全部固定提交，加 `--repo` 和仓库路径可重建每头筛选、各个不同对象的大小和选取路径。后一个路径未在当前稀疏本地工作区运行，本轮完整树来自 GitHub 接口。
