# Leased Stem causal study V4

完整执行；18 个训练副本；4,608 条 holdout；916,992 个真实 Stem forward；预注册 **1/12** 门通过，整体验收失败。

从 [RESULTS_ZH.md](RESULTS_ZH.md) 阅读全部 28 方法、12 对比、成本与限制；[MECHANISM_ZH.md](MECHANISM_ZH.md) 给出可检验的稳定性、条件均值和动作阈值分解。[THEORY_ZH.md](THEORY_ZH.md) 与 [PROTOCOL.json](PROTOCOL.json) 是实际执行前冻结的理论与规则。[NEXT_PROTOCOL_DRAFT_ZH.md](NEXT_PROTOCOL_DRAFT_ZH.md) 尚未冻结或执行。

`artifacts/RESULTS.zip` 保存原始完整 JSONL、234 个选中头、全部训练/验证和 holdout 记录；`source_bundle.zip` 保存实际 27 文件，源 hash 绑定见 `execution/PRELAUNCH_FREEZE.json`。旧机械草稿归档另存，未覆盖。最终源仅在首个任务种子前修正了 selection JSON 冷重读，并加了专门的实际尾部重载验证。

`audit/reaggregate_v4.py` 只用标准库与 NumPy 重算原始归档，不导入模型、生成任务或执行 forward。`audit/action_threshold_v4.py` 只作事后固定分桶诊断，不训练或修改策略。大审计 JSON 以 gzip 保存；解压不改变原始内容 hash。执行与读回证据在 `execution/`，不包含重复工具十六进制包装。

这是新的 research physical71 / bounded3 consumer；不是既有 Rust 28-row readout 部署。范数约束不证明 PRED 全域 [-8,8]、动态传播误差、Cell owner 接管或 RSI。未进行输出 clipping，也未从测试选择更好的副本或阈值。
