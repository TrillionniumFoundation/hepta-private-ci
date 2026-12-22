# 依赖维护：Root 独立安装与证据复核

本轮将已资格验收的依赖维护安装到真实 C3/C4/C5 发布父提交 `249acc029a2519d4f7a28aeeea83adc916b5efea`。五个旧文件逐字等于原资格包的 before；41 条 C345 代码变化保持不变。另一个独立组合工作区得到的 codex 树为 `8006f2bae3ad16ccbaa6396b8f65db856a09c2d4`，安装器还将逐字重建并比较该树。

## 实际变化

- `codex-rs/Cargo.toml`：唯一 manifest 变化为 gix 0.83.0 → 0.90.0，原 `default-features = false` 和 `sha1` feature 保留。使用已发布依赖，不研究或改写密码算法。
- `codex-rs/Cargo.lock`：更新对应依赖图，保留 C1 的 Agentd `tracing-subscriber` 测试依赖边与既有 `os_pipe 1.2.3`。
- `MODULE.bazel.lock`：只更新 `@@rules_rs+//rs:extensions.bzl%crate` facts，47 个新增、59 个删除，共有键原字未变，其余 JSON 值均未变。
- `package.json` / `pnpm-lock.yaml`：semver override 与解析结果到 7.8.6；没有其他 package.json 值变化。

原 GitHub 快照中两个当前 manifest 告警是 semver #182 与 gix #181；另 31 个告警位于历史 upstream uv 锁文件，本轮未改。研究分支的提交不等于默认分支已更新，也不等于平台已关闭任何告警。

## 正常门槛与真实边界

| 工作 | 原持久 job | 原结果与范围 |
|---|---|---|
| git-utils 正常测试 | `1a29c5745c0-d253-8210` | 40 PASS、1 默认跳过 helper；22 个源码输入前后一致，201.087717958 秒 wall |
| YAML wrapper 正常测试 | `1a29c7a67bb-d253-85e9` | 6 PASS、0 skipped；实际编译 base64 0.23.1，630 个源码输入前后一致，9.931263334 秒 wall |
| scoped fix | `1a29c5ee02c-d253-82f7` | exit 0，源码未变 |
| pnpm frozen lock | `1a29c43383a-d253-8072` | exit 0；锁文件检查，不是 JavaScript 功能测试 |
| 最终 C1 合并图 Bazel lock update | `1a29c6f5790-d253-84d7` | exit 0；239 个输入核验，实际 Cargo.lock 与最终交付一致 |
| 最终 fmt | `1a29c6febe7-d253-84f0` | exit 0，无适用源码改动 |

40 项 git-utils 门槛先于 C1 测试依赖边最终组合；最终组合的 Bazel 检查绑定了该边。YAML 六项是已有 wrapper 测试，不覆盖 vendor 全部序列化行为或所有下游。原门槛使用 Mac；未声称原生 Windows 或 Linux 已通过。本次 Root 复核没有增加任何功能测试运行，也没有把嵌套时间重复累加。

13 个同版本包的解析依赖边不是全部由 gix 单独决定：12 个是 cfg(windows) 的 windows-sys，另一个是 serde-saphyr 2.0 的可选但默认开启 serialize 所用 base64 0.21.7 → 0.23.1。逐项读取实际 vendor manifest 的范围、别名和 feature，所有解析版本均在原允许范围内。范围合法不能替代平台执行；因此补充了唯一实际直接 wrapper 的六项测试，并明确保留 Windows 和其他消费者的验证边界。

## 原失败与 Root 新定位

原包保留最初在线更新内部超时、缺 faster-hex 2.1 的测试编译失败、locked fetch 内部超时、manifest 别名提取器首版不足及两次封包失败。它们没有被删除，也没有计作成功用例。

Root 本轮补充定位最初在线更新的实际 job 为 `1a29c3ccd60-d253-7fe2`，权威 exit 1、`timed_out=false`、`cancelled=false`，stderr 记录内部 480 秒限时。原报告写的是当时尚未定位该 ID，原文保持不变，本段记录后续事实。内部命令限时不等于运行器取消。locked fetch 的内部 420 秒错误同理。

## 独立字节、代码与退出复核

Root 检查器 `check_dependency_maintenance_v1.py`，SHA-256 `9f4942cfcc9f790d1d9dd6c5f0b05afc2ed86be2a3e3a325129a04ddb35df892`，持久 job `1a29c8d60c2-d253-87d3` 权威 exit 0，未取消、未超时。

检查器独立完成：154 个归档成员与磁盘/manifest 一致；五个 before/after 的长度、SHA-256 与 Git blob 一致；对固定父提交做独立 `git apply --check` 和实际 apply，得到完全相同的五个 after；239 个依赖输入、24 个已测试消费者源码、630 个 YAML 输入逐字核对；13 份 manifest 约束片段逐字存在；完整 gate.log 的 PASS 集、默认 skip 摘要、源码前后身份和原运行器退出一并核实。测试包没有 JUnit，本次不声称存在未保存的 JUnit。

`ROOT_DEPENDENCY_CHECK.json` 的 SHA-256 为 `2ba940852e2f7d594abcc3b293975de032b2dd8342eeac112412a568aed7c28e`。原完整归档 1,387,227 字节，SHA-256 `b9eaf64127b62b2eb3d580833a881ad10b80c2901318ab8704d5b076edb3e364`；154 个成员原样交付。原失败和原门槛均可沿 [资格账本](../package/QUALIFICATION_LEDGER.json)、[原始报告](../package/README.md) 与 [独立检查](ROOT_DEPENDENCY_CHECK.json) 回溯。

上述结果完成这一明确范围的已发布依赖维护，不提供对所有平台、所有应用、PoUW 有效性或模型质量的额外结论。
