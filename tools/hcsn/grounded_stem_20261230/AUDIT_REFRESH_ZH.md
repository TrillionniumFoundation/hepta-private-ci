# GitHub 增量复核与选型变化

2026-12-30。主线、分支持续变动，以下只对固定 Git 对象负责。初次范围与扫描方式见[首轮审计](AUDIT_ZH.md)。本轮将同名分支对照、增量对象和按主题补查分开，防止把相同代码在多个分支的复制当成独立复现。

## 两个快照之间

- [主线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4a7ab4e339eb57cb34ab05e382aa68b0bb58290f) 比初查向前 79 个提交。根树只有 research 改变，其中只有 ndu_portfolio_continuation_20261229 改变。枚举该子树，文件从 7,701 到 8,026，[增加 325 个](audit/main_refresh.tsv)。名称含 hcsn 的两个新增路径均为研究夹具中的配置和上游模型，Git 对象逐一与本轮物理生成器的原件相同。未发现主干 HCSN 执行代码替换。
- 列出同仓 6,362 个分支头，265 个名称含 HCSN，其中一个是本研究分支。首轮 264 个外部分支无一消失，261 个头未变。[发生变化的三个头](audit/shift.tsv)各自的 GitHub 比较都只显示 300 项。改用两端子树逐层对照，相同树直接略过。取得 [357](audit/changed_0.tsv)、[419](audit/changed_1.tsv)、[444](audit/changed_2.tsv) 个不同路径上的新增或替换。本文中的 1,220 是三次比较之和。
- 筛选路径含 HCSN、/theta 或 parameter 加一连接字符再接 field 的 .md、.py、.rs、.hepta、.hia。475 个路径去重为 466 个对象，均成功从固定提交重新读取，核对 GitHub 返回的 SHA 及按 Unicode 码点重算的 UTF-8 长度。共 2,839,228 字节，141 份 Markdown，325 份代码。[核查表上](audit/checked_0.tsv)、[核查表下](audit/checked_1.tsv)列出每个对象的一处样本。9 个对象与原来 11,677 个重复，合并得到 **12,134** 个不同文本对象。此数字不含跨仓表、外部论文及下列另查材料。
- [主题补查](audit/other.tsv)从其余名称按独立词段匹配 stem、theta、pft、parameter-field、weight-edit 和 self-edit 等。140 次与固定新主线的比较均已取回，61 个结果可见 HCSN 路径，103 个比较达到 300 条。分叉较早时同一上游文件可能反复出现，不能将这 61 条视为新增架构。没有声称遍历全部 6,362 个头下的每份文件、已删除提交、其他账户或未挂接仓库。

## 会改变工程判断的结果

| 证据 | 适用范围及影响 |
|---|---|
| [联合参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/NDU_JOINT_PARAMETER_FIELD_EDIT.zh.md)、[有限样本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/NDU_JOINT_FINITE_SAMPLE_GAIN.zh.md)与[保留物理钟](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/THETA_CLOCK_PARAMETER_FIELD_EDIT.zh.md) | 相关 Cell 要按联合路径计，固定物理终点下同时变换漂移、扩散、停止和收益。若时钟本身随权重显式改变，不能直接用仅漂移的似然变换。确定性的网页和有限整数头没有相同的非退化扩散条件。这里采用实际成对重放和离散可逆编辑，不把连续模型的置信界直接套给网页分数。 |
| [受约束 NDU 写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a49a7fb0eb60f6136ce5cc98af21b37997a9d824/research/hcsn_free_boundary_flow_20261230/BOXED_NDU_WEIGHT_PROGRAM_RESULTS.zh.md) | 既有 Colab CPU 记录有 12 个非零写入与恢复、49 次 HIA 原生调用。对象是给定 renewal 计数收益，有限区间保证来自响应界，编辑点未重新做真实前向。不能等价为 12 个外部任务升级。 |
| [可撤销图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e61434bd8799af2b683ef08011b57206615a58b7/tools/hcsn/programmed_stem_20261230/fact_online/README_ZH.md)与[组合任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e61434bd8799af2b683ef08011b57206615a58b7/tools/hcsn/programmed_stem_20261230/README.md) | 动态事实的四种实现各对上 593,582 个合成查询。局部更新在独立区域快，连通后峰值内存达到对照的 3.07 倍。六项新任务直接迁移只得 285/6,000，补规则后 5,918/6,000，字典和图搜索也能达到。必须把规则获得、存储与访问三个问题分开。 |
| [Calc 和 Android 计算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e61434bd8799af2b683ef08011b57206615a58b7/tools/hcsn/programmed_stem_20261230/sheet_organ/README_ZH.md) | 已有临时工作簿改写、重开、恢复，以及 Android 运行时的 96 项有理数计算。共 24 个操作与列组合。桌面生成命令，移动端只接收已固定的 232 字节帧，无第三方应用动态执行。这是其他分支的实测记录，本轮未重复操作用户设备。 |
| [renewal 组织实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c8e63758a5eceb155631b915c73282845cea92c/tools/hcsn/renewal_organ_20261229/RSI_STATUS_ZH.md)、[精确 Q24 参数场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8c8e63758a5eceb155631b915c73282845cea92c/tools/hcsn/renewal_organ_20261229/PFT24_ZH.md) | 一个模拟系数投影遍历 16,777,217 个允许端点，2,730 轮可恢复原系数。另一种历史更新在 45 项旧编辑中全部改善 NLL，同时 44 项保护组变差。局部正确和旧行为完整保留必须单列。选择以初始物理权重为锚，避免逐次舍入漂移。 |
| [分支名不含 HCSN 的语音实测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d4f39b84b20ced50b879513126ae8fd2bfb87f85/research/wsp_weight_edit_20261230_9b72/speech_stage_c/README_ZH.md) | 四个真实模型只改变最后读出的共同尺度。零输出解释 99.663244% 至 99.946996% 的训练 NDU 改善。直接区间搜索耗时均高于同一维的 512 步标量梯度法。这里的梯度是历史对照。该结果要求核对空输出、恒定偏置和真正的内容正确率。 |

以上证据继续支持任务条件下的候选组合。将结构化规则和短时事件写入受保护的行，来源、排斥、撤销与候选历史单独保存。对协议已定义的可观测事件优先比较真实终局，不把权重可读回、模板收敛、算子复现或总分变好视作正式角色接收。

## 核验

在本目录运行 `python verify_refresh.py` 复核各表的连接、去重和计数。另加 `--repo` 和已包含以上各头及其基点的 Git 目录，可重算全部路径差。主题补查的截断项仍须按各自范围进一步检查。
