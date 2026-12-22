# C3 / C4 / C5 运行时后代链：独立源码审阅

本记录区分具体源码审阅、格式/应用检查与实际运行资格。共同基线是 C1/C2 whole tree `45caf5b958603099b5e0ed19745fa2d8d1c53647`、codex tree `5ee4032550726466e550087f3015dbf110788a8b`；其 62 PASS、2 个原有 skipped 不包含以下新增集成测试。

## 固定输入和阅读范围

| 范围 | SHA-256 | root 实际阅读 |
| --- | --- | --- |
| C3 数值实现 | `43e12a8cdbd64c1ab595882ec60c4a6c83cccd1bc88985a69a917d3673aa260d` | 完整 `fixed_anchor_readout.rs` 与先前独立审阅的六项数值测试 |
| C3 slot APPLIED.json | `ead7f1bc365da487299ba0b5bdd73ffe3fc7efe6a30a4b68ad9d668eaf8e300a` | 完整 fit、Prepared 来源模块、八项新集成测试源码 |
| C4 18 路径补丁 | `80dbde2fe41bd29bb90b73de6ada7de8ca67a48aa3db15463695c3b52837d158` | 六个完整生产模块及 README |
| C4 manifest | `cbcf013c5307b2c9f3684a8c21df52a2e94bfe6e94a5c6cc3ac5a7f072db0e00` | 包括 restore `dbc8f522…`、codec `8ab76c14…` 的完整文件 |
| C5 12 路径补丁 | `81fc0460c02191b44b3aec9d20e4a97f042057207dcc2879f1d233e4415663b1` | 11 个完整生产文件及 lib.rs 四个 export 的精确差异 |
| C5 manifest | `af7c2067cc776096afe03ad7762c844f503077f90fd521f7dbf31b954036f585` | 对应 main 独立 production-v1 交付 |

各独立补丁的树不能替代组合树。C3 slot 源码为 `a836081877e5d04a7b0c0e3ef50192049fd7736714b77b448a76599f2f87f038`，来源模块为 `18b4f1aabfaf5154d3f0eb8aeb92729ac222131169b2bc9b9b8df36f0a369a84`，八项测试文件为 `432bf5a9f169a162f5280e752de89bf2e86ab32e10a124686466cb95331cd2dd`。

## C3：无参数变化也要保留可继续使用的输入

固定 g1 anchor 定义累计目标，实际 g2 提供当前服务身份及非 action 参数。g3 使用新 action 参数，并保留 g2 的 value、uncertainty 和阈值。数值诊断 head、候选 head 与正在服务的 head 分开。

原 wrapper 仅在私有对象中保留 Prepared，未给调用方续累积入口。新增 `RidgeReadoutFittedCandidateV1::into_fixed_anchor_state()` 按值消费候选，移出原始 scope 下的完整成员/矩状态；它不续发后代权限，后续 extend、prepare、fit 仍重读实际 owners。

测试源码实际经过第三条唯一行、NoActionChange、C4 `NoParameterChange(fitted)`、取回状态、第四条唯一行、重新 grant/prepare/fit。第三行具有零未量化残差而仍有非零截距矩贡献；检查成员保留、数值 snapshot 改变和后续 action 变化，并检查数值阶段没有改变 slot/registry。

fit 的 `parent.take()` 之后错误或取消会关闭消费者。取消测试观察真实 SQLx worker 的 tracing phase。预算为有限同步求解前后的 elapsed 检查与数值 backing-storage 界，不是同步抢占或实测 RSS 上限。

## C4：原工件恢复与当前来源验证

V3 pin 同时固定原 g1、实际 g2 predecessor、实际 g3、规范数值 snapshot、原 λ 和双授权闭包。构造使用 `fit.head()`；优化诊断对象不能充当 g3 payload。

发布使用新的完整 CAS，并允许同 epoch 内普通推理推进 tail，只要求原 fit capture 仍为有效历史 prefix。epoch advance、冷重开旧 capture、pending 和来源撤回仍拒绝。NoParameterChange 返回原 fitted 对象。

冷恢复接收调用方打开的六个原文件，读取原 request/签名字节，重建旧 canonical state 后逐字比较，复验新目标授权并加载原 g3。代码没有拟合、签发或发布入口。32 MiB envelope、64 batches、每批 4096 行/relations、总 65536 relations、64 项来源并集的界限保留。

历史 ACK 不构成当前权限。发布后才发现来源失效的错误保留实际 ACK。staged write/sync、调用方 rename/目录 sync 与 owner publication 分开，不声称跨 owner 原子提交或整机历史防回退。

## C5：模型 CAS 与推理尾部

注册绑定实际 slot、原生 journal/witness 文件对、Memory 对象、Ledger 借用及既有 selector/artifact owners。公开 identity 是可信主机保留的启动观察；Decoded Registered 不能直接构造活跃 owner。

同进程 Ledger/Memory 约束与 B 进程从原持久文件创建新的实际 owner 分开。冷启动无需复现 A 的旧指针；固定文件对也不证明跨任意新文件对的全局 namespace 唯一性。

Registered version 绑定 namespace、head、active binding 和 epoch；普通推理增长 tail 不改变模型 CAS。AdoptG3 要求实际候选、当前 selection 验证、同 epoch 历史 capture、无 pending 和实际 predecessor。journal/witness 提交后 g2 退休；后验失败保留 adoption receipt，关闭消费者，不退回 g2。

V1 打开入口拒绝 Registered 原文件；registered-g2 恢复入口拒绝已 AdoptG3 的原文件。g3 恢复使用原 V3 工件与独立保留的可信 registration identity。原 selection 是已提交历史，当前 g1/g2/g3 与两组来源仍复验。这个实现不等于完整 CellDefinition、canonical CNS 或任意 g→g+1。

实际 execute 为 durable Begin → 原生 forward → 当前来源后验 → durable Complete。readback 复验后返回原输出且不重复 forward。取消保留 durable pending/历史并关闭消费者。恢复沿用一条完整未 ACK 帧和不完整尾部的独立处理。

仍需实际集成检查注册→正常发布→采用时 namespace 稳定性、A/B 原文件恢复、旧新来源分别撤回、取消、stale epoch、原选择身份与 g3 forward/readback；源码阅读不代替这些执行。

## 功能资格边界

root 已独立读取正常库门槛 `1a29c5ce1ac-d253-82c1` 的权威 exit 0 与 RESULT。whole tree `3b9e031a071f1612e983aa2f88ce56bcfb81a6b8`、codex tree `eb5b883d1bcd13829b99167ffebad5b4477f3977`，13624 条路径，source_mismatches 为空；RESULT SHA-256 `eef74a56c7c953bf0f17e726b20962a9507aa2eacad489cbd24f834e9d749942`。这是正常 just test 的 neuron + intelligence 库门槛，wall 43.5133 秒，不是 Agentd 新链集成资格。

本记录完成时，静态审阅未发现确定的组合阻断；完整 Agentd 门槛、后续 fix/fmt、最终源身份及 GitHub 发布仍按各自原始结果更新。没有把库资格记为 g3 已采用或 foundation model 已完成。
