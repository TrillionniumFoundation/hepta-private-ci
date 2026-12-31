# 冻结诊断的环境硬门

临时执行器重建后，本说明依据已保留的完整源码读取回执恢复；未重新运行科学、模型、旧控制或改变源码。完整读取回执见 `evidence/FROZEN_GATE_SOURCE_READ.json` 与 `FROZEN_REPLAY_READ.json`。

| 原文件 | SHA256 |
|---|---|
| run_diagnostic.py | 80407915dadaca7c0ced627a6f6fad8e50a43d19334d426b5587e3636315eb2e |
| replay_identity.py | 9a7452973593c71c3ca3fe8e16f91cdd9373ae6490a50c3a3b9f264e91b39b85 |
| PROTOCOL.json | b635c7bc0474486db1efeb2e9c3e326b59efb625bfb8264e1ae91ec778a9acc8 |
| INPUT_REQUIREMENTS.json | 5d343912b22120e3c834c238fe68e43afc6c845802c61bed82a1e3f81425f78d |
| execution_budget.py | a3b5030cb52f48b3db45fea0531ac9b734534b8b93209b1426843a7929e151ae |

路径前缀为 `research/decentralized_cell_continual_20261229_b949/diagnostics/quadratic_lift_protocol/`；完整驱动提交67bb141d8ba2049f3b9130535650645fb44ac616，原科学协议56d6dd015981a7cd8b6dc2c55d5ddce32e25646d。

`run_diagnostic.py`163–168只记录Python、NumPy、Torch版本与环境；`replay_identity.py`没有版本字符串比较。原报告Python3.13.18/Torch2.14.1+cpu/NumPy2.4.6并非版本等号硬门，因此新Python3.14.4可以接受审查，但绝不能据此预先判定科学等价。

硬门包括run_diagnostic 139–159的Linux、同钟570秒工作预算、28份原文件精确摘要/大小、float32默认dtype、非空BLAS且所有pool实际2线程、Torch2/interop1，以及实际设置确定性与关闭梯度。replay_identity 48–97核原窗口ledger、来源与state身份及无梯度；143–164严格加载原checkpoint、执行真实train/validation前向并逐项核缓存收据；166–176重新累积七类统计，dtype/shape/C-order字节完全相等；178–197核原float64 affine、lambda1e-6、形状/有限性与原validation control精确值。run_diagnostic 170、181–198先完成2941–2944全部身份门，才开始各一次自然文本quadratic fit。

18项有限控制自身含有限fixture solve；各seed preflight包含真实模型前向、原统计与基线评分。因此不能把它们描述成零模型调用。独立依赖/线程观察才是0原输入/0模型/0fit；其成功不替代四seed原屏障。

旧EXECUTION_PLAN明确provider affinity_count=1、软件两个线程共享单CPU。保留旧档原貌。H两CPU路线是另一个已存在的正式资源机制，新科学对象需要准确的新资源合同，不能修改旧Colab profile/闭枚举/回执。准备依赖在独立新venv中进行，科学内部dependency_installation=false保持。

所有原RSS1GiB、显式数值128MiB、工作文件128MiB、最终产物32MiB、前向≤612和570秒期限继续拒绝超限。跨Python/CPU或库差异造成缓存/统计不一致时，原样拒绝，不调整容差、不重建参考、不挑seed。
