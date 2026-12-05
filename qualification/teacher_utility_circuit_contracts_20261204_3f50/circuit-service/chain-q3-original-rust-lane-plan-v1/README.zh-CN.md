# 原 Chain Rust lane 静态交接

已逐原字节读 ci_job.sh 379–501 的完整 rust-baseline case，以及头部 pipefail 与线程环境。PLAN.json 是命令与环境的机器表，ORIGINAL_RUST_BASELINE_CASE.txt 保存完整原片段（不可当脱离原环境的简化脚本执行）。

原顺序为格式只检查、供应链脚本、完整 workspace all-targets/all-features 测试、原实际导出证据读回、四个指定 release ignored 测试及其读回、完整 doc tests、严格 Clippy。四个 release 入口名称和原命令逐字列入 PLAN。export 目录创建和不复用门、两 backend 的循环、每个 reader 均保留。

Q3 example 显式 test=true/harness=true，所以原 all-targets 选择其测试 harness；这不会执行普通 main 中的实际 17 次 CLI 交接。附加交接仍需在原测试之后、任何改源 fix 之前由唯一 runner 实际执行并单独留证。原 Clippy 没有 --fix。

这是原门合同定位，不是 native 准备已完成或门通过。未运行项目脚本、Cargo、格式器或任何算术实验；未扫描远端或全树。Chain 原工具链是 1.95.0，不能用 Hepta 工具链或依赖图替代。阶段预算与真实闭包仍由唯一 runner 基于实际环境固定。

首份本地元数据提取草稿因变量名正则漏数字而被四入口计数断言拒绝；AUTHORING_FAILURE.json 保留该事实。只修本地提取器，未改任何原源码或运行过的门。
