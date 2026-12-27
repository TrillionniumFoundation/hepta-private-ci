# HIA owned 入口最小复现材料

本包保留两份实际冻结的 source-stage ZIP、固定 Git commit/tree、每件 overlay 的 Git 路径映射、原 84 件编译期输入身份、精确测试组和实际 stdout。ZIP 是原件；JSON 控制摘要明确是投影，均指回完整原 RPC/RESULT 的字节和 SHA。未含完整真实 runtime 配置、账号认证信息或凭据；没有下载大二进制。

复现准备：在独立新 checkout 获取映射文件指定的 Git commit/tree，按 sparse_paths 保留源码和 fixture；验证 base_file_pins 及 compile_time_external_inputs，然后将 ZIP 的 overlay_path 原字放到对应 source_path。不要在安装目录、旧 owner 或实际生产 checkout 操作。所有新文件和全部覆盖源都有完整字节与 SHA。

使用原 Cargo.lock、Rust/Cargo 1.95.0 和已经具备的离线依赖缓存。fixture_v3 设 HEPTA_HIA_BUILD_CONTRACT_PROFILE=default；compatibility_v4 设 legacy61325-owned-v1。两者使用 CARGO_BUILD_JOBS=2、CARGO_INCREMENTAL=0、CARGO_PROFILE_DEV_DEBUG=0、CARGO_PROFILE_TEST_DEBUG=0、DEV/TEST_OPT_LEVEL=0。对每个 test_groups.module_prefix 运行 cargo test --locked --offline --jobs 2 --lib PREFIX -- --test-threads=1，逐组核对 exact_test_names，再 cargo build --locked --offline --jobs 2 --bin hepta-runtime。

上述是未在公开环境重复执行的复现说明；原实际构建使用 ZIP 内 driver 和 normal process 的 2 CPU/8 GiB/3900 秒/nice15 限额。原 driver 额外核验私有路径中的失败历史，完整原字保留但这些路径的存在不作为通用复现前提。缺少缓存时应保留失败，不擅自在线替换依赖。

fixture_v3 的 13 通过没有覆盖真实 router 可见性和 installed catalog 接口。V4 新增 5 个精确接合用例，并以独立新构建选项绑定已安装旧目录。原两次失败及成本保留。所有结果仅软件资格，不能证明真实 HIA owned dispatch、同 authority word join、3072 字完整编辑、有效 BA 范数、NDU/模型质量或生产采用。后继一字生命周期尚需独立原件。
