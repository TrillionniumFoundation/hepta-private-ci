# 两份签名评价在一个终态候选树上闭合到只读恢复

[受测代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/960e13a5b4cecdc84b4c255aef3bda4d9482e46d) · [构建清单与重试](bank_shadow_build.json) · [八组读回](bank_shadow_rows.json) · [独立 HIA 检查](bank_shadow_check.py) · [数值](bank_shadow_check.json)

**本轮完成固定二元输入下的旁路核验。** 以第 57 轮有序候选为基础，Agentd 在两份终态账本均只有已认证决策时固定两个上下文与三个 Q32 候选。读回时先核对已确认的计划，再分别读取已提交的结果，拒绝复用同一份记录、互换两份记录、改变候选顺序。调用者仍须在结果到达前向独立见证提交计划。摘要本身不能证明签收时间，两个运行标识不同也不能证明统计独立。

[新接口](../../codex-rs/hepta-agentd/src/learning_forecast_bank.rs)只返回估计、原父概率和证据，不能产生训练阶段回执或激活版本。实际 C 仍按一次评价的选择读取父模型或拟合值。双评价场景把两份观察和计划的摘要绑定到 C 检查点。原单评价的 80 字节布局不变，测试中的扩展为 112 字节。冷读子进程从原 A 和两个归档记录恢复估计及证据，重新检查 C 使用值与标签。父进程核对文件在冷读前后逐字节一致。

## 八个合成分支

A、B1、B2 遍历全部八种二元情况。C 由测试取 1−A。两机独立加载 [HIA](REG57_BANK.md)，按签名测试返回的八组冷读结果复算，同时按有序候选分别累加两次整数平方损失，三者完全相同。数值按 $2^{32}$ 归一化。父值在本试验中为 3/4。

|A B1 B2|旁路预测|实际 C 预测|动作|
|---|---:|---:|---|
|000|1/8|0|采用|
|001|3/8|0|采用|
|010|3/8|3/4|保持|
|011|5/8|3/4|保持|
|100|3/8|3/4|保持|
|101|5/8|3/4|保持|
|110|5/8|1|采用|
|111|7/8|1|采用|

这验证两类输出分离及恢复。C 是刻意构造的固定标签，不能给出真实净收益。外部先承诺、后交付标签另按[第 72 轮](REG72_PLAN.md)检验。

## 范围与重放

早期复制缓存的检查受旧 CMake 路径影响，改在空目标目录执行锁定离线的 cargo check --tests 通过。首次 signedcheck 编译期间监督端丢失，日志停在第 41,176 字节，无确认终态。确认对应目录没有在跑的编译并保留原日志后才恢复。后一次定向运行 16.277 秒，13 项库测试、14 项学习运行时测试通过，未选中 399 项。有编译告警。测试二进制用本树，外部 CLI 来自上一棵受测树。子树代回远端提交的相应路径后，根树严格一致。整包、Bazel、默认服务及四秒门均不在本项通过范围。

在 codex-rs 中使用清单内 filter，保留独立临时目录和已核对的 CLI。数值复核在本研究目录进行。

~~~bash
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CLI"
export HEPTA_TEST_SOCKET_TMPDIR=/dev/shm TMPDIR=/dev/shm
just test -p codex-hepta-agentd --lib --test learning_runtime --cargo-profile signedcheck --locked --offline --test-threads 2 --retries 0 --success-output immediate -E "$FILTER"
~~~

~~~bash
set -eo pipefail
python3 -B bank_shadow_check.py "$NATIVE57" | cmp - bank_shadow_check.json
~~~
