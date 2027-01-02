# 启动命名遮蔽修复与首次实际拟合

旧云请求 `pft-logit-solver-80a60-20270102-first-v2` 已真实执行一个子进程，但在 `run.py` 入口产生 UnboundLocalError。函数后段把 `independent` 赋为局部评价结果，导致入口读取同名导入模块失败。错误发生在源码准入和科学标记创建之前。

原始 stderr、wrapper执行报告及独立归档读回在 [failure_v2](failure_v2/)。归档 SHA-256 为 `0cae193499d31d691fea95f00da3dfd9d2cedc21e80f7df0335acc6de74a8143`，230761 bytes；全部15项冻结文件逐字节匹配，既没有 SCIENCE_STARTED，也没有 first_run。实际 optimizer 执行数为0，不能把这次启动失败写成一次有效科学拟合。

本目录只把局部评价结果改名为 `independent_result`。原数值协议、core、wire、independent oracle、数据和历史基线保持原字节。原科学清单保存在 [PARENT_FROZEN_MANIFEST.json](PARENT_FROZEN_MANIFEST.json)，旧源码仍保留在相邻 convex_solver 目录。

新增 [test_startup_entry.py](test_startup_entry.py) 调用真实入口，使其通过实际导入源路径检查，再由 mock 源验证器抛出 sentinel，停在文件写入、数据读取与拟合之前。该回归首次通过，并验证没有科学标记或输出目录。原11项数值 tiny 结果保留，没有为此命名修复重复拟合。

新清单 [FROZEN_MANIFEST.json](FROZEN_MANIFEST.json) 记录源变化；[PREFLIGHT_V3.json](PREFLIGHT_V3.json) 核对新文件身份。新独立云请求负责首次实际 central/logical-shards 拟合；不重提交旧请求，也不隐去原始失败。本文件在新请求执行前生成，不预告其质量或收敛结果。

目标函数、可加 raw statistics、模型家族差异与成本解释仍见 [MODEL_AND_COST_ZH.md](../convex_solver/MODEL_AND_COST_ZH.md)。当前算法是显式梯度/Hessian 的凸 Newton 读出训练，不是无梯度、全模型权重恢复或实测多机加速。
