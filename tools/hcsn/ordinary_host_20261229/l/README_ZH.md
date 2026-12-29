# INT-02 在隔离宿主中取得两种有值的终态收据

**状态仍为 OPEN。** 在实际 Agentd、App Server 和持久化驱动中，第一次模型回答正确，独立计算的参考答案对应终值 1。第二次翻转读出，终值为 0。两次均取得新增写入、当前检查后确认和历史见证回执。实验使用自建测试身份，生成者和观察者在同一信任环境内。它们没有外部业务授权。

## 执行边界

- 上游考察范围见 [evidence.json](evidence.json) 和 [sources.json](sources.json)。从上游正式的驱动测试宿主提取支持逻辑。原有测试走 Censored 和固定响应。此次测试由限定的本机 Responses 端点读取固定请求，以两个手写的二乘二矩阵对八个二值输入做状态转移，再经真实传输返回 EVEN 或 ODD。观察者另按置位数计数。只有一个词被用于端到端正反比较。没有用它检验 HCSN 主干能力。
- 选用原宿主的手动 admit。复用生产的学习账本、签章校验、App Server 及 ModelDriver。Agentd 到 App Server、FinalUse 测试端及观察者均使用 Unix socket。只有模型响应端使用 TCP。既有安全和来源校验仍运行。申请模型资源、业务接入、普通 ObjectiveStart、OrdinaryNativeWorkerV1 和独立使用者反馈均未覆盖。
- 两次调用分别要求恰好一次模型响应、一次观察提交、一次观察签署。拒绝错载荷及错观察者。停止观察端并关闭日志后，由第二个进程重开原日志，检查请求和应答摘要、观察绑定及原记录存在。父进程检查日志内容前后相同，重开后再查历史，不重新观察、不追加。子进程有只查意图，使用原持久控制的 open 方法。对照的直接账本试验另用严格只读文件描述符。
- 模型分数与签章均属测试域。独立计算参考值不表示独立运营者，确认回执不表示正向奖励。未执行 Credit 分配、参数更新、自动采用或发布。手动准入、测试能力、失效测例和后续任务收益不能混计。

## 版本和实测

在 26686f 上的 K 试验树叠加 c2ac0ba 的三个上游 Neuron 文件，得 Rust 树 `a9cae83ad7e9f310f8bd18e602af007e72a830a5`。核验 [K2.json](K2.json) 和 [source.json](source.json)。完整目录树对照显示，f272135 相比 c2ac0ba 只有 .github、experiments、research 和 tools 变化。与 f272135 组合的 22 件生产源码清单见 [production.json](production.json)，预计全树 `3b48d4409f924176894f1ce137e6896e5ca6fd30`。该组合是静态核验，实测只计一次。临时集成测试和本机测试脚本不在生产增量里。

|检查|已观察结果|
|---|---|
|原生 capture|原有 7 个完整名称匹配，全部通过。含取消、过期、撤销、来源变更、不同运行所有者、签章和传输形状|
|有限输入核|完整 256 个词及 3 个非法输入。另一个直接账本用例独立重算全词并拒绝 4 个非法输入|
|独立账本|两词各作一次正常和翻转，4 个决策、4 个终态、8 次错值或错角色拒绝、4 次幂等重放。关闭写者后第二进程核对见证锚定和原 8 条记录，拒绝过时锚点，两个文件均未改变|
|运行所有者|另开进程计算四次，走登记、绑定上下文、分派、观察、Prepare、签章、Commit 和历史确认。四次各拒绝错关联、错值，检查账本无变化。运行元数据系专用夹具|
|隔离条件|不具备独立网络命名空间，预检退出 90，未执行该变体。两次默认临时目录预检退出 89。只核对目录标志，未读取原配置。改用独立 tmpfs 目录后预检通过|
|本机回环|首轮构建成功，执行退出 −6，未获得通过记录。增加 libtest 测试线程的 RUST_MIN_STACK 至 64 MiB 并扩充失败分类，完全相同的测试二进制及 CLI 随后通过。首次没有明确诊断，无法唯一归因于栈空间|

[RUNS.json](RUNS.json) 保存实际程序摘要、原始测试输出摘要和终止状态，不保存宿主原始日志和用户数据。[VERIFY.json](VERIFY.json) 含 19 种字段篡改拒绝。它检查已保存证据的一致性，无法单靠摘要重新生成原始日志。未运行 GPU 训练。

### 局部隔离限制

运行期使用独立的短路径目录、空配置、关闭遥测和反馈、零重试，服务绑定与接收端都检查数字 127.0.0.1 和同一临时端口。代理指向本机未监听的保留端口，只有该数字地址例外。临时测试进程和后继进程自限 TCP 端口、禁止若干网络套接字类型。端口限制本身不限制 IP 地址，整个试验也没有独立抓包证据。固化地址、测试端点、空白用户目录与固定配置须一起保留。未修改宿主网络、未启动常驻程序。

## 复核

从本目录上一级执行。前五个输入沿用 i/README_ZH.md 的固定检出。LATER 为 c2ac0ba882a14cf3fff6d838cba6daa81ebee54b 检出。校验不启动测试服务。

```bash
set -eo pipefail
roots=("$MAIN" "$ROBUST" "$RSI" "$LATEST" "$CURRENT" "$LATER")
python3 -B l/receipts.py | diff l/VERIFY.json -
python3 -B l/audit.py "${roots[@]}" | diff l/evidence.json -
python3 -B l/audit.py "${roots[@]}" --jobs | diff l/jobs.json -
python3 -B l/production.py "${roots[@]}" | diff l/production.json -
```

本机重跑需要 1.96.0 Rust、已缓存的离线依赖和新的隔离试验副本。NEW 必须是 i/README_ZH.md 末次执行得到的已校验 K 试验目录，不能是工作检出。OUT 为未占用的绝对输出目录。不同工具版本会产生不同程序和日志摘要。兼容性检查会在构建后恢复临时 Rust 测试源码。各步骤按顺序执行。若任何一步失败则保留该结果，不累计重试数。

```bash
set -eu
mkdir "$OUT"
for mod in update direct fixture measured shm stack
do
  python3 -B "l/$mod.py" "${roots[@]}" --job "$OUT/$mod.py"
done
for step in apply probe actor cli
do
  python3 -I -B "$OUT/update.py" "$step" "$NEW"
done
python3 -I -B "$OUT/fixture.py" compile "$NEW"
python3 -I -B "$OUT/direct.py" direct "$NEW"
python3 -I -B "$OUT/measured.py" measured "$NEW"
python3 -I -B "$OUT/shm.py" compile_only "$NEW"
```

仅在可运行本地测试服务的 Linux 试验副本中，使用本次 cli 步返回的 binary_sha256 作为 CLI_SHA256。下列入口自检独立临时目录和回环约束，成功后才进入双观察测试。无需为复核主动复现先前的进程异常退出。

```bash
python3 -I -B "$OUT/stack.py" loopback "$NEW" "$CLI_SHA256"
```
