# 已知切换来源能改善两域，只读 64 条历史在一组过关

[设计和证明](SHIFT_PLAN.md) · [取数前 HIA 版本](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a42db5d5c7ef91cf1d617af89edc8677955b2216) · [评分前答题](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/69b0f520659b847f28396b139ce945a29a32d69a) · [评分](shift_score.json) · [事后诊断](shift_space.json)

**保持原策略。** 余量规则在 ATIS 两种顺序都超过固定的四种合规选择，其中一种顺序低于无余量对照。SNIPS 两种顺序都不及固定的整体值头。保护违规为零。没有用 E 重设参数。模型按原冻结路径算出所有候选，控制器依据过去选择已算出的输出，未测按需调用能省多少计算。

## 原始结果

每次按 128 条一块交替，ATIS 每侧 384 条，SNIPS 每侧 640 条。P 是恢复后的选择，T 是带保护第一名，X 是带保护整体值头。H 为过去比例低于一半就用 T，Q 为估算域内阈值，R 为主方法，把所观察比例加 $1/8$ 后比较。三者都先使用 P 16 条。所有数字均为整组正确数，原始第一名单列。

| 输入顺序 | 行数 | 原读出 | P | T | X | H | Q | R | 无保护第一名 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ATIS 单意图侧先 | 768 | 523 | 536 | 532 | 537 | 539 | 542 | 545 | 449 |
| ATIS 混合侧先 | 768 | 523 | 536 | 532 | 537 | 542 | 545 | 542 | 449 |
| SNIPS 单意图侧先 | 1,280 | 1,185 | 1,191 | 1,191 | 1,194 | 1,192 | 1,192 | 1,192 | 793 |
| SNIPS 混合侧先 | 1,280 | 1,185 | 1,191 | 1,191 | 1,194 | 1,192 | 1,192 | 1,191 | 793 |
| ATIS 单侧全长 | 500 | 452 | 447 | 461 | 445 | 461 | 461 | 461 | 477 |
| ATIS 混合全长 | 1,000 | 478 | 513 | 485 | 525 | 511 | 513 | 513 | 237 |
| SNIPS 单侧全长 | 700 | 675 | 675 | 683 | 679 | 682 | 682 | 682 | 687 |
| SNIPS 混合全长 | 2,500 | 2,222 | 2,243 | 2,228 | 2,240 | 2,243 | 2,243 | 2,243 | 719 |

ATIS 在整体值头直接有优势的混合全长上，当前适应器只能保持 P。SNIPS 两次交替都保留了两个原预订误报，混合全长有六个。四份分区合计 4,700 个位置，共重用为 8,796 条决策记录。新取的两份未清理混合文件中，没有一句未在早先的语料出现过。严格连续词去重后，ATIS 单侧 227 条，P 命中 200、T 与 R 各 212、X 为 205。SNIPS 严格只留一条。预先固定答题顺序有助于核对实施过程，不能据此把旧内容算成新独立证据。

## 损失来自哪里

立即识别所属侧的对照，在单意图侧取 T，混合侧取 P。它利用在线时不可见的侧别，不读取逐句真值。另有两个上界，按每个输入事后看答案分别选 P、T 两者之一或四个固定合规方法之一。表中“纠正 / 损失”为用真实侧别替换 R 后的变化。R 偶尔选到与所属侧预期不同、却也命中的输出。

| 域与首侧 | R | 直接给侧别 | 纠正 / 损失 | 与该侧别对应策略不一致 | 实际输出不同 | 逐项 P/T 上界 | 四项上界 |
|---|---:|---:|---:|---:|---:|---:|---:|
| ATIS 单 | 545 | 547 | 3 / 1 | 159 | 9 | 549 | 555 |
| ATIS 混 | 542 | 547 | 6 / 1 | 180 | 10 | 549 | 555 |
| SNIPS 单 | 1,192 | 1,197 | 5 / 0 | 320 | 8 | 1,197 | 1,197 |
| SNIPS 混 | 1,191 | 1,197 | 6 / 0 | 302 | 9 | 1,197 | 1,197 |

[分段重算](shift_space.py)把每块分为八个 16 条小段。相对立即给侧别，ATIS 的净损失全部位于前 64 条，SNIPS 的全部位于前 32 条。早期判断里包括首块预热。原方法即使发生数百次策略不一致，每次排列真正改变回复的仅 8 至 10 条。优化状态的估计不能单看分类正确率，要测它是否改变可执行选择以及改变后的收益。按相同历史长度和计数分组，允许每组事后取较优动作，SNIPS 也只能达 1,196，低于知道侧别的 1,197。

## HIA 和执行验证

[整数核](shift_cells.hepta) · [全窗口检查](shift_gate.py) · [分割](shift_source.py) · [无标签签发](shift_issue.py) · [逐项复算](shift_score.py) · [重复加载检查](shift_reload.json)

阈值为 ATIS 的 14,188/44,872 与 SNIPS 的 13,680/28,784。把窗口长记作 $n$、已观察到的多意图数记作 $m$、余量位为 $p$。比较 $(8m+pn)y<8nx$，其中 $x/y$ 是阈值。$0\le m\le n\le64$、$0\le x\le y<2^{32}$、$y>0$ 且 $p\in\{0,1\}$。两边都小于 $2^{42}$。越界拒绝，比较不需要除法。合计 10 组参数各枚举 2,145 种窗口状态，均与独立有理数实现相同，另核对 7 个拒绝样例。

首次同进程先核验再加载全部库时，已关闭描述符的数字被重用，动态加载器从旧路径找不到 `batch_cost`，在产生任何预测前停止。现将核验移入独立进程。另以[回归程序](shift_reload.py)在每个新进程按六种顺序组合 32 库、保护核与控制核，保留 34 个不同描述符到工作结束，每种顺序两次完整计算八条流。每轮 26,388 次控制选择和 35,184 次保护复核，十二轮摘要一致。此结果支持同一工作进程保持同一组库，升级版本需要更换进程。它没有验证任意代码卸载后在原进程替换。

## 重算

沿用 [D 的准备步骤](FOLLOW.md)。`D` 包含 D 的输入，`OLD` 包含旧混合模型和数据。`E` 和 `KERNEL` 为全新的绝对路径，`COMPILER` 指向[原固定编译器](ARTIFACTS.md)。上游库中先备齐四个对象。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0
python3 -B - "$COMPILER" "$KERNEL" <<'PY'
from pathlib import Path
import sys
from artifact_set import build_pinned
x = "shift_cells"
build_pinned(Path(sys.argv[1]),Path(sys.argv[2]),{x:x},{"shift_pick":5},
             {x:"ca11cb796223f6fbada9e8121359f5aee583fefdd1bfdfad543489188ec2b899"})
PY
cmp "$KERNEL/manifest.json" shift_kernel.json
python3 -B -S shift_gate.py "$KERNEL" | cmp - shift_gate.json
python3 -B -S shift_source.py "$AGIF" "$OLD" "$D" "$E" | cmp - shift_source.json
for d in ATIS SNIPS
do
  python3 -B shift_issue.py "$STACK32" "$OLD" "$PRIOR" "$KERNEL" "Mix$d" \
    "$E/$d/free" "$E/Mix$d/free" "$E/orders_$d" | cmp - "shift_${d}_orders.json"
done
python3 -B -S shift_score.py "$E" | cmp - shift_score.json
python3 -B -S shift_space.py "$E" | cmp - shift_space.json
python3 -B -S shift_reload.py verify "$STACK32" "$OLD/guard" "$KERNEL" "$E" | cmp - shift_reload.json
```
