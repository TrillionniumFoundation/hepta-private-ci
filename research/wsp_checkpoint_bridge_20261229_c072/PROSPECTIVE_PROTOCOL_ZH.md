# 冻结后配对预测记录的准入接口

`prospective.py` 是离线记录一致性检查器，用于接收下一次真实 PRICE 对比的封存记录。它不运行模型、不读取交易账户、不修改在线权重，也不把输入记录转换成已验证的市场收益。当前没有可准入的新行情记录。

## 计划与每行记录

计划 schema 为 `hepta.wsp.prospective-comparison.v1`，purpose 为 `prospective_price_only`。计划必须绑定 base、adapter、source、numeric profile、目标和数据流摘要，记录所有拟合完成时间，并固定冻结时刻、embargo、预测期限和允许的行情延迟。父子模型的所有拟合均须在冻结之前结束。这里的“所有”包括祖先训练、校准、候选选择和任何其他已知的数据暴露。

每行须同时提供父、子模型身份、输入摘要、来源流摘要、计划摘要、两个预测摘要和明确的先前暴露列表。时间全部为非布尔的非负 int64 毫秒值，并分别满足：

1. 完整输入窗口的最早事件晚于冻结加 embargo。
2. 最晚事件不晚于输入可用时刻；输入可用不晚于决策时刻。
3. 两个模型各自的前向开始、前向结束、预测封存依次发生在输入可用与决策之间。
4. 标签结束时刻与决策时刻相差固定预测期限；标签成熟、评估和调用方当前时刻依次在后。
5. 决策时的数据延迟不超阈值；所有已知先前暴露为空。

只有已接受的输入消耗去重键；无效首行不会阻止同一输入的完整合法记录。输入至标签结束的重叠区间合并为簇，但区间不重叠也不证明统计独立。

时间和摘要均由调用方声明。本接口不能认证时钟、原始数据、模型执行、隐藏暴露或预测的内容真实性。因此输出始终包含 `independent_samples_proved=false`、`market_return_evaluation_permitted=false` 和 `promotion_permitted=false`。下游真实采集器、预测封存、完整行为重放与晋级流程仍各自承担这些责任。

## 激活复用

`activation_reuse(stage, captured, requested)` 绑定输入、base、source、numeric profile、推理配置及明确的捕获层。实际 feature bytes 必须有摘要；调用方另外提供预期 feature bytes 时还须一致。三个固定 Laya 捕获点的依赖如下：

| 捕获点 | 必须保持相同的上游适配器 |
| --- | --- |
| `scorer.1_input` | 无；仍检查全部公共身份与推理配置 |
| `scorer.3_input` | `scorer.1.A/B` |
| `act_head.2_input` | `scorer.1.A/B` 与 `scorer.3.A/B` |

PRICE 的 softmax 值进入 ACT 特征，`.detach()` 不消除这条依赖。因此只修改 PRICE 最后读出可以复用其自身输入，却必须重新计算 ACT 输入。新增模型图、prefix 模块或捕获点应先更新完整依赖契约，不能直接套用这三个固定名称。

## 使用与资格

在本目录运行：

```bash
python qualify_prospective.py
python prospective.py --plan frozen_plan.json --rows paired_rows.json --now-ms 1798596000000 --output admission.json
```

第二条命令中的文件和时刻仅说明接口；实际使用应传入真实冻结计划、成对记录与观测时刻。资格脚本的 32 个控制全部为合成记录。独立审查保存了原版的反例、首轮 95 项结果及最终针对剩余问题的 9/9 复验，见 `INDEPENDENT_REVIEW.md`。这些测试不能增加实际市场样本数。

当前 pocket4 的 32 条历史捕获均已用于训练和编辑选择；按 16/16 再划分仍属于回顾性诊断。它们不适用于本接口的冻结后新输入用途。
