# 新命名 LS159 对照：直接谱解、同坐标 Adam 与端到端质量门

本研究已完成真实 TRAIN128、两次匹配拟合、learned-law SELECTION64，以及一次候选冻结后的 TEST1024 对（IID1024、OOD1024）。直接谱解取得更低、可认证近最优的封存二次型目标，但两臂的预定五尺度菜单全部未通过 selection；两者按原规则回退到同一 zero159。TEST 的 30 项联合门及六项 primary 联合门全部未通过。原阈值、选择规则及严格 D>A 条件均未修改。

**联合门未通过不等于每个经验指标恶化。** IID 的 zero159/D/A 经验 J 低于 E6；OOD 的经验 J 高于 E6。等权 pooled 的两 law 经验 J 分别高约 0.0083040、0.0089149，风险较低，同时 mean 较低、calls 较高。完整 24 行与原 Fraction 区间都保留在结果文件，不能只取 pooled J 宣布能力提升。

这是固定 E6 有限控制任务的研究，不是 Pocket4 上的 Laya 交易模型，不产生交易收益或生产采用结论。新工件也不是此前未恢复的 D/A 1,272 字节工件或旧 512-world 实验的替代品。

## 主要结果

| 问题 | 实际结果 |
|---|---|
| 两臂是否使用同样信息、坐标和预算？ | 同一封存 G/b/c、同一 3×53 坐标、共同球半径、固定 encoder/terminal decoder。 |
| 直接法是否使用梯度？ | 3 次 53×53 eigendecomposition、共同 λ 的 96 次二分；0 优化梯度更新、0 模型 backward。 |
| Adam 对照是什么？ | 同 159 坐标和同 Gram 二次型上的 4,096 次一阶更新；不是整模型 encoder BP。 |
| 封存二次型目标 | direct 约 0.007066439602597378；Adam 约 0.007718880851118679。 |
| 直接法数值证书 | 全声明球内次优差上界约 1.8990291×10⁻¹⁵；仅认证该编译二次型。 |
| Selection | 两臂五尺度均不 eligible；实际选中参数均为 1,272 字节全 +0。 |
| TEST | 2,048 个 world，实际请求并完成 16,384 次条件 PMF；参数同一使 D=A=zero。 |
| 统计结论 | 30/30 联合门失败，六个 primary 全失败；保留 IID/OOD/pooled、两 law 的全部结果。 |
| 训练 teacher 诊断 | 128 个 root 的自由终端与固定终端 teacher 差均为 0；71 个 root 有正 continuation option gain。 |

这些结果区分了“可直接求得权重”和“权重是否改善原端到端目标”。不把优化证书、动作一致性或快速求解替代质量门。

## 文件与证据

- [METHODS.zh.md](METHODS.zh.md)：信息边界、目标、匹配优化、选择与测试合同。
- [RESULTS.zh.md](RESULTS.zh.md)：拟合、10 行 selection、完整 24 行经验测试结果与严格门的解释。
- [SIX_COMPONENT_DIAGNOSIS.zh.md](SIX_COMPONENT_DIAGNOSIS.zh.md)：六组件实际接口、已证事实、不能判定的环节和下一项可编辑目标。
- [COSTS_AND_FAILURES.zh.md](COSTS_AND_FAILURES.zh.md)：完整准备成本、依赖首败、恢复、资源及可信终态范围。
- [PROTOCOL.json](PROTOCOL.json)、[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)、candidate/：原执行协议与源码字节。
- raw/：原结果、entry receipt、selection summary、candidate seal、全部 30 报告、六 primary、24 经验行。
- diagnostics/：只读保存数据推导；未重新执行模型、DP、PMF、fit 或 TEST。
- [FILE_IDENTITIES.json](FILE_IDENTITIES.json)：每个发布文件的字节数、SHA256 和 Git blob 身份。

原始训练数组、两臂端点参数、实际 checkpoint、完整 PMF、矩数据、SPD 证书和主机控制日志保留在私有归档中；这里不发布私有模型载荷。公开摘要可核对门与表格，重算完整 PMF/拟合仍须取得该私有输入包。新诊断源若含路径投影，会附明确 receipt；投影从未冒称原执行源码。

FREEZE.json 保留执行前 prepared_only 原状态；后续每阶段独立审批与完成身份见 EXECUTION_AND_ARCHIVE_IDENTITIES.public.json。candidate/threadpoolctl.py 是固定第三方原模块，BSD 许可随同发布。
