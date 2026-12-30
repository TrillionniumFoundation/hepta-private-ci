# 正式 Runtime 权重门与 HIA 条件恢复链的最小接入差距

本审计只读固定 Runtime 源码 `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3` 及已经完成的研究回执。没有修改 Runtime、启动编译、执行 HIA、运行模型、修改配置或新增 CI。`SOURCE_IDENTITIES.json` 绑定 14 份源码；本地提交与远端提交不同，但完整 Git tree 相同且本地工作区干净。该源码的完整 CI 仍须独立取得终态，本报告不授予 CI 资格。

## 结论

已经跑通的 v2 链证明：原生工件 API 可以发布真实 A3 修改，HIA 核可以对绑定的既有三行 PRICE logits 判定严格改善失败，受控协调器随后确实使用原生 API 恢复字节。它还不是正式 `weight_guarded_linear_patch` 内部的 PRICE 质量事务。

最小接入差距有四项：**被评价函数的精确定义、模型输出的受信来源绑定、HIA 核的正式执行入口、原生事务与恢复记录的版本化整合**。单独增加一个 JSON `metrics` 字段不能补齐这些差距。

有两个容易混淆的事实必须保留：

1. 现有 Runtime 线性前向支持每维 `1..4096`，A3 `[1,768]` 在维度范围内。本路由的障碍不是 768 超过 256；后者属于另一个 Hepta Neuron affine 编译器的合同。
2. 现有 `ActionValue` 已能对真正的多输出线性头做列方向 argmax，提供 one-hot realized values 时即可表达样本准确率。实际 Laya A3 是一输出低秩因子，七个 PRICE 候选分布在不同输入行，并且完整 PRICE 还包含其他固定参数及算子。该 A3 的单独前向不是完整七候选 PRICE logits。

## 1. 已有正式路由到底做了什么

| 组件与准确源码入口 | 当前合同 | 与本次接入的关系 |
|---|---|---|
| `src/mcp/server.rs::weight_guarded_linear_patch`，约 3016 行 | 先取得 `effect_owner_fence::admit_new_effect`，再调用 `weight_guard::evaluate` | 已有正式 MCP 注册及效果所有权入口；研究 Python harness 没有替代这一入口 |
| `src/mcp/weight_guard.rs::Objective`、`GuardedPatchParams`、`score` | 仅负 MSE 与按同一行输出列选择 realized action value；参数拒绝未知字段；不存在外部 logits、metrics 或执行回执参数 | 不能把已有 Torch JSON 直接作为正式质量判定的受信输入 |
| `weight_guard.rs::evaluate_with_roots` | 从固定父源前向，发布一个候选，再从真实候选 artifact ID 前向；所有候选约束通过且 `gain > minimum_gain` 才接受 | 现有真实性来自内部重新读工件并计算，而不是调用方声明的得分 |
| `src/mcp/weight_forward.rs::matrix_extent`、`check_inputs`、`calculate`、`forward_with_roots` | 一个 F32 rank-two tensor，1..64 输入行，4096 维上限、1,048,576 权重、16,777,216 MAC、16,384 输出值；顺序 F32 乘加；可选每输出共享 bias | 真正执行 Rust 数值前向；没有任意图、逐候选偏置、RowLoRA 合成、GELU 或 PRICE 候选分组合同 |
| `src/mcp/weight_artifact.rs::apply_with_roots`、`restore_with_state` | 精确源 SHA、旧字节、工件 manifest 与真实 ID；恢复产生反向修改的新隔离工件 | 可继续复用；没有修改源文件或生产指针 |
| `src/mcp/weight_guard_journal.rs::canonical_request`、`evaluate` | 有界持久记录绑定请求、roots/state、具名源码指纹；每次重验完整 guard；未完成 intent 的显式 reconcile 强制拒绝并恢复 | 不能把旧线性 receipt 改名为新 PRICE receipt，也不能凭已有完成记录跳过重新鉴定 |

现有 guard 的拒绝分支还会检查恢复后的**完整源 SHA 和线性预测**等于父源；恢复失败明确返回 `rejected_recovery_unverified`。其 `FirstPassageMass` 是三通道概率质量约束，未定义实际 PRICE 分类任务，也未实现 Reset 动力学。`max_update_l2_norm` 只约束本次已认证 F32 字节差；它不涵盖 caller bias、环境变化或跨次累计漂移。这些限定不能在新后端中被隐式丢弃。

源证据：[guard](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight_guard.rs)、[forward](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight_forward.rs)、[journal](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight_guard_journal.rs)、[artifact](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight_artifact.rs)。

## 2. 受控外部链已补齐的部分与边界

`conditional_native_restore_replay_v2/RESULT.public.json` 的 SHA 为 `7ccf5b7488124bc456b0f59187178ba99c24cafc5ea6cbcee8fd75fb1fd743e1`。真实执行一次 patch、15 次 HIA ABI 调用、一次 restore；质量 `0/3 → 0/3`，决定状态为 0，明确进入拒绝恢复分支。两次原生工件回执均 `reused=false`，候选完整 SHA 为 `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68`，恢复完整 SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

这是已经知道结果的历史集成重放。三行 logits 来自 `full_forward_cpu_v2` 的既有结果 `ec60840822dc3e0e762f645cb7ea01419332dd1148bc0cb5b86511c8678bf`；本次没有重新运行模型、盲测、重新拟合或增加科学样本。本次通过真实 ELF 调用既有五导出组件中的四个入口：begin 2 次、row_first 6 次、group_add 6 次、decide 1 次；row_finish 为 0 次。五入口的完整组件资格属于此前 9,489 次调用。协调、传输、历史输入加载及分支调度仍由外部 Python harness 完成。

工件 API 运行的是旧 `2d6` 版本 Linux 完整 binary，artifact/tensor 组件与本次 Runtime 源对应组件相同；它不继承尚待完成的 `0d1` 完整 CI，也没有执行新增 First-Passage guard。原生 artifact receipt 中 `behavior_evaluated=false`、`production_eligible=false` 没有被篡改。条件恢复是创建恢复工件，没有生产指针切换，也没有证明完整断电恢复策略。

HIA 数值组件单独资格执行 9,489 次 ABI 调用；其中真实三行 fixture 是回归输入。状态机可检查语法、有限数、标签范围、完成度和计数，但**不能认证调用方伪造的合法状态历史、同一个标签序列或模型输出来源**。外层来源绑定仍是必需合同。完整原件及独审见 `EVIDENCE_IDENTITIES.json`。

## 3. 两个不同范围的最小实现

### A. 仅补齐“已认证线性输出 → 分组准确率 → 原生恢复”

可以为一个真正的单输出线性 scorer 增加类型明确的分组目标：将内部 `forward_with_roots` 得到的逐候选标量按声明的固定候选数分组，再送入固定 HIA 数值核。父源和候选都由 Runtime 从实际工件重新前向，不允许 caller 直接提供判定用 logits。其余旧字节验证、精确 L2、声明的约束、严格改善和恢复后验证保持原义。

这条路线复用 `weight_guard.rs` 的内部前向和原生恢复，新增分组映射与 HIA adapter 即可形成有界数值功能。它没有解决 Laya 完整图。尤其不能把 A3 因子输出、辅助回归目标或已知历史正确数改名为完整 PRICE 分类评估。

若复用当前线性 batch，最多仍是 **64 个展开后的候选输入行**。因此固定每组 `n` 个候选时只可有 `floor(64/n)` 组，不能因为 HIA 核允许 64 组就静默扩张原生前向预算。已知 `3×7=21` 行在这一行数范围内，但这并不改变被评价函数的语义。

此外，既有多输出线性头已经可以用 `ActionValue` 表达准确率，无需重复声称新功能。新增分组目标针对的是“跨输入行的一输出 scorer”。

### B. 真实 Laya PRICE 候选的正式质量事务

建议使用一个**新类型、新语义版本**的质量合同；例如提议名 `weight_guarded_price_patch`，该名称当前不存在。不向旧线性路由添加任意 `metrics` 或通用 `exec` 逃生口。需要以下四个不可省略的连接点。

| 连接点 | 具体可复用源码 | 需要新增的最小合同 |
|---|---|---|
| 工件与任务输入 | `weight_artifact.rs::open_pinned_artifact` / `apply_with_roots`；`weight_forward.rs::capture` 的同一 descriptor 全文件鉴定模式 | 父源和候选实际 ID、完整 SHA、其他固定参数 SHA、样本与候选顺序、标签、候选有效域、精度与推理图身份；不得仅绑定 adapter 名称或一个任意路径 |
| 模型输出生产者 | `weight.rs::SessionIntent` / `JobBinding` / `load_intent` / `load_binding` / `bind_job` / `status` / `read` | 为明确的固定 PRICE 图定义受控 worker 协议；只消费原 owner 的终态、完整、成功结果及受管 raw-output artifact，验证 request/profile/package/input/model/output 全部绑定；既有 generic params 本身没有这些含义 |
| HIA 数值决定 | `hia_provider.rs` 的 typed report 与 admitted request 检查、`execute`；`hia_contract.rs`；`hia_worker_release.rs` | 把固定五入口核、ABI、后端与产物身份纳入受支持 catalog/profile/release；禁止 caller 指定任意 `.so`、命令、导出名或自制状态历史 |
| 原生事务与记录 | `server.rs` 效果入口、`weight_guard.rs` 恢复逻辑、`weight_guard_journal.rs` 版本化 intent/reconcile 规则 | 新类型的父/候选输出绑定、HIA 决定、完整来源与预算记录；失败使用真实候选 ID 恢复并核原字节；保留未知效果，不凭重试生成第二个未绑定评估 |

`weight.rs::receipt` 当前明确写 `state="admitted"`、`terminal_observed=false`；这不是模型结果认证。`weight_config.rs` 的 `worker_sha256` 是强制项，但 whole-package SHA 是可选项，`native_client` 仅表示传输端。新 PRICE 生产者需要自己的完整依赖/图/执行合同，不能从一个 generic session 或 native transport 标记推导出全图原生或可信评估。源码只读没有确认当前部署存在合格的 PRICE worker profile，不能假定已就绪。

`hia_provider.rs` 已检查 terminal typed report 的 request、profile、catalog、worker、backend、native helper SHA，并保持原 owner。但研究 ELF 的五入口组件尚未通过这一公共 profile 的接入资格；现有 scalar 执行 profile 也不能未经核实便被宣称覆盖该组件。需要支持的 catalog/release 才能走正式入口，缺失时应明确拒绝，不能修改 allowlist 或绕到自造执行通道。

真实 A3 单因子修改且上游完全固定时，数学上可以研究一个受限的“固定前缀捕获 + 完整末层 RowLoRA”评价器来降低重复成本。它仍必须绑定固定前缀、基座输出、B3/scale、候选顺序以及与完整图一致的 FP32 运算约定。已有共享 bias 的单 tensor 前向并没有这个合同；数学上的仿射性也不自动证明 Torch 与 Rust/HIA 在舍入和运算顺序上的逐位一致。若只接受 caller 给出的捕获特征，应继续标为“在供应特征上的局部评估”，不能升级为受信完整图推理。

源证据：[weight sessions](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight.rs)、[worker profiles](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/weight_config.rs)、[HIA provider](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3/src/mcp/hia_provider.rs)。

## 4. 数值与来源合同不能省略的细节

HIA 核支持 1..64 组、每组相同的 2..16 个连续有效候选。它不表示任意稀疏 mask、不同候选数的 ragged batch 或价格阈值任务。全部 logits 必须是有限 FP32，`+0/-0` 用数值比较视作并列且选首项。输入 raw words 或精确 FP32 往返必须保持原值；每个打包槽只使用声明的 n 项，其余规范为零。协调器自己从初始状态构建状态序列，不能接受 caller 的“已累计正确数”。

决定 word 必须按冻结协议解析低 8 位状态、保留位、rows、n、correct 和完成度。只有显式 `status == 1` 才是数值严格改善；`status == 0` 是拒绝，`status == 2` 是无效输入。不能 `bool(word)`，也不能用 `word == 1` 判断带计数字段的 packed word。

该 HIA 核判定的是正确数严格增加。旧 guard 还要求 `gain > minimum_gain`，因此接入时必须另行保留明确的门槛语义。可以把新分类合同定义为精确整数的最小正确数差，或明确定义均值门槛的数值比较；不能忽略非零 `minimum_gain`，不能把浮点旧合同悄悄换成另一种接受集合。约束索引也必须声明属于哪一种图输出，不能将旧线性列索引盲套在分组后计数上。

原生事务需要共同绑定同一 ordered batch、同一标签、同一有效域与任务目标，及父/候选除获准修改外的模型身份。仅有两份 SHA 只能说明文件身份；还必须证明它们就是该次 admitted 模型执行读取和产生的对象。历史 `ec608…` 及 v2 回执可以作为集成回归材料，不能代替新正式请求的来源认证或独立数据。

只有 numerical gate 返回接受、来源验证完整、所有声明的约束和预算通过，才可生成“在该固定样本上的接受”回执。任何来源冲突、无效 logits、worker 未终态、artifact 身份不一致或未知执行效果，都不能产生通过结果。已确认候选存在时的质量拒绝使用其真实 artifact ID 恢复；未确认发布或恢复的效果保留为 unverified，并仅沿原 owner/同一请求 reconcile。

`weight_guard_journal.rs` 的旧语义版本是 `hepta.guard.f32-linear.exact-l2.v2.journal.v1`，且明确说明具名源码指纹不是完整执行闭包。加入 worker/HIA 不应复用旧完成记录。新 receipt 需要新的语义版本与绑定域；旧记录保留并按原义观察，不删除、不改写、不重标。调用方取消时也不能在原效果仍运行的情况下释放所有权并启动重复任务。

## 5. 具体代码边界与必要验证

实现时应先新增一个类型明确的图/结果验证模块和 HIA 数值 adapter，再接 `server.rs` / `mod.rs` 的专门工具入口。现有 artifact、tensor、norm 组件继续复用。journal 可以在已证明语义相同的底层文件操作处共享代码；不应为省几行代码直接把旧线性 `GuardedPatchParams` 的 journal 改成可接任意 callback 的通用执行器。新 schema 必须参与源码映射/ledger 同步及对应 CI，不能沿用本次 0d1 的资格。

必要的定向验证范围如下；本审计没有执行这些未来测试。

- 身份负控：交换父/候选 raw outputs、不同 job 的结果、错 package/profile/source、相同 shape 但不同样本或标签顺序，都必须在作出接受决定前拒绝。
- 数值负控：有限 FP32、正负零并列取首、非有限、越界标签、漏行/重复 finish、未用槽非零、保留位/完成度错误，以及已知 `0/3→0/3` 拒绝。已有 9,489 次组件资格不替代新 adapter 的序列化和生命周期测试。
- 接受合同：正向严格改善、等分拒绝、降低拒绝、非零 margin、所有声明约束、精确 L2 与实际改动字节一致；完整图或固定前缀模式必须准确标明各自范围。
- 恢复与持久记录：候选发布前后中断、来源不确定、恢复失败、写 journal 失败、同一 owner reconcile、代码版本变化不复用旧通过记录；确认原文件始终未改且恢复 artifact 完整 SHA 相等。
- 资源与进程：原 owner、EOF、截止时间、累积调用预算、CPU/内存、parser 子进程与父限制兼容。v1 的 FSIZE 冲突和 v2 的修正应作为已知回归；不能降低 parser 本身的保护或提升不兼容的外部 hard limit。

以上是实现合同及代码位置建议。它不声称已经存在新 MCP PRICE 工具、不声称已验证可信外部结果导入，也不把 Rust 协调 + HIA 算术 + Torch 推理的组合称为全栈 HIA 原生。当前最具体的可复用成果是：原生精确工件链、经过真实机器码资格的分组数值核、一次真实拒绝后条件恢复，以及各自明确的版本与来源边界。
