# 固定 e992 的实际原生验证 checkpoint

源码 commit：`e9920642b2f2acb6fed9d1dcb1d0e13771635294`；tree：`db4648922a975b8b4b811a824ae39459112b7650`。使用原始 Cargo workspace、Cargo.lock 和 justfile，没有缩减 manifest。源码以受控 Git 对象包恢复；工作树为稀疏物化，首次 Agentd 编译发现并补回一个工作树外部 include 输入，详情如下。

## 已完成：Neuron 416 项

`just test -p codex-hepta-neuron` 已退出 0：7 个 binaries 中 416 tests 全部通过，0 skipped。nextest 时间 12.231 秒；完整命令时间 143.046069917 秒。开始和结束 UTC 时间、完整 argv、固定 source identity、目标缓存路径、指定 Rust toolchain 和构建并发在 `01-neuron.json`；未经裁剪的合并输出在 `01-neuron.log`（62,330 bytes，SHA256 `86c08e1222c25d91f8f5e9c1b328928aa985f69ff0833dc1b437ce13de57409a`）。SOURCE.json 保留恢复 archive/delta SHA。

## 保留失败：Agentd 首次编译退出 101

原作业 Mac `1a2c7f4069f-49c7-252d9` 第二阶段于 2026-12-30T18:06:40.026673Z 退出 101，耗时 2868.2629678330004 秒。原因是 `hepta-fleet/src/module_catalog.rs` 的 `include_str!("../../../docs/modules/MODULES.json")` 找不到文件；四个 publication integration targets 尚未进入测试，第三阶段 native_capture_ 尚未启动。原始 `02-publication.json` 与 `02-publication.log` 永久保留，不被重试覆盖。该日志 112,096 bytes，SHA256 `658de9bb63ee121f65ae8101e775224e4b8a911b83b87d527596522558c769d7`。

`MODULES_RESTORE.json` 记录按同一 e992 原始 blob `e4a5965a06b0af917130bd929158e714684a91bc` 恢复的文件（60,117 bytes，SHA256 `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`）。恢复前后 tracked source clean，HEAD/tree 和 Cargo.lock 不变。没有修改 include、源码、依赖或 feature 绕开编译输入。

## 已确认源码编译失败，后继待测

恢复后的作业 `1a2c8270cf9-49c7-25d32` 在 2026-12-30T18:13:35.722127Z 退出 101，耗时 82.7948385 秒。`hepta-agentd/tests/cell_head_campaign_publication.rs:15` 的 `use pretty_assertions::assert_eq;` 触发 E0432；Agentd 没有声明该依赖。原始文档输入已恢复，因此这是固定源码中的测试编译缺口。完整记录在 `02-publication-restored.json` 和同名 log；日志 47,637 bytes，SHA256 `5d02a14da3fcb36d111a43a5e99d868f2537a2f0ffe5a9869c2be554848c5e94`。

四个 publication integration targets 未进入测试，03-capture 未执行。不能将编译、零项测试或失败记为通过。后继将使用标准断言修复未声明导入，保持 Cargo.toml/Cargo.lock 不变；后继须单独测试，不能沿用 e992 的 416 项结果。

下载、恢复及编译时长不是训练或推理收益；synthetic source/owner fixture 不证明普通 CLI/MCP、多用户授权、独立真实任务收益或通用 foundation model 闭合。
