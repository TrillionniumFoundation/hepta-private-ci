# 同一 GEPA 记录中混合本组和其他组损失，改善没有跨批保持

[事前规则](GROUP_CREDIT_PLAN.md) · [A 拟合和 B 搜索](group_credit.py) · [独立重建](group_credit_check.py) · [支出复算](group_credit_check.json) · [逐项比较](group_credit_review.json) · [HIA](group_credit_cells.hepta)

**不采用。** 相对于同一 18 项菜单的 GEPA 赢家 E，半权选择 R 在第一批少损失 878,150、多命中 4 次，在第二批多损失 267,736、少命中 2 次。两批分别只赢 12、10 组。两次继承都保持参数 5，两个批次均没有产生可验证的代际收益。这是两批已披露结果上的开发实验，没有访问留出的 1,696 户。

## 共同投入和计算边界

GEPA 0.1.4 的实际优化循环从 S0x1 出发，沿用 Pareto 父代和严格接纳条件。每批三期、每期十组，当前组每个已接纳选择使用三周，其他组只使用所有方案都具备的前两周。每个方案从 A 拟合。按[周内目标](WEEK_SHARE.md)的同一份 A+B 重训成绩复算 C。程序先保存没有 C 输入的选择和记录，再另算 C 成绩。两机各自验证 576 次 A 拟合、模型和预测摘要、组内提案及接纳轨迹。复核器绕过 GEPA 和 HIA，逐个复算可见分数。原始 GEPA 提案器仅限这 18 种配置，未调用语言模型。B 是本地离线评价，C 使用既有测量，没有新增真实外部购买。

| 任务量 | 第一批 | 第二批 |
|---|---:|---:|
| 每批提出新候选 | 510 | 510 |
| 接纳者总数，含各组原始父代 | 194 | 176 |
| GEPA 评价调用 | 82658 | 81992 |
| 不同的方案与户周组合 | 47138 | 46472 |
| 重复调用 | 35520 | 35520 |
| 末周未取得的分数 | 12802 | 13468 |
| 11 种权重的 HIA 评分 | 2134 | 1936 |

GEPA 与 R 的 B 请求完全相同，R 额外承担汇总和 HIA 计算。两机六份完整搜索记录、独立重算结果逐字节相同。E 和 R 分别与历史六项选择 G 比较，任务相同但训练与搜索开销不同。

## 结果

| 选择 | 第一批总损失 | 命中 | 第二批总损失 | 命中 |
|---|---:|---:|---:|---:|
| 历史 G | 908041133 | 114852 | 906784339 | 114906 |
| 扩大后 GEPA 赢家 E | 908599480 | 114914 | 905226951 | 114954 |
| 接纳集内只看本组三周 | 907882242 | 114914 | 905324003 | 114956 |
| **半权 R** | **907721330** | **114918** | **905494687** | **114952** |
| 接纳集内只看其他组前两周 | 907541696 | 114900 | 905827463 | 114924 |
| 每批最强固定方案 | 907061558 | 114892 | 904984540 | 114966 |

第一批最强固定方案为 S0x1，第二批为 M0x2。R 相对 E 改选了 20 和 22 组。第一批三期损失差 −258,664、+95,780、−715,266，第二批 −402,150、+402,708、+267,178。把后两期合成均分会隐藏期别反转。

**预测误差和排序分开判断。** 以候选三周、其他组两周、未来五周的样本数 111、666、185 的最小公倍数 3,330 统一尺度，记录本组与其他组预测的误差平方和、交叉项及混合误差。对照本组三周，R 在两批的单项损失均方误差分别变动 +5.19% 和 −7.13%。排除 C 损失相同的候选对后，预测平局记半分。第一批 722 对的排序正确率由 49.58% 降至 47.51%，第二批 540 对由 55.19% 降至 51.67%。共同偏移可改变绝对误差，却不会改变同组排序。

[接纳和权重上限](group_credit_review.py)允许逐组事后选。接纳集内最多赢 E 24、22 组。限定 11 个权重时降为 21、15 组。第二批因此无法只靠已接纳者达到 24/30。放开接纳集、允许全部 18 种的[上限](group_credit_limit.json)为 26 和 29 组。在不改变成本规则的前提下，下一轮[检验复用确定性评分后按明细补齐末周](GROUP_CREDIT_COMPLETE_PLAN.md)。

## 复现

按[周内训练](WEEK_SHARE.md)准备 ROOT 和 WEEK，按[搜索来源](RETENTION.md)准备 GEPA 0.1.4 源码及原始 wheel。GROUP 为尚不存在的私有输出目录，COMPILER 为固定版本的编译器。最后两条仅使用标准库和仓库记录。

~~~bash
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
bash group_credit_build.sh "$COMPILER" "$GROUP"
cmp "$GROUP/manifest.json" group_credit_kernel.json
for label in retention coverage; do
  for w in 0 1 2; do
    python3 -B group_credit.py "$ROOT/$label/parts" "$label" "$w" "$WEEK" "$GROUP" "$GEPA" |
      cmp - "group_credit_$label$w.json"
  done
done
python3 -B group_credit_check.py "$ROOT" | cmp - group_credit_check.json
python3 -B -S group_credit_review.py | cmp - group_credit_review.json
python3 -B -S group_credit_limit.py | cmp - group_credit_limit.json
~~~
