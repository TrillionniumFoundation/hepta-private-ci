# PR #8832 的 CI 修复与实际记录

提交：`bc62a1d7376b93ce5dc3c38b3b90bc08c48405ef`，父提交 `33253e4cf8b514ec2971be195dee1586e09a8f14`。3 个文件，实际新增 61 行、删除 18 行，共 79 行变更。

## 修复

- `scripts/format.py` 统一全量与范围格式化的 Starlark 文件分类，排除 `.json` 记录；原 BUILD、WORKSPACE、MODULE、`.bzl` 和 `.sky` 选择规则保留。
- `scripts/test_hepta_format_scope.py` 加入全量/范围、检查/修正路径的 JSON 记录回归。
- `codex-rs/hepta-ndu/src/preference_artifact.rs` 仅将注释 `Implementors` 改为 `Implementers`。

## 实际验证

原执行的 10 个子命令全部返回 0，其中 34 项 Python 测试通过、`just fmt` 通过、`git diff --check` 通过。最终源码核对脚本把已经计划的文档修改误列入“55 个文件不变”的要求，因此原 H 退出 1；该原件完整保留。

后继只读核对没有重新测试、编译、格式化或修改源码。它完整读取 57 个文件两次，确认 54 个不变，3 个修复文件与测试时字节完全相同；H 返回 0，双流完整持久且到 EOF。随后 GitHub 全文读回和实际 diff 核对通过，使用预期父提交更新原分支。

新提交的 Codespell 已实际 success（job `161895859812`）；这不是整套 CI 已通过的声明。原 `cargo-deny` 日志读取失败，原因尚未判定，新 CI 保持正常运行，未放宽规则。

`.archive.json` 的 `content` 字段是原 UTF-8 全文；其 bytes/SHA256 针对解码后的原文。大的请求原件通过 immutable blob 指针保留，避免重复存放源码。
