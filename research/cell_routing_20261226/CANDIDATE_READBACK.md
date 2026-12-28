# 三个候选上的四组独立核验

2026-12-28 UTC。按实际提交分别报告，三棵源码树不能合并计算通过率。没有更改上游 PR、合并主线或授予发布权限。

## Agentd 集成

[#8809](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8809) 源为 c701a2538a5301c45fc453ca5a7e5af4b70cc2d3。独立分支的 [a92b3a15](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a92b3a1580652211f24dbe4b561b80da253b291b) 树为 526304bcc4ca3ae2222930d9780009295db40a5a。只调整测试的套接字目录选择与覆盖测试。原 33bd1727dd4e2b1c60527ff89bc3fddce29ca02d 库测试中 2,684 通过，10 失败，188 跳过。失败涉及五项控制服务生命周期、两项普通记忆和三项重放。普通临时目录受配额限制。

本次 15:34:14 至 15:53:33 完成回读、格式化、运行时构建和测试。Linux x86-64，Rust 1.99.0，nextest 0.9.151，local，NEXTEST_TEST_THREADS=2，HEPTA_TEST_SOCKET_TMPDIR=/var/tmp，独立 0700 子目录。按 scripts/hepta_ci_runtime_binaries.py 为 codex-hepta-agentd 和 codex-hepta-infer-worker-host 构造原生运行时及环境，包含 codex、hepta-infer-worker、hepta-joint-propose 和 hepta-paired-consent。工作区无改动。执行下列库测试，**2,695 通过，0 失败，188 跳过**。测试时长 610.902 秒。独立原始权限、特定宿主和专用输入等条件未放宽。

~~~sh
just test --locked -p codex-hepta-agentd --lib --retries 0
~~~

## 组合 Cell

[#8831 固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/62187d6df4180b52d4d2ff03f18113f0e26ebcef) 的树为 75d445e5d9b213251e6a909a684ed01fa991491c。独立工作区，Linux x86-64，Rust 1.96.0，nextest 0.9.151，单测试线程。第一次离线解析缓存只有 wasm-bindgen-futures 0.4.80 和 0.4.79，锁要求 0.4.81，退出 101。允许按原锁补齐依赖后，16:11:48 完成，**631 通过，0 失败，3 跳过**，测试时长 46.053 秒。工作区无改动。

|库|通过|跳过原因|
|---|---:|---|
|hepta-neuron|334|1 项需要原始 E64 私有压缩包|
|hepta-learning-artifacts|192|2 项只由父测试启动的子进程入口|
|hepta-intelligence|105|无|

其中包括 6 项 cell_composite、5 项 cell_composite_current、11 项 cell_parameter_bundle、15 项 multimodal_f32_input、6 项 f32_q24_input 和 4 项 multimodal_shared_encoder。另在该树按仓库检查流程执行调用方自检和验证，扫描 6,734 份 Rust 文件，均通过。未把不同候选的新增代码覆盖到 Agentd 集成树中。

~~~sh
(cd codex-rs && just test --locked --lib -p codex-hepta-neuron -p codex-hepta-learning-artifacts -p codex-hepta-intelligence --retries 0)
python3 -B scripts/verify_hepta_callers.py self-test
python3 -B scripts/verify_hepta_callers.py verify
~~~

## 特征扩展原始证据

[#8823 交付](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f25358f75d7b4cf86392f085b89b282240070d24/research/cell_federation/persistent_memory/online_head/feature_expansion/evidence/20261228) 的六个分片在内存中重组为 21,276,030 字节。此步骤只读归档，未运行包内可执行文件或脚本。[独立核验](expansion_readback.py)按字节逐项检查 1,919 份载荷、266 份最终源码、测试报告与原始 stderr。原始测试源 38364b5f0abfc530a8bbcb5f0f62532a83042a3c，最终源 8a049a820b2d01819b6d40588c2ef4c8c2ffe5ed，交付源 f25358f75d7b4cf86392f085b89b282240070d24。三者不可混同。

338 个互不重复的普通 JUnit 用例全部成功，覆盖启动清单内全部 52 个必测项。676 条通过显示可按序号和用例名合并为 338 个，12 项新增控制各有两个相同序号的显示和一个完整轨迹。原测试子进程返回 0，外层收集器保留 accepted=false。此前收集器未识别进度序号。读回未修改原记录，未证明样式变动后的最终源也运行了同一批测试。四次求解及其嵌套调用详见[结果](expansion_readback.json)。无宿主验收、跨任务收益、BP 加速或真实结算结论。

~~~sh
python3 -B expansion_readback.py "$DELIVERY_DIR" | cmp - expansion_readback.json
~~~

## 本地日志的 SHA-256

以下只用于对照保留的本机日志，含运行时间和临时路径，复跑无需产生相同日志字节。

|检查|摘要|
|---|---|
|Agentd 修复前|a0dc254fc6f622fc904828e3ce7f9e13f3340184f940ebe6033e4d17f4a59f94|
|Agentd 修复后|472b11b33a151bd3bcf013f5434519036666cedf45c8a136b08c295757b65d9b|
|组合 Cell 离线缺依赖|5bd6435d41bf994151ec1eb0bfa199023a69e9966d34b17336b721db32d09299|
|组合 Cell 三库|7e9c8e1786089f50075283bf449a4f9bee7b8af7090db1d27e0aa93a0ef8a908|
|组合 Cell 调用方|fa372846e519c1ab5b6b6d711606bf249444dc022a7ea76d2c7fc772babf32de|
