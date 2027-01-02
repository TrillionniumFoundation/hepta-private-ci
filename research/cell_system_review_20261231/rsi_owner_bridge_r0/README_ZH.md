# 原 owner 的 R2 只读研究桥接 R0

本版把已验证R2数值核连接到原比较身份、原风险账与原outcome位置的**研究投影**，没有修改生产Rust，也没有创建第二个owner、风险账或任务。核心接线事实与剩余阻断见[OWNER_INTERFACE_AUDIT_ZH.md](OWNER_INTERFACE_AUDIT_ZH.md)，36个固定源码对象及版本差异见[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

## 已完成与实际验证

- 原anchor、完整消费历史、计划和有序artifact pair精确绑定；错误预算来自原family分配，D向上取整，不能表示则拒绝。
- Pending/Censored/延迟结果回原冻结episode和位置；根行与修正均匹配原截止。终结值改变要求原证据失效处理，不保留旧crossing或退还预算。
- 32种故障拒绝通过；24个位置的两条端点补回仍为24个观察，数值等于完整原前缀重算；重复调用全结果相同、输入未改。
- 两次实际HeptaRuntime operator CPU执行均成功：首次验证原冻结版，第二次验证Codespell所需的变量命名修复。当前Python3.14.4，子进程wall58,445,222 ns，maxRSS21,216 KiB；这些仅为子进程计量，不包括调度。两次stderr均0，各自四个冻结源码和原结果均独立完整读回，本地/远端输出字节相同。

[REPLAY_RESULT.json](REPLAY_RESULT.json)保存实际检查结果；[EXECUTION_SUMMARY.json](EXECUTION_SUMMARY.json)是原远端子进程摘要；[EXECUTION_VERIFICATION.json](EXECUTION_VERIFICATION.json)记录两次终态、读回核验、仅命名修复的AST/结果等价检查，并逐字保留首次结果、摘要及验证文件；[EXECUTION_CONTROL.py](EXECUTION_CONTROL.py)是同源执行控制。原结果SHA256为`60d5b63a2bf7d85c051548e748d1a8468222e4f51ca2f6e34069bd84d383db48`。独立作者的端点缺口发现、修复复核与统计边界见[REVIEW_ZH.md](REVIEW_ZH.md)。

## 运行

在仓库根目录执行：

```sh
python3 research/cell_system_review_20261231/rsi_owner_bridge_r0/test_replay.py
```

只依赖标准库与同级冻结R2的reference.py，载入前核SHA256。三个桥接源码均小于300行。测试不重跑历史Agent或native工作负载。按AGENTS尝试just fmt时本执行机缺少just，返回127；本版没有Rust修改。

## 准确的边界

Python dataclass/checksum不是Rust receipt、签名或可信当前head。当前生产缺少该R2证据类型、已认证导出器、全费用/配对/条件null合同和真实NextUse连接。研究结果不能填充旧MetricGate区间，不能重新消费旧holdout；production_profile_available、input_authentication_verified、selection_eligible、next_use_verified、authorizes_adoption始终false。

本次所有输入都是明确合成的投影，真实Agent episode、模型更新、生产采用均0。越界与恢复测试只验证这个研究接口；它们没有证明真实模型更好、已有完整自主RSI或所有blocker已闭合。原R1/R2源码、理论与测试保持冻结。
