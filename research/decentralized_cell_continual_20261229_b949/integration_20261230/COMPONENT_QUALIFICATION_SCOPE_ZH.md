# 独立客户端 / adoption 组件资格范围

生产源码固定为 42ca0e2085d1f8cfda258dd8b2ff43e20a647a8c，tree cdd4b4b570538296417f6cc82fe117e329deca03。受测事件提交只能是该提交的直接子提交，并且恰好新增本轮五份 CI/请求/说明文件；原 Rust、Cargo/nextest 配置、旧默认工作流、旧 runner 和历史结果均保留原字节。事件提交与生产基底分别记录，不能把两者混写成同一 commit。

本源文件是执行前计划，尚无运行结论。新工作流只在 research/hepta-components-qualification-r2-20261230-b949 的明确 push 上执行，contents 权限为 read，不自动提交或推送后处理结果。

## 顺序和通过门槛

1. just test --locked -p codex-app-server-client --lib observed_turn_start::tests:: --test-threads=1：必须实际通过四个明确客户端控制。
2. cargo build --locked -p codex-cli --bin codex：只构建本次源码的真实 CLI；本阶段不是测试。保存完整二进制身份，在 adoption 前后重新核验。
3. env HEPTA_COGNITIVE_TEST_CODEX_EXE=<实际同源 CLI> just test --locked -p codex-hepta-agentd --test native_q24_encoder adoption_tests:: --test-threads=1：必须实际通过三个明确 adoption 用例。

测试使用原 just test / run-nextest 及原 local profile。每阶段保留原始日志、实际退出码、精确 source/tree、命令和实际通过/失败计数。逐名验收读取本次执行收据所绑定的完整原日志，并重核其字节数和 SHA256；必须只有一次 local run、一个固定计数 Starting、一个完整 Summary，且 PASS 整行中的 binary 与完整测试名恰为指定集合。同样计数的无关用例、重复名称、缺失结果、跳过、失败或重试、编译成功及零测试均不能通过此组件门槛。原 profile 的一次重试仍会实际执行和保留，不将重试后的输出改记为首试通过；这是本组件验收范围，不改原默认门。JUnit 若存在则原样归档，缺失本身不冒充测试失败。原八个 Python 控制只检验 CI 准入与调度，模拟进程收据不会被记为 Rust 或模型执行。

客户端失败不压制独立 CLI 构建及可执行的 adoption。构建失败或二进制身份变化会阻止实际依赖它的 adoption。任何组件失败都会保留原失败并阻止后处理，不以未开始记录替代成功。

## 后处理与范围

仅三个阶段都实际通过后，依次执行：

- just fix --locked -p codex-app-server-client -p codex-hepta-agentd
- just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c

该 formatter 基底经审查位于本次 ACK/adoption 和客户端改动之前。保留后处理的完整二进制 Git diff、文件散列、锁文件前后身份；不在 fix/fmt 之后重新测试，不将未复测 derivative patch 写成测试过的原提交。后处理只在独立 CI checkout 进行，不改正在推进的其他生产分支；应用差量仍须核对相同原 blob。

新工作流使用原托管 Ubuntu 前置、同一 Rust/nextest/just/V8 工具版本和一个共享 110 分钟预算。没有修改原测试时限或默认 profile。

原默认完整七阶段工作流和 driver 保持原 blob，新的 4+3 项组件结果不代表它们通过，也不抵消既有 CI11 五项失败。MCP 的真实工具执行路由仍是独立未关闭项；这次不执行已知空路由用例，不减少原默认流程的计数要求或删除其用例。

自然质量、训练增益、teacher 质量、全局 foundation 性能、奖励结算与默认部署不属于本组件资格。
