# 两次真实换代没有胜过共享阈值

**实际继承的学习器序列为 0、0、4、6、6、6、6、6、6、6。** 九个正式批次相对冻结初代四胜、一平、四负，累计少损失 640,406。换代后第一批的两次直接比较合计少损失 975,203。对最强共享阈值仍多损失 2,669,405，多读 25 次，命中多 47。所选序列和跟随历次累计最低损失的简单规则逐批完全相同。未通过[事先条件](METER_PLAN.md)，无法把收益归因于递归选择的独有能力。

| 正式批次方案 | 归一化损失总和 | 命中 | 读取 |
|---|---:|---:|---:|
| 本次换代 | 631,593,425 | 31,266 | 19,412 |
| 共享阈值 4 | 628,924,020 | 31,219 | 19,387 |
| 分组阈值 5 | 634,671,627 | 30,674 | 21,470 |
| 初代 0 | 632,233,831 | 31,023 | 19,787 |
| 冻结 6 | 630,064,715 | 31,309 | 19,369 |
| 冻结 7 | 630,201,158 | 31,156 | 20,000 |
| 累计跟随 | 631,593,425 | 31,266 | 19,412 |
| 上批跟随 | 631,272,629 | 31,282 | 19,400 |

[全部对照与路径结果](meter_paths.json)中，冻结 6 与一直用 6 的定义相同，依然可读取已经结算的历史。即便它的命中、费用和读取都好于实际继承序列，损失仍不及共享阈值。以下所有费用为预先规定的对象周整数分，不能解释成电费或物理能耗。

## 怎么发生换代

[预登记](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/de6f14175bed960ebc105b29d7ccb40b4b99bbfb)后，在 [UCI 321](https://doi.org/10.24432/C58C86) 的 370 个对象上运行。每批 37 个新对象和一个新的 105 天窗口，分段内的预热周只提供缓存。没有删掉零值。每个对象用 A 的 112 行拟合十二种行为，B 用 84 行比较，C 用更晚的 140 行结算。370 个对象共 41,440 行训练、31,080 项 B 和 51,800 项 C。第一批只用于启动。正式比较为 333 个对象、46,620 项 C，1,665 个对象周。

[输入](meter_source.py)按此前承诺的时刻封存，解析当前批相应的列。模型由[状态和规则](meter_rules.py)给出，包括一个共有区间和八个情境区间。每个区间聚合相同 x 的净节省后，在有序缓存上找最大子段，端点之间没有观察过的整数也保留。[动作进程](meter_actor.py)只用模型、时钟组和旧值。[执行进程](meter_play.py)按每个动作执行 8 字节的定址读取，核对响应后才计分。只有同一行为的确定性结果可以在学习器之间复用。A 和评分读取另计。源表为回放档案，代价由预先定义的损失函数计量。没有与廉价常量方法配平端到端时延。

[HIA 比较](meter_cells.hepta)在 B 和 C 两层使用相同的有界整数计算。风险位把每周的第三份拷贝全部换成最差周。历史位增加一份旧均值，其权重等于一周的三份拷贝。余量位要求超过变动代价才能偏离父代。每个当前学习器只允许保持或翻转一位。对八种学习器全部计算反事实，再按当任编号确定继承。每批 B 共 3,552 次、C 后 32 次原生排名。[独立边界检查](meter_grid.json)另含 13,104 个有效和 9 个非法输入。宿主仍负责整理顺序、读写和最终选择。

每一批的 [B 和 C 程序](meter_run.py)在不同的进程执行。先向远端发布 B 的全部拟合参数和选择，确认先前提交和文件身份后才处理 C。下一批从已结算状态重建历史。运行期间没有决定是否接受一条新路线的人工步骤。生成程序、候选集合和更新法则预先有限，能完全枚举。这里只能检验在这套学习器之间发生的递归选择。

## 逐批证据

“改变”是本批 C 将当前学习器与上批学习器放在同一批新对象、同样可见历史上替换，动作不同的次数。“换代差”为这样的当期损失差，负数有利。箭头右边为本批结算后才产生的后继，不能回填到当期。第 0 批不计入主分数。

| 批 | B 选择提交 | C 使用提交 | 现任 → 下任 | 改变 | 换代差 | 相对初代 |
|---:|---|---|---|---:|---:|---:|
| 0 | [d22a2ca](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d22a2ca9df05bdcddb93d97792dbed370bd55bc9) | [5cf4abc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5cf4abcfc04500a823f9589aacdc7d89e724babf) | 0 → 0 | 0 | 0 | 0 |
| 1 | [be0e1ac](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/be0e1ac04afc7ce5b1e1479229d5ae225ff2b7dd) | [5c2ed97](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5c2ed97e756c2e1c22b0e16dc3c7fb58fe99c71b) | 0 → 4 | 0 | 0 | 0 |
| 2 | [4956a64](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4956a641a4424ffc871fd775170edcd92ba04242) | [da80ac4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da80ac4ee752bbe97a59908a56da49bcea7fca62) | 4 → 6 | 125 | 667,495 | 667,495 |
| 3 | [09a8bd8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/09a8bd83f06a1fd1a8ac4f5897b8c5f23dc60820) | [dd92026](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dd92026f0057a7077e316e8bffe1736a96229540) | 6 → 6 | 189 | -1,642,698 | -1,499,693 |
| 4 | [acdee7b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/acdee7bb572204577ff425b1012c636aeb982985) | [97e31f8](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/97e31f896f6a481dd4a119d5839660638bca23fe) | 6 → 6 | 0 | 0 | 437,097 |
| 5 | [a42f2ea](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a42f2eaf928c1e84b3fe0fadb04c5305c527d60d) | [03297bc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/03297bcacd6683e848e9a980c36dbee9a898da8f) | 6 → 6 | 0 | 0 | 231,477 |
| 6 | [6f24cbf](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6f24cbff9e27516b74e67f961693de39a5b10f12) | [f592413](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f592413176fc2b56314adb3426925c1a672cd75a) | 6 → 6 | 0 | 0 | -263,043 |
| 7 | [ed0c9f0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ed0c9f041f99db8f0fd203813a96d1edf73e21ed) | [5af744c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5af744c6ace2f4edee0e9322e9bd10f08ac8f92b) | 6 → 6 | 0 | 0 | 208,431 |
| 8 | [8c0dcfb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8c0dcfb1e211839a70637be2385cb51f3c915e6c) | [e23436b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e23436b33fe1c87d8adf1e67830f494d849374f7) | 6 → 6 | 0 | 0 | -58,084 |
| 9 | [099d906](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/099d9067a47579a710e40d571444c97de7bf1a59) | [0d4c2f0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0d4c2f06b8f59c452fd0a4b753cc254bdf1a5e50) | 6 → 6 | 0 | 0 | -364,086 |

学习器 4 打开历史权重，6 在其上增加改变余量。0 → 4 带来的 125 次不同动作使损失升高。4 → 6 的 189 次改变足以抵消前次损失。第 5 个正式批次结束时至多还能获得五胜，之后仍完整执行四批。全部 B 的十二臂有 159,507 次收费读取，全部 C 有 272,218 次，合计 431,725 次、3,453,800 字节。正式分数表中的读取只计各个策略会执行的动作。

## 哪里能改，哪里没有空间

保持 12 个行为不变，旧批次会完整结算全部行为和八个学习器，因此逐批价格和动作不依赖实际继承序列。给定一条后代路线，只需查每一批对应行。如果未来只观察选中臂，以下分解不再自动成立。

先固定初代，随后的九步各允许原地保持或翻转一位。[全树枚举](meter_paths.py)得到 4 的 9 次方共 262,144 条。仅 2,704 条能严格低于共享阈值，1,841 条同时满足命中和读取条件，1,454 条所有条件都达到。最小损失路线之一是 0、4、6、7、3、2、2、0、4、6，损失 627,231,125，命中 31,452，读取 19,148。该路线使用未来成绩事后选择，第一步甚至需要在历史为空、0 和 4 表现相同时切换。现有保持优先的规则不会这样做。

[独立递推](meter_gap.py)用到达某个学习器的最小代价，逐批加上本批代价，同时对上一批允许的四个来源取最小值。与完整枚举相同。[分层结果](meter_gap.json)逐步放宽选择范围，数字仅为固定样本中的最低可能损失。第二列到下一行的差值是在取得更多事后信息时最多能追回的分数。

| 允许使用的信息与方法 | 总损失 | 相对上一行下降 |
|---|---:|---:|
| 真正运行的序列 | 631,593,425 | — |
| 事后选最佳单步邻接路径 | 627,231,125 | 4,362,300 |
| 每批任意挑一个学习器 | 626,630,599 | 600,526 |
| 每个对象挑一个学习器 | 621,407,943 | 5,222,656 |
| 每个对象直接挑十二种行为 | 580,580,872 | 40,827,071 |
| 每道题预知真实误差 | 446,898,376 | 133,682,496 |

333 个正式对象中，178 个对象在八个学习器下整条动作串相同，123 个出现两种，27 个出现三种，5 个出现四种。仅看能否调整换代顺序会漏掉更大的损失来源。必须检查同一旧值在不同条件下能否获得不同动作，并分开衡量新增信息和更好的学习方法。

### 连续调权也不能过关

这是看过结果后增加的[可达性诊断](meter_options.py)。每个结算点都允许事后自由选用八种打分器中的一个来决定后继，邻居关系、模型、B 的决策及所有 C 结果不变。能生成的只有 492 条路径，最低损失 630,010,279。再将继任者的评分放宽到五周均值、五周最大值和以往全部对象周均值的任意凸组合，允许任意非负的统一切换余量。不限制跨代权重的选择方式。没有旧数据时历史项用当期均值代替。

令 a、b、1−a−b 为三个权重。除保持外，如果某个挑战者能胜出，令余量为零仍能胜出，因为所有挑战者相对顺序不变，胜过现任只会更容易。保持可由足够大余量实现。对指定挑战者，要求现任和会在平分中优先的其他挑战者的分数严格更高，其余不低。这些条件都是 a、b 的线性半平面。先把严格条件放宽，枚举边界交点，包含单纯形边界。非空集合是有界凸多边形或退化的线段、点。每个严格条件若能在可行域内严格满足，至少存在一个顶点有正余量。所有顶点的等权平均因而能同时满足全部严格条件。反过来，若平均点有零余量，则相应条件在所有顶点都取零，无法严格满足。因此只需有理数和顶点即可精确判定。

[结果](meter_options.json)共有 6,863 条这样的路径，最低损失 629,765,375，比共享阈值多 841,355。另一种逐位置异或枚举同时核对了原 262,144 条邻接路径的计数和最优值。这证明在这十批、原八个 B 选择器和邻居关系下，单靠调整上述三个指标的非负权重无法获胜。它没有排除改变候选生成、使用新的已知情境或新的学习器。

## 交叉复核

[重算程序](meter_review.py)独立读取各时刻的原始列，以有理数换算负荷，枚举区间两端，并把加权排序还原成整数列表，逐步核对行动、账目、历史、程序和转移。两台主机重放 20 个阶段的结果逐字节一致。[复核摘要](meter_review.json)覆盖 994,560 个行为判决和 35,840 次 HIA 排序。第一台主机从归档提取 30 份时段文件。第二台最初下载超时，经逐文件摘要核对相同原始时段后重放。两者共享相同切片，不能按两个独立数据源计算。第二台的系统临时目录曾拒绝创建临时文件，改用实验目录后通过。重复验证和一次相同动作的均匀对照均未计入实验样本。

## 重放方法

从 [UCI 公开包](https://archive.ics.uci.edu/static/public/321/electricityloaddiagrams20112014.zip) 取得原文件，保持 ZIP 字节不变，放到空的绝对临时目录 D。按[编译说明](FORECAST_JOIN.md)设置编译器目录 H。以下命令从本目录运行，仅使用临时文件和已经发布的承诺，不能产生新的盲评样本。

~~~bash
set -euo pipefail
umask 077
mkdir "$D/tmp"
export TMPDIR="$D/tmp"
bash meter_build.sh "$H" "$D/image"
python3 -B -S meter_source.py "$D/uci321.zip" "$D/clock" | cmp - meter_index.json
python3 -B -S meter_grid.py "$D/image" | cmp - meter_grid.json
for g in {0..9}
do
    python3 -B -S meter_run.py "$D/clock" "$D/image" "$g" B | cmp - "meter_b$g.json"
    python3 -B -S meter_run.py "$D/clock" "$D/image" "$g" C | cmp - "meter_c$g.json"
done
python3 -B -S meter_review.py "$D/clock" 10 | cmp - meter_review.json
python3 -B -S meter_paths.py | cmp - meter_paths.json
python3 -B -S meter_gap.py "$D/clock" | cmp - meter_gap.json
~~~

完整原始文件与按时段切出的数据只留在实验目录。GitHub 保存协议、状态、模型统计、行为计数和摘要。历史分批提交用于重建公开顺序，不能保证同一研究方永远无法直接取得公共归档。使用固定对象组和时间窗的单次证据不足以声称泛化。
