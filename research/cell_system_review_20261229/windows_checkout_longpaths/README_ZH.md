# Windows 首次 checkout 的长路径配置修复

## 结论和精确范围

基线固定为 `31755cf02e0c2bc1097882bb0598ee1f863d1c83`。本轮按该提交列举并读取全部 **74 个 workflow YAML，解析 186 个 job**，识别出 **17 个能够在 Windows 上执行 checkout 的 job，分布于 11 个文件**。增量为 85 行，全部是同一段首次 checkout 前配置；精确原 blob、最终 blob 和 SHA-256 在 [CHANGE_MANIFEST.json](CHANGE_MANIFEST.json)。

本轮已完成 Linux 上的静态结构、字节范围和 Bash 语法检查，并取得另一代理对完整 patch/manifest 的只读复核。本轮没有 Windows 本机或修后 Windows CI 执行记录，不能据此声明 Windows 全套测试已恢复通过。

## 原始失败证据

[checkout_job_162865527292.log](checkout_job_162865527292.log) 来自 GitHub 连接器对 job `162865527292` 的真实 decoded log 返回值。本文件将返回字符串直接编码为 UTF-8，保留原 CRLF；24599 字节，SHA-256 `8045af2cbf5a2c00a1915c80c4ea1b8860101eafe6db7c0b94225df6a164b2be`。它不是下载 ZIP 的原始压缩字节，也不是此前由 apply_patch 写出的换行规范化副本。

日志记录的是 PR `8841` 的 `refs/pull/8841/merge`，实际 fetch/checkout 目标为 `b01062608996e39350430b7e77e9ce899f8b59a6`。取出 research/NDU 内嵌 science_repo 的若干长路径时报 `Filename too long`，随后 Git checkout 以 128 退出。不能将 PR head 身份与这次实际合并候选 checkout 身份混为一谈。逐行提取和错误计数见 [FAILURE_EVIDENCE.json](FAILURE_EVIDENCE.json)。

## 修改

每个适用 job 的首个 checkout 前加入：

```yaml
- name: Enable long paths for Windows checkout
  if: runner.os == 'Windows'
  shell: bash
  working-directory: ${{ runner.temp }}
  run: git config --global core.longpaths true
```

Git for Windows 的官方说明将 `core.longpaths=true` 作为其内建 Git 命令处理长路径的选择项；它并不保证所有外围程序支持同样的路径。因此修复范围是这次 checkout 前的 Git 配置，不是所有 Windows 工具的长路径证明。[官方说明](https://gitforwindows.org/git-cannot-create-a-file-or-directory-with-a-long-path.html)

现有 checkout action 固定在 `de0fac2e4500dabe0009e67214ff5f5447ce83dd`。实际读取其 `src/git-auth-helper.ts`，确认临时 HOME 建立时先复制原用户 `.gitconfig`，然后才把 Git 子进程 HOME 指向临时目录；这使此前写入的 global 配置能进入 checkout 使用的配置。[固定实现](https://github.com/actions/checkout/blob/de0fac2e4500dabe0009e67214ff5f5447ce83dd/src/git-auth-helper.ts#L85-L125)

`working-directory` 必须显式设置：这 17 个 job 中有 7 个继承 `codex-rs` 作为 run 默认目录，而首次 checkout 前不能依赖该子目录已经存在。新增步骤使用已经存在的 `runner.temp`，不依赖仓库文件或 checkout 后才能加载的本地 composite action。使用 Bash 与这些既有 Windows job 后续使用 Bash 的要求一致；不引入额外 shell 安装。

命令只在 Windows 分支执行，使用 runner 用户级 Git 配置，没有使用系统级配置或 Windows 注册表。后续真实 CI 执行时会修改该 runner 用户的 global 配置；自托管用户可能保留此设置。本轮静态核验没有在任何主机执行这条配置命令。

| Workflow | 涉及 job |
|---|---|
| bazel.yml | test-windows-shard、test-windows-native-main、clippy、verify-release-build |
| hepta-lane-d-semantic-conformance.yml | rust-package-contract |
| hepta-vnext-qualification.yml | portable-product |
| hepta-windows-scope-lane-wal.yml | windows-crash-tail |
| repo-checks.yml | native-paths |
| rust-ci-full-nextest-platform.yml | archive、shard |
| rust-ci-full.yml | argument_comment_lint_prebuilt、lint_build |
| rust-release-argument-comment-lint.yml | build |
| rust-release-windows.yml | build-windows-binaries、build-windows |
| rusty-v8-release.yml | build-windows-source |
| v8-canary.yml | build-windows-source |

两个 reusable nextest job 根据调用方输入选择 runner，已包含在修复中。仅名字或目标平台包含 Windows、实际运行于 Ubuntu 的 job 没有因此加入配置步骤。

## 实际验证与边界

[STATIC_VALIDATION.json](STATIC_VALIDATION.json) 是最终静态核验实际输出，运行环境为 Linux、Python 3.12.16、PyYAML 6.0.3。核验逐项比较完整 YAML，删除新增步骤之后必须与原结构全等；逐字节删除新增块之后也必须与原文件完全一致。未选中的 workflow/job 保持原字节/结构。由原 runner/matrix/input 配置独立识别的 Windows checkout 集合，必须恰好等于 17 个选中 job。

这些对照保留全部原 checkout ref、with、固定 action SHA、凭据设置、矩阵、过滤条件、权限、超时、测试命令和原步骤顺序。新增配置位于索引 0，原首次 checkout 位于索引 1。Bash 语法检查返回 0。Git no-index 差异检查返回 1 且没有任何空白错误诊断；记录保留此真实退出码。

最初静态核验脚本错误地要求 no-index 比较返回 0，因此在所有结构断言通过后报告失败。修正的是核验脚本对正常差异退出码的解释，workflow 补丁没有再改。初版核验源码和失败说明保留于 `history/`，没有把该失败改写为成功。最终检查同时要求比较返回 1、stdout/stderr 均空。

[STATIC_REPRODUCER.zip](STATIC_REPRODUCER.zip) 包含固定的 base/source 配置和核验器/输入清单。将它解压到独立临时目录后运行 `python3 review/verify_scope.py`，会生成新的静态输出；需要 Python、PyYAML、Git 和 Bash。该重现仍是静态检查，不模拟或替代真实 Windows checkout。

相关 AGENTS 只读核对：根 `AGENTS.md` 与之前 db722 版本相同；固定提交的 `.github/` 与 `.github/workflows/` 列表中没有更近的 AGENTS.md。本轮也读取了 workflows README，保留其精确 source-head/merge checkout 和测试分工。

后续由 root 将精确 blobs 集成并更新分支，让原有 Windows CI 正常执行，核验 checkout 是否越过原失败点。任何后续构建或测试失败需按其新日志处理；本记录不预先将其标为闭合。
