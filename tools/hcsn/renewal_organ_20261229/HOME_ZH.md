# 64 类家庭与设备指令

依据[预先固定的方案](HOME_PROTOCOL_ZH.md)，在 HWU 家庭指令第一个测试折运行完整 0.1B 和两组手写路由。数据来自 Xingkun Liu、Arash Eshghi、Pawel Swietojanski 与 Verena Rieser，[Benchmarking Natural Language Understanding Services for building Conversational Agents](https://arxiv.org/abs/1903.05566)，IWSDS 2019，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。固定[分支提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/04c43cd49a30603be0ad170ee5fd4f8dede42a18)后再读取这 64 个文本文件，验证全部 Git 对象身份。1,076 个不同的非空句子，各类 3 至 19 条。指标均为文本分类，不涉及真实账户操作。

| 方法 | 正确数 / 1076 | 宏平均 F1 |
|---|---:|---:|
| 仅对象和独立触发 | 584 | 0.54963 |
| 仅条件动作 | 561 | 0.56335 |
| 两次事件直接求和 | 663 | 0.64542 |
| 0.1B 加 HIA | 663 | 0.64542 |
| 独立手写语义规则 | **768** | **0.74247** |
| 固定置信度切换 | 757 | 0.72701 |

[逐类指标及混淆](results/home.json)中的原生路径共 4,304 次 HIA 调用。父代传递的全部离散坐标经舍入恢复，最大读出偏差 0.000159368，小于半格 0.015625。与廉价直接求和逐项相同。两个事件都带来信息，主干尚未带来分类增益。

**风险集中在动作类型。** 原生路径有 11 条询问外卖的指令被路由到下单，还有 8 条添加列表项被路由为查询列表。原生结果 56 条全零，88 条最高分平局。平局只为评测选择默认类，不能交给执行器。独立手写路由也有 308 条错误。两套程序同时符合分数条件且意见一致时，接收 474 条，仍错 39 条。任何模型初选、仲裁或一致性都不产生动作授权。

[置乱后的预测与选择位置](results/home_predictions.json)不包含原文。复现时按索引准备 testset/text，将目录赋给 HWU。沿用[运行环境](RUN_ZH.md)。

```bash
python home_eval.py "$STEM_ROOT" "$HWU" "$OUT/home"
```

本轮保留独立手写规则作为下一轮必须跨过的强对照。首折错误汇总已经看过，应使用其他文件评估后续编辑，明确列出重复文本。
