# 区间间隔改善前缀迁移，同时放大相邻提示误触发

**[预设联合检验](PLAN.md)失败。** 开发误差和旧前缀都通过，新前缀命中明显增加，但普通及邻近提示的保持率和 KL 均未过门。首轮计时没有更快。不得默认写入长期模型。

[求解与评分程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d8c6c1b8c2dc4e765bd315243b7942421d2fb8da) → [六个候选的参数摘要和开发选择](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5bd09b352309ba5b04982a8eaa04dc707e78c699) → [独立抽样](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/25495c21220b5933f9eae23f5f955ae2e82958fc)。拟合四遍逐字核对，评分进程再拟合四遍并核对封存结果，随后读取种子。在真实 Pythia 模型最后一个 MLP 增加六个神经元，完成后恢复全部原参数。任务是可控反事实写入，模型不应将这些目标当成真实知识。

| 原始候选 | 旧前缀 /24 | 新前缀 /288 | 普通首选 /288 | 普通 KL | 邻近首选 /288 | 邻近 KL |
|---|---:|---:|---:|---:|---:|---:|
| 区间主方案 | 21 | 276 | 259 | .1210 | 140 | 2.3082 |
| 原输入门与点式写入 | 16 | 236 | 269 | .0400 | 163 | .7694 |
| 原输出列乘 1.5 | 18 | 270 | 261 | .0823 | 146 | 1.6147 |
| 原输出列乘 2 | 20 | 261 | 259 | .1367 | 140 | 2.6141 |
| 负例阈值 −4 | 18 | 255 | 242 | .0744 | 133 | .8957 |
| 缓存 BP | 0 | 0 | 288 | 0 | 288 | 0 |

开发门拒绝乘 2 和缓存 BP，回退后两者新旧前缀命中均为零、保持首选均为 288。单次实验只比较固定的 32 步基线与本地直接解。主方案相对原点式写入在 48 个新前缀中 24 组改善、24 组不变。每组包含相同的六道题。增量 13.89 个百分点，4,000 次按前缀配对重抽逐项 95% 区间为 [9.38,18.75]。共享模板与任务不构成 288 个独立语义泛化样本。

## 将损失定位到输入门

- [求解器](solve.py)数值检查每一个竞争词的连续最小间隔，六个单元均通过四条开发正例的单门检验。新前缀有 246 次目标响应进入区间，在区间内漏 1 次。相同输入门下，原输出漏 28 次。没有同时打开别的正门。即使在区间内换上下文，残差本身也会变化。
- 只用于诊断地强制打开正确单元至 GELU(8)，并关闭其他单元，主方案 288 次都命中，补回 12 次漏答。这里使用了正确任务身份，不能用来部署。
- 主方案的输入门在普通提示 55 次、邻近提示 182 次产生正响应，与原点式相同。写入方向和幅度改变后，邻近提示有 148 次首选词改变。不能使用旧面板的 12/12 保持率代替新样本复核。[全部结果](results.json)列出各任务和各保留提示的分解。

[首轮](fit_time.json)直接法 CPU 中位 1,906.54 毫秒，BP 为 1,902.77 毫秒。[评分复跑](timing.json)为 1,071.24 与 2,039.16 毫秒。时钟波动很大，按首次封存计时判失败，未改选较快的一轮。推理时获得的额外监督、硬位置规则或负例若有增加，应另报。

在研究根目录用[原模型和环境](../README.md)运行，输出路径须是新的。

```sh
python -B -m neuron_write.interval.train "$PYTHIA_MODELDIR" "$FIT_OUT"
cmp neuron_write/interval/sealed.json "$FIT_OUT/sealed.json"
python -B -m neuron_write.interval.evaluate "$PYTHIA_MODELDIR" "$EVAL_OUT"
cmp neuron_write/interval/results.json "$EVAL_OUT/results.json"
python -B -m unittest neuron_write.interval.test_interval neuron_write.interval.test_results
```
