# 四格研究结果的当前消费入口

本入口校验身份字段的结构和类型，然后调用原版 `admission.py`。统计公式、父代优先的四格顺序、候选级错误预算、成本要求及输出语义均沿用已冻结实现。Python 3.10 及以上，无第三方依赖。

```bash
python3 -B tools/hcsn/improver_identifiability/evaluate.py input.json output.json
```

输出文件必须不存在；无效输入不会创建结果。结果先完整写入同目录临时文件，flush、fsync 并关闭后，以不覆盖的硬链接操作发布最终路径；异常时清理临时文件。文件系统不支持该发布操作时返回失败，不退回覆盖式写入。合法旧格式样例的输出与原消费者历史输出逐字一致。返回仍含 `adoption_authority=false` 和 `rsi_established=false`。

## 身份字段范围

身份必须为非空字符串，长度不超过 **256 个 UTF-8 字节**，且不能有首尾 Unicode 空白。不接受 null、布尔值、数值、数组或对象。内部字符不被规范化；相同身份值及相同实验结果可以出现，不要求它们不同。

| 位置 | 校验字段 |
|---|---|
| 顶层 | `evaluation_law_id`、`training_budget_id` |
| 顶层数组 | `parent_ids`、`improver_ids` 各恰好 2 项；`previously_used_final_batches` 为身份数组，可为空 |
| 每个 block | `id`、`evaluation_batch_id`、`evaluation_law_id`、`training_budget_id`、`training_data_id` |
| 每格 arm | `parent_id`、`improver_id`、`training_data_id`、`child_frozen_id`、`improvement_run_id` |

request、block、arms 和 arm 必须是对象；blocks 必须是数组；arms 必须正好包含 `00/01/10/11`。固定样本数、身份匹配、实际数值范围、run 复用及最终数据复用的检查继续由原消费者负责。原有不同运行身份要求保持不变。

这些是格式和一致性检查。它们不能认证身份真实性、冻结时间、训练独立性、真实费用或未泄漏的最终数据。现有 owner/ledger 仍须事务化管理全局候选 k、完整事前协议和已用 final batches，输出不能直接充当生产采用权。

## 来源和测试

原 57 文件包原路径原字节保存在 `research/cell_rsi_audit_20261228/improver_identifiability/`。`SOURCE_IMPORT.json` 记录提交 `4c70ce172c273b4acd582653c9253a76ae28609f`、57 个 Git blob、大小及 SHA256；它是本次导入记录，未改动原 PUBLIC_FILES、冻结清单或历史执行回执。

```bash
python3 -B -m unittest discover -s tools/hcsn/improver_identifiability -p 'test_*.py'
python3 -B research/cell_rsi_audit_20261228/improver_identifiability/verify_evidence.py
```

集成测试覆盖旧样例输出（普通及 `-O`）、所有身份位置的坏类型、数组长度、UTF-8 边界，以及 null 父代、布尔 child、unknown cost 和复用 final batch 的 CLI 拒绝。另验证既存输出不被覆盖；Unix 子进程以 `RLIMIT_FSIZE=128` 触发实际写失败，并检查最终路径和临时文件均不存在。该子进程单独关闭 core dump 并处理 SIGXFSZ，不修改调用者的资源限制。测试样例是合成格式数据，未产生新的训练、自然任务结果或 RSI 证据。本轮日志放在原冻结目录之外。
