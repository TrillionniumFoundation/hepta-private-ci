# 去中心化 Cell 学习：R3

本轮补充固定共同表示的闭式学习推导、编辑容量条件、实际 callback-history 修复和 Chain 评估/来源 reader 修复。它继承 R2 的既有实验，不把保存结果计作新的训练。

- `AUDIT_REPORT_ZH.md`：双仓固定截面、实际进度、验证与发布。
- `CIRCUIT_SYSTEM_DESIGN_ZH.md`：轨迹绑定、充分统计、Circuit 连接、HIA 分工与验收条件。
- `wsp_research_notes.md`：截至 2026-12-30 的相关一手研究、证明和合成实验。
- `wsp_federated_stat_experiment.py`：在本目录运行 `OPENBLAS_NUM_THREADS=1 python wsp_federated_stat_experiment.py`。
- `wsp_federated_stat_experiment.json`：全部逐 seed 输出和精确重复样本反例。
- `SOURCE_AUDIT_INDEX.json`、`HEPTA_INVENTORY_RECEIPT.json`：固定 Git 身份与全树结构读回。
- `INSTALLED_HIA_PROFILE.json`：本轮安装 profile 的实际读回。
- `wsp_circuit_design_review.json`：独立审阅与三项修订记录。

复现脚本依赖 Python 3 和 NumPy；本轮为 NumPy 2.3.5。实验是固定模型上的合成数学验证，未读取生产 Checkpoint、未调用外部编辑模型、未进行 BP 对照或宣称实际网络加速。
