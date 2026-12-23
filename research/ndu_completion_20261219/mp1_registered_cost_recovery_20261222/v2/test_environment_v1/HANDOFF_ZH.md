# MP1 固定提交：原 just 测试的准备交付

## 当前结论

固定提交 `71c95bc89fb6d69015108a45bd06ef07e6d09f7d` 的源码、锁定依赖及原测试工具已经准备好，根代理可以启动唯一原配方测试。本轮实际 Rust 编译次数为 0，Rust 测试次数为 0；不能把准备成功写成测试通过。

运行根为 `/home/qian-qi/.cache/ndu-mp1-cost-test-282018167c22-v1`。源码位于 `cargo_workspace_v4`，包含完整 `codex-rs/` 和实际 recipe 所用的根文件、启动脚本。这是测试依赖闭包，不是完整仓库工作树；没有物化与该测试无关的大型 research 归档，没有改变 Cargo.lock、workspace、测试目标或 recipe。

## 实际来源与依赖

固定 Git tree 为 `13d491553131ad9c801b016c22ff980ab1c3d71c`。17,216 路径的完整 Git 清单仍在 `clone_filter_v3/FULL_BLOB_PLAN.json`；恢复时复用了原下载失败归档中已完整的成员，每个成员按 Git blob 和 SHA256 核对。没有重传完整大包。

最终源码闭包为 10,455 文件、110,243,137 B，`source_closure_v1/SOURCE_MANIFEST.json` 的 SHA256 是 `5846fcb04b46c01c155d1e27ee98a1d2e4c2de4a997f3bda38cab863f25551c8`。六个新 MP1 源与已发布字节相同；全部 19 项本地 patch、path 依赖、实际 include 文件及原 integration targets 均保留。静态文件引用核对的边界见 `SOURCE_CLOSURE_REVIEW_ZH.md`。

Cargo.toml 的显式 workspace member 列表有 190 项；实际 `cargo metadata --locked --offline --no-deps` 解析出 196 个 workspace members。这是两个不同口径。原 `codex-hepta-ndu` 有 9 个 test-enabled targets：1 个库、5 个 binary、3 个 integration targets；本请求不添加 target 或测试名过滤。

`cargo_home` 是本任务 owned 缓存。全部 1,305 个 `.crate` 归档、266,671,460 B 已逐项匹配固定 Cargo.lock 的完整 checksum；完整表为 `dependency_seal_v1/REGISTRY_ARCHIVES.json`，SHA256 `637d573e3505856da7088e0db7b3b76499540b0ff2656ff9de414fc4546e5506`。5 个 Git dependency checkout 的 HEAD 均等于 lock revision，tracked 文件干净；唯一观察到的未跟踪文件是 Cargo 的零字节 `.cargo-ok`。

先从现有全局缓存只读复制了 1,287 个 lock 匹配的归档到独立 seed，逐 SHA 验证；原全局缓存未改。仅在原网络 fetch 的真实终态确认后才合并到本任务缓存。另从官方 `static.crates.io` 取得 18 个缺失完整归档，共 3,718,437 B，并逐一核对 lock checksum。随后原 Cargo 的 `fetch --locked --offline --target x86_64-unknown-linux-gnu` 实际退出 0，源码及 lock 前后完全相同。

## 原失败与真实终态

| 阶段 | 原 H job | 实际结果 |
| --- | --- | --- |
| 源码闭包 | `1a2a329c30f-d253-1366b` | exit 0；6,463 / 0 B，双 EOF |
| 原网络依赖 fetch | `1a2a32afa58-d253-1368b` | H exit 1、Cargo 101；`tonic` sparse index 下载过慢失败 |
| 独立已核 seed | `1a2a335c366-d253-137a8` | exit 0；2,877 / 0 B，双 EOF |
| 已核缓存合并及小额补齐 | `1a2a339f0ff-d253-137f4` | exit 0；6,924 / 0 B，双 EOF |
| 最后依赖封存与离线 metadata | `1a2a33bd502-d253-1381a` | exit 0；5,019 / 0 B，双 EOF |

这些终态均已保存原工具回包，`complete`、`durable`、`terminal_publication_confirmed` 为真。原网络 fetch 的取消请求返回 `already_exited`；不能把该失败改写成“取消”。更早的工具下载中断、Git early EOF、blob batch timeout、归档 reset 也全部保留。它们没有通过修改 lock 或测试目标来消除。

## 唯一待执行请求

`JUST_TEST_REQUEST.json` 是 951 B，SHA256 `e6f72c0e29c13f0806aff63b4dc1961773c6d7a3381b5dc1479dd843bf658d8b`。它逐字复制已经准备的 closure-v4 request；旧错误 cwd 的未执行草稿另行保留，没有提交。

入口为 owned `bin/just`，参数是 `test --locked --offline -p codex-hepta-ndu`，cwd 为 `cargo_workspace_v4`。原 recipe 经 `just-shell.py`、`run-nextest.py` 调用 `cargo nextest run --no-fail-fast`，保留 local profile、原一次 retry 及其全部 attempt。没有改成 `cargo test`，没有 `--lib`、单 target 或测试名过滤。

固定工具为 just 1.51.0、cargo-nextest 0.9.103、现有 Rust 1.96.0；两前端工具的官方归档及已安装二进制身份、Rust/LLVM、C 编译器/linker 和实际 Python/shell 启动器身份均在 `TEST_PREPARATION_BINDING.json`。对应的是 NDU workflow 的工具 pin，不外推为所有 CI lane 的统一版本。

请求使用 1,800 s H 外层时限、8 GiB 内存上限、200% CPU quota、2 个 Cargo build jobs、nice 10，使用 owned Cargo home、target 和 TMPDIR。依赖封存时观测剩余磁盘 308,020,035,584 B，仅是该时刻观测，不是预留。`--offline` 是 Cargo 解析/获取模式，不宣称为任意 build script 的网络沙箱。

根代理持有实际测试启动权；这里交付 request，但没有提交该 idempotency key。测试启动后应保留原 H 请求/真实终态/完整双流、原 nextest attempt 与 junit 输出，失败不得改目标后重新包装为同一次通过。

## 范围

本次准备只支持后继真实包测试。它没有调用模型、未知 HIA operation，没有 adopt 或权限改变；注册费用及 checkpoint 恢复的结构不变量也不能代替真实四模态后端执行、持久化防回退或生产部署验收。Cargo metadata 记录的 targets 是待测试集合，实际测试数量须由根代理的真实运行报告。
