# Hepta Weight-Space Programming 研究与实测

日期：2026-12-17。当前综合结论、模型身份、全部正负结果和原始目标的剩余条件见 [REPORT_ZH.md](REPORT_ZH.md) 与 [BLOCKERS.json](BLOCKERS.json)。

## 已执行的关键增量

| 材料 | 内容与范围 |
|---|---|
| [当前模型审计](current_model_audit/FROZEN_GRAPH_MAP.md) | pocket4实际Laya/HeptaTrader图、六张量2379个F32参数、服务/训练身份与CI研究组件 |
| [官方Standard Library原语](library_contracts/README.md) | 五个固定官方模块，数值秩、序列化与预算边界 |
| [官方MSP原语](msp_protected_ridge/README.md) | 原protected ridge与精确代数对照 |
| [官方MSP B-W01实际任务](msp_bw01_source_reproduction/README_BW01_ZH.md) | 同checkpoint与calibration，官方直接patch、LoRA1000、Identity及舍入诊断；六臂先封存后评分 |
| [四态原合并头精确界](reachability_exact/README.md) | 原预算实数外包中的4个winner和84个pair保持；不扩写为自由factor FP32全图证明 |
| [四态ACT实机捕获](act_capture/README.md) | configured-parent的4次CPU全图前向，旧缓存逐字一致；新ACT私有快照与公开身份 |
| [NDU终端混合](ndu_terminal_control/DERIVATION.md) | 原256记录的风险分析与统一采用率排除 |
| [T6共同bias实测](terminal_bias/README_ZH.md) | 354字/177策略，原门零通过，闭式BCE与Adam同目标对照 |
| [T6完整失败原件](terminal_bias/posthoc/README_ZH.md) | 371成员公开ZIP与精确两根失败覆盖，原未知启动/正式fence历史 |
| [公共CB策略数学模型](terminal_cb_policy/TERMINAL_CB_POLICY_BOUNDS.md) | 全阈值CVaR、原root-law、分量/全局界与权重表示性的分离 |
| [SCAN最终原件恢复](scan_final_recovery/README.md) | 八个不同模型的完整原F结果，未重跑已暴露数据 |
| [October运输试验](october_transport_pool/README.md) | 40/88小时；一次连接复用pilot遇503，未新增数据或证明连接收益 |
| [正式云资源检查](cloud/README.md) | Colab/keyring、Kaggle HTTP及已占用target的原回执 |

原生HIA guard、有限合成及参数事务位于hepta-runtime。三Rust修复实施提交为[711deab7](https://github.com/TrillionniumFoundation/hepta-runtime/commit/711deab7dcbec77a1a750d7b28c5b074aad649e0)；23项实际定向资格与原工具恢复的167文件包位于[379ebd89](https://github.com/TrillionniumFoundation/hepta-runtime/tree/379ebd89f5031e5f875e9690b9cedc4ce7174f3d/qualification)。完整19门CI单独验收。

## 阅读约定

每个目录保留固定输入、协议、源、原结果与明确范围。负结果、工程失败、旧启动unknown及正式调和记录都保留。算术案例、运输/编译检查、旧训练态和独立模型质量样本各有自己的计数，不混用。

这些提交不替换生产模型，不宣称已完成新holdout、全部目标、全权重空间最优或不存在训练需求。持续研究通过实际推导、有限可复现实验与产品修改推进，没有按小时自动续研任务。
