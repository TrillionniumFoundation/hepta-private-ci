# 两次 scoped just fmt 的原始执行证据

本目录只归档两个独立源码点的实际格式化调用，不修改这两个源码点，也不增加测试或科学执行。

| 范围 | 固定源码 | --base | 实际格式化作业 | 结果 |
|---|---|---|---|---|
| ParameterFlow 原输入修复 | b0d0a40e65fd3ad8640fbdf51b5cc0b180e2e45b | b33629dd4317cc12ca359cb4fa611385dc905b7d | 1a2ca00cb54-13a23-654 | exit 0；7 个物化文件前后相同；空补丁 |
| 联合编辑干扰理论 | b94a353a6793da001234ee33af719f4bf27eb0ca | 05f447ce97dd80c04e65daa54cbeed2ea39ef860 | 1a2ca0767d1-13a23-702 | exit 0；17 个物化文件前后相同；空补丁 |

两次均使用 ROG 实际 /home/qian-qi/.cargo/bin/just（1.58.0）及各固定 Git 树的原 justfile、scripts/just-shell.py、scripts/format.py。formatter blob 是 4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb。两个独立 detached sparse worktree 都经过固定 HEAD、base、完整变化路径、实际物化文件 Git blob 核验；原 checkout HEAD 始终为 dd0d046de9ec30a6dbf89d0e2887c33fd618ef69。

## 结论边界

原 formatter 没有为 tools/hcsn 或 research 路径分配 formatter owner，两次实际 stdout 都是：

```text
No changed files need formatting. Use --all for a full repository check.
```

这是要求的原 just fmt --base 步骤完成，不是 Ruff/Python 风格检查通过，也不是 Rust 编译、科学资格或质量实验。没有使用 --all，没有安装依赖，没有重跑原 6 项或 9 项测试，格式化后没有重测。

## 原始记录

- parameter_flow_original_evidence.zip：56 个原文件，包含首次准备失败、正常物化修正、实际 fmt 和所有命令 stdout/stderr。
- joint_edit_original_evidence.zip：108 个原文件，包含独立 fetch、17 个源文件物化、实际 fmt 和所有命令 stdout/stderr。
- PARAMETER_FLOW_INDEX.json、JOINT_EDIT_INDEX.json：逐文件原始名字、字节数、SHA256 与 Git blob；完整 ZIP 为这些原件的运输容器。
- ARCHIVES.json：ROG 原始 ZIP 生成回执。
- RUNTIME_RECORDS.json：原 H 请求、launch、逐段 stdout/stderr 与权威终态。eof 不单独作为完成证据；实际 jobs 均以 terminal publication/output_complete/output_durable 联合检查。
- LOCAL_VERIFICATION.json：下载后 ZIP CRC、唯一成员名、164 个原件的长度/SHA256/Git blob、fmt 原 argv/exit/stdout/stderr、源码前后和空补丁的独立 stdlib 读取核验。
- parameter_flow/ 与 joint_edit/ 内的 JSON/日志是从 ZIP 逐字节取出的便于审阅副本；原 JSON 不重序列化。

ParameterFlow 首次准备作业 1a2c9fea52a-13a23-627 的 exit 2 保留在原 SETUP.json。原因是 worktree add --no-checkout 后索引仍空，尚未物化 AGENTS.md；该次 format_executed=false。后继实际检查索引为 0、未跟踪文件为空后，在自己的独立 worktree 用原 git read-tree -mu HEAD 正常物化并验证，随后仅调用一次 fmt。此准备修正没有改源码，没有覆盖原失败记录。

本归档采用已有 Git 项目研究目录，不另行创建或重启 CI、科学任务或未知作业。
