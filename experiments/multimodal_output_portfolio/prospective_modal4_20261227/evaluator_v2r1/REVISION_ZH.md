# N7 V2R1：费用公开表示修订与有限 ABI 回归

## 1. 原失败条件与保全边界

原 N7 V2 的科学源清单 SHA256 为 `735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d`。该版本尚未启动 N7 科学。独立源码审阅发现，评分入口先完成目标处理，随后直接将 `mm4_fees.record(...)` 交给只接受 JSON 原生类型的 `pe_contract.digest`。费用记录包含 `Fraction`，因此原表达式会抛出 `TypeError`，不能抵达首个硬评分。

生产侧保存的 `item['fees']` 已采用公开 JSON 表示，其中分数为 numerator/denominator 字符串字典，元组按 JSON 数组保存。原生分数记录与其公开表示不能直接使用同一个普通 JSON digest 比较。

原 V2 源、源码清单、模板、初次发布预检及独立 HOLD 收据全部保留。`ORIGINAL_V2_HOLD.json` 是收到完整同行结论之前写出的历史状态；其 `other_peer_findings_pending` 不追溯改写。完整同行结论确认仅此一项确定阻断，新修订不将旧静态准备重新解释为实际成功。

## 2. 最小运行修复

仅在 `source/n7_score.py` 引入同源 `mm4_public.project`，将费用比较改为：

```python
digest(project(mm4_fees.record(row['packet'], fees, price))) == digest(item['fees'])
```

这使用生产侧原公开投影，不改变费用算术、F64 费用字、目标、评分、模型、四臂、候选选择或调用数量。投影不会将保存 F64 费用替换为名义 `9/2000` 或 `18/2000`。`FEE_PROJECTION_ONLY.patch` 保留两行精确运行差异。

另外两个科学清单成员仅更新新 profile 的身份与独立执行位置：`source/n7_contract.py` 和 `PLAN.json`。远端根与四个幂等键均追加 `r1`，源码清单采用新 SHA；数据 schema 继续兼容 V2。三个执行器保持原字，174 个其他科学源成员保持原字。旧请求、旧源与未执行状态不被覆盖。

## 3. 已完成的一次纯 ABI 回归

`pure_abi/PROCESS.json` 记录唯一一次本地回归退出码 0；`first_regression_v1/RESULT.json` 记录八案全部通过，耗时约 0.0644 秒。每案完整返回及原异常字符串均已保存。未重复运行回归。

固定输入来自已完成 development B2 的保存结果 `root_modal4_B_actual_v2r2/RESULT.original.json`，仅提取两行公开费用记录及费用策略。该文件为 1,311,551 字节，SHA256 为 `1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`。两行原 visible_count 为 16459 与 16455。

八案分别验证：两行原费用函数的公开投影与实际保存表示一致；旧比较在两行均真实抛出 `TypeError`；修订比较在两行一致；JSON 往返及 F64 费用字保持；修改一个分子字会被拒绝；互换两行记录会被拒绝。原价差以精确 Fraction 检查，未用容差代替身份比较。

回归从固定源 AST 仅提取原 `per_row`、`record`、`fee_identity`、`project`、`digest` 和旧/新比较表达式；没有导入候选模块，没有执行 encoder、模型、codec、目标阶段或 N7。NumPy 仅为原 `project` 的类型分派提供类型，未构造数组。用于费用函数的 packet 是只承载可见计数的显式合成对象，故本回归不认证真实 packet 准入、数组投影分支或完整 N7 图。

## 4. 冻结与待执行范围

`freeze_revision.py` 只进行 create-only 源物化、逐字读回、原清单核对、AST/compile-only 与模板换身份；不导入或调用候选。`SOURCE_HANDOFF.json` 给出新清单与静态结果，`SOURCE_DIFFS.patch` 包含全部三个成员差异。最终同行 delta 收据与发布清单另存，先前 pending 状态保留。

完整 N7 仍需实际 GPU 环境与十份源锁、固定窗口生产、28 组 F32 及各 G/R/T/S 独立实际准入。当前仍绑定正式 GPU V3；尚未冻结的 desktop 后备不进入本修订。七个视频仍是 P17 与 P37 两个 participant 聚类，权重与四臂保持原协议；历史整 CSV 暴露及未知预训练范围不因修复改变。

全部模型、窗口、目标消费和科学 START 由根代理在实际发布与准入后统一执行。本修订的八案通过仅关闭该费用表示阻断，不宣称 N7 完整运行或前瞻质量成功。
