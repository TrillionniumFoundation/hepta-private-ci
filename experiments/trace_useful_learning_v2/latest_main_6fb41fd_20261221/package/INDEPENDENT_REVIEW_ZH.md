# 固定 6fb 综合审计的独立复核与交付说明

日期：2026-12-21（America/New_York）。复核者：`/root/research_evidence`。对象是本目录的综合 [README.md](README.md)、24 份固定主分支原文及机器结果，以及此前已完成的 HCSN 审计和源码恢复。固定提交为 `6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f`。

本次逐点核对数值、数学适用域、统计单位、方法比较和成本口径，没有重新训练、推理、求解或运行源码恢复资格。24 份源文件的 Git blob 资格沿用主代理此前保存的 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)；本次封包另生成完整文件长度、SHA256 与模式清单，不把封包字节检查称为科学复现。

## 独立复核结论

没有发现会推翻综合结论的数值或数学错误。以下关键边界与固定来源一致：

- 全 MLP 为 85→48→4、4,324 参数；10,000 个优化步、2,560,000 个训练反向样本及 3,024,272 行总前向与原 RESULT 一致。两个 law 都进入拟合，不能称其中一个是未见 law。训练样本计数与附加梯度检查的计数分开。
- 新 64 环境的 BP 均值、25/64 个负根、旧 305 世界上的负均值及同时置信下界均保留。平均逐世界 CVaR 与总体混合分布 CVaR 是不同统计量；后者约 +0.053326 / +0.052496，不能用前者约 +0.0067 代替。
- READ49 的参数支撑、目标和约束不同于全 4,324 参数 BP。现有结果可以比较完整方法，不能作为仅改变求解器的公平对照。表示传输仍须计入 BP 教师成本，局部最优不等于策略收益。
- HCSN 的 166 坐标梯度资格与实际四维子空间训练不同。原生 reverse、JVP、有限差分、输出目标构造、逐样本可达性、共享 32 参数回归和自由运行质量是不同层次。
- WeightCode 的 257 参数、0→2563/2568、旧 996/1000、47,372 前向行和 487.380 秒对应原始记录。299 个新测试输入及全部旧测试输入曾被无标签探测，不能称完全未见输入。重放发布程序不等于 Agent 重新发现程序。
- WeightLoop 的官方合成例没有展示隐藏参数修复；完整测试事件含 80 步 Adam。ALTER 先训练 LoRA 再编辑，ASPIRE 的若干分支也有梯度。CoreWSP 的新网络构造、开发标签和多轮反馈不能冒充原 Hepta 参数族内的免数据编辑。
- 固定 C 首批 Colab 只覆盖 16 个已曝光环境与 57 个 η 子问题。约 0.45 秒科学 CPU 不能代替 execute、collect、计划和其余完整任务成本。
- HCSN 的原始 5014 B `training_common.rs` 已从固定归档找回。恢复关闭的是显式历史源码布局的版本缺口；数据、模型、父结果及后续运行仍有各自来源要求，没有改变原负结果或产生新的训练优势。

## 接受并应用的两项修订

**READ49 的 law 范围。** 原句把 86 个负根与 learned-law 的均值、调用和风险相邻表述。修订明确：86/305 属于 independent law；learned law 的平均价值下降、调用数和平均逐世界 CVaR 增加分别陈述。

**HCSN 的可达性和残差。** 修订明确 v3 的目标通过的是逐样本强迫 drive 域内的可达性检查；约 8.88e−16 是 KKT 自由坐标驻点残差。共享系数回归只消除了约 8.1%–10.7% 的 anchor forced-drive MSE，因此不能把线性系统求解准确解释成自由运行目标已经实现。v4 的已曝光开发集退化也明确保留。

两项意见落实为 README 的三个文本区块变更。审阅前原字在 [review/README.before-review.txt](review/README.before-review.txt)，精确修改在 [review/APPLIED_REVISIONS.diff](review/APPLIED_REVISIONS.diff)，前后文件身份及范围在 [review/APPLIED_REVISIONS.json](review/APPLIED_REVISIONS.json)。没有修改任何固定源文档、原 HCSN 工件或原协议。

## 嵌入与链接范围

原 HCSN 审计目录整体嵌入 [hcsn/](hcsn/)，源码恢复目录整体嵌入 [hcsn_recovery/](hcsn_recovery/)。两者内部文件原字和模式不变，嵌入身份记录在 [EMBEDDED_PACKAGE_RECEIPTS.json](EMBEDDED_PACKAGE_RECEIPTS.json)。恢复工具由自身所在目录定位 payload，嵌入不改变其相对依赖。

本包保存选定原文快照，不声称把每个上游实验的全部模型、二进制、数据和论文附件复制进来。原快照中的相对链接按原字保留；指向未收录对象的链接在 [LINK_CHECK.json](LINK_CHECK.json) 单独列出，不改写为虚假的本地文件。交付入口 README、此复核说明及嵌入包的说明文档，其本地链接必须全部可解析。

历史回执中的绝对运行路径只是原执行记录，保留原字；不是当前部署或重放入口。外部网页只记录链接，没有在封包阶段新增网络复验。

## 封包核对

[PACKAGE_MANIFEST.json](PACKAGE_MANIFEST.json) 记录所有交付文件的相对路径、长度、SHA256 和 POSIX 模式，仅排除该清单自身与 [CHECKSUMS.sha256](CHECKSUMS.sha256)，避免自引用。CHECKSUMS 另覆盖 manifest 与全部其他文件；最终 tar 的完整 SHA256 和二者身份由包外交付收据绑定。

可在完整解包目录只读执行 `python3 verify_package.py`。它核对文件集合、模式、长度、摘要与 CHECKSUMS，不导入实验模块、不启动恢复程序、不访问网络、不写生产路径。
