# 独立编译复核

按[构建步骤](README.md)，第二台主机从 Git 对象 58b196367826f87b9a0c65f7d24fd229b8d47413 读取未改动的模块，使用 rustc 1.96.0 和同版 release 依赖，SDK 0.28.0，Python 3.12。四个 Journal 测试单独通过。53a175ae 下默认掩码 0022 时新模拟宿主目录过宽，控制器在启动前拒绝，改用 0077 后五个测试通过。77b95fce 已对六处新目录明确设置 0700，控制器要求保持不变。

在 0022 和 0077 下分别执行以下步骤，各有六个测试通过，随后各执行一次完整 demo。[默认掩码结果](replica-0022.json)和[严格掩码结果](replica-0077.json)的动作、读取、重启、拒绝、撤回、进程、日志与见证长度全部同原机一致。可执行文件大小、运行时间、含临时标识的传输字节不同，保留实际观测。数字不能证明整套服务的响应时间或异地容灾。

~~~sh
cd research/cell_utility
j=host.native_cell.journal
out=$(mktemp -d)
for mode in 0022 0077
do
  (
    umask "$mode"
    python -B -m unittest "$j.test_journal" "$j.agentd.test_agentd" "$j.agentd.test_review" &&
    python -B -m "$j.agentd.demo" "$HEPTA_CELL_BIN" "$HEPTA_JOURNAL_BIN" "$HEPTA_AGENTD_PROBE" > "$out/$mode.json"
  ) || exit 1
done
python -B -m unittest "$j.agentd.test_replica"
~~~

最后一个测试只对已归档的输出做字段比较。新运行的输出可另调用 test_replica.normalized 后与原机比较。
