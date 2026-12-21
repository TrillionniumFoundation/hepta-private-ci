# A4b Stage 1：数据 journal facade 的独立复核

## 结论

**PASS_FUNCTIONAL_WITH_DECLARED_LIMITS。** 限定的数据存储接口、原存储复用、已执行的定向测试及最终源码/证据绑定均一致；没有发现需要阻断该 Stage 1 功能的错误。冻结合同中“每个 Rust 文件不超过 500 行”的字面条件存在明确的既有 lib.rs 例外，不能报告为全部门槛通过。Stage 1 没有实现完整 temporal durable attempt，后续 live permit、原 A2 attempt 和 typed completion 仍须单独验收。

独立检查只读取原始工件，没有重新运行测试、credit、训练或 native 实验。原 303 个基线文件、306 个实测输入、32 文件交付、8 个 A4a 原历史 fixture，以及最终格式化前后字节全部核验；结束时 369 个已审阅文件保持不变。

## 固定来源

| 对象 | 固定标识 |
| --- | --- |
| 执行前合同 commit | `0a2dfd1d422bca5501b059b6b3680118d16cd133` |
| A4a 产品基础 | `2a361f8fb985e2243dab2fb352cadf44e91debff` |
| Stage 1 发布 commit | `af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225` |
| Stage 1 证据树 | `d2de5ff242a04f8461f3bb3e581ac6797d90f493` |
| 作者 PROVENANCE SHA256 | `936c05ccd484329cd514769727c8355654e67c1644b1672b94e3d71f4b2a9673` |
| 成功测试 source manifest SHA256 | `c9229d3c4f075ace978cdd7bc495259716c146eedc56c69e8c4ea2caa3ead04b` |
| 原 frame_store SHA256 | `8af6064b7a1278bf66a1a51c76b35b1e8b403e449ecd9e4bc116db33bd51df72` |
| 独立 REVIEW_RESULT SHA256 | `dbef3ad3b58a6f15266805a6ca7ae2ba697958092d9252f463538754ce340ec7` |
| 独立 CHECK.py SHA256 | `cdcb1c6e78e9368efbbe1798ececa67e1b0ba2dfe46d6827d499fda843ca8629` |

[固定执行前合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a2dfd1d422bca5501b059b6b3680118d16cd133/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/EXECUTION_CONTRACT_ZH.md)与[合同适用范围补充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/af7cf38b8856bb5f28ee0daab0b6cc4aa3efe225/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/CONTRACT_QUALIFICATIONS_ZH.md)分别保留原计划和实际执行口径。没有修改原合同字节来消除偏差。

## 功能接线

新 facade 的字段私有，仅公开 open、binding_digest、readback、append 和 recover。内部实际使用原 `Store<Extension<P>, W>`，原 LockedFile/witness/fsync/CAS/两帧恢复代码逐字未动；没有复制另一套持久化实现。

扩展 profile 的固定文件 MAGIC 为 HPTXFR01，frame domain 固定。完整 profile ID、非零 schema、固定 payload cap 与完整 owner bytes 编入存储绑定。owner bytes 限于 64 KiB，payload cap 为 1..=1 MiB；两帧加 40 字节 header 的长度在进入原 Store 前检查数值转换和上界。binding digest 只表示数据关联，不认证调用者或发放 live 权限。

append 的实际顺序是 require_healthy→长度检查→纯 transition→原 persist→成功后更新 status。持久化不确定时返回原错误，readback 仍要求健康；recover 仅复原历史数据。它没有 learner、propose 或 permit 构造入口。

纯度、owner 不可变性与完整编码是受信 profile 实现的合同。Rust trait 签名本身不证明无副作用，也不隔离任意第三方实现。此限制已在作者 README 和本报告明确。

## 原有代码及格式化的绑定

从 Git 固定对象直接取得旧 training.rs 和 lib.rs，并核对准备快照。删除新增模块注册/导出后，training 的原内容完全相等；lib 删除新增两条导出后与原文件完全相等。另有 22 个 raw/strict/A4a 相关文件逐字保持不变。

最终 just fmt 后没有重新执行测试。保留的 PREFORMAT_SOURCES 精确匹配成功测试 manifest；新 facade/test 的非空白词法 token 一致，仅含格式化及尾逗号变化。training 的新 module 注册被排序，原业务代码不变；lib 本身与实测字节完全相同。上述静态比较不被描述为“最终格式化版本已重新实跑”。

四个产品文件共新增 349 行、删除 0 行；新增 facade 为 164 行，新增 test 为 179 行，training 为 267 行。原 lib 从 577 变为 579 行，仅新增两条公开导出。因此统一 500 行句子没有字面满足。根代理已在固定补充中说明：原 AGENTS 将非测试 Rust 模块 500 行作为目标，约 800 行以上优先另建模块；此处新业务位于独立模块，保留旧 lib 两导出的受控偏差，避免扩大无关重构。本报告不将这一偏差改写为所有文件门槛通过。


## 实际执行记录

| 轮次 | 保留的实际结果 | 本轮覆盖 |
| --- | --- | --- |
| data_round1 | 编译退出 101，E0283，未进入测试 | 测试中的 Journal::binding_digest 未明确 W 泛型 |
| data_round2 | 3 passed，0 failed | 实际两帧与冷读、schema 分离、completion lost ACK 后原 Store 恢复 |
| raw_legacy_round1 | 1 passed，0 failed | 显式单独执行原历史文件 cold probe |
| raw_gates_round1 | 17 passed，0 failed，2 ignored | 现有 raw candidate/NoUpdate/error/consumer/budget/lost ACK/process exit/file lock |

从失败到成功，306 项源码清单只有测试文件变化，具体为补上 FileAnchorWitnessStore 泛型；失败日志、原失败源码与两个 manifest 都保留。成功的三个轮次使用同一份测试 source manifest，所有执行前后 source_changes 为空。日志保留了实际 just test --offline --locked 的范围；未将这些定向门槛描述为全 workspace 测试。

17 个 raw 测试条目含过程辅助测试，不是 17 个独立科学样本。两个 ignored probe 没有算作 passed；本阶段另行显式运行的只是 cold probe，最初原字节 writer export 属于 A4a 历史执行。

原 8 个 A4a fixture 的长度与 SHA256 逐个核对，覆盖 admitted/completed 的真实 journal、witness 与四个 JSON 配套对象；与新冷读回执完全一致。新 Stage 1 数据测试则在真实临时文件上执行断言并记录 digest，测试结束会删除临时目录。它没有另外归档这次新产生的二进制文件，不能称为保留了全部新的冷恢复样本。该限制已列入作者 README；Stage 3 的 typed 文件需要单独保留。

## 闭合范围与下一阶段边界

本次闭合的是公开而有限的数据 journal 接口、原 Store 复用、原 raw 历史文件可读性及相应证据绑定。Stage 1 新 temporal credit 调用为 0；现有 raw 回归仍会执行原 ridge 流程，两者不能混为“整个验收没有任何学习调用”。

Stage 2/3 仍须分别核对：

1. 从真实 A3 CURRENT 入口冻结完整 A2 inputs、完整请求与源 head；cold 路径只做无执行的身份/格式检查，不构造 live learner/permit。
2. admission material 对 request、scope、base、frontier、dataset、profile、generation、mask 和预算的检查与 A2 实际门槛一致。
3. run 再次检查当前源和实际 owner，并消耗一次 live permit。源复核或 A2 前置拒绝可能没有原 attempt；此时保留 AdmittedUnknown 和真实错误，不制造 completion。
4. consumer entry、原 attempt 是否存在、实际 credit 调用数分别记录。恢复出的 AdmittedUnknown 不足以推断历史调用数为 0；0 只能来自本次已知前置拒绝或真实原 attempt 的计数。
5. cold read/recover 不重跑 credit、不重新计算 candidate、不恢复 permit；实际 admitted/completed journal、witness 和 canonical material 必须能逐字回读。
6. 此处有限持久化仍不关闭 selection、adoption、next-run-consumption、真实用户轨迹授权或 RSI；这些只能由后续各自证据支持。

这些是对冻结合同的可执行解释与后续验收点，不是本 Stage 1 已完成的能力。

## 可复核附件与成本口径

本目录的 REVIEW_RESULT.json 保留逐项计数、实测/最终源 pin、测试回执 pin、8 个原 fixture pin、行数偏差和未闭合项。CHECK.py 是本次只读核验程序；REFERENCE_INPUTS.json 保存直接从 Git 固定对象取得的合同和父源码，避免把准备快照误当原版本。

检查读取并对照 retained bytes，没有启动作者测试、native、credit 或 fitting。四轮作者命令的记录 wall time 分别约 7.925 s、6.577 s、0.048 s、0.553 s，包含失败编译与对应进程范围；独立 retained-file check 的记录约 0.054 s。这些均不是学习收益或系统吞吐 benchmark。

**结论限定于这些已固定对象和实测范围。** 未发现数据 facade 的必要功能修正；字面 500 行合同例外、格式化未复跑、新测试临时二进制未归档及后续 durable attempt 边界全部保留。
