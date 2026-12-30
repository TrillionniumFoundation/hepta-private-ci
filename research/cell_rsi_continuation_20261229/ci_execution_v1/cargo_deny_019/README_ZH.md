# cargo-deny 固定版本与隔离复现

**官方固定 action 使用 cargo-deny 0.19.0；原 CI 的具体失败原因仍未知。本地精确参数复现达到 570 秒预算后被终止，两个原始诊断流为空。**

## 版本与参数

直接读取固定提交的 [Dockerfile](https://github.com/EmbarkStudios/cargo-deny-action/blob/82eb9f621fbc699dd0918f3ea06864c14cc84246/Dockerfile)、[action.yml](https://github.com/EmbarkStudios/cargo-deny-action/blob/82eb9f621fbc699dd0918f3ea06864c14cc84246/action.yml) 和 [entrypoint.sh](https://github.com/EmbarkStudios/cargo-deny-action/blob/82eb9f621fbc699dd0918f3ea06864c14cc84246/entrypoint.sh)。结合原提交工作流，最终 argv 为：

```text
cargo-deny --log-level warn --manifest-path ./codex-rs/Cargo.toml --all-features check
```

Docker action 在仓库根目录运行，使用 Rust 1.96.0，开启彩色输出，Git CLI fetch 默认为 false。该版本由 Dockerfile 直接给出，未以另一个诊断工作流的版本代替核实。

官方 musl release 压缩包 8,265,108 字节，SHA256 `0e8c2aa59128612c90d9e09c02204e912f29a5b8d9a64671b94608cbe09e064f`，与 [官方 release](https://github.com/EmbarkStudios/cargo-deny/releases/tag/0.19.0) 的当前资产 digest 相同。安装后的程序输出 `cargo-deny 0.19.0`，程序 SHA256 `06f9d1a0ba92b201bff1215b6dc24e669b212c151ecd52cae5d38aab73931d3c`。官方 action 自身没有校验资产 digest，因此没有声称取得原 GitHub 作业当时使用的二进制字节证据。

## 输入身份与隔离

已测 source、当前 publication_v2 和隔离副本的 Cargo.lock、工作区 Cargo.toml、deny.toml、toolchain 配置一致。220 份 Cargo.toml 逐个与原 CI 提交 `d81470eeff49325566d80e3533b829ec1c4b06c6` 的 Git blob 相同，没有额外 Cargo.toml。Cargo.lock SHA256 为 `7fb40fdd6a468b3fde0dd359b1740ffa945fcc8f2f5149e045102ed8cae2119a`；deny.toml 为 `5ca53961a7d44e05471a34ccb62b260e2f304724e9631e039966d4312825c91a`。

检查在专有目录的只读源码副本上运行，使用独立复制的 Cargo 缓存及本机已有 Rust 1.96.0；没有修改全局配置。执行后重新核对原已测源码与隔离副本各 10,586 个文件，字节均不变。完整 Rust 实现包含本轮已测试改动，原 CI 身份匹配只针对依赖清单及策略；不能把 receipt 的简写字段解读为全部 Rust 源与旧 CI 提交相同。

## 实际结果

唯一一次 online 检查运行 570.269 秒，守卫发出 SIGTERM，cargo-deny 的实际退出码为 -15。外层执行记录程序退出 0，只代表成功保存证据，不是依赖检查通过。stdout/stderr 均为零字节，其 SHA256 都是 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`。

执行限制为两个 CPU 的共同亲和性、nice 15、继承的单进程地址空间上限 4 GiB，所有单步不超过 600 秒。专有目录观测峰值 2,770,300,928 字节。检查结束后，保留的 advisory 数据目录没有可解析的 HEAD，Git 返回 128；因此未得到可复核的完整 advisory 快照。这是本地数据获取/执行未完成的具体边界，不能据此推断原 GitHub 作业的原因。

本轮没有新增政策豁免、没有改锁文件、没有追加 offline 或变更参数的检查。未把任何未完成检查报告为通过。原 CI 首因仍需该作业的原始诊断或后续可完成的受控执行证据。

## 格式检查边界

`SCOPED_FORMATTER_BOUNDARY.json` 记录了独立源码比较：Rust 全量、逐文件和变更范围三个函数在 Bazel 分类补丁前后 AST 相同。变更范围模式包含全部变更的 `.rs`，无 Cargo owner 时使用独立 Rust 默认配置；全量模式在 codex-rs 运行 Cargo formatter。根代理报告 canonical `just fmt-check` 已通过，额外 `--base` 检查选到冻结外部 Rust 快照而失败。这是既存范围边界，不应扩大本次 Bazel 补丁或重写冻结源。

## 证据

精简材料包括官方源、输入身份、精确执行脚本、下载/安装/检查记录、执行后的字节复核和空原始诊断流。完整源清单、220 份 Cargo 清单身份和独立缓存保存在 ROG 专有目录 `/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/continuation_cargo_deny_019_v1`。本目录没有复制二进制、整个缓存或整个源码树。
