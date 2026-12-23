# 固定 MP1 测试依赖闭包：只读核对

## 结论与范围

本轮以提交 `71c95bc89fb6d69015108a45bd06ef07e6d09f7d`、Git tree `13d491553131ad9c801b016c22ff980ab1c3d71c` 为唯一来源。已恢复完整 `codex-rs/`，并保留原根配方与实际调用的两个 Python 启动脚本。没有修改 Rust、Cargo 清单、Cargo.lock、nextest 配置或 just recipe。这里交付的是测试依赖闭包，不是完整仓库工作树。

完整 Git 树的 17,216 个路径记录仍保留于远端 `clone_filter_v3/FULL_BLOB_PLAN.json`。原 archive 下载因连接重置失败；之后直接从该保存前缀读取完整成员，逐 Git blob/SHA256 核对，恢复 11,547 个非 research 文件、155,581,763 B。中断成员及原失败记录保留。没有重传完整归档。

闭包核对的 H job `1a2a329c30f-d253-1366b` 实际 exit 0，完整双流：6,463 B / 0 B。源码闭包清单共 10,455 文件、110,243,137 B，含全部 Cargo workspace 文件和根 `AGENTS.md`、`justfile`、`.cargo/config.toml`、两个 recipe 脚本。闭包清单 SHA256 为 `5846fcb04b46c01c155d1e27ee98a1d2e4c2de4a997f3bda38cab863f25551c8`。

## 真实依赖与资源引用

按完整 Cargo.toml 的 normal/build/target 表以及根包 dev-dependencies 追踪，本地 path 图包含 `hepta-ndu`、`hepta-contracts`、`hepta-types`、`utils/path-utils`、`utils/absolute-path`。该图保守纳入 Windows target 依赖，没有把 Linux 以外的声明删去。所有 19 项本地 workspace patch 的 Cargo.toml 和源码均在完整恢复的 Cargo 树内。

`hepta-contracts/src/authbus.rs` 的 `include_str!("../fixtures/AUTHBUS_SOURCE_MANIFEST.v1.json")` 位于已核对的恢复目录。其余匹配的存储读取围绕调用者目录或测试临时目录；NDU 存储测试自行构造文件、注入写入故障与链接，不需要下载旧 research 实验数据。

三个原 integration target 全部保留：`generation_completion_feedback.rs`、`generation_control_feedback.rs`、`generation_execution.rs`。它们的输入在源码内构造。本轮仅只读这些文件和相关文件访问上下文，没有运行 fixture。命名主机资格 binary 的 `/proc/self/stat`、`/proc/self/status` 属于该程序的实际主函数接口，不是缺失的仓库数据文件；未执行该程序。

完整原始搜索在远端 `source_closure_v1/SOURCE_REFERENCES.txt`，36,096 B，SHA256 `3cb54c9fd78999fbdf20dfcd2dea84b2f5a77deb451bc1e339785dca70a3d0b5`。静态检索不是任意 Rust 宏/运行时文件访问的形式化完备性证明；上述判断来自实际本地 path 图、源码引用、测试资源及完整 Cargo 文件集合。真实 build/test 仍是后继验收门。

六个已发布 MP1 改动源已从恢复树实际全文读取，SHA 与根代理公布的六源完全相等。没有用替身 Digest32 或删掉模块来减少依赖。

## 原 recipe、工具与待执行范围

根 `AGENTS.md` 要求使用 `just test -p codex-hepta-ndu`，不直接调用 `cargo test`。原 recipe 先通过 `scripts/just-shell.py`，再执行 `scripts/run-nextest.py`，后者保留 `cargo nextest run --no-fail-fast` 和原目标集合。限定 package 的 metadata 优化是固定源已有行为，不是本轮测试裁剪。

本包 NDU CI workflow 固定 `just 1.51.0`、`cargo-nextest 0.9.103`；另一全平台 lane 的版本不同，不宣称全仓只有一个 nextest pin。本轮两工具均以官方固定归档的完整 SHA 校验安装到 owned bin 目录，实际版本命令已成功。Rust 使用已存在的固定 1.96.0 工具链；没有安装或改动系统工具链。

原 `.config/nextest.toml` 的 local profile 继承 default：一次 retry、30 s slow-timeout 两个周期以及原 junit 设置均保持。执行时必须保留全部 nextest attempt；本轮没有手工重跑任何 Rust 测试。

唯一拟交根执行的命令是 `just test --locked --offline -p codex-hepta-ndu`，在上述原 recipe 下运行，包含包的全部默认测试目标；没有 `--lib`、单个 `--test` 或过滤表达式。前置 `cargo fetch --locked --target x86_64-unknown-linux-gnu` 只准备依赖缓存，不作编译/测试通过断言。

所有旧整仓 fetch、HTTP/1.1 取消、blob batch timeout、归档连接重置均保留真实原件。源码闭包准备成功不消除这些失败，也不证明任何真实模态后端、模型收益、持久化防回退或生产部署已完成。
