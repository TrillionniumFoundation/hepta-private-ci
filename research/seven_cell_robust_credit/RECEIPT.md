# 已付费读回能改变动作，四城的升级条件仍未通过

[冻结的协议](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/259965f9efb39d292af6c26be169365175019bc1) · [A 训练承诺](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4cb61cd18c0dd621a9739af645e06d8737e94d22) · [B 先行决定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c65b8c33511a8db683c2512b693a1c6ce24baa97) · [C 与冷重放](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1cb29b61096bf5767b64d5775c7c769226c0204b)

**保留七箱基准。** 两个学习提案均未过 B，C 使用基准，再由全新进程读回决策与训练表，重放 13,485 笔，14,383 次分区读取逐字节一致。没有在 C 结果公布后追认任何候选。真实读回的数值确实改变了动作，效果取决于城市和年份。以下将实际验收、前瞻性限制与事后可达性分开。

## 先承诺，再看 B，再开 C

[北京原始训练](receipt_train.py)在 2010 至 2012 年有 24,274 对两端真实值，11,970 次高值。含当前箱缺失的原对照有 24,418 对。四张表各 7,889 项，各 31,556 字节。两台机器独立训练，[四个输出和基准配置](receipt_train.json)字节相同。训练器在 CPU 上运行。[分区保管](receipt_views.py)使用 [UCI 394](https://doi.org/10.24432/C52K58) 的四个非北京城市。压缩包同时包含 B 和 C，解压成员需要处理连续字节。先只解析 B 对应时段，冻结 B 后才制作 C 问题和运行 C。未对这些城市重拟合。

[独立决策进程](receipt_cell.py)先取得一天中当前时刻和箱号，发出首选。[读取进程](receipt_dispatch.py)用 pread 在指定偏移真实读取 16 字节，只有拿到明确空记录才读取另一侧。首次响应前不传答案。逐次核对时刻、分区、补读条件和数值。一个有值回复可以供下一步使用，两个连续回复可以计算变化方向，遇双空立即停止。HIA 执行[联合投影](JOINT_READ.md)，每一个日内前缀最多比同任务的基准多读一次、累计 Brier 多 1/8。训练和保管没有下放给 HIA。

[另一评分程序](receipt_assess.py)从公开表单独重建时刻、分箱、原始回复、查表位置、投影、预算和分母，核对有序轨迹。[选择程序](receipt_gate.py)只以 B 的整数合计作出两次决定，C 与重启均要求对应 B 回执摘要。原始数据与监督进程受同一研究方控制，未验证独立第三方裁决、真实网络收费、断电或普通 daemon 升级。这是只读文件任务的行为证据。公开数据未原样上传。

| 方法 | B 读取 | B Brier | C 读取 | C Brier | 相对基准改选 B / C |
|---|---:|---:|---:|---:|---:|
| 最新七箱 | 14,514 | 0.06207403 | 14,383 | 0.04773087 | 0 / 0 |
| 数值 | 14,515 | 0.05836074 | 14,376 | 0.04542196 | 19 / 13 |
| 数值加方向 | 14,510 | 0.05822041 | 14,388 | 0.04565307 | 26 / 29 |
| 方向去掉额度限制 | 14,467 | 0.05595203 | 14,401 | 0.04531097 | 228 / 203 |
| 提升树 | 14,511 | 0.05746893 | 14,394 | 0.04495554 | 57 / 41 |
| 极端随机树 | 14,501 | 0.05751937 | 14,393 | 0.04487303 | 51 / 32 |
| 用所在箱中位数替代已付费值 | 14,514 | 0.06160214 | 14,383 | 0.04765644 | 0 / 0 |

[2014 B](receipt_b.json)每臂 13,359 项，13,180 个可核对结果、179 个双空、1,241 项未发起。[2015 C](receipt_c.json)每臂 13,485 项，13,315 个可核对结果、170 个双空、1,115 项未发起。七臂在两个阶段共 202,250 次读取、3,236,000 字节，其中五臂共 134,220 次实际 HIA 投影，各阶段分别计入 66,795、67,425 次。冷重放再读 14,383 次，所选基准没有投影。逐臂 [B 实际账目](receipt_runs_b.json)、[C 实际账目](receipt_runs_c.json)、[冷重放](receipt_runs_cold.json)、[结果核对](receipt_result.json)分开记录。

- **[B 两次保持](receipt_selection.json)。** 第一次相对基准多读 1 次，只在广州同时改善两项。第二次少读 4 次，只有广州、沈阳同时改善。成都持平，上海多读一次，未达到三城。审批比较没有把一个城市的收益强行抵作另一个城市的成功。
- **[C 的机会成本](receipt_result.json)。** 仅数值会在成都和广州分别少读 5 和 2 次，另两城持平。保持基准错过了合计少读 7 次的机会，仍不满足三城门槛。方向在 B 不受约束时多省 43 次，到 C 却比受约束版本多付 13 次。不能由这两个年份断定限制永远有益。
- **干预。** 用当前箱训练中位数重走同一数值模型时，两批都没有发生首选变化。用真实值时，B 的 11,899 次后续决策改变 19 次，C 的 12,025 次改变 13 次。按实际读数计算，B 从对到错 10 次、从错到对 9 次，C 对应 3、10 次。[逐条对照](receipt_effect.json)确认两批的改选均有可验证结果。这些是选择变动，无法单独归因于学习器增强。

## 保持全年不变时，为何没有办法过 C

下面均为事后诊断。公开的[分月汇总](receipt_months.json)每项依次给出读取次数、Q48 平方损失总和、有效值、发起问题数。用[汇总程序](receipt_months.py)从已核对的取回轨迹重新相加，再由[容量检查](receipt_capacity.py)分别求解以下情形。只使用月度数值也能重算[全部组合结论](receipt_capacity.json)。

每城每天从同一初始状态开始。当天的可见问题由原表及双空规则决定，所有臂都补读另一侧，所以首选不会改变下一题能否发起。对按月份预先决定的臂，可以逐日归纳，再把相应月份的真实费用和损失直接相加。这一推论不适用于把某臂读到一半再临时切给另一臂，或把昨日的余额带入今天。

每个城市全年固定选择一条路线。放宽到所有七种方法，C 相对基准能做到的最小额外读数，按成都、广州、上海、沈阳顺序为 **−5、−3、0、0**。因此即使知道答案，每城独立挑选，严格少读也最多两城。任何全年固定的路线抽签在期望上仍受此下界约束。实际比较 2,401 组，B 有 352 组通过，C 有 0 组通过。只用三种预先允许的臂则 81 组在两年都没有通过。

## 能表达不等于学得出

允许每城最多在一个月末切换一次，两个年份用同一日历。设可用方法数为 $m$，每城有 $m+11m(m-1)$ 条规则。只保留两年均符合单城退化上限的规则，按两年是否达到严格双改善合并为四种模式。对每城每模式取最少切换数，再枚举四城模式，只要求两年都至少三城严格改善。忽略总额符号得到必要下界。用实际月数据验证某个达到此下界的组合还满足汇总的严格条件，就同时证明最小性。缩小候选后直接穷举核对 11,282 个组合。

| 允许的程序 | 同一日历两年达标所需最少切换 | 两年都看过后找到的例子 B / C | 仅按 B 逐城选最省日历 B / C |
|---|---:|---:|---:|
| 七箱、数值、方向 | 2 | −7 / −8 | −11 / +5 |
| 上述三种、两种树、取消读回 | 1 | −6 / −7 | −24 / +11 |
| 再含无额度限制的方向 | 1 | −20 / −6 | −69 / +16 |

数值是相对七箱基准多花的读取次数。选择时 B 读数相同先比平方损失、再比切换数及程序名。第二行一个可行例子是成都全年数值、广州和沈阳全年方向、上海前六个月极端随机树而后回七箱。该例子依赖已经看到的 C。按 B 最省得到的组合在 C 没有一座城市严格双改善。即使切换免费也不能建议启用。若增加一次切换的实际费用，还要从收益中扣除。

对七类职责的下一步取舍有直接含义。PERC 与 MEM 应同步保存读回值和出处，PRED 应区分仅数值和方向，CTRL 单列投影及切换成本，ACT 只接受已登记的首选，VERIFY 独立持有后续结果，LEARN 在另一个来源比较学到的切换法与固定方法。候选能否在新城市自动找出有益切换，仍需新的证据。

## 重做

先按 [JOINT_READ](JOINT_READ.md) 构建数值库 K。需要 Python 3.12、NumPy 2.3.5、scikit-learn 1.8.0 和可读 RAR 的 libarchive。D 为全新的私有工作目录，BEIJING 为 UCI 381 原表，ZIP 为 [UCI 394 原始归档](https://archive.ics.uci.edu/static/public/394/pm2+5+data+of+five+chinese+cities.zip) 的本地路径，同目录可写入 `.rar` 文件。所有命令在本研究目录执行。以下是既定方法的复算，B 决定已经公开。

~~~bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B receipt_train.py "$BEIJING" "$D/A" | cmp - receipt_train.json
python3 -B -S receipt_views.py "$ZIP" 2014 "$D/inputs_B" | cmp - receipt_views_b.json
python3 -B -S receipt_dispatch.py B "$D/inputs_B" "$D/B" "$D/A" "$K" 3 none | cmp - receipt_runs_b.json
python3 -B -S receipt_assess.py "${ZIP%.*}.rar" "$D/A" "$D/B" B | cmp - receipt_b.json
python3 -B -S receipt_gate.py B | cmp - receipt_selection.json
PIN=$(sha256sum receipt_selection.json | cut -d' ' -f1)
python3 -B -S receipt_views.py "$ZIP" 2015 "$D/inputs_C" | cmp - receipt_views_c.json
python3 -B -S receipt_dispatch.py C "$D/inputs_C" "$D/C" "$D/A" "$K" 3 "$PIN" | cmp - receipt_runs_c.json
python3 -B -S receipt_assess.py "${ZIP%.*}.rar" "$D/A" "$D/C" C | cmp - receipt_c.json
python3 -B -S receipt_dispatch.py cold "$D/inputs_C" "$D/cold" "$D/A" "$K" 1 "$PIN" | cmp - receipt_runs_cold.json
python3 -B -S receipt_assess.py "${ZIP%.*}.rar" "$D/A" "$D/cold" cold | cmp - receipt_cold.json
python3 -B -S receipt_gate.py C | cmp - receipt_result.json
python3 -B -S receipt_effect.py "$D/B" "$D/C" | cmp - receipt_effect.json
python3 -B -S receipt_months.py "$D/B" "$D/C" | cmp - receipt_months.json
python3 -B -S receipt_capacity.py | cmp - receipt_capacity.json
~~~

首次三臂并发的 B、C 执行段各 1.770、2.272 秒，单独重放 0.251 秒。另一台机器依次执行 1.989、2.070、0.335 秒。原始时钟另存于各阶段 time.json。以首次站点为例，四个模型分别训练约 11.1、7.4、79.3、351.1 毫秒，输出表约 0.93、0.94、16.95、13.91 毫秒，顺序为数值、方向、提升树、极端随机树。墙钟并发存在重叠。两个主机的模型、问题、费用、逐次轨迹摘要和评分一致。从中无法推断端到端速度优势。
