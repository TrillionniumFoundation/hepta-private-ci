# 让外部评价端按顺序提供结果

[前置消费和恢复](FORECAST_USE_RUN.md) · [冻结方案](SAMPLE_DESIGN.md) · [输入和回传](../../codex-rs/hepta-agentd/src/objective_published_sample_tests.rs) · [构建和测试](forecast_sample_run.json) · [复核程序](forecast_sample_run_check.py)

训练端原来只拟合一次成功。这个受控入口允许 A 为 0 或 1。B 和 C 的值由另一端在收到预测后给出。它复用已有的签名决策、独立操作号、训练产物、选择、终态记录和新进程检查。实际动作仍为读。五处修改只涉及测试模块。

开启外部模式需以非零票号和 A 初始化单一试验。程序分别写出 B 和 C 的票号、阶段、运行号、绑定摘要、预测、父值和是否保持，刷新后才读取一行。只接受与该票号、阶段和摘要完全相符的单个二元观察。冷读通过后才输出恢复标记。进程边界之外的顺序、两份记录的对应和失败时的处理由[传输和核验端](SAMPLE_RELAY.md)另行检查。这里的测试结果不能替代端到端运行。

不提供外部输入时，同一新增测试依次跑 000、011、110、101。覆盖两个训练值、两种选择和两种 C 结果。定向测试 26 项通过。构建 CLI 后按 signedcheck 锁定离线、四个测试线程、零重试运行 Agentd 整包，37.748 秒内 475 项通过，13 项跳过，JUnit 无失败或错误。逐名覆盖此前十份记录的 474 项并集。核对 codex-rs 的 10630 个路径和 10501 个不同对象。

在副本执行 just fix、just fmt。仍有告警。测试辅助函数多余的 Send 和另一处无关的 compaction 修改没有混入已测树。复核提交号取本页首次加入的提交。带日志复算时还要提供原 CLI。

~~~bash
python3 -B forecast_sample_run_check.py "$COMMIT"
python3 -B forecast_sample_run_check.py "$COMMIT" --logs "$LOGDIR" --cli "$CLI"
~~~
