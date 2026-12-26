# 观察到实际输出后逐次向任务方请求分数

[原请求时推理](ENDPOINT.md)已使用模型算出 B 和 C 行动，测试发起方却能在请求前得到目标词。本轮在受控的普通终端学习测试加入延后评分。两个分区的总分、实际读取和采用顺序保持原样。

## 任务时序和边界

1. [独立任务进程](deferred_owner.py)从原始日期、A 期公开输入和[原生 HIA](sensor_cells.hepta)分组。它没有取得训练模型、选择、预期动作表或预计算的 B/C 分数。先发三道 A、五道 B、一道 C 的九个不同问题摘要。摘要只承诺来源、时间、已知值和价格。评分方能读原始答案，任务进程与模型端点并非两个独立组织。
2. [任务协议](../../codex-rs/hepta-agentd/tests/support/learning_deferred.rs)拒绝重复、无效或非规范编号。A 仍为两臂受控输出。B 的两个运行号各包含相同题号，C 的预约运行号包含第九个题号。[训练驱动](../../codex-rs/hepta-agentd/tests/support/learning_fit_setup.rs)及[请求时推理](../../codex-rs/hepta-agentd/tests/support/learning_inference.rs)均交给[观察方](../../codex-rs/hepta-agentd/tests/support/native_capture_observer.rs)结算。
3. 观察者先核对运行输出与承诺行为，再在阻塞工作线程中向任务进程发送槽位、题号、角色、实际核对过的动作。观察方每次只接受完全相同请求的回显和单个二值分数。回调只允许一次。每个真实读取动作通过四字节文件读取执行。观察者在收到回复后才按原单位出具签收。单道题的两个动作各有一次实际结算。
4. [选择和冷恢复](../../codex-rs/hepta-agentd/tests/support/learning_cache.rs)在 C 已执行、选择尚待确认时由另一个进程核对原始记账结果。完成后终端关停，再起新进程读原始账本、选择、结果和模型。最后由任务方检查恢复时报告的 C 分数是否与本次实际打分一致。B 和 C 中原有的头部载荷、实际请求和选择检查保留。原来的任务服务也可以继续使用。

分数到达前，测试驱动没有从这条任务协议得到正确答案。已确定的二元动作和分数可在事后推知标签。先提交的两种 B 动作来自同一固定评价窗口，首臂结果不会改变另一臂的固定模型。单次回调约束限于活进程。没有实现跨服务故障下外部读取恰好一次的保证。题目承诺本身也不能证明评分进程持有独立可信的真值。

## 结果与复现

| 分组 | A 命中 | B 命中 | C 首题命中 | A/B/C 实际读取 | A/B/C 损失 | 采用 / 保持 |
|---|---:|---:|---:|---|---|---|
| [原日历](deferred_clock.json) | 24/48 | 47/80 | 3/8 | 24 / 25 / 4 | 1,446 / 3,288 / 320 | 4 / 4 |
| [缓存值](deferred_value.json) | 24/48 | 44/80 | 4/8 | 24 / 20 / 4 | 1,620 / 2,475 / 189 | 4 / 4 |

每套 136 次调用，272 个终端记录，八个实例分别完成待确认核对和最终冷恢复。每组 C 只有下一道题。分组改变了题目分配，不能按两表推断命中提升。ROG 实际执行 Rust 路径，另一台机器仅复算。[独立复核](deferred_check.py)从另一份日期解析器重建每个请求与回执。首版复核脚本把排序输出与未排序的序列化结果比较，另在第二台机器导入了只用于主机日志的依赖。按评分进程的标准化顺序输出并延后导入日志模块，两台机器的重建字节均等于实测。

默认测试 408 项通过、13 项跳过，执行 162.603 秒。[名称核对](deferred_check.json)逐一保留上次的 407 项。新增用例检查任务重复、零标识、错位回显、无效分数、提前发送和同一回调重入。外部用例单独三次通过，各筛掉另 23 项。缓存值 23.447 秒，原日历 23.069 秒，原协议兼容 23.399 秒。实际耗时均来自开发配置。

首次全套 363 项通过、44 项失败、1 项超时。24 项失败涉及 Unix 套接字路径超长，19 项明确报磁盘配额超限，另有响应核对失败。第二次使用系统短目录，387 项通过、20 项失败、1 项超时。出现 SQLite 写入错误及服务不可用。改用工作盘短的私有目录，同时设置普通临时目录和套接字目录，先复核原失败项再全跑通过。测试环境的两项变更无法分别解释全部失败。限定包的 just fix 输出 162 行警告，两处无关源文件的自动修改均排除。在只含五项 Rust 差异的索引执行 just fmt 和 just fmt --check。五项内容仍与测试版本一致，未在格式检查后重复运行。

沿用[原复算设置](SENSOR.md)。D 是短的独占工作盘目录，建议绝对路径不超过 48 字节，已有 uci275.zip 和 sensor 编译目录。脚本需要支持 Unix 套接字的主机。

~~~bash
set -euo pipefail
umask 077
R="$TREE/research/seven_cell_robust_credit"
Z="$D/uci275.zip"
cd "$TREE/codex-rs"
export TMPDIR="$D" HEPTA_TEST_SOCKET_TMPDIR="$D"
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
suite=(just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1)
unset HEPTA_TEST_CACHE_DEFERRED HEPTA_TEST_CACHE_SOCKET
for mode in clock value legacy
do
    socket="$D/$mode.sock"
    if [ "$mode" = legacy ]
    then
        args=("$R/cache_owner.py" "$Z" "$socket")
        unset HEPTA_TEST_CACHE_DEFERRED
    else
        args=("$R/deferred_owner.py" "$Z" "$socket" "$D/sensor" "$mode")
        export HEPTA_TEST_CACHE_DEFERRED=1
    fi
    python3 -B -S "${args[@]}" >"$D/$mode" 2>"$D/$mode.status" &
    owner=$!
    for i in {1..200}
    do
        grep -qx ready "$D/$mode.status" && break
        sleep 0.05
    done
    test -S "$socket"
    HEPTA_TEST_CACHE_SOCKET="$socket" "${suite[@]}" --test learning_runtime --run-ignored ignored-only calendar_refresh_with_external_questions >"$D/$mode.test" 2>&1
    wait "$owner"
done
"${suite[@]}" >"$D/full" 2>&1
python3 -B -S "$R/deferred_check.py" "$Z" "$D/clock" "$D/value" "$D/legacy" "$D/clock.test" "$D/value.test" "$D/legacy.test" "$D/full" | cmp - "$R/deferred_check.json"
~~~
