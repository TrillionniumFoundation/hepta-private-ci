# Chain 当前源码从接收到消费的路径

固定 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)。[统计与逐文件命中](chain_sources.json) · [复核程序](source_scan.py) · [模块成熟度审计](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/984e9c48f3d3c491d9154bef586d7b9cea9a9450/qualification/cell-routing-20261226/AUDIT.md)

**链端已有接收、候选评估、预算和结算部件。此次没有找到同一次普通 Hepta 任务经这些部件到实际消费者的连续证据。** 可先复核外部任务结果，不能仅凭动作模仿回放计酬。

| 逐字节校验及检索范围 | 路径 | 不同内容 | 物理行 |
|---|---:|---:|---:|
| Rust | 1,829 | 1,770 | 814,118 |
| Python | 1,830 | 1,667 | 525,793 |
| Markdown | 1,236 | 1,230 | 180,410 |
| Cargo.toml | 69 | 58 | 2,094 |
| 主工作区 Cargo.lock | 1 | 1 | 1,757 |

目录合计 4,965 条路径。统计含示例、测试、注释、历史证据副本和路径字符串。全范围做字节与标识符核对，下述接口另追踪调用。没有逐行人工审阅所有路径，也未编译整个工作区。SHA 与文件大小在接收时对照固定树，程序另对照 Git blob 并生成有序路径和内容标识的整体摘要。

## 逐段核查

1. [成果交接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs)将撤回头、注册表、任务范围、导出授权、有效期与评估方案等纳入期待的上下文。对应的 [Hepta 端](../../codex-rs/hepta-learning-artifacts/src/admission_v3.rs)产出绑定撤回头的准入结果。两个仓库的结构和拥有者不同，端侧产物单独不足以确定链上上下文。
2. [SP27 示例](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-research-protocol/examples/sp27_03_authorization_adapter.rs)确实引用了接收类型。三份 Python 文件对该示例名的精确命中均为 CI 路径字符串。26 个工作区包中没有其他包直接声明依赖 trnm-research-protocol。单独二进制、外部调用、动态生成、别名和另一个仓库的适配器都不能由此排除。
3. [评估执行器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs)调用公开评估逻辑，含资格排除后的采用判断。[节点观察](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/evaluation_observation.rs)可报告相位和确认信息。独立任务来源、科学质量和用户真实获益仍须另证。
4. trnm-pon-node 普通依赖中有 trnm-service-settlement。[需求证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/demand_evidence.rs)和[异步代次](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/store/async_w1_generation_v2.rs)使用原生预算接口。[双边消费内核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-service-settlement/src/lib.rs)的 ConsumptionSettlementStoreV1、ConsumptionReceiptBodyV1 在 Rust 中各有三份文件命中，均位于该结算包内。预算申请不能替代实际推理消费。
5. [上游责任划分](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/NEXT_HEPTA_OWNER_BINDINGS_V1.md)仍保留普通任务接入条件。最有价值的下一份证据是相同 operation 和代次上的授权来源、同预算对照、有效终局、原始运行时读回、独立消费确认与撤回后拒绝记录。本分支不合成这些事实。

[工作区](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/Cargo.toml)标注生产共识未启用。26 个包按名称和版本核对。范围内普通依赖 26 项，条件依赖 1 项，开发依赖 2 项。以每包内部依赖名并集对照 Cargo.lock，无单边差异。没有解析实际目标特性、第三方图或编译宏。开发分支文件、其他后缀和工作区外的锁未计入。

## 复算

CHAIN 为上述固定提交的干净 Git 工作树，使用原始换行。脚本仅读源文件，不运行被审计仓库中的代码。

~~~sh
python3 -B -m unittest test_source_scan
python3 -B source_scan.py "$CHAIN" chain full | cmp - chain_sources.json
~~~
