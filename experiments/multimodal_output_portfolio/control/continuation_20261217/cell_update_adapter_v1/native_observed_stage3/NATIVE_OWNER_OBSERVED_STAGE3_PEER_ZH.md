# Native owner observed-fit Stage3：独立静态审阅

结论：PASS_STATIC_WITH_ENGINEERING_GATE_PENDING。实际发现的测试可见性阻断已由一行修正闭合；本范围未见其他静态阻断。
基线 6c3bc487a5636b656719f0a9b0f734b96e6f19d5 / tree 0509a6c3214e09ecad0536d9af552048f1aa1b1e；审阅人 control_theory。
绑定最终清单 53fd39e9e676965289636841d93d4b909d6faa50、差分 fd191e3347360a755e37bed2971b4be7e62ba863、合同 5ea82ec9cde21ff88697bcc473f05f2b672e73fe。
最终 helper 787faf03a3f82a79fd19ed95fed0b375d0d82bf4（93 行/4094 B，SHA256 f03549f8b311451f36eb662d8ce8a6443ec0c5f1e9e46c5cb6adff142c236c93）；父 runtime 907c894d820f95073f15e2163532babdade3f1b1。八源总 101185 B。

## 实际阅读与原字核对

全文读三个新增模块（115/93/113 行）、runtime473、protocol282、合同55及完整差分；读旧 full-chain fixture 1–290 行及全部改动处、Candidate 私有字段/ledger/source 重验与 Memory await 实际函数。
全文重读旧 bound-training 50621d381ddb58eb795039694fb776761f164855（139 行）。测试模块关系实读 0b4d7e3177fc72492ad4cf7a33d197fa41de94ae、intuition_policy 1cb7ac1d96134ea35f5fda4aaaab702f40376461 的相关声明及 3ee6ca0bf3a6a0aaab17df5418ca8b902476c532 的 imports；不冒称全文重审其余旧库。
真实 Bellman fit/counters 沿用已审 Stage2（peer 7e02b8a19d6998cebd5acb8f1c9306bb946ae4b4），本阶段没有改这些源。
环境离线前，纯文件 reader 独立重算八源 bytes/lines/SHA256/Git 和五前像 Git，均相等；逐 hunk 重放完整 PATCH 精确恢复八份候选，+362/−32。
最终一行由 Git 原字回读：逆替换 pub(crate)→pub(super) 精确恢复旧 helper 7d6f91831b23e23690a2331bd608ac520bf198d2；最终 PATCH 同样逆替换逐字恢复 ba966b62ef7a480e4740428bf26fe64a74414cd6。最终清单只有这一 helper 身份改变，其余七源及总量不变。

## 真实接线、错误与成本

新请求保留 native queue/admission；Memory await 不持有 learning writer。同一 WorkControl 在 source 读取前、真实 fit、最终成功返回处检查，没有重建 deadline。
实际 writer 内检查 admission 与 fresh native clock，冻结 owner plan、读取原 Decision/Outcome、验证 Generator 的 Decision↔Replay 原签名关系，然后直接调用私有 plan 的 fit_observed_v3；不接 caller 预训练 artifact、成本或批准布尔值。
fit_work=Some(work) 在展开原 fit Result 前赋值，因此普通 fit Err 保留完成工作；未进入 fit 的 None 不等于无成本。
成功后私有构造函数编码真实 artifact，保留 dataset/source/profile/generation/relation；编码、ledger、Memory 当前 source 或最终 control 拒绝会销毁成功 candidate 并保留实际 fit 工作。
reject_candidate 仅替换 Ok；后到拒绝不覆盖原 fit Err。actor 最终 admission 转换同样保留工作，旧 Append/Publication/Historical 恢复逐 arm 保持。
父 runtime 已正确写为 Err(Self::admission_changed_reply(reply))，不是将 Error 当 Result 返回。Memory 重验后再次用 fresh clock 校验 ledger；没有公开 candidate 构造字段或扩大 DENY_ALL。
N+S×A 是结构单位，max_operations 为单次 fit 上限，不是总 CPU/I/O/hash/encoding 或跨调用余额。fit elapsed 不含队列、Memory、签名及外部重验；合作式 checkpoint 不强制抢占。
memory 仍 None，require_cell_update_memory 明确拒绝，没有以零或逻辑容量冒充实测内存。attempt 不是耐久成本账；panic、强杀、分配 abort、丢响应不保证回执。完整 CellUpdatePort、neuron credit/mask/frontier/bundle 授权仍未接通。

## 已闭合阻断与真实工程门

原 admission_changed_reply 为 pub(super)，仅在 crate::shared_terminal_runtime 可见；新测试实际在 crate::intuition_policy::shared_terminal_runtime_tests::training::observed，两次调用越域。
这是实际模块树揭示的静态阻断，不是观测到的编译失败。最终仅把此方法改 pub(crate)；train_bound_observed 仍 pub(super)，没有新增 crate 外 API 或 authority。
新增 helper 扩展既有真实 Fleet/Memory/签名 durable ledger 的一个 test leaf，含五个请求，不是五个已通过测试。
静态核对成功整 artifact/source-use 与旧 TrainBound 相等、DENY_ALL、required4/completed(2,2)、elapsed 向上取整和缺失内存拒绝；短预算原 Err+(0,0)、预取消 None、minimum2 原 Err+(2,0)、缺关系 fit 前拒绝均有明确断言，且逐次比较完整 ledger snapshot。
真实成功/失败 attempt 的 post-admission 转换保留检查有覆盖，但不是活体 Fleet 并发撤销实跑；旧 publication/load/current-use/revocation 流程保留。
实际 compile/tests/lint/fmt 后字节与跨 crate enum 消费兼容须正常工程门验证，旧 2bc numeric 门不覆盖此阶段。本审阅没有 H、候选 AST/import、编译、模型、RNG、VM/native、科学重跑或 tree/commit/ref 写入。
