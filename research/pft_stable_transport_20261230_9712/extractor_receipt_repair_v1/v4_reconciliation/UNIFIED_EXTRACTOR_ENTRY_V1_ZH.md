# 后续提取器统一入口

后续新任务统一采用固定 commit `8a13999f664e6e69d89577a821bda4f090b897ed` 中的 `feature_extractor_v4/extract_features.py`：40,013 B，SHA-256 `89bd10fda697a37b046c3345b9e2fa1ac7afc94bae3feceec674a26eab2b8077`，Git blob `a8fcb3b2faa41a65af77b3e5fd7bcea2bc0f37a3`。目录位于 `research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/`。

V4 的原源码、标准库故障结果及依赖门保持原字节。本线程 a71 R2（SHA `a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563`）仅作为独立修复及已执行资格记录保留；它的 22 case / 108 assertions 不迁移给 V4，不覆盖仓库旧提取器。V4 已保存的三项故障检查只支持其各自限定范围。

原 V3 的 98 次模型前向及其来源、计划、数组和终态仍使用原执行身份，不能重标为 V4。为了入口统一，不重跑旧模型任务，也不重放任何 UNKNOWN 请求。

V4 后续实际任务需要真实目标环境的全部 installed distribution 精确版本、Python patch、canonical 集合 SHA、新 plan/source identity，以及原正常 external admission。现有 `PLAN_REQUIREMENTS.json` 是字段合同，明确不是已准入的可运行计划；合成 pip 版本不得用作实际观测。

独立只读审阅见 `V4_RECONCILIATION_REVIEW_V1_ZH.md` 和 `SOURCE_IDENTITIES_V1.json`。本说明本身不执行测试、模型、云流程、Git 写入或服务部署。

