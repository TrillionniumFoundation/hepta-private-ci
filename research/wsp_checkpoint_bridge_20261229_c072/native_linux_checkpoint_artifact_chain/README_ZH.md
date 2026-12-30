# 实际 Laya Checkpoint：Linux 原生字节编辑与原生恢复

## 已完成的验证

在既有 x230 Linux Runtime 的 **stdio MCP** 上，已实际完成原 24 臂中预选的 `unprotected / direct_guarded_ball / seed=null` 候选的工件链。没有重新训练或拟合，也没有改变原臂的选择。

这次调用的是既有 Rust Runtime 的 `weight_artifact_patch` 和 `weight_artifact_restore`。Python 仅承担 JSON-RPC transport、固定输入检查与只读输出核对；候选文件与逆恢复文件均由 Rust 原生工件 API 生成。不是 Python 复制得到的“原生恢复”。

| 实际调用 | 结果 |
| --- | --- |
| 一次预声明旧字节负控 | 精确返回 `tensor element 0 does not match its exact expected bytes`；源 SHA 不变；没有留下 candidate 或 pending 工件 |
| 一次固定 768 元素 patch | 新原生文件全 SHA 与先前冻结的真实候选完全一致 |
| 一次原生 restore | 使用 patch 返回的真实 artifact ID；新恢复文件全 SHA 及全部 9,988 字节与原 child 完全一致 |
| 正常退出 | stdio EOF，exit 0，无终止信号 |
| 独立操作后检查 | 7 个 `h_file_info` 完整 SHA 全部与预承诺一致 |

原 durable job 是 `1a2c50ce1b7-49c7-1cba6`，状态 `succeeded`，exit 0，`timed_out=false`、`cancelled=false`、输出完整且 durable。没有重跑此资格。

## 文件与真正原生工件身份

输入是 Pocket4 上已有的 9,988 B child。只改 `model.scorer.3.A`，F32[1,768]，绝对字节范围 [6912,9984)。768 个元素都改变，共 3,022 个字节改变；其余文件字节保持不变。

| 文件 | 完整 SHA-256 |
| --- | --- |
| 原 child / 暂存源 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 先前冻结候选 / 本次原生 candidate | `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68` |
| 本次原生 restored | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

新 patch 的真实 artifact ID：

`wa1_301685fa99dec71c692ea896f887b4521cc9965095d2bbdc2a5fd25e00c5bc5d`

新 restore 的真实 artifact ID：

`wa1_f454af686f94e9196aa4f2e892b21fed7d39bc3552395d55d66814a0efdb9e1b`

二者均是 private 新工件，`reused=false`、`source_modified=false`、`production_eligible=false`、`behavior_evaluated=false`。原 child、原冻结候选和新原生 candidate 都保留不变。

## 实际运行的版本边界

运行的是原先已经安装的完整 Runtime binary，源 commit：

`2d6af0fc259986e2a048c1fc783b800fe987805f`

源 tree：

`994a47ad01fb37d274410b7db9d55cb646b5b2c0`

实际 binary 为 29,334,424 B，SHA：

`ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`

原 build observation 和 binary readiness receipt 已取回保存。启动后还通过 `/proc/<pid>/exe` 对实际加载的 binary 再次核 SHA；运行前后文件 inode、长度与 SHA 均一致。

本次所需两个组件在旧 `2d6af0` 与待验证 `0d1ca654` 源中相同：

| 组件 | SHA-256 |
| --- | --- |
| `src/mcp/weight_artifact.rs` | `6822c543eb3fdaef2694162f7ce0b056029bef8dd5424b880a113f0564651049` |
| `src/mcp/weight_tensor.rs` | `8a5b0a154f5cd6236b06585833e4ce6fdc98dcad9428f51c308a0baea18c4e6f` |

这**不代表运行了完整的新 0d1 binary，不继承其尚未完成的完整 CI，也不验证新的 FirstPassageMass guard**。本次只补实际 checkpoint 的原生工件编辑 / 逆恢复 / 旧字节拒绝链。组件同源不能替代整套版本的资格。

## 使用已有配置与权限

实际命令形态：

`<已有 binary> mcp --path <已有 workspace> --runtime-config <已有 runtime.json>`

没有 `--bind`，没有对外 HTTP 服务。配置为原先已经存在并实际运行过普通 stdio 的：

`/home/qian/hepta-hia-release-e8e4620c-270d-r3/binary-readiness-v1/ordinary-stdio/runtime.json`

该 770 B 配置的 SHA 始终是：

`8aacd687664f4fd8d71a904565471541ebd303c58690091b2e6bfc68f15e4134`

使用配置中已有的 `ordinary-stdio/workspace` 和 `ordinary-stdio/state`。仅在 workspace 下新建 0700 的 `c072-native-checkpoint-chain-20261230` 任务目录，输入、请求与日志文件均为 0600。原生 API 按已有合同在 state 的 `weight-artifacts-v1` 新建两个 private 工件。没有更改 config、policy、allowlist、平台 guard 或 state root，没有启动或停止既有生产服务。

启动前与 EOF 后均检查没有其他进程使用这个精确 config；Runtime 自己的 controller owner lock 仍照常生效。运行后，独立 `h_file_info` 又核对了 binary、config、暂存源、新 candidate、新 restored、Pocket4 原 child 和 Pocket4 原冻结候选的完整 SHA，7/7 一致。

## 预声明协议与资源

`PROTOCOL.json` 在执行前冻结，SHA：

`8deb43a424808fd11a9d4f3240a3aaf5ba7a27f4c5d4252b3039b9214319bb56`

transport driver SHA：

`dd77cee4d5a83ba735265679d5e7e5b551ec91940ca65fbaf5113bf2659e6d17`

真实 768 项私有请求 SHA：

`75067859014878e2ff04d8b9d32c5f78a54a3772bfce4290c0c8db2be0fc509b`

外层 durable job 声明 512 MiB MemoryMax、100% CPUQuota、180 秒超时、nice 10；每个 MCP 响应有 60 秒读超时。实际 driver 内部整个调用和核对耗时约 0.907 秒，已回收子进程 user CPU 0.186770 秒、system CPU 0.065509 秒，子进程最大 RSS 35,376 KiB，driver 最大 RSS 31,320 KiB。RSS 是 Linux `getrusage` 口径，不是整 cgroup 的瞬时内存总和；这个耗时也不是模型质量或推理加速基准。

## 与原 Mac 拒绝的关系

原 `native_checkpoint_artifact_chain/` 拒绝包及其 manifest 保持冻结。当前 ChatGPT h connector 的 controller 仍实际拒绝 Linux-only publication；本次是经只读确认后使用**另一条既有、符合 Linux 合同的 stdio 入口**，没有绕过 Mac 的平台 guard。

本次成功允许把“实际 checkpoint 的 native patch/restore 从未执行”这一具体缺口改为已完成。它不证明通用 GPT 权重理解、自动最优规划、HIA 全栈公共路由、完整 Reset 动力学或 NDU 端到端质量已经完成；候选的已有质量结果仍须由其冻结实验及相同全 SHA 连接。本次未新增质量评估、未加载 644 MB base、未修改原 116 臂，也未做生产激活。

## 复核入口

- `RESULT.json`：原执行结果，SHA `163fb8a98d5c51f2d20176f5780db2712ed3455914e511a99d677f9783f15662`。
- `native_patch.response.json`、`native_restore.response.json`、`expected_bytes_negative.response.json`：实际 MCP 原回执。
- `selected_native_capabilities.json`：从实际 tools/list 取得的这两个 API schema；完整 tools/list 原件保留于私有远端任务目录，完整长度与 SHA 载于 RESULT。
- `execution_launch.json`、`execution_status.json`、`execution_read.json`：原 durable job 与终态。
- `post_execution_file_info.json`：7 次独立的操作后完整文件核对。
- `source_binding.json` 及两份 existing original receipts：已安装 binary 与固定源的关联。
- `manifest.json`：本交付目录所有文件的长度与 SHA。

**交付目录不含原模型权重、候选权重或完整 768 项请求字节。** 原始 bytes 和请求只保留在私有目录中；GitHub 研究记录可以发布此证据包，不应发布私有权重或原生 reverse manifest。
