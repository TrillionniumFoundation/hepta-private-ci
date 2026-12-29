# B02 桌面机旧版 Bazel 联合构建复核

**[已验证]** Linux 归档的 14 个 Bazel 测试目标中，9 个通过，5 个 Windows 交叉目标跳过。9 个通过目标中 7 个包含 Rust 用例，2 个执行了 0 个用例。按 libtest 的终态和唯一通过行复算共 **376 项通过**，失败、忽略、计量、过滤各 0。本次仅读取已有产物和日志，没有启动新构建、训练或推理。

|目标|原生通过数|同名 Windows 交叉目标|
|---|---:|---|
|Fleet leased 二进制单测|0|未列入|
|Fleet 单测|54|未列入|
|Cell population 二进制单测|0|未列入|
|Neuron pen phase|4|跳过|
|Neuron qvi golden|4|跳过|
|Neuron qvi trained predictions|1|跳过|
|Neuron shadow readout|7|跳过|
|Neuron plasticity allocation probe|3|跳过|
|Neuron 单测|303|未列入|

每份 XML 只有一个 Bazel 包装层 testcase，均为 run，错误及失败各 0。XML 的 system-out 去掉生成器提示和首尾空白后逐一与 test.log 对齐。Neuron 单测还出现一次内部 running 1 test，终态与唯一通过行均为 303，未重复相加。Fleet 和 Neuron 分计 54 与 322。跳过平台的原生用例数未知，不能把五个目标直接计为五项 Rust 测试。

## [已验证] 树与锁

- 独立暂存树为 `334b2648b39900ad350e2b0770d02f339139a8e8`，观测到的 HEAD 为 `3f5fbbab3f230fbdd72818b9eba27d8c7124fd83`。原封存程序核对 22,106 个 Git 索引项的文件内容或链接目标及模式，例外数为 0。二次只读程序用索引项的 Git 编码独立重算树，前后索引一致，9 个选定文件另行比对工作区与 Git blob。该树是暂存状态，不能将 HEAD 当作已提交该树的证明。
- Fleet 的 Cargo.toml 第 24、25 行直接固定 trnm-protocol 和 trnm-release-bundle，版本均为 =0.1.0，均禁用默认特性。Cargo.lock 第 16993、17008、17019 行及 MODULE.bazel.lock 格式 28 的 rules_rs crate facts 分别以相同 rev 与 fragment 固定三包，含 trnm-crypto-primitives。Chain 版本为 `047e78c0d887b9f75fff2e8b3a58612d7edad3b0`。只读脚本比较完整来源键，保留值摘要。未把其余历史记录或后续版本算入此树。
- .bazelversion 要求 9.2.0，无法据此确认当时执行文件版本。execroot 下 MODULE.bazel、MODULE.bazel.lock、codex-rs/Cargo.toml 与 Cargo.lock 的解析路径均已在封存时与原树对应。defs.bzl 第 32–35 行将 WINDOWS_GNULLVM_ONLY 默认设为不兼容，第 738、749 行约束二进制和包装目标，符合本次 local_linux-fastbuild 下五个 -windows-cross 目标均跳过的记录。

## [已验证] 原始日志与采集边界

- resumed55.log 共 130,530 字节，日志报告 4 目标成功、4,449 动作、9,686 次动作缓存命中。对应输出目录有 Agentd、Fleet、Neuron、Infer Worker Host 各一份 rlib，总计 68,904,614 字节，每份有 16 个对象及 1 个元数据成员。产物清点与日志并存，缺少原始逐动作溯源证明，不能证明每一份均从零编译。Agentd 与 Worker Host 在这里仅有构建产物。
- resumed55test.log 早先的 2,302 字节采样与末次 4,589 字节原文的同长度前缀摘要完全相等。最终日志报告 6 个普通目标和 14 个测试目标、58 动作、2,121 命中。日志中的进程、内部及沙箱计数保持原值，未强行求和。两轮都有 platforms、rules_cc 版本选择与 libgit2-sys、libssh2-sys 注解提示，构建另报告 4 条 Rust 警告。
- 原始两次 Bazel 日志均有成功标记，**最外层退出码未知**，保留 null。collection.json 两个零退出码仅对应后续归档读取和源码元数据核对。初次封存工作仅执行一次，复核沿用同一份 38,704 字节传输档案。检查前缀时使用未改写的最终测试日志，避免本地路径替换改变字节偏移。
- 该目录仅保留私有研究分支可用的脚本、项目相对目标、文件摘要和脱敏统计。排除原始日志、用户路径、库二进制、原始 XML、测试用例名清单、完整索引和私仓源文件。数字记录只能在给定证据范围内复查，不能替代原机观察或独立生产认证。

## [已实现] 复算方式

在本目录使用 Python 3 标准库运行。六项自测包含退出码、平台资格、嵌套计数、依赖版本、XML 绑定与确定性复算。

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - verified.json
python3 -IB test128.py -v
python3 -IBO test128.py -v
```

如已在原机获得本轮项目的合法只读访问，可将 BASE 指向项目根目录，保留原始 Git 暂存索引。以下命令不要求新的 Bazel 运行。可选参数 `--stage96` 指向具有原始采集脚本与两次辅助观察日志的本地 stage96 目录。

```sh
python3 -IBO check_source.py "$BASE/step14/unified46" | cmp - source.json
python3 -IBO extract128.py --archive "$BASE/step128/bazel55.zb64" \
  --test-log "$BASE/step15/strict/joint33/resumed55test.log" | cmp - projection.json
```

## [未解决 / 纯概念] 尚无此轮证据的事项

Windows 真运行、干净构建、项目全部测试、原始外壳返回、独立对外发布或生产资格均不在本轮验证范围。没有用理论估计填补未测数量。
