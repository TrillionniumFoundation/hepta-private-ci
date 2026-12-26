# Native Hepta operator：共同资格候选

本目录封存接入真实 Hepta 之前的共同源码候选。候选把已发布的 Memory 训练、独立 CurrentCut、同用户借用 provider-auth 的 Agentd/AppServer 和独立实例启动器组合起来。当前状态是 **SOURCE_CANDIDATE_UNQUALIFIED**，必须用该共同源码的实际二进制通过限定测试后，才进入真实会话接入。

## 组合与来源

首父是 #8063 的 `5d2dbbb122a9c834beaff6936aa2b4659439086f`，完整继承其 19 个产品路径和 ColdRoute 的 4 个 Neuron 文件。额外父提交保留 #8065 的 Auth 与 #8064 的 CurrentCut 历史。Stage02 的 24 文件覆盖清单、launcher v4 的 7 文件及实际格式回执一并封存。Agentd 的共同 lib.rs 使用 `c708cec0b2eacecab601c470a4ad287fa87bc086`，保留各组件的组合导出。完整路径和 blob 身份见 COMMON_COMPOSITION.json。

Auth 的 13 产品路径与首父从共同祖先以来的修改没有直接冲突。CurrentCut 三个源码与 Stage02 完全相同。显式大型资产名单取精确路径并集；尺寸阈值和检查程序没有更改。

## 已发生的验证及失败

三轮原 desktop Stage02 执行均保留。第一轮编译失败，涉及共享 Cargo target 的旧本地构件和测试摘要解析；第二轮完成一次正常实际 operator 子场景，但两个测试最终均失败，其中一次 Memory authority unavailable 的原因尚未确定；第三轮编译完成后两个测试均在 Agentd AppServer socket 等待阶段超时，本轮没有 provider 请求。当前观察到的磁盘 IO 阻塞不能被倒推成第二轮 authority 错误的已证原因。

已单独完成冻结 8 个公开任务的纯输入预检：8 个计划输入、8 个不同 Q24 值，退出 0；没有连接 endpoint、启动 owner 或调用 provider。这只验证格式和容量，不构成真实轨迹、训练或收益证明。

Launcher v4 已在 Mac 的独立投影执行仓库真实 just fmt，只有两个新文件发生格式变化，六个测试尚未执行。Cargo.toml 只新增一个显式 bin，不增加依赖；仍记录共同候选实际的构建和 Bazel 锁检查状态。

## 下一项实际资格

Mac 使用新的私有目录、短 TMPDIR 和共同源码构建的 codex helper，执行两个原生 operator 测试和六个 launcher 测试。保留每次原命令、退出状态、完整日志和源身份；合成 provider 测试不会使用真实账号。通过后，真实启动器的 ready 回执才可以提供后续配置所需的 Agent UUID、generation、socket、home 和 workspace。

尚未完成真实 teacher 的原生在线训练、独立收益判断、链奖励授权或基础模型能力融合。既有失败、无法解释的 authority 拒绝和生产边界继续开放。
