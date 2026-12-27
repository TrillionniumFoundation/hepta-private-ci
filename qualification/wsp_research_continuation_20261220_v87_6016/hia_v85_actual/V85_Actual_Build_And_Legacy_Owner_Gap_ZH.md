# V85：保留 HIA 结果与权重事务接合的实际软件构建

## 已完成的实际范围

隔离 V85 源码已正常暂存并逐字读回 23 件文件，33 件本地审阅来源 pin 均匹配。唯一离线构建实际成功，耗时 535.9938254896551 秒。原控制器终态为 `succeeded / exit 0`，stdout 与 stderr 完整、持久化，终态发布已确认。没有取消、超时或自动重试。

构建固定在 HeptaRuntime commit `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`，保持原 Cargo.lock / 依赖，使用 Rust 与 Cargo 1.95.0、两条 Cargo jobs、`--locked --offline`，外层上限为 2 CPU / 8 GiB / 3900 秒 / nice 15。新源码作为隔离 overlay；没有更改既有 release、二进制、配置或 owner。

三组有限测试的 13 个精确名称全部通过：

- 1 项原 HIA 求值完整性条件：拒绝未完成、未终止、未覆盖或不支持的结果。
- 8 项完整文档、实际字映射与来源约束：完整 SHA、重复 JSON key、缺失/额外/重排 case、旧字/新字/拒绝码、native 与 VM 双臂一致、Core/安装/工件绑定、有限且唯一的累计映射，以及来源保留不能提升质量资格。
- 4 项 cohort 请求与逆工件边界：调用者不得提供认证记录/host、累计上限与正向质量拒绝、逆工件绑定原 forward，以及 caller plan 与内部认证来源分离。

这些是文档和保留状态的软件资格。它们没有构造真实认证 owner，也没有运行 HIA worker、模型、训练或新权重事务。原测试输出完整字节位于 `finite_tests.stdout`；构建结果的公开投影仅替换私有路径，其余命令、身份和结果保留在 `BUILD_RESULT.public.json`。

## 产物身份

独立资格二进制为 122,763,520 字节，SHA-256 `3498c61ee2b892ff8d326252e6f050d551f5d26eaaf66b3c32fb0f881f52df2f`。正常 `file_info` 读回与构建 RESULT 一致，权限 0700、单链接。没有下载该大二进制、安装或启动它。

原 RESULT：11,752 字节，SHA-256 `3392ff1951046ae8071d734eb90b0c6e7a56bba5f3bc8455674b80070b3e6c82`。

原三组测试输出：1,826 字节，SHA-256 `9cd110031ae4aa4028c98d75a6433315ac6f434f888f6c916ed8ddb4a0b56d74`。

## 实际配置发现揭示的未闭合部分

只读发现正常 HIA controller 配置，并通过闭合白名单投影读取所需非秘密字段。原配置全文 SHA 和来源投影身份已保留；本公开包不提供完整 runtime.json、SSH 目的地址、私有路径或凭据。第一次使用历史源码记载的 Python 路径时，该路径不存在，控制器明确 exit 127，投影代码没有运行；后继系统解释器只读请求 exit 0。两次记录分别保留，不把前者改写成成功。

正常配置中的 catalog / worker / backend 与此前实际 HIA 资格链相符，但该配置走 `execute_legacy`，未配置 selected Worker release 或 ledger。固定 Rust 源码中，这条路径只建立原 native job，不建立 `hia_release_owner::FrozenOwner`。V85 接合刻意要求完整 FrozenOwner，因此仅迁入同样配置不能使其成功；没有复制或补造旧 owner，也没有派发一个注定缺 owner 的新科学求值来掩盖该边界。

另对实际 worker 的 `hia_agent_contract.py` 做完整字节读回，13,745 字节 / SHA-256 `003ec857b42ebc939e1c6261b8924a8f4781b9fff683fcf254442d3d83a8914b`，确认 scalar workload 最多 512 cases。V85 存储层允许总计 3072 words，与一 case 映射一 word 的 HIA 容量并不相等。后继首个真实机制试验可固定一个原候选 word，并明确标记 `UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION`；不能把多个请求拆分为完整 3072 的原子资格。

## 接合的意义和限制

新源码使认证来源来自内部原 owner 及其完整结果，而不是 caller SHA 或摘要；实际返回字经 native/VM 原报告逐件匹配后，才进入独立不可变权重工件。反向操作创建原字逆工件，不改变模型 incumbent 或生产指针，也不声称撤销已发生的外部行为。

当前实际结论是软件构建和 13 项针对性资格成功。真实同 authority 的 HIA → 权重 → 逆工件生命周期仍被 legacy owner 来源缺口阻挡。`storage_factor`、`effective_parent` 与 `behavior` 资格继续分开：HIA word gate 不是 NDU 优化器、真实 BA 范数证明或端到端模型质量证明。
