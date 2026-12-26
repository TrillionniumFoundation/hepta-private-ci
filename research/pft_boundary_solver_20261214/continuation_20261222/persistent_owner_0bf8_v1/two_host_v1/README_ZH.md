# 持续 owner 的实际两主机延伸

此目录注册一次 24 轮实验。`rog` 与 `ai395` 各保留一个 owner，中央协调器按同一个全 softmax 参数目标收集并汇总梯度。另在 `rog` 单独运行相同纯标准库内核的中央基线；所有 25 个状态再与已完成 Colab 实验的 NumPy `central_0` 轨迹核对。数据直接使用已收集原件，不重新按随机种子生成。

这是经认证 H 传输上的两个配置主机和中央协调器。`PROBE_RESULTS.json` 记录的是事前只读能力探测，没有任何梯度迭代。主机名/boot 指纹用于发现别名复用或进程重启，不能证明物理网络、资源所有权或故障域相互独立。此实验也不能证明去中心化共识、HIA 价值、LLM 完整训练效率或输入/输出反推全部权重。

## 文件职责

| 文件 | 职责 |
|---|---|
| `math_core.py` | 两端和中央共用的纯标准库 F64 数值内核、矩阵和 ASCII 帧 |
| `tty_owner.py` | 有界持续进程、请求版本检查、缓存重复响应、终止计数 |
| `reference.py` | `rog` 上一次同内核中央求解，输出完整轨迹 |
| `records.py` | 保存真实工具回执、逐字节游标收集、去重、进程/源码绑定 |
| `coordinator.py` | 从原始产物准备数据、生成请求、唯一提交状态、最终数值重放 |
| `stage.py` | 从有界 JSON stdin 创建本轮唯一任务目录；不覆盖既有目录 |
| `PROTOCOL.json` | 冻结的设计、输入 SHA、判据、预算和失败规则 |

## 冻结和准备

先提交源码/协议并记录 Git commit、文件 SHA；得到 root 的 GO 后才执行。以下路径中的 `T` 为当前目录，`R` 为本次尚不存在的输出目录；推荐 session `pft2-0bf8-20261222-v1`。

```sh
python3 -B coordinator.py prepare --out run_v1 --session pft2-0bf8-20261222-v1 --single-run ../colab_v1/owner_run_v1
python3 -B coordinator.py bundle --out run_v1 --owner 0
python3 -B coordinator.py bundle --out run_v1 --owner 1
```

`prepare` 校验原始 manifest、完成判据、最终 single-host 源码、已注册 DATA / TRAJECTORIES SHA，并产生 `MODEL.json`、`FULL.json`、两个 JSON shard 和初始状态。它不执行梯度迭代。`bundle` 输出可直接作为 H process 的 UTF-8 stdin 的 JSON。只向各 owner 传其 shard；owner 0 另带中央参考的完整数据。所有数组保留全局权重。

## 确切 H 调用方式

H 工具名称是 `mcp__codex_apps__h_process_start`、`mcp__codex_apps__h_process_status`、`mcp__codex_apps__h_process_read` 和 `mcp__codex_apps__h_pty_start/write/read/close`。每批最多两个 H 调用。先用受控 process 执行 `stage.py` 的完整源码，传入 `bundle` 输出；成功产物位于目标账户的 `~/HeptaRuntimeTasks/<session>/`。实际目录必须以成功 staging 输出为准；本轮预期账户在 rog 为 `/home/qian-qi`、ai395 为 `/home/qq`。

```javascript
await tools.mcp__codex_apps__h_process_start({
  host, executable: "/usr/bin/python3", args: ["-I", "-B", "-c", stageSource],
  stdin: bundleJson, idempotency_key: session + "-stage-" + owner,
  cpu_quota_percent: 50, memory_max_bytes: 134217728, nice: 15, timeout_seconds: 60
});
await tools.mcp__codex_apps__h_pty_start({
  host, executable: "/usr/bin/python3", cwd: remoteDirectory,
  args: ["-E", "-s", "-B", remoteDirectory + "/tty_owner.py",
    "--shard", remoteDirectory + "/shard_" + owner + ".json",
    "--shard-sha", model.shards[String(owner)], "--owner", String(owner),
    "--model-id", model.model_id, "--session", model.session,
    "--steps", "24", "--idle", "600", "--lifetime", "3600"],
  env: {OPENBLAS_NUM_THREADS: "1", OMP_NUM_THREADS: "1"},
  idempotency_key: model.session + "-owner-" + owner
});
await tools.mcp__codex_apps__h_pty_write({
  host, session_id: runtimeSessionId, data: request.data, request_id: request.request_id
});
await tools.mcp__codex_apps__h_pty_read({
  host, session_id: runtimeSessionId, offset: exactCursor, limit: 131072, raw_bytes: true
});
await tools.mcp__codex_apps__h_pty_close({host, session_id: runtimeSessionId});
```

中央参考同样由 `pty_start` 在 rog 启动一次，参数改为 `['-E','-s','-B', remoteDirectory+'/reference.py','--model',remoteDirectory+'/MODEL.json','--data',remoteDirectory+'/FULL.json']`，launch key 为 `<session>-central`。`-E -s` 排除 Python 环境/用户 site 干扰，同时允许加载本任务目录的 `math_core.py`；不能换成会排除脚本目录的 `-I`。中央参考完成并读取全部轨迹后，再启动两个 owner，避免占用其 3600 秒寿命等待前置工作。

## 回执和 24 轮控制

每次 H 调用外层记录 `{started_unix_ms, finished_unix_ms, elapsed_ms, result}`；工具异常记录 `error`。`result` 是工具的实际结构化结果或 `content` 内的 JSON，不能用估计替代。外层 `elapsed_ms` 使用同一协调器的单调时钟；两个 wall 字段使用实际 Unix 时间。写请求另加 `request_name`。完整回执 JSON 通过 stdin 交给：

```sh
python3 -B coordinator.py record --out run_v1 --owner 0 --phase start --operation start_0
python3 -B coordinator.py record --out run_v1 --owner 0 --phase read --operation ready_0
python3 -B coordinator.py requests --out run_v1 --round 0
python3 -B coordinator.py record --out run_v1 --owner 0 --phase write --operation r00_write_0
python3 -B coordinator.py record --out run_v1 --owner 0 --phase read --operation r00_read_0
python3 -B coordinator.py advance --out run_v1 --round 0
```

同样记录 owner 1；中央参考使用 `--owner central`。每一个工具尝试有独立 `operation`，包括空读取、错误和关闭回执。`requests` 仅在相应 owner 已绑定后生成带稳定 `request_id` 的完整 ASCII 请求。只有在 READY 身份校验通过后才能发送科学请求。`read` 使用上次 `CURSOR.json` 的 `offset`，增量收集到本轮两个 gradient 帧齐备，再 `advance`。按 0 到 23 顺序进行，不把后续迭代批量提前发送。

第 24 次提交后运行 `stop` 生成两个停止请求，发送并记录；收集 terminal 帧，以及实际 H 状态 `exited/0`、`output_complete=true`，然后记录所有 `pty_close` 尝试。已观察到完整退出时，关闭 acknowledgement 未确认仍如实保留；不把未知关闭回执伪写成已确认。最后运行 `finish`。冻结输出目录之后不要向其中补写验证结果。

失败时保存已经取得的回执和帧，对仍可达 owner 发送 `abort`，并关闭仅属于本轮的 session。完整成功条件不满足时不能运行 `finish` 或报告完成。未知 launch/write 只能对相同幂等 key 和 session 做状态协调；不能另换 key 再跑一次。没有自动重启、轮询定时续研或长期无人值守任务。

## 成本和判据

每轮会保存前后参数、两条响应 SHA、计算 CPU/墙钟、请求到提交窗口。最终比较所有迭代、原始 NumPy 逐步梯度重放、输出概率和最终残差，同时核对每端恰好 24 次计算、两个 owner 启动、输入/输出 ASCII 字节总量、进程身份及关闭证据。

H 调用窗口包含传输、工具执行和协调器间隙，不能称为纯网络 RTT。主机 `process_time()` 在 terminal 构造前读取，已包含解释器启动 CPU，但尚未包含该终端帧序列化和最终退出；PTY API 没有提供完整回收后的进程 CPU。H/SSH 控制封装和底层网络字节也不可见，不能混入已测量字节。完整观察窗口与同 kernel 中央基线一起报告，保留异构主机限制。源代码 SHA 和普通 F64 残差用于功能一致性核对；严格区间误差界尚未计算。
