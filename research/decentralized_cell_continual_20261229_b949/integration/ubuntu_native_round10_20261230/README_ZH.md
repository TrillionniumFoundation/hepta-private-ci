# 原 owner 采用与 MCP 公开投影：统一 Linux 第 10 批

## 已完成与本批目的

原 `3ace02f432189cd09e35619469708c59909ab342` 的运行 52870483688 / job 163674417225 已真实终态通过：Rust 1070 passed、0 failed；原生阶段 15、Worker capture 2；最后 scoped fix 与 fmt 均 exit 0，之后未测试。该结果只属于原源码。本批新增原 Cell partition/bundle 采用、原训练 Replay 存续、第二原始请求实际新代际 head readout，以及真实 MCP 生命周期的有界公开投影、Memory 保存与回放。

合并后的 32 个变更源码文件已在固定父提交逐件全文读回，并核对原件或明确的共同文件合并。两新增采用测试采用三个独立双请求夹具；训练来源和下一来源分别在 fresh owner 上撤销，另一权限始终有效。第二请求比较同一实际 feature 下 old/new 系数，正式 old-head API 仍必须拒绝新代际批次。数值不同不等于任务质量提高。

## 固定队列与接收条件

原工作流未改。七阶段、共享 110 分钟预算、原 source-head 身份、同源 CLI 编译和使用前后身份、锁文件不变以及成功后 scoped fix/fmt 顺序全部保留。Native 阶段新增 `native_public_mcp_projection`，最低通过数 15→18；Worker capture 最低数 1→6。`EXPECTED_ROSTER.json` 的每个具体名字必须在实际 Linux 日志核验，计划的 Rust 总数 1081 不作为运行结果。任何新编译/回归失败保留完整诊断，修源码后才产生新的资格请求。

原命令以 `just test` 为测试入口；`cargo build --locked -p codex-cli --bin codex` 只构建随后实际使用的同源 CLI。最后 fix/fmt 的差量另行保留；不在该批最终 fix/fmt 后追加测试。

## 13 项调度控制的实际记录

新两脚本及原 `hepta_ci_exec.py` 已在隔离 Python 实际执行 13 项控制，全部通过，前后源码身份一致，实际 Rust 命令数为 0。这些控制用明确模拟的调度结果检查错误来源、失败测试、旧数量、缺失 MCP/encoder target、CLI 替换、共享预算、完整准入和 fix/fmt 顺序，不冒充 Rust 或模型实验。

原执行返回完整保存在 `CONTROLS_EXECUTION_TOOL_RECEIPT.json`；其第一行实际摘要解析为 `CONTROLS_EXECUTION_SUMMARY.json`。`CONTROLS_RETURNED_STDERR.log` 从该完整返回中逐字提取，长度与实际摘要 2562 bytes 一致。执行容器随后 offline，独立的模拟阶段 stdout 文件正文尚未取回；实际记录的身份为 5670 bytes、SHA256 `2a48992267ae54d999f0150d1838b83ba41206ae8da141aeb893d467af57c902`。没有重构其正文或重跑控制来替代这个原件。待启动的云 CI 会产生其自身的完整新源码日志和 artifact。

## 范围

当前原生新增源码未编译/执行。下一请求仍在真实 terminal capture 后对原请求输入作 advisory head readout；未替换 teacher 响应，也未执行 Sparse policy。采用仅为这两个真实进程内 owner，durable journal 的定义表未改。MCP 投影捕获公开的实际工具事件，尚未将这些事件自动转换为训练目标。新 head 的独立校准、自然任务收益、完整物理成本与 proof-of-useful-work 奖励仍须后继工作。
