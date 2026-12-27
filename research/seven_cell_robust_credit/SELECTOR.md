# 保持排名的字符片段优化与普通任务实测

[原始成本定位](SETTLE_DRIVER.md) · [实际选择器](../../codex-rs/ext/skills/src/dynamic_skill_selector/character_ngram.rs) · [单元测试](../../codex-rs/ext/skills/src/dynamic_skill_selector/character_ngram_tests.rs) · [构建记录](selector_build.json) · [明细](selector_records.json) · [重算](selector_result.json)

**本次两版各 32 次全部按时，31 对优化后更快。** 选择器优化后的槽内合计下降 13.52%，资源组 CPU 合计下降 12.07%。四组交替次序下这两种指标都下降。本次原版也达到 32/32，不能把前次 30/32 与本次优化版直接相减来认定时限问题已经解决。

| 无插桩版本 | 日历和缓存值合计 | 最短 / 中位 / 最长，秒 | 槽合计，秒 | 含外层，秒 | 资源组 CPU，秒 |
|---|---:|---:|---:|---:|---:|
| 重建原版 b67dd1a2 | 32 | 3.000 / 3.212 / 3.908 | 106.143 | 118.278 | 29.559 |
| 新选择器 b64c0f5b | 32 | 2.696 / 2.880 / 3.399 | 91.798 | 104.058 | 25.992 |

按日历原版先、缓存值新版先、日历新版先、缓存值原版先的次序，每对批次各八个槽。累计快 2.725、6.006、2.600、3.015 秒。四次记账即使同一输入，也都申请新凭据。重复使用了同一批开发任务，不能按 32 个独立任务作总体推断。系统负载与页缓存状态不固定。共同运行配置沿用 25,000/100,000 微秒、固定单核、2 GiB、零交换、256 个任务，常驻评分、B 分组、每槽新 Rust 进程。

## 为什么过滤不改变排序

旧版对文档名、短描述、描述分别收集不重复的字符片段，统计每个片段在多少文档出现。对于每个查询片段 g 和候选 d，定义三个字段各自出现时相加的权重 $W(d,g)$。由于三项权重依次为 8、4、1，$W$ 在 0 至 13 之间，$W>0$ 等价于在任一字段出现。因此只保存每个查询片段的这一个字节，就能从非零行数还原文档频率，再按原查询顺序累加同样的浮点得分。未命中的片段对分数与匹配数量的贡献都为零。最多 1,000 行 512 列，权重内容至多 512,000 字节，另有容器、频率和单字段临时空间。没有跨请求缓存。

每个字段先沿用原字节、词数和字符片段数限制。ASCII 的三字符以上词从长度三开始，其余词从二开始，长度上限五。非 ASCII 用 Unicode 标量的 UTF-8 边界取片段。按词、片段长度、起点的原次序取前 512 个不同片段。其余片段已无法替换前缀中的元素。即使不在查询中也必须占一个位置，故在截断后才过滤。权重、对数公式、最小匹配数量、名称和编号破平次序不变。

## 实测与复现

- Rust 组件的格式检查和 `just test -p codex-skills-extension --locked` 均通过。178 个测试通过，零跳过，含三项新增测试。此次运行限于受改组件和普通学习路径。
- [差分程序](selector_replay.rs)用简化接口直接编入原、新两份选择器文件。固定输入跨多种文字、组合字符、重复标识符、空查询、截断与返回上限，逐项对比整个返回对象。ROG 的 Rust 1.96.0 一次和 Pocket4 的 Rust 1.95.0 三次，每次 4,096 组都一致，合计返回 13,285 个编号，查询截断 222 次，候选截断 8 次。这是相同输入的重复复核。
- 完整启动采用同一调试 CLI 3c1c067f、同一 signedcheck 配置。1,262 项中重建 26 项，485.921 秒。执行端从原 UCI 压缩包和八批结算目录重算，逐次核对 AC 和 B 的消息、物理调用、判定、付款及冷恢复。第二台机器可据摘要独立复算计时。原版和插桩版的既有报告仍按各自的固定摘要复核。
- 以相对较长的西雅图十二年为第二个服务测试，在 2013 年先运行原版，以后每年交换先后。每个构建单独准备全套未使用的账本，按相同约束运行，不按结果替换年份。原学习样本、跨机结果和以往超时全部保留。

在仓库根目录复现差分与摘要，临时目录只放编译输入与测试程序。最后一行输出的两个纳秒数随主机变化。

~~~bash
set -euo pipefail
L=research/seven_cell_robust_credit
R=codex-rs/ext/skills/src/dynamic_skill_selector/character_ngram.rs
D=$(mktemp -d)
git show 07d7b9dba9076f539304cc3f53fa63e185f5aff1:"$R" > "$D/previous.rs"
cp "$R" "$D/current.rs"
cp "$L/selector_replay.rs" "$D/main.rs"
rustc --edition=2024 -Dwarnings -Copt-level=2 -Cdebug-assertions=true -Coverflow-checks=true "$D/main.rs" -o "$D/check"
"$D/check"
cd "$L"
python3 -B -S selector_report.py | cmp - selector_result.json
python3 -B -S settle_driver_report.py | cmp - settle_driver_result.json
~~~
