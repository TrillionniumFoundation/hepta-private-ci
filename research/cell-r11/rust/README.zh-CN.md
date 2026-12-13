# V4 策略状态与本次神经更新的绑定

[两文件补丁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4644332f559ee85829e6c9dcc41b6efbcfc95f71) 已在独立 Linux 检出上测试。基准提交是 15bcef428334d8af90779463bf1aab84e7480193。基准 codex-rs 树为 31ae21750f957c2f5b645348a27f4cf78fc7e251。加入补丁后，该目录在测试机的 Git 索引和本次远端提交中均为 04737b11b190670e5060f6c1d146ffb5868510e3。模块目录文件 docs/modules/MODULES.json 的文件对象为 e4a5965a06b0af917130bd929158e714684a91bc。单独检出此文件后消除了稀疏检出的首次构建错误。

|路径，均在 codex-rs/hepta-agentd/src|Git 文件对象|
|---|---|
|terminal_host.rs|dccf0f85b604ad996f05e4b709747c648c7e8995|
|terminal_host_tests.rs|cf1185049feb8798562132979dd708eb8dfb1e2e|

在显式 V4 主机的 stage 内核对输入的目标摘要。在准备决策和查回历史前，依据配置、输入和前驱重算稀疏后继。策略的状态摘要必须与后继相同。合法候选集合的状态摘要仍表示目标。准备策略时重读当前时钟。这个修复适用于当前完整后继契约，若换成投影表示，必须绑定投影及版本。执行侧仍需要检查活动 NDU 的前驱。预先多运行一次稀疏更新会增加延迟，尚未测定生产成本。

[测试摘录](test.log)保留脚本实际输出的末段，去掉临时路径。同一集成测试增加了交换两个各自有效输入、清空驱动向量、已提交后用错误组合查回历史三项断言。原请求和合法历史查回仍通过。它在普通库测试中重复出现，只计一个不同测试。常规库 270 项全部通过，另 3 项 HIA 资格测试需显式启用。默认 nextest 对 192 条签名事件连续两次在约 60 秒时中止。复测只将该单项的测试执行器上限改为 600 秒，未改仓库默认配置和应用内有效期，实际 179.628 秒通过。故按测试名合计 273 项通过。该结论限 Agentd 库目标。没有运行全仓每个包、所有集成二进制或正式流量。

三条资格路径各给出 24 行相同的队列输出，逐字节等于 R10 native.tsv。192 条记录的前八列逐行匹配 R10 events.expected，后两列共 384 个不同事件标识。事件标识包含当次签发信息，各次运行的完整轨迹 SHA-256 可不同。长轨迹和显式 V4 状态绑定是两条不同测试。长轨迹仍依赖固定带标签任务，不能解释为 192 名用户。

## Linux 复核

从本研究分支完整的干净检出开始。预备 Rust 1.96.0、cargo-nextest、just、Python 3、GNU ld 和仓库系统依赖。下列命令对应本轮测试。最后一步以临时文件调整一项测试时限，保留原工具、测试和判据，运行时在终端显示临时结果目录。

~~~bash
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=5 RUST_MIN_STACK=16777216
git rev-parse HEAD:codex-rs
cd codex-rs
just test -p codex-hepta-agentd --lib native_v4_signed_objective_start_reaches_seven_owners_and_same_queue
just test -p codex-hepta-agentd --lib
just fmt
cd ..
bash research/cell-r11/rust/native.sh
~~~

R10 的 changed.sha256 对应其原版本。要检查旧版 17 项，可从该版本的干净检出执行。补丁更新了其中两项，不能将本次源码直接和原版散列比较。
