# 四组 v2 的独立聚合与已记录 dense MAC 核算

日期：2026-12-19。对已经完成的科学 v2 / 执行包装 v5 做只读算术核查，没有模型前向、训练、标签生成或修改原始结果。

## 实际核查范围

`operations/audit_v5_descriptive_results.py` 固定原 RESULT、COLD_VERIFY、协议 SHA，并从 verifier 的输入表读取全部 24 个案例的 CONFIRMATION/TRAINING_TRACE。核完整 seed/相关性/方法集合、每阶段已引入任务×两个输入族面板、原始 NLL 聚合和每次候选训练/门控的计数。最后再次核全部 51 份原输入 SHA 未变。`1e-12` 是数值对照容差，未用作采纳或统计阈值。

原 job `1a2922c421c-774e-b8d2` authoritative exit 0；结果状态 READ_ONLY_DESCRIPTIVE_ARITHMETIC_VERIFIED。脚本 SHA-256 `e34baf7013343d7c03a670bcd7a86e9b6d3f16773fa1125b3ddfcddac2441c19`，完整原结果 64,334 bytes，SHA-256 `6129b7c1259daa08dd96dd289d91ff12e89278995076b269dc6e94aa202f9d1d`。结果主差与原实验同为 +0.013620199774550298；6 个 seed joint 较差、2 个较好。

## 相同的实际声明预算

下列计数在三个适应方法的每一个案例上都匹配，未只按配置推定预算相同。

| 每个适应方法、每个案例 | 已记录 dense MAC |
| --- | ---: |
| 候选训练 | 6,214,080 |
| Gate | 1,617,920 |
| Owner observation 消费 | 290,400 |
| 在线输出 | 364,032 |
| 拟合阶段合计 | **8,486,432** |
| 原确认输出 | 1,456,128 |
| 原确认 interaction 诊断 | 3,235,840 |
| 拟合至原确认合计 | **13,178,400** |

Owner observation 项按源码实际只计其执行的前向部分；PRED 此处只取 recurrent state，不能补算并未执行的读出 head。三个方法都生成一个 MEM 与一个 PRED 候选并缓存四组合评价，所以 enumeration 没有在该范围内额外获得候选训练机会。

24 案例合计：sequential、joint、enumeration 各 **316,281,600**；frozen **43,683,840**；shared warmup **318,658,560**；shared confirmation **3,883,008**。相加为 **1,315,070,208 dense MAC**。

## 成本解释

这个总和应称为**“拟合至原确认的已记录 dense MAC”**。它包含共用 warmup 和原确认 interaction，**不包含后来冷验证器重复前向**，也不包含所有标量/优化器逐元素操作、loader、I/O、SSH、归档、服务、能耗或峰值内存。因此它不是完整审计工作流的物理总成本，三个方法计数相同也不表示端到端延迟相同。

这里核对的是已保存的计数与冻结算子的声明公式，未再次执行原优化器或建立新性能结果。原 wall/process CPU 仍使用各自包含关系清楚的原始回执。

## 保存与复核

仓库 `results/joint_continual_cost_audit_v2.json` 是明确标记的摘要，省略逐 case 重复材料和重复时钟，保留完整原件身份。完整 JSON、原脚本和原 job 回执在持续审计补充证据中；冻结科学原件另在完整 v2 归档。以 `--root` 指向原解包布局、`--output` 指向新的文件可重新核算；不要覆盖原结果。该工具不导入模型或 study 代码。
