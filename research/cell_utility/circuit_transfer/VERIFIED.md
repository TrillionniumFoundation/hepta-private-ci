# 数据更正后，两个方向都比最强对照多救回，但仍未通过

[错误来源与排除规则](VERIFIED_PLAN.md) · [更正方案和图的提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/19a9c7a59c4cf015fdc43c8ae54c15970670c398) · [逐份检查](verified_audit.json) · [程序](verified_graph.py) · [总量](verified_result.json) · [重连公式和首次回放](DIVERSITY.md)

**以本页替代首次回放的结论。** 剔除三个完整却存在通过率冲突的配置后，迁入 Verified 相对训练最强的其他端从少救回 4 项变为多救回 11 项。但比保持相同目标入度的均匀重连少 0.485 项。迁入多语言多救回 50 项，额外调用也增加 4,180 次。前一方向连边本身未过线，后一方向成本未过线。

| 目标与设置 | 首次通过 / 总数 | 重试 | 理想最多救回 | 全局最强可选 | 同入度均值 | 学得救回 | 额外调用相对全局差 |
|---|---:|---:|---:|---:|---:|---:|---:|
| [多语言，跨域](verified_transfer_multilingual.json) | 1,948 / 3,000 | 1,052 | 732 | 362 | 406.41 | 412 | +4,180 |
| [Verified，跨域](verified_transfer_verified.json) | 3,544 / 5,000 | 1,456 | 836 | 460 | 471.49 | 471 | −14,334 |
| [多语言，逐项目外留](verified_project_multilingual.json) | 2,353 / 3,600 | 1,247 | 887 | 412 | 419.71 | 421 | −7,117 |
| [Verified，逐项目外留](verified_project_verified.json) | 11,101 / 18,500 | 7,399 | 5,586 | 3,629 | 3,500.33 | 3,499 | +40,335 |

每个跨域图有 10 个源。按初始配置与全局对照比较，多语言方向 6 胜 4 平，Verified 方向 4 胜 5 平 1 负。与对应的 763 和 231 张同入度图的精确期望比较，分别 7 胜 3 负与 8 胜 2 负。第二个方向多数配置受益、合计仍略低。逐项目外留只有多语言合计通过，并且 41 个项目中仅 4 个单独通过。Verified 的 12 个项目没有一个单独通过。

这是已查看数据后的资格修订。对所有配置只检查静态记录的一致性，没有重新做题或确定哪份上游记录绝对正确。判题即时准确和失败后可独立重试均为仿真假设，不能把同一公开任务的重复尝试记为新的有用工作。

按[原输入](diversity_sources.json)和[元数据](diversity_metadata.json)清单取得同一提交的 110 份小文件。MATRIX 指向其仓库根，PyYAML 6.0.3。评分同时写出四份明细。

~~~sh
python3 -B verified_graph.py "$MATRIX" audit | cmp - verified_audit.json
python3 -B verified_graph.py "$MATRIX" lock | cmp - verified_lock.json
python3 -B verified_graph.py "$MATRIX" score | cmp - verified_result.json
python3 -B -m unittest test_verified_graph test_diversity_graph test_diversity_eval
~~~
