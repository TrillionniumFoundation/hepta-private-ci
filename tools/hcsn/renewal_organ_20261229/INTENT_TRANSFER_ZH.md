# 四事件工作台 V2 · 115 项直接赋权与第二批复核

先读取已评过的公开 700 条测试例，按错误现象写入气象、餐厅评价、播放列表、文艺作品与放映等词汇和短语。保留父代与时钟。随后[冻结脚本、权重和通过条件](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/57f90f0190510b4f4b8a0eb3a6cca63a80eb1eff)，再从公开仓库取 dev 文本并[先提交两个版本的预测](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/94dcbac6ba1cfd03ed47ee98171f99c3500a5054)，最后读取 dev 标签。两批同源，未使用训练集。本次顺序与统计界限见[验收记录](INTENT_GATE_ZH.md)。

| 指标 | 已用于设计的 test | 冻结后取得的 dev |
|---|---:|---:|
| 逐条正确 | 639 → 679 / 700 | 653 → 669 / 700 |
| 修正与退化 | 42 对，2 错 | 17 对，1 错 |
| 两项全对 | 292 → 329 / 350 | 306 → 320 / 350 |
| 宏平均 F1 | 0.9165 → 0.9702 | 0.9336 → 0.9562 |
| 输入响应变化 / 最终类别变化 | 158 / 44 | 116 / 18 |
| 两侧精确二项描述量，逐条 | 1.13 × 10⁻¹⁰ | 0.000145 |

第二批有 1 条经空白与小写规范化后重合。去掉这条仍从 652/699 升至 668/699。两批都达到预定的净增至少 14 条、原正确变错至多 7 条、整对数不降。**PlayMusic 在两批各少对 1 条**，原始入口保留。第二批在七类上的正确数变化，按工作台顺序为 +5、+1、+3、−1、0、+1、+7。不能将一个数据集内的分割当作跨来源能力。第一批已经用于改进，其描述量无独立验证意义。

## 知识实际写在哪里

[旧表示的碰撞上界](intent_ceiling_ZH.md)给出可检验的区分。第一批保持原始七分不变时，任何只看这七个分数的共享逐条决策最多 677 条正确，整对最多 328 对。新版在该批取得 679 条和 329 对，越过旧限制所依靠的是新词汇特征。词表从 257 行扩到 363 行，115 个系数发生变化。早期的方向性知识与本次新写入的知识都在词汇场里。

两个版本均通过 0.1B 四事件末态与 HIA 逐层检查。每批每版本 HIA 调用 5,600 次，分别完整恢复 19,600 个符号。第二批还用解释器独立重跑两版，隐藏末态摘要和预测逐项与原生一致。直接对输入四组数相加的对照也给出相同预测。**没有观察到大骨干对这项分类准确率的独立贡献。** 本次证明了有序转存和读出可组合，并展示了一次由人类语言知识驱动的可复算权重改动。模型尚未自主发现这套新词汇。

## 如何运行和回退

V2 离线包提供新旧两个实际权重文件。入口检查封存的候选与两份独立记分文件，重新构造词表逐阵列对照后预测。该选择只在这个离线实验中生效。原主干、旧文件和设备权限均无变化。在 V2 包的根目录执行以下命令，第一条应输出 GetWeather 和 PlayMusic，第二条回退到 SearchCreativeWork 和 PlayMusic。第三条向新文件重建本次增量，拒绝覆盖已有文件。

~~~sh
python stem_v2.py "will there be a snowstorm" "play jazz"
python stem_v2.py --previous "will there be a snowstorm" "play jazz"
python intent_patch.py write reconstructed.npz
~~~

[便携入口](stem_v2.py) · [构建与计分](intent_patch.py) · [第一次记分](results/intent_known_scores.json) · [第二次记分](results/intent_next_scores.json) · [第二批原生](results/intent_next.json) · [第二批解释器](results/intent_portable.json) · [冲突复核](results/intent_ceiling.json)
