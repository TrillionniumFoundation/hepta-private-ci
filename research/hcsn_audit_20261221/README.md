# HCSN 仓库与分支审计证据

本目录保存 2026-12-21 已完成的结构清单、选择性源码审阅和历史实验对照。比较基准固定为 main `95db28a351a65fe6b274d38c3eac8ad2213c71f8`，tree `a40e2a5c6200c82e91ccd985dbeeac0b879f7eb4`。日期按 America/New_York。

## 阅读入口

- [2026-12-22 续研与当前审计](../hcsn_audit_20261222/README.md)：当前主树／远端 heads 复核、固定物理上壁的成本逆解、归一化 BP 构建资格，以及与历史科学结果分开的最新执行状态。
- [RESEARCH_REPORT_ZH.md](RESEARCH_REPORT_ZH.md)：完整研究判断、金融模型映射、原生导数与实际训练、v2/v3/v4内部编辑、反射profile与166参数pilot、历史多模态比较、权重编辑文献和HIA作用。
- [BASELINE_DELTA_REVIEW.md](BASELINE_DELTA_REVIEW.md)：基准后151个主线提交与完整截止树复核，27份冻结依赖身份、Twig真实参数重放、CoreTab fixture及其他并发研究的明确范围。
- [Colab匹配对照结果](../../tools/hcsn/reflected_comparison_20261221/RESULTS_REVIEW_ZH.md)：相同32个有效参数、数据次序及搜索规则下的BP/Direct真实比较、全部成本与60,540项独立保存数据检查；[原始包](../../tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip)。
- [HCSN_REFLECTED_COMPARISON_20261221.pdf](reflected_comparison_figures/HCSN_REFLECTED_COMPARISON_20261221.pdf)：实际质量、成本、查询数与逐例改变的四面板比较图；对应[PNG](reflected_comparison_figures/HCSN_REFLECTED_COMPARISON_20261221.png)。
- [DIRECT_REALIZATION_BOUND.md](../../tools/hcsn/reflected_comparison_20261221/DIRECT_REALIZATION_BOUND.md)：从下降目标到自由网络CE下降的误差充分半径与实际保存分解。
- [DRIVE_RESIDUAL_PROPAGATION.md](../../tools/hcsn/reflected_comparison_20261221/DRIVE_RESIDUAL_PROPAGATION.md)：驱动拟合残差经边界、人口律和重置传播到最终特征误差的有限时域证明。
- [REFLECTING_UPPER_PROFILE.md](REFLECTING_UPPER_PROFILE.md)：反射上壁、首达与延迟重置的双解析场、长期事件率及连续概率模型；对应[独立数值资格](../../tools/hcsn/reflected_boundary_20261221/RESULT_REPORT.md)。
- [STATIONARY_VERIFICATION.md](../../tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md)：固定环境下带不应期干预的完整QVI验证，包含全策略可积性、local time与达到最优值的证明。
- [BOUNDARY_COST_SENSITIVITY.md](../../tools/hcsn/reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md)：固定物理上壁时成本到最优边界的唯一可微反函数、非退化导数及折现干预次数解释。
- [GLOBAL_COST_RANGE.md](../../tools/hcsn/reflected_network_20261221/GLOBAL_COST_RANGE.md)：整个阈值半轴的成本范围、全局唯一性及高成本渐近关系。
- [反射网络结果](../../tools/hcsn/reflected_network_20261221/RESULT_REPORT.md)：750整网与134局部导数检查、24步166参数真实微调、完整原始记录和独立保存数据审计。
- [HCSN_REFLECTED_EVIDENCE_20261221.pdf](HCSN_REFLECTED_EVIDENCE_20261221.pdf)：反射解析场、网格细化、整网梯度与固定pilot的四面板科学图；对应[PNG](HCSN_REFLECTED_EVIDENCE_20261221.png)、[绘图源](plot_reflected_evidence.py)及[身份清单](REFLECTED_PLOT_MANIFEST.json)。
- [BOUNDARY_PHASE_TRANSITIONS.md](BOUNDARY_PHASE_TRANSITIONS.md)：固定其他驱动后的平滑边界分岔、折叠和临界敏感度推导。
- [HCSN_EVIDENCE_20261221.pdf](HCSN_EVIDENCE_20261221.pdf)：由本轮保留数据生成的收敛、时间与编辑结果图；对应 [PNG](HCSN_EVIDENCE_20261221.png)、[绘图源](plot_evidence.py) 和 [输入/输出身份](PLOT_MANIFEST.json)。
- [HCSN_Branch_Audit_20261221_ZH.md](HCSN_Branch_Audit_20261221_ZH.md)：已有分支成果、精确来源与本轮贡献边界。已确认同模型 NumPy 手工 reverse、全有限时域敏感度论证，以及旧原生近边界稳定实现；当前新增工具属于原生移植、独立实现和当前格式资格。
- [HCSN_HX_Prior_Comparisons_20261221_ZH.md](HCSN_HX_Prior_Comparisons_20261221_ZH.md)：HX 多模态对照、同质量时间与失败项。全部数值来自明确标注的历史报告，本次分支审计未重跑这些训练。
- [HCSN_Repository_Audit_20261221_ZH.md](HCSN_Repository_Audit_20261221_ZH.md)：固定 main 的完整结构清单和早期专项审阅。它形成于分支审阅及本轮新增实现之前，所述“当前 main 缺少”只适用于上述基准，不能解释为项目所有分支或后续实现都不存在。

三个报告均按原字节归档，未根据后续实现改写历史结论。后来实际完成的原生梯度、训练及输入恢复证据位于 [qvi_sensitivity_20261221](../../tools/hcsn/qvi_sensitivity_20261221/)；原金融通道的本轮独立实现位于 [boundary_channels_20261221](../../tools/hcsn/boundary_channels_20261221/)。这些新增运行结果不计入本目录旧研究重放次数。

## 覆盖范围

| 层级 | 已完成范围 | 保留的边界 |
|---|---:|---|
| 固定 main | 13,870 个 tracked blob，197,564,620 字节的完整 Git 清单 | 不等于逐行审阅全部文件或运行全部 crate 测试 |
| 远端 refs 快照 | 5,844 个 heads | 不等于所有分支语义审阅 |
| 选中分支树 | 263 refs、261 个不同 tip，完整读取各树后按声明路径范围比较 | 未下载全部历史；归档内容索引仅含声明路径范围 |
| 去重文件版本索引 | 55,561 个 path/blob/mode 记录，附 tip 关联 | 历史版本和副本不是同等数量的待合并项或 blocker |
| Rust 定位检索 | 389 个源码 blob、449 个路径版本、3,830,915 字节 | 完整读取和内容检索，不宣称全部逐行语义证明 |
| 来源审阅 | 52 份来源、15 个 tip；其中 32 份完整文件、20 份局部读取 | 其余 246 个 tip 仍为树级覆盖；局部摘录未当作完整 blob 核验 |

名称筛选为 `hcsn|rrsnn|rollover|continuous[-_]?spik`，对两个仅由 rollover 命中的非 HCSN tip 作明确排除，再加入 21 个 WSP ref 和一个 pft-sensitivity ref。内容路径范围为 `hcsn|rrsnn|rollover|continuous[-_]?spik|hepta-neuron|hepta-ndu|wsp`。完整算法、被排除 tip、分支列表与对象身份保存在结构化报告中。

## 证据布局与校验

[ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json) 记录每个归档文件的路径、字节数、SHA-256、原始来源路径以及压缩前身份。[ARCHIVE_SHA256SUMS](ARCHIVE_SHA256SUMS) 可在本目录用 `sha256sum -c ARCHIVE_SHA256SUMS` 校验。两个文件覆盖本次归档的固定清单，不将其他代理随后新增的研究文件误记为归档输入。

`evidence/` 中保留：

- 完整主树 inventory、远端 heads、分支 tree audit、去重内容索引、Rust 定位检索、候选与筛选清单；大 JSON、TSV 和 JSONL 使用 gzip。新增 gzip 使用固定零时间戳；已存在的内容索引 gzip 保留原字节。
- 四份原 source manifests，以及 `branch_source_excerpts.tar.gz`。该 tar 仅含 manifests 指明的 52 份只读来源副本；成员名保留原 `branch_source_excerpts/...` 相对路径。完整来源的 Git blob 和全部摘录的 SHA-256 均在结构化主报告中。tar 内的部分 README 或 Python 文件确实只是声明行范围的摘录。
- 四次初始 GitHub compare 的辅助结果。每次只返回 300 个文件，存在截断；完整差异判断依据后来的本地树索引。
- `source_scripts/` 内两份原索引脚本。它们按原字节保存，是当时的执行源，不是一个自动恢复所有历史依赖的新入口；不应在归档目录直接启动或覆盖已冻结结果。

读取压缩 JSON 可使用 `gzip -cd evidence/HCSN_Branch_Audit_20261221.json.gz`。内容索引每行一个 JSON，其 `tip_indices` 对应 tree audit 的 `branches` 数组下标。原 manifests 中的 `local_file` 是 tar 内相对成员名；原结构化报告中的其他 scratch 路径只说明当时的来源，不要求读者拥有原主机目录。

本次整理只复制、压缩并核验已完成的证据；未重新运行模型、未打开官方测试数据、未合并或删除研究分支。原 scratch 审计文件全部保留。HIA 专项合同等同目录其他文件由各自作者负责，不在本归档清单中。
