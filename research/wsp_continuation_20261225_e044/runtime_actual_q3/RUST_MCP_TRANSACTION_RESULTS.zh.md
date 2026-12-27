# HeptaRuntime：实际数据上的原生权重事务与 Rust MCP 闭环资格

## 结论

实际 Rust MCP／socket 路线已经完成一次完整的原生权重事务：原模型切片通过质量门，候选真实写入后被拒绝，逆向操作消费前向返回的实际字节，最后恢复完整 9,988 字节并通过复验。冷启动第二个 MCP 控制器后，重复请求复用原 Rust client 作业，同一个 request key 的不同内容被拒绝，新增 native 调用为 0。原 worker、两个 client 都取得成功且持久化完整的终态，原 owner 关闭，两个 generation 1 lease 释放。

这一结果闭合了此前“只有 Python 直接调用闭环，Rust MCP／socket 组合未执行”的工程缺口。它对应固定的 P321／ACT2 缓存合同，没有产生新的模型质量提升证据。

## 执行与独立审计

| 项目 | 实际结果 |
| --- | --- |
| 唯一成功事务作业 | `1a2b0506a0e-d253-2b92d`，成功、exit 0、输出持久化且完整 |
| 封存协议 SHA256 | `5ed3187cd6ea6c22ae9c871fc399f0380a679849175b2a0b2c5a5e5fbf23c8ff` |
| 原始输入 | 48 个真实角色；全部经过未替换的 `validate_cache` 与 `validate_v2` |
| 质量输入 | 原 72 行缓存：ACT40 与 PRICE32 的 ACT2 logits 保持合同 |
| 权重格式 | 完整 9,988 字节 safetensors；472 字节 header、9,516 字节 F32 payload |
| 允许编辑 | 固定 payload word 64、65；未开放任意新候选或新坐标 |
| 事务调用 | 216 次质量调用，加 1 次实际 patch、1 次实际 inverse，共 218 次 owned 调用 |
| 准入调用 | 4 次 Core、4 次 native；事务与准入合计 222 次 native |
| 生命周期 | 1 个 owner、2 个 generation 1 lease；最终 0 active lease、0 pending call |
| 独立审计 | 387 个 artifact、459 条生命周期记录、651 个源文件、123 条 MCP 调用全部核验 |
| 完整恢复 | actual stage output → inverse input；全 9,988 字节恢复 |
| 新模型前向／梯度／生产写入 | 均为 0 |

独立审计没有实例化 Hepta、加载 native image 或再次调用模型。它从留存数据库、artifact 内容、原生调用记录和两个 MCP 控制器的原始消息记录核对结果。原始数据库为 995,328 字节，SHA256 为 `b223f658093ab00de9304791ee6ddba44875d186e20a2b10c72015ad644cd0a7`；数据库、零字节 WAL 和 32,768 字节 SHM 在审计前后的完整字节摘要一致。这里没有声称跨审计证明 inode 或其他文件系统身份不变。

## 质量门确实拒绝了候选

| 指标 | Baseline | 实际 Stage | 实际 Inverse |
| --- | ---: | ---: | ---: |
| ACT40 raw correct | 20 | 20 | 20 |
| ACT40 coverage | 40 | 40 | 40 |
| ACT40 recommendation cost | 1/2 | 1/2 | 1/2 |
| PRICE32 ACT2 logits 字节保持 | 是 | **否** | 是 |
| 决策 | ACCEPT | **REJECT** | ACCEPT |

候选的 ACT40 三项汇总指标没有下降，但它破坏了 PRICE32 行上的 ACT2 logits 保持条件，因此触发拒绝和恢复。这里的 PRICE32 门验证的是缓存 ACT2 行为保持，不是 PRICE 预测能力，也不是新的收益或风险测评。Baseline 与 Inverse 的 576 字节 logits 摘要均为 `d3d4d0633e1d11d736f3936025e88ee373d414e9d809c1016129dc44c4814195`，Stage 为 `d2ba540ca891eb91093abefd035b93fafe5cd984177369049f814dd07098cdf6`。

## 保留的失败与修复

q1 在创建服务前发现历史依赖目录缺少原 rpds 扩展。只读审计确认其余 120 个文件完整一致，随后从已经留存的原证据包恢复同一 121 文件闭包到新私有目录。q2 在创建服务前发现原 `frozen_runtime_73e12` 副本不存在；原构建路径仍保留完全相同的 29,598,104 字节二进制，SHA256 为 `d9145aec4c88cb00fe7e11e8f0f6925b8f10e81a84388577019d50514c1d0ee8`。q3 将这些原字节复制到新私有路径并设置 0500 权限，没有重新编译或替换版本。q1、q2 的 Core、native、owner、lease、socket 数均为 0，原始失败和回执全部保留。

q3 事务成功后的第一版独立审计，因为要求 WAL 文件完全不存在而失败；实际残留 WAL 长度为 0。单独的 `AUDIT_EMPTY_WAL.py` 仅允许 WAL 不存在或恰好为零字节，并增加主数据库、WAL、SHM 的前后完整摘要比较；非空 WAL 仍拒绝。原冻结 `AUDIT.py`、协议和事务代码保持原样，没有重跑 218 次事务。审计修正后的唯一作业 `1a2b053c069-d253-2b9a5` 成功。

完整失败汇总见 `RUST_PRE_EXECUTION_FAILURES.json` 与 `RUST_TRANSACTION_FAILURES_Q1_Q2.zh.md`。独立审计的初次失败另保存在公开摘要和私有原始证据中。

## 成本与资源范围

| 尝试 | Wall 秒 | 协调器 CPU 秒 | 协调器直接子进程 user+system CPU 秒 | Core / native |
| --- | ---: | ---: | ---: | ---: |
| q1 | 0.187831 | 0.082801 | 0 | 0 / 0 |
| q2 | 1.248198 | 0.105408 | 0 | 0 / 0 |
| q3 | 71.662946 | 2.419445 | 3.404726 | 4 / 222 |

协调器由 H 作业限定为 100% CPU、2 GiB、nice 19、600 秒；内部 wall alarm 为 540 秒。远端 worker 的实际 cgroup 读回为 100% CPU、2 GiB、nice 10，worker lifetime 为 480 秒，请求上限为 120 秒。Rust client 使用既有原生 client 的独立受监督路径。上述 CPU 计数仅覆盖明确记录的协调器及其直接子进程，不是整台机器或远端 worker 的总 CPU 计数；也没有声称存在单个覆盖所有进程的资源上限。归档、回读和只读审计不产生额外 Core/native 调用。

## 源码和版本边界

实际运行使用原 Rust 二进制 `73e12d840c9c9a8c47661c0432483d820b01d010`，以及已发布 `fbc389f659327aaa8bcc04b0be554a7fa1b19bae` 的九个逐字相同 worker 模块。新的私有入口只绑定任务目录、完整 121 文件依赖闭包和固定 Python 3.14.4 的 `-I -S` 启动方式。HIA package 身份为 `b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54`。

本次没有修改生产 worker 模块，没有切换训练 checkpoint，没有采用任何生产 slot。只有研究私有 HIA service 中的两个新 slot 被用于功能资格。

UNKNOWN 的不重放约束针对同一个稳定 journal、profile 和 owner；不能把它扩张为另建 owner 或另建日志也无法重复执行的全局保证。冷启动重复请求返回的是原请求历史回执。本次在事务结束前后另外核对了原数据库状态，不能据此把所有历史回执都称作当前模型状态。

## 与原 E6 的 F64 资格的关系

此前独立的 P641 F64 原词资格与真实 v3 候选桥接已经完成：原 E6 147 坐标的实际 F64 写入、实际输出物化、负质量绑定和完整 gzip 恢复都已有独立证据。这次 Rust 组合资格覆盖 P321 F32 合同；它不自动扩展为 P641 F64 的 Rust dispatch 资格。完整 checkpoint 的 gzip 编解码和原 Actor 质量仍在 Python 路径上，不存在本次新增的全 HIA Actor 质量评估。

因此，能够直接编辑并可靠回滚的工程路线已经得到实证，但任意模型内部电路理解、任意坐标自动规划、模型能力稳定提高，以及把状态表示缺陷完全修复，仍需各自的数学、科学实验与接口资格证据。本报告不把原 v3 候选的负质量结论改写为提升。

## 证据定位

公开文件清单由 `RUST_PUBLICATION_FILES.json` 给出，包含必要源码、三版协议、原二进制来源、失败摘要、最终结果、质量门细节、成本和独立审计。私有证据层包含所有新事务输入、实际输出、数据库与旁路文件、MCP 记录、原二进制、完整脚本及终态回执；各成员有完整摘要。它引用已经保存的 `Hepta_HIA_WSP_Actual48_F32_Transaction_Evidence_20261225.private.zip`，不再嵌套重复其 9,252,500 字节内容。外部依赖的所有 341 个支持文件位置及原 310 个 package 文件都可通过清单定位和重新核验。
