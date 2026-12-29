# 真正向前的时间留出

[协议提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2a4e116267d096f2f62c460d798ad1f142913364)固定采集、写法、对照和计分。[预测承诺](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4ed0ca3b6abe82a3643a8e1cff09e4067eed4879)的 Git committer 时间是 UTC 2026-12-29 05:53:14。窗口从 2026-12-29 05:54:14 至 2026-12-30 13:54:14，含两端。预测文件 SHA-256 为 36aa5723060985dc1b59b0aa1af9e89052043aaec4aa34b57392febeff93df46。Git 元数据仅供可审计顺序，不充当第三方独立时间见证。

36 个公开仓的 [6,786 条原始列表记录](CONTEXT.json)中选出 31 仓 67 流。5 仓不足入选条件。每流为未来四个二值结果枚举 1+2+4+8 个已知前缀，共 1,005 个预测位置。因相同输入复用，只有 297 种独特窗口。模型重新从零历史边界执行 16 步。每批不超过 24 条，0.1B 权重在每一遍都验证完整加载摘要。以本次窗口最后隐藏为输入，真实写入后从 F32 文件读回，运行第一行整数投影。没有逐次重算整模的其他输出头。

[预测表](PREDICTIONS.json)的最后两项分别绑定行和隐藏。60 对不同的整数分子、分母对应 58 个物理内容。两组重复分别为 74/108 与 148/216，56/108 与 112/216。直接写入和只读混合的最大绝对预测差为 3.070×10⁻⁷ 以内。穷举全部 65,536 种二值历史，136 对可达整数分别通过原生 HIA 与独立 F32 公式逐字节比较。偏置在 [1/8,7/8]，分母不超过 2,736，若恰在 F32 舍入中点，约分后分母需要至少 2²⁵，不可能出现，因此正数加半分母整除足够。

## 复核与现场结果

在仓库根执行以下命令。KIT 指向三档 CPU 包根目录，需在 PYTHONPATH 内提供原 HIA 编译包。数值复核使用 Linux x86-64、单线程、NumPy 2.3.5，其他 BLAS 可能引起浮点隐藏摘要变化。重跑不得替换封存的预测表。

~~~sh
export OPENBLAS_NUM_THREADS=1
D=$(mktemp -d)
R=research/hcsn_forward_panel_20261229
T=tools.hcsn.forward_panel_20261229
python -B -m "$T.commit" "$KIT" "$R/CONTEXT.json" "$D" "$D/patch"
cmp "$D/PREDICTIONS.json" "$R/PREDICTIONS.json"
python -B -m unittest "$T.test_forecast"
python -B -m "$T.judge" "$CAPTURE"
~~~

CAPTURE 需提供 forecast、start、end 和 by_repo。按 GitHub 仓 Actions 公开列表用 created 时间切分、分页，每份区间给出 start、end、total、pages 和 rows。total 与 pages 在工作流过滤之前计。核查所有页的总行数、创建时段和跨页 ID 去重数相等后，仅保留选中流的记录。每行依次为运行 ID、工作流 ID、创建时刻、结论更新时间、结论、尝试号。仅第一次尝试有效。抓取失败的仓标 null，不得记录为空结果。评分程序验证在场记录的区间与页数，原始 API 内容是否完整还需另作外部验证。使用所有仓名单、所有预定工作流。出现缺仓或未到终点时，程序不允许稳定收益或物理优势判定。

初次验证只用于检查分页、去重与计分实现，不用于提前选择模型。即使 32 小时窗口达到样本要求，也仅是同类公有 CI 任务，不构成真实用户闭环。
