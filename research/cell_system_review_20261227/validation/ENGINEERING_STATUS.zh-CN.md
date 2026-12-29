最新状态见 [ADMISSION_PROGRESS.zh-CN.md](ADMISSION_PROGRESS.zh-CN.md)。下文是 v4 发布时的历史快照，后续状态以该增量为准。

# 工程候选快照：源码已复核，等待标准 Rust 门

T8 单次冻结实验与独立数值复核已发布至 main `45e73287911be25fc8e1f72aa9bbe87410b9f690`。本快照补充实际工程候选、独立源审和 CI 启动记录；生产源码尚未采用这些候选。

## 已冻结的输入链

- 原始生产基线：`9f1ae4287ce04762858634d5551618aa94c6cfb4`。
- 17 文件 Objective/Prompt 候选：`3bbfb27ed2617242f9e89b468f1a9a12e11c1aeaa1c533067aa2117dd9e0781c`；路径仍为 `canonical_objective/recovered_candidate`。
- v4 预算核心：`7f05b5fa6a9837eff34b074c3b45e82033fc7b633e908c788ae1df5cdd1b5a45`。
- v4 真实锁回归增量：`5b1591416115d46f857ffbcffb2f3ec56808774ac47e9d708faa08e766c6b97c`。
- 相对 3bb 的组合补丁：`e324ecbbbcdaa1f858e8b51f4fbd0e60a731394cef589da0d01b4f2afb71c7e0`。使用组合补丁时不能重复叠加 core 与 lock 两份补丁。

v4 将原有四槽 permit 与单调时间预算从真实发布入口传递至 provider、真实 owner 准备和最终准入；超时或丢弃调用不能提前释放仍在执行的 blocking worker 所持 permit。真实锁回归使用现有签名 Objective、七 owner、策略 host 和持久回执，覆盖生产后准备准入方法。它没有安装完整生产 provider，也没有接通普通任务学习闭环。

root 与独立 reviewer 已审阅 core/lock 源码。独立静态核验确认 9 个增量文件身份一致；去除唯一测试观察点后，生产方法正文 5,517 字节与原正文相同。此结论不等于 Rust 编译或测试通过。标准门仍是后续采用的必要条件。

## 实际 CI 记录

初次控制提交 `edb2642f291506d52ea982e6be4b4951f96d18c5` 的 run `52124552075` 在工作流解析阶段 failure，jobs 为 0。原 YAML 把 `runner.temp` 放在不支持该上下文的 job env 中，原文件及失败记录保留。

修正提交 `03adb4ae07752570ce52037095fd2c47bd6ed9d4` 只将这两个路径定义移到 runner 步骤，写入 GITHUB_ENV；原 driver、3bb 候选及全部旧步骤保持原样。run `52124931418` 在 2026-12-27 14:46:04 UTC 观测为 queued。这个时间点尚无 Rust 运行或测试通过证据。

`ci-control-v1-source-and-local-checks.tar.gz` 是原始不可变控制包，包含当时失败 YAML；有效 workflow 应叠加 `workflow-v2/workflow-v2.yml`。原包中的 Python 8 项回归、本地全源 prepare 与 522 个受保护输入核验有实际运行记录，但均不是 Rust 标准门。

## 仍在处理的相邻缺口

真实 run 在 start 成功后，若后续预算、时钟或 attach 检查失败，v4 仍可能保留 Admitted 记录。已有 coordinator 的取消机制能够在同一锁内关闭本次新建记录；必须保护幂等重试中已有的运行。该问题单独开发后续增量，未把 v4 说成完整事务回滚。

另一源审发现 plasticity 的准入 predicate 遗漏 critical stores、revocation、required ports 和 admission_open。修复候选已冻结为 `876d4ccf19d7d18a42bb5dd7b457096c364c1d90ab91418e40e74216ad38eba2`：4 文件，生产谓词复用现有完整 readiness 条件；正向重启 fixture 使用真实 CognitiveStore 初始化，负向回归逐项关闭四项前置条件并经真实两类队列要求拒绝，账本和两套 registry/anchor 完整字节不变。root 源审与适用性静态核验完成，仍未运行 Rust。详见 `ordinary_learning_readiness/research/AUDIT.md`。单次 dequeue readiness 检查也不等于整个 proposal 事务对并发撤销提供原子性。

真实任务结果到 credit、候选生成、独立评价、采用或拒绝、冷启动 next-use 的普通产品闭环仍未接通；7 族/11 角色的实际 kernel 绑定、完整 HIA 学习、独立任务净收益、电路优势、最优干细胞与真正 RSI 仍保留为开放出口。
