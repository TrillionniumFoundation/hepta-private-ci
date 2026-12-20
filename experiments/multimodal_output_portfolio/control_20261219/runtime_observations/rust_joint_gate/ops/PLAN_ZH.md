# 固定 joint world model Rust 工程门计划

状态：运营脚本待 ROOT 审阅冻结，尚未启动本方案的远程源码准备或工程门。

## 源码与执行窗口

科学/工程源固定为 `c22c7301579ee360afff8e56850d63ab02e43f5a`，tree 为 `326b5a33ff7daa958c32da9058acc8adf6c7b2d0`，唯一父提交为 `2d81f01bba8f38a687b600fe700addb8d5622686`。该提交修改 5 个 Rust 文件、crate mapping 和两份研究说明。独立目录为 `/home/qian-qi/HeptaRuntimeTasks/ndu-3179-joint-world-model-rust-c22c7301-20261219-v1`，其中 source、target、evidence 分开。既有 checkout 和 Torch 环境不承担写入。

actor 的原 desktop 科学任务已终态，generation_design 已明确释放重操作窗口。本工程门与后续 Portfolio 安装/科学执行继续串行。Colab/Kaggle 入口的原 blocker 记录保持不变。

正常 Git 使用 depth=2、blob:none 和非 cone sparse checkout，实体化完整 codex-rs、docs、scripts、.cargo、root 元文件和两份变更研究说明。完整 Cargo workspace 的 manifests 和 vendored 路径因此可解析；只对指定 crate 编译和执行测试。核验 commit、tree、parent、8 个变更路径，并对每个实体化文件重新计算 Git blob 身份和 SHA256；仓库已有一个 LICENSE symlink 只核验链接文本，不跟随其目标。所有执行均使用冻结仓库原 justfile、run-nextest.py、format.py 和配置。

## 固定顺序与预算

1. 运营脚本 staging 最多 180 秒，源码准备独立最多 900 秒。staging 复用已发表的 prepare_frozen_sources.py，仅取本 ops 三件，不启动 Cargo。
2. 工程门单独由正常 runtime supervisor 限制整个进程组最多 1800 秒，依次执行 `just test --locked -p codex-hepta-bellman-operator`、`just fix -p codex-hepta-bellman-operator`、`just fmt --base 2d81f01bba8f38a687b600fe700addb8d5622686`。无自造内部阶段时限，无人工按 PID 杀 Rust。
3. 完全收齐原执行身份终态后，以独立最多 120 秒 collect 任务打包证据。若外层超时，仍按原进程身份回收已经落盘的 started 记录和输出；没有 finished 记录不能被写成未执行。

每一阶段都使用实际 cgroup 2 GiB、1 CPU、nice 15。Rust 工具链为已安装的 1.96.0，禁用自动安装；CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 都为 1。保留仓库 local nextest profile 和原 retry 配置，不能把仓库自动 retry 与控制器重发任务混为一谈。控制器不重跑测试。固定 target 目录是新的，Cargo 正常复用现存 registry/git dependency 缓存；若缺依赖，允许 Cargo 按 Cargo.lock 从正常源获取，但不安装 Rust 工具链。

已读固定 format.py：此 base 的 5 个 Rust 源会由其 owning crate context 下的 rustfmt 格式化，Markdown 不触发额外工具。没有格式化全 workspace 的请求。NEXTEST_TEST_THREADS 的官方接口依据为 <https://nexte.st/docs/configuration/env-vars/> 和 <https://nexte.st/docs/running/>。

## 结果口径

保存完整前像 manifest、8 个变更文件的原字节、测试前复核、所有原 stdout/stderr、未经筛选的 JUnit，以及 test/fix/fmt 各后的 manifest、diff 和变化文件原件。7 个新测试必须在原 JUnit 中实际出现；任何失败、跳过或缺失均保留。原测试 source 绑定 c22c7301；修复/格式化后产生的变化单独交 ROOT 审阅，不能冒称被前面的测试覆盖。

测试非零时仍按注册顺序尝试 fix、fmt，分别保存退出码；后续步骤成功不能消除原失败。源码/资源前置核验失败则停止工程门，保存失败原因。达到外层期限时以 runtime 的真实 terminal state 为准，不降低预算、不更换 key 自动重派。

固定 keys 与完整参数见 CONTRACT.json。运营脚本自身三件必须逐字等于 ROOT 发布的运营冻结 commit，prepare 与 gates 都保存该绑定。collect 只打包本任务 evidence 目录。
