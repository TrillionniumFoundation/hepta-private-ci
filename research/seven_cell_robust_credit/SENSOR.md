# 已知缓存值能否改善 PERC 的八个实例

[方案和 A/B 参数](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0181b76c0bac9a6bb8b1a1ee7505b187f9ca4a7f) · [宿主结果](sensor_owner.json) · [全年核对](sensor_check.json) · [原日历任务与许可](CACHE.md)

**八个实例可以分担任务，四种分区内的固定动作都无法超过原来的分组阈值。** 这是一项开发实验。使用已看过的 UCI 275 华盛顿数据，首项 C 也已由本次任务服务使用。研究结论限于预先训练的这四个分区和当年的 8,519 项。

## 从已知输入选择实例

保持[原来的价格、日历和任务承诺](CACHE_PLAN.md)。原来的八个实例由工作日类别与六小时时段组合得出。新分区用 A 期所有合格任务的七日前缓存值估计分位点，路由本身只见旧值与时钟。分位点按离散次序统计量取，等号归入左侧。数字核[单步分叉](sensor_cells.hepta)返回两倍当前前缀加一个严格大于指示。三个步骤以内得到实例号。缓存与切点上限为一百万，前缀最多为 3，合法返回值均在 0 到 7。域外返回无效标志。两机各验证 20,363 例核输入，以独立顺序统计量核查每个路由结果。

| 输入 | 形成八组的方式 | B 后采用数 | C 全年命中 | 读取 | 总损失 |
|---|---|---:|---:|---:|---:|
| 原日历 clock | 工作日类别 × 四时段 | 4 | 5,161 | 3,378 | 312,273 |
| 时段 hour | 每一时段按中位数分两组 | 3 | 5,777 | 4,082 | 258,017 |
| 周末 weekend | 两类分别按四分位数分组 | 2 | 5,130 | 4,029 | 312,555 |
| 旧值 value | 按 8、28、54、84、122、176、267 分组 | 4 | 6,393 | 5,836 | 184,544 |
| 最强原对照 | 原日历每组按 A+B 损失定阈值 | — | 6,463 | 6,726 | 151,311 |

每一行重新按各组时间顺序等距抽 A 三项、B 五项。前四行使用相同的二值配对判决。原始数据预处理可以接触历史全表，标签拟合限于指定的 64 个探针。每个新分区的 64 项与原分区均无重合，不能把表中的差值解读成只改变路由的收益。

## 固定题目再换路由

[第二组比较](sensor_probes.py)在每一行内固定同样的 64 项。四列给出使用不同分区聚合这些题后，对同一批 C 问题的损失。对一个实例，如果探针绝对误差之和大于 20 倍题数就刷新，否则保留。没有空组。这个固定损失规则与上表的二值训练、配对判决分别核算。

| 取题分区 | 原日历 | 时段 | 周末 | 旧值 |
|---|---:|---:|---:|---:|
| 原日历 | 151,677 | 151,677 | 200,836 | 159,873 |
| 时段 | 151,677 | 151,677 | 170,380 | 159,873 |
| 周末 | 151,677 | 151,677 | 152,741 | 153,297 |
| 旧值 | 167,276 | 151,677 | 152,741 | 153,297 |

逐组动作固定时，第 j 组的损失只能是保留总误差或 20 倍组大小。逐组取小值相加得到不设限的下界。枚举各分区的 256 个动作向量后，再加上读取不多于 6,726、命中不少于 6,463 的条件。原日历、时段、周末、旧值的可行向量数分别为 1、2、1、2，最小损失为 151,677、151,677、172,939、161,435。即使去掉这两个条件，四种分区内仍至少多损失 366。这个结论没有排除其他分区、逐题阈值或带状态的动作。

## 实际执行和独立复算

- [全年动作服务](sensor_service.py)让独立进程只接收日历组、缓存和题号，按动作实读四字节。每个采样方案八个原动作、一个共用阈值、三个交叉分区，共 48 个方法。每机每轮合计 289,185 次实读，1,156,740 字节。每次全年重放按路由深度调用 51,114 次原生分叉，多个方法共享一次分叉结果。新进程重做，完整轨迹逐字节相同。两机[回执](sensor_calls.json)一致。[独立实现](sensor_reference.py)重算 A/B 抽题和路由，用两种原表解析方式核对任务。再[逐题验证](sensor_check.py)动作、实际读取、损失和命中。
- 另将旧值路由分区交给[外部题目服务](sensor_owner.py)。ROG 的 Agentd、App Server、测试用本地推理端点和签收路径完成 48 次 A、80 次 B、8 次 C，实际购买 24、20、4 次，成本为 1,620、2,475、189。四组采用、四组保持，八次冷恢复，共 272 条账本记录。测试 1 项通过，22 项未选，执行 34.231 秒。两台机器分别从原表重算任务服务往返和动作。仅 ROG 执行了 Rust 用例。此处沿用[已通过默认套件的 Rust 版本](ENDPOINT.md)，本轮只重跑外部定向测试。
- 八项 C 首题命中 4 次。原日历首题命中 3 次，两边选的题不同。全年 8,519 项由付费服务重放，宿主只跑各组首题。外部进程负责先分组，端点内部仍只识别一个 terminal 传感器。路由没有成为生产默认入口。

## 重放

按[原环境](CACHE.md)准备 TREE、H、短目录 D 和 uci275.zip。首次运行，各工作子目录需为新目录。

~~~bash
set -euo pipefail
umask 077
R="$TREE/research/seven_cell_robust_credit"
Z="$D/uci275.zip"
cd "$R"
bash evaluation_panel_build.sh "$H" "$D/panel"
bash sensor_build.sh "$H" "$D/sensor"
python3 -B -S sensor_routes.py "$Z" "$D/sensor" "$D/panel" | cmp - sensor_routes.json
python3 -B -S sensor_probes.py "$Z" "$D/sensor" | cmp - sensor_probes.json
python3 -B -S sensor_service.py "$Z" "$D/sensor" "$D/view" | cmp - sensor_calls.json
python3 -B -S sensor_reference.py "$Z" value | cmp - sensor_owner.json
python3 -B -S sensor_check.py "$Z" "$D/view" | cmp - sensor_check.json

cd "$TREE/codex-rs"
export TMPDIR="$D"
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
socket="$D/s"
python3 -B -S "$R/sensor_owner.py" "$Z" "$socket" "$D/sensor" value > "$D/actual" 2>"$D/status" &
owner=$!
for i in {1..100}
do
    grep -qx ready "$D/status" && break
    sleep 0.05
done
test -S "$socket"
HEPTA_TEST_CACHE_SOCKET="$socket" just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1 --test learning_runtime --run-ignored ignored-only calendar_refresh_with_external_questions
wait "$owner"
cmp "$D/actual" "$R/sensor_owner.json"
~~~
