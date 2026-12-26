# 同时检查实际使用、冷恢复和服务代价

[先行协议](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ef45de70540c65883860992c99495eb3b6082e5) · [八项选择](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e2511b68acbe6defd538ed2c37d8443dc8a4719a) · [跨年结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f694b8888e05cf108ec9a29cec8b2d522af6f88d)

**不批准升级。** 同一套 A、B 和 C 任务在普通训练通路上完成四次采用、四次保持以及八次实际使用和新进程恢复。2012 年全量重放时，保守的成批选择比最低损失对照多损失 160,962。事后知道答案的分组固定动作也无法达到该对照。把读取条件改为依赖已知缓存，是有可检验必要性的下一步。

## 分开核算两条证据

[来源](https://doi.org/10.24432/C5W894)为 Hadi Fanaee-T 公开的 Bike Sharing Dataset，UCI 275。两台主机分别取得相同的 279,992 字节压缩包，按表中日期划分。三期互不借用缓存。目标是决定是否刷新七日前同一时刻的租用数。刷新支付 20 个假定损失单位，保留时支付本期和旧值的绝对差。恰好相等就保留。原始记录没有入库。

[训练与冻结](cache_gate.py)只解释 2011 年数值。在上、下半年 4,250 和 4,395 行中，各取八种时间情境内等距的 3 项和 5 项。A 的两动作都执行，同题二值结果决定均值的方向。B 以 A 选出的动作和固定保留作对，HIA 核确认抗一次标签变化的判决。任务按时刻、已知缓存和规则承诺，64 项无重合。候选五组想刷新，B 允许其中四组。另三组候选与父代同动作，即使两者均正确也不能据此升级。

[全年执行器](cache_service.py)把 2012 年的 8,519 个合格问题交给[独立动作进程](cache_actor.py)。每题只传时段、旧值和任务标识。执行器按每个动作实际调用 pread 取 4 字节新值，保留时没有响应值。原表预处理与评分读全量真值，不作为动作服务费。全臂共 39,735 次读取、158,940 字节。每台机器首次运行后新开两个进程重新执行，全轨迹逐字节相同。[第二实现](cache_audit.py)用独立的日期切分、顺序统计量和损失计算，核对了每个时刻、动作和读回。两机的[评分摘要](cache_audit.json)一致。

| 方法 | 执行读取 | 命中 | 总损失 |
|---|---:|---:|---:|
| 成批选择 | 3,378 | 5,161 | 312,273 |
| 始终刷新 | 8,519 | 5,034 | 170,380 |
| 始终保留 | 0 | 3,485 | 517,493 |
| A 多数 | 4,900 | 5,991 | 219,845 |
| B 多数 | 4,900 | 5,991 | 219,845 |
| A+B 多数 | 4,900 | 5,991 | 219,845 |
| A+B 平均损失 | 6,412 | 6,507 | 151,677 |
| A+B 缓存阈值 | 6,726 | 6,463 | 151,311 |

同题损失只比较假定刷新价格和绝对误差。每法最多使用相同的 64 项 A、B，始终刷新等固定方法无需拟合。文件读取计数独立，未匹配所有工程开销。全臂走相同执行器，运行耗时含管道、解释和顺序写盘。每机每次分别约 0.18–0.48 秒，没有独立的逐臂时延结论。

### 不可达部分

对于每组 g，令 n 为行数，E 为缓存绝对误差之和。常量动作只能承担 E 或 20n 的损失，所以无论训练方法如何，每组独立最优的总下界为 Σ min(E,20n)=151,677。A+B 平均损失对照已达到。把 256 种部署作任意随机混合，其期望损失也不能越过这个界，前提是整组决策不随单项输入改变。逐题先知的损失为 127,396。缓存阈值用的是事前能见的旧值，所以有可能越过常量动作的界。

- 工作日 6–11 时，A 仅 1/3 项应刷新，B 仅 2/5。C 保留损失 98,408，刷新为 30,240，相差 68,168。多数票漏掉了少数大额误差。
- 工作日 12–17 时，A 有 2/3 项应刷新，B 有 3/5。候选领先 1 分，抗一次变化的规则保留父代。C 多损失 122,868−30,440=92,428。
- 其他六组达到了分组常量的最低损失。还有 151,677−151,311=366 无法通过调整分组常量动作解决。三项合计 160,962，完整解释了与最强对照的差额。

## 通过 Agentd 的独立复核

[训练助手](../../codex-rs/hepta-agentd/tests/support/learning_fit_setup.rs)复用原来一对训练的入口，支持每题两份实际终端观察。[可选的端到端测试](../../codex-rs/hepta-agentd/tests/support/learning_cache.rs)从[单独运行的评分进程](cache_owner.py)接收三个 A 的标签和五个 B 的任务承诺。模型在 B 开始前完成训练和载荷读取。每一次 B 先按任务顺序交付两个动作，评分进程核对后才返回本题标签。B 收据和动作完整性由成批入口核实。持久化选择后才发出 C 动作。此时检验的是能否在不同执行链上复现已知决定，不能再把同一组数据当作一次新盲测。

| 阶段 | 终端调用 | 实际刷新 | 命中 | 损失 |
|---|---:|---:|---:|---:|
| A 每题两个动作 | 48 | 24 | 24 | 1,446 |
| B 两模型各一次 | 80 | 25 | 47 | 3,288 |
| C 每组第一笔 | 8 | 4 | 3 | 320 |

初版在同一进程连续启动多个主目录，第一组完成后第二组因进程身份已绑定而拒绝。现在由八个新进程分别运行，再用八个独立子进程恢复。冷进程没有任务端口，核对最终头、选择、检查点和使用凭证。采用时从候选字节重读预测，保持时检查原常量动作。冷启动所需预期绑定、摘要和训练元数据由父进程传入。每次都要求恢复选择与实际 C 动作逐字节相同。仅测试正常关闭后重开，未验证断电或父进程同时失去独立见证。

合计 136 次调用、272 条终端记录，53 次服务读取、212 字节。两台机器分别[从原表重算交互](cache_review.py)，与[任务进程回执](cache_owner.json)相符。签名终端在一台机器执行。真实的训练、记录、模型使用与恢复由受控测试宿主驱动，生成器仍按动作回显。独立进程与任务源有重放价值，测试方仍能控制全部机器与信任输入。未验证生产流量、第三方评分或通用 RSI。

专门的外部测试 1 项通过、21 项过滤。首次成功时外层检查错误地期待复数 tests，已核对原始单数摘要和任务回执。未重算为两次通过。默认 Agentd 406 项通过、13 项跳过，135.468 秒，包含原来相同的 406 个测试名。新外部测试必须显式启动评分进程。

对 Agentd 执行 just fix 后排除两项与本实验无关的自动修改，再在独立索引执行 just fmt。仍有静态警告。四个发布的 Rust 文件与测试时逐字节一致，未在排版后重复运行。

## 如何复核

按[原编译说明](FORECAST_JOIN.md)准备绝对目录 TREE、编译器 H 和 V8。D 为新的临时目录，放入 [UCI 压缩包](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip) 并命名为 uci275.zip。建议使用较短的 D 路径以便创建 Unix 套接字。不要把行级文件或运行日志加入版本库。

~~~bash
set -euo pipefail
R="$TREE/research/seven_cell_robust_credit"
Z="$D/uci275.zip"
cd "$R"
bash evaluation_panel_build.sh "$H" "$D/native"
python3 -B -S cache_gate.py "$Z" "$D/native" | cmp - cache_gate.json
python3 -B -S cache_service.py "$Z" "$D/view" "$D/now"
python3 -B -S cache_service.py "$Z" "$D/view" "$D/cold"
python3 -B -S cache_audit.py "$Z" cache_gate.json "$D/now" "$D/cold" | cmp - cache_audit.json
python3 -B -S cache_review.py "$Z"

cd "$TREE/codex-rs"
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
suite=(just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1)
socket="$D/cache.sock"
python3 -B -S "$R/cache_owner.py" "$Z" "$socket" > "$D/result" 2>"$D/status" &
owner=$!
for i in {1..100}
do
    grep -qx ready "$D/status" && break
    sleep 0.05
done
test -S "$socket"
HEPTA_TEST_CACHE_SOCKET="$socket" "${suite[@]}" --test learning_runtime --run-ignored ignored-only calendar_refresh_with_external_questions >"$D/focus" 2>&1
wait "$owner"
cmp "$D/result" "$R/cache_owner.json"
"${suite[@]}" >"$D/full" 2>&1
python3 -B -S "$R/cache_review.py" "$Z" "$D/focus" "$D/full" | cmp - "$R/cache_review.json"
~~~

[下一轮](SCALE_PLAN.md)比较按情境分化与共享的连续尺度，预先定义新城市测试。
