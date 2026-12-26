# 保留动作时仍可节省少量读取，独立积分的严格调用门失败

[原主项](PLAN.md)对裁剪后换价的对照。先逐项复原过去的[两套评分](exposed.json)，再用另抽的 2,048 个环境实测。新旧完整条件去掉编号后无重合，旧条件共 21,040 个。[主算法锁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ad2e6a5b2c8ceddd2bc1829371a58539fac58164)与[额外诊断锁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/daf3600b762f4a60587169e350a45d63caa708d8)均早于[抽种](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bb020d30f0d2a5c0cc33944801e6f4a065f461b9)。

## 逐路径

[必要位置证明](PROOF.md)给出精确实数收费下逐赋值的调用数、读取和价格下界。新样本中有 65 个世界的最低价调度与旧换价不同。浮点实付在 18 个世界出现至少一次增加，整世界退回。实际接受 47 个世界。覆盖 1,492,992 种赋值，最终动作和停止时间逐条相同，实付均不增。在其中 7,533 种赋值免去读取，18,711 种少付。实付曾下降的 29 个世界里，仅 13 个有精确实数读费下降，其余受收费顺序和浮点运算影响。按两种法则的分布，28 个世界均值改善，其余没有严格改善。不能把全部微小浮点差额用作奖励。

| 评分法则 | 综合分数增益 | 配对区间 | 均值增益 | 每世界最大期望调用偏差 |
| --- | ---: | --- | ---: | ---: |
| 拟合 | .00038836 | [.00012297, .00074399] | .00025590 | 1.28e−15 |
| 独立 | .00038695 | [.00012471, .00073879] | .00025589 | 9.89e−17 |

[分树积分](results.json)在两个法则中各有一个世界期望调用数严格上升，混合调用门均未过，保留失败。4,000 次按环境配对重抽，单尾 .025/2。[同源诊断](COUPLING.md)保留旧策略每个叶子的联合质量和后验，仅替换选定的收费、动作及调用。[新样本](coupled.json)的每个世界调用数在有理计算中都相等，两项诊断过线。分别积分会使用不同的观测历史，浮点转移和逐支归一化不保证得到同一个边际。两套积分之间的单世界最大均值差 4.25e−15。旧样本的对应差异见[原诊断](coupled_prior.json)。

[首轮](time.json)和[复测](time_repeat.json)主结果逐字节相同，旧对照准备耗费 2.78 / 3.96 CPU 秒，新增规划 .033 / .042 秒，验证 1.46 / 1.94 秒。计划省的是模拟读取费用。新方案没有降低终止决策次数。没有真实部署或支付。

~~~bash
a=("$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT")
python -B -m budget159.essential.study "${a[@]}" "$OLD"
cmp "$OLD/exposed.json" budget159/essential/exposed.json
python -B -m budget159.essential.run "${a[@]}" "$OUT"
cmp "$OUT/results.json" budget159/essential/results.json
python -B -m budget159.essential.coupled --prior "${a[@]}" "$OLD_PAIR"
cmp "$OLD_PAIR/coupled.json" budget159/essential/coupled_prior.json
python -B -m budget159.essential.coupled "${a[@]}" "$PAIR"
cmp "$PAIR/coupled.json" budget159/essential/coupled.json
python -B -m unittest budget159.essential.test_schedule budget159.essential.test_coupled
~~~
