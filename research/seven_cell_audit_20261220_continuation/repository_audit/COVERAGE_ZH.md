# 固定 main 全文件内容与结构清点

固定提交：`9b849ab60cb26677831b3fcac409317093e9585e`。本轮在隔离对象库中取得该树全部 **12,636 个跟踪文件**，逐对象重新计算 Git blob identity 和 SHA-256；总内容 **176,525,286 字节**，12,416 个不同 blob。12,390 个文件可解码为 UTF-8，共 3,489,356 行。没有执行目标仓库程序。

这补齐了此前全目录/Cargo 清点与关键源码精读之外的全内容覆盖。它是逐文件内容核验及自动结构分析；不能据此声称人工逐行审阅 349 万行，也不替代编译、测试或部署路径验收。

## 语法与结构范围

| 语言/格式 | 文件数 | 本解析器直接通过 | 需分类的条目 |
|---|---:|---:|---:|
| Rust | 6,918 | 6,915 | 3 |
| Python | 533 | 533 | 0 |
| TOML | 272 | 272 | 0 |
| JSON 后缀文件 | 859 | 855 | 4 |

Rust 使用 `tree-sitter 0.27.0` 和 `tree-sitter-rust 0.24.2`；Python/TOML/JSON 使用本轮 Python 3.12 标准库。Rust 树中登记 93,413 个 function item、13,450 个 impl item，以及目标 owner/cell/encoder 名称相关的 129 个 call-expression 位置。宏内部 token、生成代码、类型解析、别名解析和实际 cfg 组合不在这个解析器的能力范围内。声明、属性、祖先模块与原始文本命中一并保留，后续人工审阅据此追踪真实产品入口。

全部 49 个 `codex-rs/hepta-*` crate 另保留了完整 1,817 文件内容副本与 pin，其中 1,535 个 Rust 源文件。主线 cell 更新接口、owner、共享 encoder 与 CLI 的调用审阅以这些实际字节为基础。

## 七个语法提示的实际含义

1. `.devcontainer/devcontainer.json`、`.vscode/extensions.json`、`.vscode/settings.json` 使用注释或尾逗号，属于编辑器配置中的 JSONC 风格；严格 JSON 解析提示不能当成产品程序错误。
2. `codex-rs/app-server/src/main.rs` 与 `codex-rs/utils/pty/src/process.rs` 的提示均位于带 `#[cfg(...)]` 属性的解构 pattern 字段。本 Rust grammar 在该位置产生 ERROR 节点。保留原始记录，未把它说成 Rust 编译器已经拒绝这些文件。
3. 第三方 Starlark 的 `src/values/traits.rs` 提示位于带默认值的 associated type。该项也需要由相应工具链判断，本轮没有编译第三方 crate。
4. `tools/hcsn/native_financial_r20_20261101/development01/SUMMARY.json` 确实在一个值的位置截断；同目录的 `SERIALIZATION_FAILURE.json` 明确保存 `numpy.bool_` 无法序列化的失败说明以及原始数据保留信息。同一研究目录另有 development02 和 confirmation_01 的有效 JSON 汇总。该文件是保留的历史失败工件，不应删掉或伪造一个通过结果来让清点全绿。

因此，本轮没有从这些七条提示推出新的普遍构建故障。原始 `SYNTAX_FINDINGS.json` 保留未经重写的解析结果。HIA product 隔离 feature 的 `borrowed` cfg 遗漏是另一项独立的静态条件编译发现，见 `../hia_branch_audit/`。

## 可复查工件

`SUMMARY.json` 固定本次执行的输入树、脚本、版本、计数和三个完整输出文件的 SHA-256：

- `FILES.json`：12,636 个路径、模式、Git blob、内容 SHA、大小、UTF-8/行数。
- `SYNTAX.json`：全部受支持后缀的解析结果。
- `RUST_STRUCTURE.json`：所有 Rust 文件的声明、目标调用、标识符和原始文本命中。

较大的完整输出随本轮私有证据包交付。当前目录保留清点程序、摘要和七项提示；完整源字节仍可按固定 Git 提交重新取得。源代码取证采用的 Git/SHA 校验仅用于确认内容一致性。

复核命令（需要该固定提交的全部对象已在本地）：

```bash
python -m pip install tree-sitter==0.27.0 tree-sitter-rust==0.24.2
python -B census.py --git-dir /absolute/repository/.git \
  --head 9b849ab60cb26677831b3fcac409317093e9585e \
  --output /absolute/new-census-output
```

程序要求全长提交和新的输出目录，并在所有对象可读后进行逐内容校验。每次运行的墙钟会不同；源码 identity、文件清单和结构输出应按冻结版本核对。此程序不会改写仓库文件、分支、旧失败记录或访问控制。
