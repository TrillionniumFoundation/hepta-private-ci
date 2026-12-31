# HCSN 集成 CI 修复：文件类型与 Windows checkout

固定失败来源是集成提交 `a49a7fb0eb60f6136ce5cc98af21b37997a9d824`。
本阶段只修复实际日志揭示的两项工程问题，科学源码、冻结结果、
效应阈值及原有 CI 必须通过的条件保持原值。

## 文件类型判定

`repo-checks / build-test` 作业 `163395076140` 把研究证据中的
`BUILD.json`、`BUILD.stdout.log` 交给了 Buildifier。它们不是 Starlark。
`scripts/format.py` 的全仓入口与变更范围入口现在共用一个判定函数：
保留原有 BUILD、WORKSPACE、MODULE.bazel、bzl、sky 及模板规则，
排除 JSON、JSONL、log 及其 gzip 数据后缀。没有排除 research 目录。

新增回归通过实际命令参数核对：两条入口选择同一组合法源码，
证据文件不进入 Buildifier，纯证据变更不启动该格式器。
本地运行 `python -m unittest scripts.test_format_starlark_scope scripts.test_hepta_format_scope`：34 项通过；`ruff format` 检查两份
改动 Python 文件无需重写。最先额外尝试的 `test_format_rustfmt`
在 setup 阶段因本环境无 rustfmt 而报错，未把它记为通过。
本地材料通过 GitHub 文件接口还原，缺少完整 .git；已安装固定
just 1.51.0 并尝试 `just fmt`，它无法判定 Git 变更范围。
本地明确执行的拥有者格式器是锁定 scripts 项目的 Ruff；全仓
`just fmt-check` 继续由真实 checkout 的 hosted CI 执行。

## Windows 长路径

`repo-checks / Native Hepta paths` 的 Windows 作业 `163395076272`
及 Windows Bazel/WAL 作业在 checkout 阶段出现 Filename too long。
三个工作流的八处 checkout 前加入仅在 Windows 执行的
`git config --global core.longpaths true`，从 runner.temp 执行，
因此不依赖尚未创建的源码目录。原始 action pin、checkout ref、
测试矩阵、测试命令、超时与失败条件未变。

机械检查把新增前置步骤移除后，三个工作流的 YAML 对象与原值
完全相同；随后 repo-checks 单独增加格式器回归运行步骤。
Windows 实际 checkout 和后续测试仍以新提交的 hosted CI 为准。

Git for Windows 的官方长路径说明支持此配置。
本仓固定的 actions/checkout 提交
`de0fac2e4500dabe0009e67214ff5f5447ce83dd` 的
`src/git-auth-helper.ts` 会将原全局 gitconfig 复制到临时 HOME，
因此这一设置不会因 checkout 的临时 HOME 丢失。

## 证据链接

- [失败集成提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a49a7fb0eb60f6136ce5cc98af21b37997a9d824)
- [格式器失败作业](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52787275902/job/163395076140)
- [Windows 路径失败作业](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52787275902/job/163395076272)
- [Git for Windows 长路径说明](https://gitforwindows.org/git-cannot-create-a-file-or-directory-with-a-long-path.html)
- [固定 checkout 全局配置处理](https://github.com/actions/checkout/blob/de0fac2e4500dabe0009e67214ff5f5447ce83dd/src/git-auth-helper.ts)

## 仍在推进

Codespell 的数学符号、归档第三方文本和编码数据需精确分类；
scoped Rust CI 的 V8 archive 与 feature 一致性仍需修复；
cargo-deny 的实际失败日志暂未通过连接器成功返回，RustSec
前置检查已经通过，不能将日志不可读解释为依赖门通过。
