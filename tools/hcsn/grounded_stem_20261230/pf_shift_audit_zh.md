# 主线和具名分支复查

本轮固定 [30b15bf8 到 b342ce4c](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/30b15bf8799f198027663477703f2a422c3f2a03...b342ce4c1e2c0ec5611b2cbdd70e3f44d4b55f4c)，终点提交时间 2026-12-31 04:56:41 UTC。GitHub compare 返回前进 28 个提交，落后 0，122 路径，新增 119、修改 3。源码和数值试件另用较早的 d0b741e4 固定，以区分复算输入与复查窗口。独立运行只包括 [pf_shift.cjs](pf_shift.cjs) 的计算。以下其余运行情况均来自原仓记录。

| 变化 | 路径数 | 适用范围 |
|---|---:|---|
| tools/parameter_field | 7 | 31c70c29434b8b7a9a356b827a359b0cbcb4e429 的 summary_transport.py 对 H_new=HT 在 QR 后保留全部二次目标及残余。0b05bacb9f6f0585d7f41739df96296a8a28839b 的 margin_readout.py 给定单行目标和保护空间，求最小 Frobenius 修改，校验 F64 物化、父身份和残差。存为 F32 仍需重新检查 |
| tools/hcsn/task_edit_20261230_r2 | 9 | cd00163976b05174ff207b935dad3917942df479 已冻结预评测方案。两核 b、ready 的四个差及全部奇三次项共 24 维，双类对称 F32、训练 RMS、四档软保护、同算法 EWMA。使用标签监督的 ridge 求解。单改 θ 记忆速率无法影响这里的四差。不读取新留出，不预判结果 |
| tools/hcsn/phase_adjoint_20261230_r2 | 9 | c3baa3ee 与 4fc49333 的连续伴随及短轨迹资格，100 次模型调用。主短例伴随 2.4940 秒、原变分 0.5214 秒，未证加速 |
| tools/hcsn/hia_gaussian_20261230_r2 | 3 | 356845a9 的 HIA Gaussian CDF 与导数有限区间构造，声明范围仅为绝对值不超过 8。该提交不包含整网生产验收 |
| tools/hcsn/feature_identifiability_20261230_r2 | 9 | d0b741e4 的固定单位完整函数观察条件，97ec111e 保留第一次序列化失败，b342ce4c 新增邻域和反例记录。不能从完整精确函数的可辨识性推出有限含噪样本的稳定恢复 |
| codex-rs/hepta-bellman-operator/src 与 research/ndu_portfolio_continuation_20261229/native_moment_history_adapter_v1 | 6+79 | 有界历史适配与验证资料。未将其计作自编辑能力验收 |

## 分支与旁路

[旧表](hcsn_heads.tsv) 加 [branch11 增量](branch11_delta.tsv) 得 265。仓库 TrillionniumFoundation/hepta-private-ci 本次 GitHub 分支名称搜索 hcsn 分 100、100、66 三批。按 [branch11 的 16 个前缀](branch11_zh.md) 读取 matching-refs 后过滤、去重，名称集合相等。266 名、266 个提交号，旧名没有消失，原有 4 名移动，新增 1 名。具体 SHA 见 [pf_shift_delta.tsv](pf_shift_delta.tsv)。将上述两份增量按顺序应用，按分支名升序写 branch、commit 表头、制表符分隔、LF 结尾，SHA-256 为 `57c5559bc91188c6aadf0dfe3c318a184ed35a3a76287dfa3a6591d688979522`。这是分批观测，不是 GitHub 原子快照。本研究分支采到 23cbb6c6，写本报告时已继续前进。

- 新增 e2ff9aba8ea1e42e3ede75b6174fd7e851667b77，`research/decentralized_cell_continual_20261229_b949/integration/parameter_flow_real_inputs_20261230/FIX_AND_EVIDENCE_ZH.md` 记录原复数静默转实数的边界修复。原记录五类输入复现、十字段实数对齐和六项测试，未改变模型动力学。
- 9fafed4b 的 `tools/hcsn/programmed_stem_20261230/joint_export/TEN_ZH.md` 发布两个十段 1B 版本。每版 996,692,508 个 F32 参数；十段共存不代表十种任务通过。较旧头前进 62 个提交，compare 路径达到 300，未穷尽逐文件差异。
- 220a8a03 的 `tools/hcsn/renewal_organ_20261229/results/large/SCAN_PLAN_ZH.md` 冻结三档 512 地址任务，尚不能仅由计划判定验收。较旧头前进 66 个提交，compare 同样达到 300。
- 45308897 的 `tools/hcsn/mobile_razr_20261227/candidates/021/backend_presentation/README.md` 修复后端展示，明确主机核验范围。较旧头前进 12 个提交、163 路径。未复测设备。
- 其余一个移动头是本研究分支自身。

名称不含 HCSN 的分支也有直接可用的技术。另按 pft、theta、parameter-field 搜索各得 55、4、23 个名字，存在重叠，未逐个审计提交。重点读取如下。

- `codex/cell-theta-streaming-20261230-fa4e20ba` 的 a0d68e67a979031ffffeafd14ed4825e465e53f2，`tools/hcsn/normalized_spectrum_drift_20261230/THEORY_ZH.md` 给出固定正速率共同输入下的统一漂移界。对应 README 自报 669 记录及 1,280 个 Stem 前向。此处新增的速率切换结论见 [独立推导](pf_shift_zh.md)。
- `research/pft-joint-transport-20261229-9712` 的 d35b4a2d554952dd134e980ad01d0d0c49bffc4d，`research/pft_stable_transport_20261230_9712/native_integer_and_rounding_v2` 增加 HIA 整数比较与最终 F32 舍入分析。固定族的次优性上界约为 0.000372419，属于存储能量保证，不是任务分数或推理提速。

组织枚举返回 37 个可见仓。以 2026-12-30 00:00 UTC 起的已索引提交消息检索 HCSN、PFT、theta，分别见 97、2、13 条。前两类仅见本仓，第三类也涉及同组织理论仓，最近命中强调停时条件求值，未在该提交见可直接替换本模型的训练或读出脚本。该检索不覆盖无关键词提交、未索引分支或权限不可见仓库。未把名称覆盖等同于架构全量验收。
