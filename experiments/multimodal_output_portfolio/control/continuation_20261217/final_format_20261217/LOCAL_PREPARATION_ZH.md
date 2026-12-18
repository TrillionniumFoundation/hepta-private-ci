# 当前研究快照的本地 just fmt 准备审计

## 结论

可使用官方支持的 Python wheel 安装真实 just 1.51.0，再执行仓库原有 recipe；当前无需为此先安装完整 Rust 工具链。

本次固定 head 为 `2a87510a5a0fbe498da69c8d0973f5946f5bacfe`，基线为 `c48dc9df0021443679094df8d0fbedfa1fdf134e`。使用给定 CA 的完整本地 `git diff-tree` 已真实成功，得到 **537 个变更路径**：536 个在 experiments/ 下，另一个是 .github/workflows/ndu-tt-actual-q-native.yml。按当前 format.py 的实际归属，这 537 个路径没有 formatter-owned 输入。GitHub compare 仅返回的前 300 个路径未被用作完整性证明。

这支持“固定变更范围预期为 scoped no-op”，不等于已经运行 just fmt，也不等于所有研究 Python、Markdown、JSON、YAML 均已格式检查。

## 原 recipe 与工具归属

已全文读取 AGENTS.md、justfile、scripts/just-shell.py、scripts/format.py 及相关配置。justfile 设工作目录 codex-rs，fmt 将参数通过真实 scripts/just-shell.py 交给 ../scripts/format.py。Unix shell 将 recipe 的 {args} 转为 "$@"，故 --base 参数沿原路径传递。

| format.py 选中的输入 | 实际工具 |
| --- | --- |
| 根 justfile | just --unstable --fmt |
| Rust .rs 或触发范围的 rustfmt 配置 | rustfmt，按 Cargo manifest 确定 edition |
| BUILD / WORKSPACE / MODULE.bazel 与 Starlark | dotslash tools/buildifier |
| sdk/python 下 .py / .pyi | 该项目冻结 uv 环境中的 Ruff check 与 format |
| scripts 或 .github 下 .py / .pyi | scripts 项目冻结 uv 环境中的 Ruff format |
| experiments 下 Python、研究 MD/JSON、workflow YAML | 当前 recipe 没有对应 formatter 分组 |

--base 同时包含该基线后的已提交差异及当前 staged/unstaged/untracked 文件。配置变化可能扩展归属子树，不能只按文件扩展名忽略配置。

当前 Python 3.12.16 可用 tomllib 读取 Rust edition；只有真正选中了 Rust 输入才需要 rustfmt。--all 会引入全仓 Cargo/Bazel/Python 等格式依赖，非本任务最小路径。codex-rs/rust-toolchain.toml 声明 1.96.0；scripts/uv.lock 实际固定 Ruff 0.15.13。两者本次均不需要安装。

## 已观察到的本地前提

- Python 3.12.16、uv 0.13.15、git 2.56.1、curl、tar、xz 已存在；just/cargo/rustfmt/rustc 未找到。
- /tmp 观察时可用 4,629,636 KiB；workspace 仅 7,664 KiB。新增工具应放独立 /tmp 目录。
- /tmp/hepta-ndu-recovery-20261218 最初只有 .git，尚未物化工作树；不能直接从该状态取得有意义的格式结果。
- 原 clone session 62009 已不能读取，返回 Unknown process id；未猜测原 clone 的退出或 stderr。
- 未带给定 CA 的初次 base 读取发生 TLS 证书错误；随后带 CA 的完整 Git 元数据差异读取实际 exit 0，base 与树对象已可读取。没有关闭 TLS 校验。
- 本审计没有安装或执行任何 formatter，没有执行测试，没有 H 调用或 ref 写入。

## 正规 just 安装候选（交 root 执行）

官方 tag 1.51.0 README 的安装节明确列出 uv tool install rust-just。以下 wheel 是官方 PyPI 项目该版本 Linux glibc 2.17+ x86-64 文件；元数据已通过正常 TLS 读取，文件本身尚未下载：

- 文件：rust_just-1.51.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
- bytes：2,093,583
- SHA-256：71fdbd29ad68d67d0ee885ed0eb74f0e906f3e89601b860f69d88bdd4454a869
- requires_python：>=3.7；requires_dist：null
- URL：https://files.pythonhosted.org/packages/9c/96/ae3eca10e3ab476a372279df61c09c9968b540ea2adbffe74078d939710d/rust_just-1.51.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl

根代理可在新建的 /tmp/hepta-local-just-20261218-v1 中保存该 wheel，核完整 SHA 后使用本地 wheel 安装。下面仅为审阅命令，未执行：

```bash
mkdir -p /tmp/hepta-local-just-20261218-v1/bin
mkdir -p /tmp/hepta-local-just-20261218-v1/cache
mkdir -p /tmp/hepta-local-just-20261218-v1/tmp
curl --fail --location --max-redirs 5 --max-time 60 --retry 0 \
  --cacert /opt/codex/browser-runtime/acs-proxy-ca-bundle.pem \
  --output /tmp/hepta-local-just-20261218-v1/rust_just-1.51.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl \
  https://files.pythonhosted.org/packages/9c/96/ae3eca10e3ab476a372279df61c09c9968b540ea2adbffe74078d939710d/rust_just-1.51.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
```

完整 SHA 与上列值相符后，执行普通 uv wheel 安装；此命令不构建源码、不下载新的 Python、不读取新的索引：

```bash
timeout --kill-after=2s 120s env \
  SSL_CERT_FILE=/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem \
  UV_TOOL_DIR=/tmp/hepta-local-just-20261218-v1/tools \
  UV_TOOL_BIN_DIR=/tmp/hepta-local-just-20261218-v1/bin \
  UV_CACHE_DIR=/tmp/hepta-local-just-20261218-v1/cache \
  TMPDIR=/tmp/hepta-local-just-20261218-v1/tmp \
  /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/uv \
  tool install --no-index --no-config --no-build \
  --python /opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 \
  --no-managed-python --no-python-downloads \
  /tmp/hepta-local-just-20261218-v1/rust_just-1.51.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
```

UV_TOOL_DIR / UV_TOOL_BIN_DIR / UV_CACHE_DIR 和 SSL_CERT_FILE 均是官方支持的配置；未重定义 HOME，也未替代原 just recipe。--no-index 仍允许明确给定的本地 wheel，且该发行版没有声明依赖。正常安装成功与磁盘实际使用量应由 root 的真实返回决定。

另一个已核正规发行源是 casey/just 的 1.51.0 Linux musl 归档，2,257,502 bytes，SHA-256 c8f085ca3e885723c341d06243fc291b5abfdc8bbe3b2c076b117de490387b59；无需同时下载两条路线。

## 实际格式门的前置与记录

root 应先在独立、正确物化且 index 与固定 HEAD 对应的正常 checkout 上工作，保留已有未追踪文件，不 reset 原任务目录。必须有 justfile、scripts/just-shell.py、scripts/format.py、codex-rs 工作目录及需要处理的实际路径；不能借缺失的工作树让 format.py 的“仅保留现有文件”过滤静默跳过输入。

安装成功后先记录真实 just --version。然后从该 checkout 调用：

```bash
env PATH=/tmp/hepta-local-just-20261218-v1/bin:"$PATH" \
  SSL_CERT_FILE=/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem \
  GIT_SSL_CAINFO=/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem \
  /tmp/hepta-local-just-20261218-v1/bin/just \
  fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e
```

保留实际 argv、HEAD、基线、完整 stdout/stderr、exit 和执行前后 Git 文件变化。若 HEAD 已前进或有额外本地文件，须先重新确定范围，不沿用本次零归属结论。固定快照上真实输出预计是原 formatter 的 no changed files 提示；这只闭合既有 scoped 命令的执行事实，不应写成 full-repository 或研究实验 Python 格式全覆盖。

## 证据身份

机器记录：fdfc816ef47a55c77123a1f93f15ce8122005cd0。其含全部 source pins、真实完整 diff 计数、工具和空间观察及未执行状态。

- AGENTS.md：faa57cc0db48123e1011f1eb47692cd3bbbcfc3a
- justfile：a215a76cf407ace9715bca39c20497014e7dd4dc
- scripts/just-shell.py：bb2db6ebc4312a301ee39d2793fde16289d046d8
- scripts/format.py：4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb
- codex-rs/rust-toolchain.toml：917d2492264a35bc9c0feaef41878d8825870866
- scripts/pyproject.toml：4340b6b78e83971e0032a7c90852f02791d3acbf
- scripts/uv.lock：6c0c3bd0810badf5f901317b61d642d1dc84e026

公开来源：[just 官方安装说明](https://github.com/casey/just/blob/1.51.0/README.md)、[固定 PyPI 版本](https://pypi.org/project/rust-just/1.51.0/)、[uv 环境变量](https://docs.astral.sh/uv/reference/environment/)。公开文档只支持安装/配置结论，仓库路径归属来自上述私有仓库原源。
