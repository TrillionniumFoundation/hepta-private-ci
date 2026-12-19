# 实际 Rust crate 验证的冻结入口

本阶段验证固定提交 `e8732f21ade84a250128a8cf9a8cb3cf168d1da7`，以 `b451a9adf7e1eebbb81626a421815dee7c0ad61d` 为格式基准，精确相距三个提交。两阶段新增的五个 Rust 路径和共 24 个来源 pin 已写入最终请求。后续研究文档提交不改变本次编译源。

实际解释器使用 `/opt/homebrew/bin/python3`（先前正常预检为 3.14.3），Rust 1.96.0、just 1.58.0、nextest 0.9.143；runner 在隔离目录中验证这些值、完整 checkout 的 Cargo 依赖与 source pin，然后执行原仓库 `just test --locked -p codex-hepta-bellman-operator`，测试成功才执行 `just fmt --base ...`。不使用替代 Cargo workspace 或虚构成功。

v1 任务 `1a2887d79c4-774e-4d3d` 在进入任何命令前因断言失败而结束，exit 1；原回执 `commands=[]`，没有 clone/test/fmt。正常诊断发现 Homebrew 与 Cargo home 均有 nextest，原 PATH 选择的入口与冻结路径不符。v2 只交换 nextest 与 Python 目录在 PATH 中的次序；逆替换逐字恢复旧 runner，未放宽版本、来源或测试门。

v2 任务 `1a28886724d-774e-4db2` 已启动，实际请求明确 nextest 为 `/Users/qianqi/.cargo/bin/cargo-nextest`。第一次日志清单已观察到八项工具预检、clone、sparse 成功并进入 checkout；本提交尚未获得最终 crate 测试与格式结果，不能以启动或静审代替通过。

原准备协议和模板作为当时的冻结材料保留，最终实际参数以 RUN_E873_V2.json 与 H START 原件为准。H 外层 timeout 为 1,800 秒；command admission/deadline 为 1,740 秒，单次 test 为 1,200 秒、fmt 为 120 秒，构建和测试各一线程。Mac 未声明 Linux cgroup MemoryMax 或硬 CPU affinity。
