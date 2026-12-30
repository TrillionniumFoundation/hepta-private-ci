# 固定 e992 的实际原生验证 checkpoint

源码 commit：`e9920642b2f2acb6fed9d1dcb1d0e13771635294`；tree：`db4648922a975b8b4b811a824ae39459112b7650`。使用完整原始 Cargo workspace、Cargo.lock 和 justfile，没有缩减 workspace。

`just test -p codex-hepta-neuron` 已退出 0：7 个 binaries 中 416 tests 全部通过，0 skipped。nextest 测试时间 12.231 秒；完整命令时间 143.046069917 秒。开始和结束 UTC 时间、完整 argv、固定 source identity、目标缓存路径、指定 Rust toolchain 和构建并发在 `01-neuron.json`；未经裁剪的原始合并输出在 `01-neuron.log`（62,330 bytes，SHA256 `86c08e1222c25d91f8f5e9c1b328928aa985f69ff0833dc1b437ce13de57409a`）。SOURCE.json 保留完整源码恢复来源的 archive/delta SHA。

此 checkpoint 的后续队列尚未完成：四个 Agentd integration targets（cell_head_publication、cell_head_update_publication、cell_head_trajectory_publication、cell_head_campaign_publication）正在首次原生编译；随后才运行 native_capture_ lib 组。当前不声明这两阶段通过。运行作业为 Mac `1a2c7f4069f-49c7-252d9`，完整输出按独立字节游标持续回读。

后继完整收据/source-window 组合源码 `a7bf2770d411519e27cfed52315d004a93b1d4e1` 未替换此队列固定源码，必须另记其实际定向测试结果。下载、源码恢复及编译时长不是训练或推理收益；测试使用明确的 synthetic source/owner fixture，不表示普通 CLI/MCP、多用户授权、独立真实任务收益或通用 foundation model 已闭合。
