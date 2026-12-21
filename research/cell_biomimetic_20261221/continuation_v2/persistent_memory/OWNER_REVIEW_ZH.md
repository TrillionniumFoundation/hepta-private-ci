# 持久 MEM：owner 接线审阅与独立核查

## 当前证据

本轮主线程在 ROG 使用 fixed B3 实际构建与调用，报告 PASS：43 个边界案例、130 次轨迹转移，共 173 次 HIA 调用；34 个拒绝保持整个 output 不变。实际库 SHA256 为 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`。数字来自主线程执行结果，原始归档是最终可核依据；九份 numeric 输入已经冻结。

架构协作者独立静态审阅 numeric 源与 owner 接线，均未发现阻塞。数值方面，所有坐标在首个 store 前检查，元数据加法在已限界的 u64 域，宽度最多 64，source/output 索引最大 319/591。owner 方面，owner epoch 与 source checkpoint SHA 在调用前核对，真实 `_settle` 前中断保留 pending，冷读没有拿测试日志伪造 readback。上述是静态结论，真实 native/owner 结果分别由实际执行文件给出。

本文件另外记录实现者自审修正及独立 checker 的范围，不将自审冒称第二位审阅。四进程 owner 执行须读取 `live.json`、`cold.json`、`PENDING_NATIVE_RETURN.json`、`pending-cold.json` 和原进程日志；此文不预填其结果。

## 1. 版本、状态与恢复

新增 exact type 只允许 `MEM / persistent_memory / hia_first_cue_q24 / frozen`。旧 temporal、参数化模型和 Bundle 分派保持原逻辑。`lifecycle.py`、原 intent、checkpoint、事务与 request fingerprint 没有修改。

| 字段 | 真实含义 | 边界 |
|---|---|---|
| component identity | ABI、width、kernel generation、write policy、实际库 SHA、state encoding | 冻结代码/布局 |
| execution binding | cell ID、episode ID | 不跨 cell/run 串用状态 |
| kernel generation | 冻结配置版本 | HIA RESET 不可修改 |
| memory epoch/revision | HIA 遗忘代数、接受转移数 | 重复 WRITE 和陈旧命令 |
| owner epoch | 原 `StepContext.epoch` | 原 owner restore/reset 生命周期 |
| request ID | 原 intent 主键与 fingerprint | 原回执重放、参数冲突 |

`CellOwner.restore` 只从它自己保留的 checkpoint 取 state，并增加 owner epoch。memory revision 可回到旧值，因此新命令还必须匹配 owner epoch。harness 恢复 live 阶段真正保留的 WRITE checkpoint，再核旧 owner epoch 的新 request 被拒绝、native counter 不增，随后用新 owner epoch 读出原 cue。

同一历史 request 的原参数仍返回历史回执，这是既有 owner 语义，不是旧请求在新 epoch 执行。新请求被拒绝时 receipt 的 `state_applied=true` 表示原状态原样提交；内存操作是否接受须看 `output.accepted`，两者不能混同。

## 2. 可变配置自审修正

初稿 runtime 暴露 public 函数/库/摘要属性，宿主可能意外改变调用目标而未同步 identity。执行冻结前已改为 slots、私有 CDLL/f0/SHA 和只读 `library_sha256`。组件本身为 frozen dataclass，其 identity 从真实 width/generation/库配置计算；正常 API 不能替换函数或库。

这仍是可信 Python host 边界。可修改私有属性、类方法或进程内存的宿主不属于防篡改主张；此修正不新造认证、权限或可信执行环境，也未改变旧 temporal runtime。

## 3. 真实 call 后、commit 前中断

故障注入只替换测试进程中该 owner 实例的 `_settle` 入口。原 `CellOwner.step` 先持久化 pending intent 与预算 reservation，执行真实 HIA，经 runtime guard/frame 验证产生 `StepResult`，然后在原 settlement 事务开始前 `os._exit(79)`。native 函数未替换。

下一进程打开同一数据库，分别尝试原 request、新 request、checkpoint、未知 readback；四者应由原 owner 拒绝，native counter 为零，初始空 state、pending 与 reservation 保留。测试只保存少量调用事实，不把 status 日志冒充完整 durable readback，不补写原 receipt。

可验收的是已提交后的恢复、历史回执零调用重放、未决不自动重跑。不能声称所有崩溃点恰好一次完成或可自动恢复结果。故障调用的原始成本在 owner ledger 中未知，必须保留未知，不能算作零。

## 4. 四进程和只读 checker

原 population 惰性导入需要 `scripts/hepta_pred1` 和 NumPy；MEM 不运行这些模型。harness 固定 `hepta_cells`、`hepta_pred1` 的所有 Python 源以及 fixture/driver 的 SHA。保持 repo 目录布局，执行：

```bash
python3 verify_owner.py --phase live --build BUILD --numeric-evidence NUMERIC --evidence NEW_OWNER
python3 verify_owner.py --phase cold --build BUILD --numeric-evidence NUMERIC --evidence NEW_OWNER
python3 verify_owner.py --phase pending-kill --build BUILD --numeric-evidence NUMERIC --evidence NEW_OWNER
python3 verify_owner.py --phase pending-cold --build BUILD --numeric-evidence NUMERIC --evidence NEW_OWNER
python3 check_owner_evidence.py --evidence NEW_OWNER --output NEW_CHECK.json
```

每条命令独立启动进程。`pending-kill` 预期 exit 79，必须保留外层进程日志；其他成功阶段预期 exit 0。预定 native calls 分别为 10、2、1、0。失败保留原目录，不覆盖重试。

独立 checker 不加载 `.so`、不导入 owner/runtime、不创建数据库。它只读三份 SQLite 快照，用独立整数 oracle 重算逐条 state/readout，核 request fingerprint、回执 state digest、work units、reservation、生命周期 sequence、native_calls/native_ns，且确认旧 intent/receipt 字节未改。它验证结果一致性，实际执行来源仍依赖主线程保留的进程日志与构建身份。

## 5. 本地检查与剩余范围

新 codec/registry 四项测试通过；原 population session 五项回归通过。原回归首次缺 `PYTHONPATH=scripts`，在 import `hepta_pred1` 前失败；纠正导入路径后通过，未改被测旧逻辑。AST 与 harness `--help` 导入检查通过。这些检查均不是 native/owner 实测。

此寄存器解决一种具体持久状态和真实研究 owner 接线。learned write/reset policy、容量/淘汰、多细胞耦合收益、Rust owner 采用、RSI 仍是独立问题。其他六职责在功能 fixture 中明确使用未执行的占位组件，不能据此称七职责共同闭环。
