# GEPA 和 Hepta 在同一搜索后，选出的模型能否在新任务降损

**预定的三项主要判决都未通过。** 在 1,110 个此前未使用的伦敦家庭上，给同一个 GEPA 搜索结果再加 Hepta 单户删除检查，相对引擎原选择多损失 406,621、少命中 24 次。只看有机会产生差别的 7 组，2 胜 5 负。变更记忆地址有小额总收益，未达到预先约定的分组门槛。改进器改变了两次参数，只有一次改变实际行为。

按[事前约定](RETENTION_PLAN.md)执行。来源、版本、缺失值处理和许可同[伦敦项目](LONDON.md)。使用 [GEPA 0.1.4](https://pypi.org/project/gepa/0.1.4/) 的原优化循环、Pareto 父代、严格改善和末周验证。提案器为[受限的六种记忆配置](retention_search.py)，没有调用大语言模型。Hepta 借用同一搜索，保留候选、原始评分和请求次数。这里检验的是末端再筛选的增量，无法由此推出哪套完整 Agent 框架更好。

## 未见户的实际执行

每次先[保存模型和选择](retention_train.py)，推送并读回承诺后，再开该期 C。[宿主](retention_service.py)按周向[独立进程](retention_worker.py)发上一周缓存，收到选择后逐项查本地归档，记录位置和数值。每个方案每户每周额度相同。六固定模型、阈值、四个选择器各有收费记录。同一批推理结果供同模型的各选择器复用。各机另做一次新进程冷重放。不同进程和机器没有增加独立样本。

| 冻结提交 | B 评价次数 | 每种方案 C 实读 | 主方法 H 减 GEPA 损失 | 继承减 GEPA 损失 | 平移减中位数损失 |
|---|---:|---:|---:|---:|---:|
| [第 1 期](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/7bb2c62a9eb0d48ec2e495065693d9cdc26b3a96) | 8,547 | 49,782 | +244,087 | +244,087 | −184,656 |
| [第 2 期](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/49f727316ee0fcbaa30ef7e09f0f0f65ab097ebe) | 8,473 | 50,179 | +257,337 | +257,337 | −81,366 |
| [第 3 期](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/59cf9b657f4088dd217e140a28c0c24d76f210e3) | 8,473 | 50,462 | −94,803 | −596,050 | +239,048 |

在每台机器上，[独立重建](retention_referee.py)用不同特征实现、直接重新拟合的 180 个初始模型、整数分数和删除动态规划核对全部 30 组，共核对 300 种父代与 k 的选择。对未通过准入的提案没有补算末周标签。[终评复算](retention_check.py)用有理数解析字段，重新找价格和阈值，独立走树、匹配全部动作和付费回执。两机的模型承诺、搜索记录、复核、逐期结果与[汇总](retention_compare.json)一致。评价独立于执行程序，两台仍由同一研究方控制。

每个可执行方法的 155,400 个决策中，实读 150,423 个位置，可重新分配的不读取位置为 4,977 个。11 条执行路线合计 1,654,653 次真实本地读取。HIA 对 B 做 713,804 次位置排序、890 次删除分数计算，C 的一遍执行做 932,400 次位置排序。以下总损失为每户周的归一化百万分整数求和，越小越好。

| 方案 | 总损失 | 命中 | 相对 GEPA 损失差 |
|---|---:|---:|---:|
| 共享阈值 | 932,298,077 | 114,390 | +24,256,944 |
| G，GEPA 原选择 | 908,041,133 | 114,852 | 0 |
| P，准入后三周合计最优 | 908,062,110 | 114,846 | +20,977 |
| H，删除最多一户 | 908,447,754 | 114,828 | +406,621 |
| 逐期继承 | 907,946,507 | 114,850 | −94,626 |
| 固定两户 | 907,861,291 | 114,844 | −179,842 |
| 固定四户 | 907,327,007 | 114,874 | −714,126 |
| 固定八户 | 907,620,817 | 114,880 | −420,316 |
| old | 907,620,817 | 114,880 | −420,316 |
| mixed | 907,606,580 | 114,890 | −434,553 |
| wrong_day | 908,335,599 | 114,872 | +294,466 |
| slow | 907,061,558 | 114,892 | −979,575 |
| median | 908,362,573 | 114,848 | +321,440 |
| flat | 908,348,462 | 114,866 | +307,329 |

平移相对中位数少损失 26,974、多命中 24 次，30 组中胜 16 组。相对 old 多损失 714,782、少命中 8 次。最好的固定读出是同位置历史均值。全部读出未获得对其他任务的普遍排序。

## 改进器的交换检验

按已经结算的过去 C 自动产生路径 1、2、4。第二期 1 变 2 时，从旧模型 D 和引擎所选 G 两个起点的实际选择都没变。第三期 2 变 4 时，从 D 出发有 3 组改变，合计少损失 189,329、多命中 12 次。从 G 出发仍然不变。以 G 的变化减 D 的变化，损失交互为 +189,329，命中交互为 −12。第三期相对 k 固定为 1 的 501,247 降损含此前迭代积累，不能全算作本次一步改进。

[穷尽八条合法三期路径](retention_compare.py)，实际路径已经是其中总损失最低者。它仍比固定四户多损失 619,500，比固定 slow 多 884,949。继承相对 G 少损失 94,626，却少命中 2 次，5 胜、4 负、21 平。即使事后知道所有得分，保持同一起点和相邻移动限制也不能让这组规则超过最强固定读出。

## 在哪里扩大候选才有用

第一期进入 C 前，H 和 G 已有 8 组相同。相同模型在相同缓存和额度下逐位相同，三期最多 22 胜，已低于 24。最终 30 组有 23 组选中同一模型。原判决和失败全部保留。

| 每组允许事后选择的范围 | 相对 G 最多严格胜出组数 |
|---|---:|
| 固定 H | 2 |
| D 起点任意一个 k | 16 |
| 两个起点任意一个 k | 16 |
| 任意 GEPA 已接纳候选 | 19 |
| 六个固定候选全开放 | 27 |

每组只选一种，已接纳候选至多赢 19 组。要赢 24 组，至少有 5 组必须选原来未接纳的候选。[精确动态规划](retention_capacity.py)按已处理组数、超出准入集合的组数、胜数和命中差记录最小损失。相同前两项计数时，若一个状态在命中和损失都不优，追加任意共同后缀都不会反超，可删去。另以 23,328 条五组路径直接穷举检查。动态规划先忽略分期要求求下界，再用完整路径核对期数。[可达证据](retention_capacity.json)恰用 5 组额外候选，赢 24 组，三期均降损，合计少损失 2,707,693、多命中 84 次。这是事后存在性证明，不能拿来上线。

B 真实评价 25,493 次，仅有 16,613 个不同的候选与户周组合。8,880 次重复来自按原搜索规则重评。准入后可见末周的共 89 个组内候选，仍有 3,367 个未评的组合。若另立一个实验直接比较六个固定候选，每组只需 666 次，总计 19,980 次，比这次少 5,513 次。这个计数依赖确定性结果和有限菜单，无法外推到随机生成器。

## 时间与局限

三期合计。前四项为单进程 CPU 秒，最后两项为含进程启动、发包、模型加载和计费的墙钟秒。均为一次实测，未把网络传输、下载、独立再训练、复核算成服务本身。

| 机器 | A 拟合及 B 预测 | GEPA | 附加 Hepta 比较 | A+B 重训及核对 | C 首次 | C 重开 |
|---|---:|---:|---:|---:|---:|---:|
| ROG | 36.236 | 0.902 | 0.0084 | 81.118 | 24.990 | 25.273 |
| Pocket4 | 47.254 | 1.005 | 0.0098 | 110.155 | 34.932 | 34.421 |

另有输入准备各 6.413 秒、8.407 秒。全体共用的推理、搜索和购数可以匹配。单独部署不同方法的全成本仍未完全等同。研究端此前已经看过同日历其他家庭的数据。不能把 5,550 个家庭周当成独立日历重复。下一步优先确认六臂完整评价能否在更少评价下、提前选中较好的读出，并继续用未用家庭检验。

## 复算

准备[伦敦环境](LONDON.md)和原始归档。H 为固定编译器，D 为短的绝对空工作目录，含 original.zip。以下脚本从研究目录执行。GEPA 只从固定公开 wheel 提取 Python 源码，读者无需提供模型凭据。

~~~bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="$D"
mkdir "$D/gepa"
python3 -m pip download --no-deps --only-binary=:all: --dest "$D/gepa" gepa==0.1.4
python3 -B -S - "$D/gepa" <<'PY'
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import sys
root=Path(sys.argv[1])
wheel=root/"gepa-0.1.4-py3-none-any.whl"
assert sha256(wheel.read_bytes()).hexdigest()=="12b971039599625c156d2231f6d72a29c31a22e9c237689459b5f1a3c353f532"
with ZipFile(wheel) as z:
    for n in z.namelist():
        if n.startswith("gepa/") and n.endswith(".py"):
            z.extract(n,root/"0.1.4")
PY
bash weekly_build.sh "$H" "$D/week"
bash retention_build.sh "$H" "$D/native"
python3 -B retention_bound.py "$D/native" | cmp - retention_bound.json
python3 -B retention_search.py "$D/gepa" | cmp - retention_search.json
python3 -B -S retention_index.py "$D/original.zip" "$D/parts" | cmp - retention_index.json
for k in 0 1 2
do
    file="retention_fit$k.json"
    pin=$(sha256sum "$file" | cut -d' ' -f1)
    model="$D/models$k"
    out="$D/service$k"
    python3 -B retention_train.py "$D/parts" "$model" "$D/native" "$D/week" "$D/gepa" "$k" | cmp - "$file"
    python3 -B retention_referee.py "$D/parts" "$k" | cmp - "retention_referee$k.json"
    python3 -B retention_service.py "$D/parts" "$model" "$D/week" "$out" "$k" "$pin" | cmp - "retention_calls$k.json"
    python3 -B retention_check.py "$D/parts" "$model" "$out" "$k" "$pin" | cmp - "retention_results$k.json"
done
python3 -B -S retention_compare.py | cmp - retention_compare.json
python3 -B -S retention_capacity.py | cmp - retention_capacity.json
~~~
