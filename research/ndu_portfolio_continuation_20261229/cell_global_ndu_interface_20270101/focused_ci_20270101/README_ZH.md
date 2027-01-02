# Neuron / Cell / NDU 聚焦 CI：实际通过与独立读回

## 已完成的实际范围

[GitHub run 53258012931](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53258012931)
在工作流提交 `07e5265b02853da34c97aed44e2bdeeb85c1831d` 上启动，测试的源码固定为
`ac39908cc18c1528bc5f0b4978985f01f1593f58`，直接父基线为
`48bfa1eef76b2f5717d80290bd9580c688ab91e8`。实际 job 为 164930274248，attempt 1。

全部十项执行记录通过：candidate、workspace、lock、NDU source policy、metadata、
Neuron 编译、Cell 测试、NDU identity 测试、原 Clippy 门和 Neuron 格式检查。
32 个指定 Cell 测试与 5 个指定 NDU identity 测试全部真实通过，重试为 0。
它们是同一包中两个明确过滤的集合；日志分别保留 514、541 个 skipped，
不把跳过项写为通过，也不相加为全仓测试覆盖。

编译命令为 `cargo check --locked -p codex-hepta-neuron --all-targets`。
测试遵循仓内 `just test`/nextest 路径，test threads=2、build jobs=2。
工具为原锁定 Rust 1.96.0、just 1.51.0、nextest 0.9.103。
格式步骤实际执行 `cargo fmt --package codex-hepta-neuron -- --check`；
不是声称执行了全仓 `just fmt`。

所有执行前后源码身份保持相同、工作树无修改，原 13 个策略/工具 Git blob 固定。
这次资格属于指定源码的默认特性和指定测试，未验证 reverse consumers、潜在合并、
全局 generation solver、HIA native、生产激活或 release。

## 原件与复核

`NDU_FOCUSED_CI_53258012931_ORIGINAL.zip` 是云端原 artifact，
76,685 字节，SHA256：

`312697c4bb0b6f3f8b8b4eb6821bd3c647a58ea9c42825b07330703e6bb4d971`

24 个成员包括 REQUEST、RESULT、SOURCE_BINDING、TOOLS，以及十对执行记录和原始日志。
原件内完整 metadata 日志保留；没有从摘要重新生成执行结果。

根代理独立检查全部成员 CRC、十份日志长度/SHA256、命令、返回码、前后源码、
精确测试名称集合与日志逐条 PASS、无重试，以及聚焦范围标记。
`ROOT_READBACK.json` 为这次只读复核，新增 Rust 测试、编译、模型调用均为 0。

在此目录执行：

```bash
python -B readback_ci.py \
  --archive NDU_FOCUSED_CI_53258012931_ORIGINAL.zip \
  --output /tmp/ndu-focused-ci-new-readback.json
```

输出路径必须尚不存在。这只读原 artifact，不派发 CI 或运行仓库测试。

## 已保留的第一次失败

[run 53256122657](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53256122657)
在检出完整多分支/标签历史时触发原 5 分钟超时。该次编译和 Rust 测试都没有运行。
原失败 artifact 与完整 job 日志仍分别保存，不能把第二次成功改写为首次成功。

后继工作流保持完整源码工作树、精确源码和直接父基线、全部身份及策略门，
把历史检出改为 depth 2、检出上限 8 分钟。29 项本地控制检查包含实际 depth-2
祖先检查通过以及 depth-1 缺少 BASE 被拒绝。此修复没有关闭测试或改写科学门。
