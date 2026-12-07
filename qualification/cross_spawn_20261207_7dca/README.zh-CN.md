# cross-spawn 7.1.2：限定范围的依赖修复证据

本改动把根级 resolution 和 pnpm 锁文件中的 cross-spawn 从 7.0.6 固定到 7.1.2。实际安装图中 MCP SDK 的 stdio 传输、ESLint、execa 和 foreground-child 均解析到该版本。锁文件由仓库指定的 pnpm 10.34.5 生成；原 minimumReleaseAge、trustPolicy、blockExoticSubdeps、strictDepBuilds 和已有 allowBuilds 规则保持原字节。

这是针对依赖修复的功能证据，整体发布资格保持 **HOLD_NO_GO**。它不证明全项目 CI、原生 Windows 命令处理或端到端 PQ 已通过。

## 输入与来源

执行时 Git HEAD 为 `88e44e7f36ca1d2a4d345d7eb6a63bceb8392031`，package.json 和 pnpm-lock.yaml 为尚未提交的明确候选字节。精确 SHA-256 见 INPUTS.json；运行前后这四个配置输入均相同。提交后的树使用相同产品输入字节，不能据此把执行时间改写为提交后独立重跑。

上游资料：

- [GHSA-ghv9-86vm-4v8m](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)
- [GHSA-w3gc-668g-rf8f](https://github.com/advisories/GHSA-w3gc-668g-rf8f)
- [cross-spawn 7.1.2 发布说明](https://github.com/moxystudio/node-cross-spawn/releases/tag/v7.1.2)

  7.1.2 的登记发布时间和原始 registry 响应已归档。准备安装时发布年龄约 12,219 分钟，超过原有 10,080 分钟门槛。选择 7.1.2 包含后续修复及 Windows PATH 兼容性改动；这里没有伪称在 Windows 上进行了执行验证。

## 已执行的验证

| 验证                                       | 结果               | 范围                                                                           |
| ------------------------------------------ | ------------------ | ------------------------------------------------------------------------------ |
| 仓库指定 pnpm 的 lockfile-only 生成        | exit 0             | 生成两个候选文件，既有策略输入不变                                             |
| 正常 frozen install                        | exit 0，138.280 秒 | 使用原严格构建策略，包含原 SDK prepare/tsup；没有给该次安装传入 ignore-scripts |
| package.json、pnpm-lock.yaml Prettier 检查 | 通过               | 两个产品输入                                                                   |
| TypeScript SDK lint                        | 通过               | 既有 lint 命令                                                                 |
| SDK exec.test.ts                           | 14/14 通过         | 该套既有单测模拟 child_process，不等同真实 CLI 执行                            |
| 实际 MCP stdio 往返                        | 通过               | 已安装 SDK 调用实际 cross-spawn 7.1.2，启动不同 PID 的 Node 子进程             |
| pnpm why --recursive                       | 通过               | 保存实际安装依赖路径                                                           |

真实 MCP 检查覆盖 initialize、ping、tools/list、tools/call、关闭进程，以及空格、中文、引号、&、百分号和末尾反斜杠参数的字节一致往返。执行平台为 Darwin arm64，Node v25.9.0；实际 MCP stdio.js 与 cross-spawn 实现文件哈希已记录。检查器源码以原始 gzip 保存。

原生 Codex 二进制尚未在此隔离 checkout 中构建，所以没有运行需要该二进制的完整 SDK 集成套件或 MCP conformance 套件。已有 exec 单测中的 Windows PATH case 仍是模拟用例。

## 保留的工程失败与边界

第一次 checkout 的 read-tree 在 60 秒超时，runtime 报告 effect_unknown / exit 125，并明确 output_complete=false、output_durable=false。该尝试保留在 runtime-setup01.json 及原 stderr 中，不能重标为成功。只读核对进程已结束、索引不存在且空锁遗留后，第二次 checkout 使用明确的 GitHub 凭据通道和独立执行记录完成；这不是原未知结果的改写。

正常 frozen install 中，既有、已准许的 conformance Git 依赖在 prepare 内运行 npm install。日志包含 npm 不识别部分 pnpm 环境选项的告警。根 pnpm 策略未被放宽，但不能据此声称嵌套 npm 构建过程受完全相同的 pnpm 策略约束。该既有构建图边界需要另外治理。

没有全量升级其他依赖，也没有凭这个组件结果宣称依赖告警已全部闭合。ESLint 9.36.0 的版本未变；锁文件生成器仅增加其登记的 deprecation 元数据。

## 证据使用

RAW_MANIFEST.json 按原始字节及归档字节列出 SHA-256。raw/ 内文件为原始日志、收据、源脚本、依赖图和 registry 数据的无损压缩；既有 gzip 文件保留原容器。对于没有终态的尝试，以 runtime 的 unknown 状态为准。原始命令日志不是独立管理员签名，也不能代替合并后 CI。

The original repository just fmt recipe also completed with exit 0 after the evidence was written. Its changed-file scope selected no Rust/Python/Bazel inputs; Node formatting is covered by the separate Prettier check. The first evidence-packaging script was rejected by Python source decoding before execution; its failed runtime status and stderr are preserved in runtime-setup01.json. The subsequent ASCII transport retained the same Unicode document content and completed successfully.
