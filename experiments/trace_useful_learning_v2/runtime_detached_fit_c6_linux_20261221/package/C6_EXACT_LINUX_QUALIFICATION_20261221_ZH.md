# C6 精确最终源码的原生 Linux 门槛

本包记录一次新的原生 Linux 正常门槛。当前源码的 Agentd `decision_replay_binding` 目标实际运行 **85 项、85 PASS、0 FAIL、4 个原有 helper 默认跳过**；其中 1 项被 Nextest 标为 slow 后正常通过。H 权威终态为 `succeeded / exit 0`，`cancelled=false`、`timed_out=false`。这不是先前被取消的 Linux 运行，也不把 macOS 的结果改标为 Linux。

## 1. 精确身份与结果

| 项目 | 固定值 |
|---|---|
| H 作业 | `1a29cdc026e-d253-8e43` |
| whole tree | `978a4f1e6a9b3b2cfeb49ce4326472493fb66f04` |
| codex tree | `41ad1330a70f779c4076d122af4e04ab439872fb` |
| 完整源码清单 | 13,632 路径，216,286,214 B |
| 清单 SHA256 | `468e5d4c84e6046337aaa1333aae0b006b5042d2e3e9140fcf7b9259fae1d7d8` |
| Cargo.lock SHA256 | `99ffafb361d629fbb9e4fa96a9e03859f1ecb2fc8d7d3adde803243599dba852` |
| 工具 | Rust 1.96.0 (ac68faa20)、just 1.58.0、Nextest 0.9.137 |
| 平台 | ROG，Ubuntu x86_64，AMD Ryzen AI MAX+ 395 |
| normal gate | `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2` |

详细环境和命令见 [START.json](gate-attempt1/START.json)，原始 H launch/终态文本见 [H_AUTHORITY_RECORDS_V1.json](H_AUTHORITY_RECORDS_V1.json)。大整数保留为原始工具文本，没有经过 JavaScript Number 的数值往返。输入见 [FULL_SOURCE_MANIFEST.json](FULL_SOURCE_MANIFEST.json)、[C6_PARENT_FREEZE.json](C6_PARENT_FREEZE.json)。

运行前后逐路径检查源码 SHA256、长度及模式，[RESULT.json](gate-attempt1/RESULT.json) 的 `source_changes=[]`。未改变 Rust 源、五路径维护依赖、锁、测试配置或默认 Nextest 策略。隔离目录的本地 Git commit 仅作输入映射，不声称是上游祖先。

- 原始日志 [gate.log](gate-attempt1/gate.log)：109,677 B，SHA256 `c168a9a7c527552417126b1c902ef9ffe5b4ac51beb83d438dd72918fd05ad9d`。
- 原生 [native-junit.xml](gate-attempt1/native-junit.xml)：23,186 B，SHA256 `6b0ea538e81b2de5b564de68727b6564df2f4870b4a7f48d7d26f2a72654a4e3`。命令退出后立即 create-only 复制并 fsync；不是从日志合成的 XML。
- RESULT SHA256：`70bb5620a61bfbab48169dba4be2635eb1084c5d5bcfc73cccad243f006a1ce8`。
- command wall 517.7361988979392 s，含冷构建/启动/测试；Nextest 阶段 116.935 s。两者不是训练吞吐或跨平台性能比较。

JUnit 与原日志均有 85 个成功案例。4 个 helper 默认跳过，不能额外计作独立通过；其父测试显式执行的子进程属于父案例行为。6 个 C6 detached-fit 案例全部通过，包括 worker 已进入时同 owner execute 后继续 publish/adopt、取消后真实 worker 配额、prepare/complete 取消、来源/epoch/reopen/真正 foreign owner 拒绝、不可重置预算，以及实际 adoption 使旧 completion 失效。暂停 observer 证明生命周期和借用释放，不证明数值 CPU 与推理的吞吐提升。

## 2. 云端优先检查与实际资源

先检查已安装的官方 Colab launcher。只读 `manage inventory` 的真实 inner exit 为 3，返回 `AUTH_KEYRING_LOCKED / authorization_required`。没有创建云任务、换账户、调用授权流程或绕过状态。用于保存结果的外层 wrapper exit 0 不能当作云资格通过；原始输出保存在 H 记录中。没有发现可直接使用的 Kaggle 入口，这不证明所有 Kaggle 资源均不可用。按既有授权使用 ROG。

起跑时 MemAvailable 约 47.8 GiB，home 可用空间约 266.7 GiB；请求 jobs=2、CPUQuota=400%、MemoryMax=24 GiB、nice=15、timeout=7200 s。没有终止其他用户作业或修改服务策略。

本轮是新 source、新 target 和独立公共 Cargo 输入缓存。先前 ROG target 的退休标记仍保留，没有恢复已退休编译产物。仅复制仍保留的公开 crate/index/Git 输入和已安装 Nextest 工具，复制件为不同 inode；没有复制 credentials、秘密配置、锁文件或旧 debug 产物。缺包从 main 按 Cargo.lock checksum 传输。最终核对 1,292 个 registry archive 与全部 1,293 个锁定 index 项；仅 Windows 的 winreg 0.56.0 archive 未预置，正常 Linux gate 实际成功。因此不声称 Windows 原生资格或所有平台依赖已齐。

## 3. 准备阶段失败保留

两项准备失败均在 Rust gate 前，原件保留：

1. 普通 Git add 遗漏归档中 56 个上游已追踪但被当前 ignore 命中的路径。源文件已经存在且字节无差异；只对完整清单列出的这些路径 force-add，随后全树精确匹配 C6-final，没有改源码。对应 SOURCE_ASSEMBLY_FAILURE_V1、INDEX_REPAIR_V1、SOURCE_EXTRACTION_V2。
2. main 首次 cache export 辅助脚本把 Cargo.lock 尾部 `[[patch.unused]]` 表并入最后一个 package，误判 zune-jpeg 版本。保留失败，改为下一张 TOML 表即终止 package 解析；锁、crate 内容及 checksum 均未变。修正后才产出缺包归档。

一次只读 evidence-inventory 的 H 读取在 MCP 层超时，不是 Rust gate 的取消/超时/失败，也未触发 Rust 重跑。Linux normal gate 只有上述一个真实作业身份。原始构建 warning 与 1 项 slow 标记仍在日志，没有删掉或另跑来替换。

## 4. 结论边界

本轮闭合 **C6 精确最终源码的指定原生 Linux Agentd 门槛**，覆盖其实际文件 owner、取消、冷恢复、原签名素材跨进程加载及历史 ACK 与当前可用性的分离。没有修改旧 C6 冻结包。

这不是全仓、Windows、任意输入形式化证明或生产部署授权；不覆盖后续 C7.1/C7.2，不开放 g4、无限代恢复、跨机训练、全 Cell 安装或 foundation-model 能力。没有进行新的模型训练研究或性能对比。发布由 root 统一处理。
