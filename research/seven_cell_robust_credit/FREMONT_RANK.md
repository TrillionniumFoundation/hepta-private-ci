# 每日同额度，改变最终选择能改进多少

[方案](FREMONT_RANK_PLAN.md) · [获准候选的上限](FREMONT_RANK_REACH.md) · [逐年汇总](fremont_rank_report.json) · [实际 GEPA 调用记录](fremont_rank_lock.json)

**主方法没有通过跨年比较。** 后九年每个方案在 24,840 个可用位置中读取 6,210 次。X 起点只在 2024 年相对 GEPA 改变了 180 个位置，多命中 6 次、少损失 238。L1 起点九年行动完全相同。主方法的起点交互，按 L1 的相对差减去 X 的相对差，命中为 −6，损失为 +238。

## 两个起点的后九年比较

E 表示原始 GEPA 0.1.4 优化循环在限定菜单和固定提案器上得出的选择，按末四个验证组排序。Hepta 只重用这些调用，按十组计分并删除最多 k 个对候选最有利的组。L 系列对八组误差率按不同强度共享历史，M 只看组内平均误差，X 只看缓存。下表每格依次为命中、损失。固定模型不需要选择，未折算它们节省的搜索成本。

| 选择方法 | X 起点 | L1 起点 |
|---|---|---|
| E 外部对照 | 18,448 / 457,681 | 18,458 / 457,916 |
| K0 | 17,882 / 489,208 | 17,884 / 489,170 |
| **K1 主方法** | 18,454 / 457,443 | 18,458 / 457,916 |
| K2 | 18,448 / 457,681 | 18,464 / 457,626 |
| K3 | 18,448 / 457,681 | 18,464 / 457,626 |
| 继承 | 18,448 / 457,681 | 18,464 / 457,626 |
| X | 18,448 / 457,681 | 18,448 / 457,681 |
| L0 | 18,430 / 459,461 | 18,430 / 459,461 |
| L1 | 18,464 / 457,626 | 18,464 / 457,626 |
| L4 | 18,464 / 457,481 | 18,464 / 457,481 |
| L16 | 18,454 / 457,252 | 18,454 / 457,252 |
| M | 16,982 / 562,592 | 16,982 / 562,592 |

固定模型中 L16 损失最小。K1 从 X 起步命中相同、多损失 191，从 L1 起步多命中 4 次、多损失 664。相对 E 的严格胜年数为 1 和 0，原门槛为各 7。单纯汇总降低了 X 的损失，但两个起点都未在三个后续时段逐一降损。不作部署推荐。

## 逐段承诺和实测继承

两机在原线上实验结束后，才向市政府分别补取缺少的 A 或 B。两个训练目录都仅有 24 个原始文件。先训练、搜索、冻结各年各起点全部选择，之后按三年块评分。每块先检查分支已核对的政策文件，再把本块三个 C 文件复制或下载到新目录。ROG 先前持有 C 供终端使用，这里实施程序分期，没有建立第三方保密盲评。以下链接在每次揭示之后确定下一块参数，并由两台主机核对。

| 期间 | 进入时的 k 和锁定内容 | 对照结果和下一步 |
|---|---|---|
| 2013 至 2015 开发期 | [1，参数和候选](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f62781dd09b6732fdcb3af2895bde000d8afee1e) | [改为 2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e50f8fff88ebe3d459ddcb5bf95c05be8f7f7e9) |
| 2016 至 2018 | [2，揭示前计算的上限](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2144823f7070ea89ba5e297dbaad1bf3f525cd2) | [保持](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3219be5afa15a59f1e3e8b5361da13176c9fd1be) |
| 2019 至 2021 | [2](fremont_rank_policy2.json) | [保持](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc84107850b4ed8b37dc6dc82ee7509d255deb4c) |
| 2022 至 2024 | [2](fremont_rank_policy3.json) | [终期记录](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7238887203f1c9e89ec2c0c5f33d2995aec5e56f) |

开发期用 2 代替 1，两个起点共改变 1,230 个位置，分别少损失 13,714、12,891，并多命中 220、218 次。但在下一块两个起点都没有改变一个位置。以后三个留出块的继承选择与固定 k=2、3 完全相同。已有正式反例说明，开发期同时改善两个指标并不能保证下一批有不同的动作，更不保证改进器会继续提高。只有在候选生成、记忆或拟合也可以变化时，才有希望解除当前集合造成的上限。

## 费用和独立复核

- 每个年份只用 24 个 A 和 40 个 B 题目，每次候选复评按实际调用计数。两个起点、十二年合计每机 1,608 个四元组评价，42 次获准模型验证含起点，四个 k 共享一份调用证据。B 搜索用 A 拟合，C 排序用 A+B。X 和 M 是整数基线，L 的量化打分和删除净值由 [HIA](fremont_rank_cells.hepta) 加载。实际搜索时每机原生打分 3,840 次、净值 168 次，按全部年 C 的六个模型反事实另有 132,480 次原生打分。独立的[有理数复核](fremont_rank_review.py)对照调用位置、提案顺序和模型成绩，每个已验证模型还核对 176 个删除子集，共 7,392 个。
- 后九年实测单核亲和性下的 X、L1 两个起点，ROG 搜索分别 16.21、14.89 毫秒，Pocket4 为 26.62、27.70 毫秒。对同一轨迹额外计算四个 k 的时间分别约 0.300、0.238 和 0.464、0.463 毫秒。X 起点在 ROG 的 E 和 K1 所选模型，按各年独立排序计时加总分别为 11.18 与 21.15 毫秒。C 计时含逐次整数核对，不含取数、编译、单独重做全部候选或全系统调用。E 与 K1 的起点、输入和读取数相同，系统 CPU 和总墙钟并未强行配平。固定候选与有限确定性反思不能代表通用 GEPA 或所有 Agent。
- [搜索验证](fremont_rank_verified.json)、[端点条件](fremont_rank_test.json)、[模拟搜索](fremont_rank_smoke.json)、[继承和破平](fremont_rank_daily_test.json)以及四块的分数和动作摘要在两机逐字节一致。每次根据小时排序只接收缓存和已给的可用时刻，标签另算。相同分数用完整日历时间先后破平。2024 年 X 起点的少量变化应单独解释，不能从两起点共用的资料外推统计独立性。

按[原计划](FREMONT_RANK_PLAN.md)准备 AB、每块 C、HIA 编译树及 GEPA 0.1.4 目录。第一条仅需标准库和仓库里的记录。OUT 和计时文件均用新路径。后一组命令从已公布的固定选择重算各块，不会重新登记一次前瞻性试验。

~~~bash
set -euo pipefail
python3 -B -S fremont_rank_report.py | cmp - fremont_rank_report.json
bash fremont_rank_build.sh "$COMPILER" "$OUT"
cmp "$OUT/manifest.json" fremont_rank_kernel.json
python3 -B -S fremont_rank_score.py "$OUT" | cmp - fremont_rank_test.json
python3 -B fremont_rank_search.py "$GEPA" "$OUT" "$AB" "$NEW/fit.time" | cmp - fremont_rank_lock.json
python3 -B -S fremont_rank_review.py "$AB" | cmp - fremont_rank_verified.json
for i in 0 1 2 3; do
  python3 -B -S fremont_rank_stage.py "$i" | cmp - "fremont_rank_policy$i.json"
  python3 -B -S fremont_rank_daily.py "$i" "$AB" "$RELEASE$i" "$OUT" "$NEW/time$i" | cmp - "fremont_rank_release$i.json"
done
~~~
