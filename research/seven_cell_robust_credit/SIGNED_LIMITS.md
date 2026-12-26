# 只靠实收收益作采用门槛，能避免多少损失

[接入方案](SIGNED_ADAPT_PLAN.md) · [全量原始计算](signed_panel.json) · [HIA 复演](signed_full.json) · [逐组及所有阈值](signed_limits.json)

在已经研究过的 M4 季度序列中，只取最后 16 个训练值和 8 个测试值。每条先花四次购买费用。A 的四笔实际收益为 \(r_i\)，相位 i 的读出为 \(r_i+\sum_jr_j>0\)。B 只试用提案实际要求的购买。C 固定八步。使用同一个效用单位，以不买并保持上期值为零点。全部数据上只作数值复演，不把 384,000 个位置都算成宿主签收。两种实现的完整路径摘要相同，所有 16 种四位提案都出现了。

| C 策略 | 净分 | 购买次数 |
|---|---:|---:|
| 全不买 | 0 | 0 |
| B 的四步实收严格为正才采用 | 9,935,486 | 76,310 |
| 全买 | 10,880,041 | 192,000 |
| 全部沿用 A 的提案 | 11,450,242 | 111,598 |
| 看过 C 后挑最优单一 B 总分门槛 | 11,511,250 | 109,232 |
| 看过 C 后逐条选用或停用 | 14,245,892 | 取决于平手处理 |

A 共购买 96,000 次，B 共购买 55,799 次，C 中的每条路线都按相同价格计分。上表只计 C，运行及审核费用尚未折成点数。实际分支在 11,324 条采用，其中 C 有正收益的 8,696 条、负收益的 2,618 条、打平的 10 条。在抽出的八条联测轨迹中，B 的门槛比直接沿用多 379 点。在全量八个编号组中，它却**每组都少**。联测刻意覆盖四种不同决策，无法估计总体收益。

## 有限样本恒等式和精确上限

令 \(b_i\) 是 B 的净分，\(x_i\) 为 C 实际照搬提案的净分，\(q_i\) 为对应的 C 购买次数。保持分数恒为 0。对于任意实数门槛 t，直接沿用相对选择器的差为
\[
\sum_{b_i\le t}x_i =
\sum_{b_i\le t}\max(0,x_i)-\sum_{b_i\le t}\max(0,-x_i).
\]
取 \(t=0\) 时，错过 2,892,693 点，避免 1,377,937 点损失，相减得 1,514,756 点。多买 35,288 次。将两条路线固定，若每次购买另收同一个额外费用，盈亏平衡价为 \(378689/8822\approx42.93\) 点。B 在这两条路径上的采购若不同，应另计。禁止把这个静态临界价用作重新训练后的最优报价。

将相等的 \(b_i\) 合并为组，从高到低把每组的 \(x_i\) 相加。任何门槛都只能选中一个前缀，反之任意前缀都对应一段门槛。故把空前缀也纳入最大值即为**该族全部实数门槛**的精确后验上限。3,334 个相异分数下，最佳前缀包含最低分 −1,134，至多比直接沿用多 61,008。按每次购买的 B 平均分排序有 4,698 档，最好为 11,495,710。即使 16 种提案各自事后选一个独立门槛，最多也只有 11,557,722。对每一个离散分值允许任意采用或拒绝，上限变为逐组正部之和。后一上限允许同分以外任意非单调，用它挑规则容易过拟合。

按提案每个周期买 1、2、3、4 次分开，直接沿用的增量分别为 101,137、72,044、146,540、1,195,035。约 79% 的损失来自全买提案被拒。应该继续考察动作覆盖度、数据生成过程变化和验证方的不确定性。不能用修改门槛补齐任意按例排序的缺口。此结果针对效果选择，权限、完整性、预算和不可逆动作的确定性约束始终独立执行。

## 复算

按[季度环境](QUARTER_HOST.md)准备 M4、W、HIA 以及 sense 和 quarter 两个动态库。设置绝对路径。构建文件名参与 GNU ld 的符号表，必须保留 `signed_cells.o`。在本目录执行以下命令。

```bash
set -eu
python3 -B - "$HIA" "$W" <<'PY'
import json,sys
from pathlib import Path
from artifact_set import build_pinned
compiler,w=map(Path,sys.argv[1:])
m=json.loads(Path('signed_kernel.json').read_bytes())
k='signed_cells'
assert build_pinned(compiler,w/'signed',{k:k},m['arguments_u64'],{k:m['artifacts'][k]['elf']})==m
PY
python3 -B -S signed_panel.py "$M4" "$W/sample.json" > "$W/panel.json"
cmp "$W/panel.json" signed_panel.json
python3 -B -S signed_limits.py "$M4" > "$W/limits.json"
cmp "$W/limits.json" signed_limits.json
set -- "$W/sense" "$W/quarter" "$W/signed"
python3 -B -S signed_full.py "$@" "$M4" > "$W/full.json"
cmp "$W/full.json" signed_full.json
python3 -B -S signed_recovery.py "$@" > "$W/recovery.json"
cmp "$W/recovery.json" signed_recovery.json
python3 -B -S signed_host.py "$@" "$W/sample.json" "$W/expected.json"
cmp "$W/expected.json" signed_expected.json
```

[故障测试](signed_recovery.json)遍历了 2,049 个付费净差编码和 1,290,452 个数值边界内的时钟、提案、分数组合。对完整 16 步的合成路径，检查每一步快照截断和逐字节单比特变化各 7,608 次。错位回执、旧前驱、缺少检查点、重复写入及写入后确认丢失均被拒绝。确认丢失时须取回独立保存的正确检查点摘要才能继续。没有独立摘要时，停止比补发更合适。改变 A 会改变 B 提案，改变 B 会改变 C 行动，反转 C 的负正号不会反写已选版本。[数值预演](signed_expected.json)包含 128 次写入和 136 次冷读。每次都重载 HIA 并复演同一条轨迹的已有前缀，未体现增量执行的性能。
