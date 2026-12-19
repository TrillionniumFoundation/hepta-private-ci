# 固定 main430f 的 Objective→Neuron→Prompt 新增生产源码审计

## 结论与范围

本轮新增全文审阅14件、203712 B、5414行：13件生产源码172461 B/4600行，1件测试31251 B/814行。
固定版本为 `430f7da79585611adc14e192c1c349aa822f37ee`；这不是“当前最新main”断言，也不是全仓语义审计完成。
逐路径与六份命名旧账本去重均无重复；全14件原字 independently SHA256/Git SHA1 核对一致，账本保存具体范围。
另复用旧已全文的 Agentd runtime/lib；ext/hepta-prompt 只读342–492行接口验证，不计新增全文。
只做静读与纯数据身份/差分核验，未执行AST、Rust、测试、formatter、模型、H或ref写入。

最直接的接入问题是：生产 Neuron V1 只接1..512维Q24特征，而研究编码器的单模态输出是768维；四路拼接更不符合此合同。
另一个会影响NDU成本闭环的接口差异是：InferenceControl已返回的失败/取消/indeterminate receipt 在当前Neuron适配层被压为错误枚举，调用者不能仅靠此返回恢复原资源记录。
已有的V2模型绑定、私有prepare→commit和witness恢复必须保留；不能再把这些已实现部分写成“全部缺失”。
Prompt的真实生产消费者是受授权的DeveloperInstruction注入及provider发出/终态记账；这条路径尚不等于四模态decoder或联合输出价值控制器。
另附一个正常cleanup错误分类的最小候选：原状态本身完好，却可能对合法non-final历史返回CorruptState。候选+94/−2，未测试。

## 逐件完整阅读身份

| 编号 | 文件 | Git blob | B / 行 |
|---|---|---|---:|
| S1 | `codex-rs/hepta-agentd/src/objective_runtime.rs` | `1bbc54f28975f1939e280148407cb366ef4408ff` | 26298 / 652 |
| S2 | `codex-rs/hepta-agentd/src/objective_input_replay.rs` | `32dc0fa79b03d891b1a00e8e345f294eef48503b` | 13629 / 367 |
| S3 | `codex-rs/hepta-agentd/src/neuron_runtime.rs` | `58b196367826f87b9a0c65f7d24fd229b8d47413` | 2221 / 70 |
| S4 | `codex-rs/hepta-agentd/src/prompt_runtime.rs` | `c94b0503ffe74b12c832d635214bc3cc7cf88bb8` | 49001 / 1321 |
| S5 | `codex-rs/hepta-agentd/src/objective_input.rs` | `b50346687a142d8a50bdbc8bb7b2d6d32973c788` | 8439 / 228 |
| S6 | `codex-rs/hepta-agentd/src/prompt_runtime_tests.rs` | `e47c02a692de23d56e4c60cf44190dc1d71a53d3` | 31251 / 814 |
| S7 | `codex-rs/hepta-intelligence/src/neuron_runtime.rs` | `d8ec317e73cf73b8e971654d977ca436053a018f` | 975 / 29 |
| S8 | `codex-rs/hepta-neuron/src/runtime.rs` | `2495a6f7ade8534c8a144e592d83171d78194311` | 15566 / 419 |
| S9 | `codex-rs/hepta-neuron/src/inference_control.rs` | `4a18bed8ebb8299de2e23001f89924a14a6ecf03` | 5438 / 128 |
| S10 | `codex-rs/hepta-neuron/src/runtime_types.rs` | `79eb64c6dbbcb8cf09f6178352fc73c626eae2f4` | 21476 / 610 |
| S11 | `codex-rs/hepta-neuron/src/runtime_bound.rs` | `a1aae857d0d33c4263945cbfcc323fddea5c2ca2` | 5943 / 155 |
| S12 | `codex-rs/hepta-neuron/src/runtime_prepared.rs` | `108f8ba75c2ed18ff796aac36a2448db46676bec` | 9329 / 239 |
| S13 | `codex-rs/hepta-neuron/src/runtime_output.rs` | `c3e48797c098c0cfae913e13d009e6d46f3fb22a` | 3492 / 82 |
| S14 | `codex-rs/hepta-neuron/src/runtime_binding.rs` | `53cd320f74c8d448b6c00beadc36d07c82c8be95` | 10654 / 300 |

所有文件正文已全文读到，不以目录盘点、搜索结果数量或下载完成冒充语义审阅。
旧账本：21515e3（30件）、5680a78（NDU13件）、2dc08c0（生产接线）、6b7fcd3（原55件）、3292849（推理12件）、084f3ed（currentness18件）。
完整SHA256、全文范围、复用/partial列表与每项未执行状态见 `FULL_READ_LEDGER.json`。
root AGENTS为 `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`；相关七个嵌套候选路径正常404。
默认分支搜索只用来定位ext类型文件，结果索引版本14454b9没有被写成新的main观察或固定源。

## 1. Objective入口已经真实接通，但它不是原始四模态encoder

S1 的 ObjectiveRuntime 处理经过AuthBus验证的结构化ObjectiveStart，冻结profile、owner generation/fence，创建/读取durable RunStart发布证据，再复核当前信任。
源码开头明确不编译自由文本objective。32KiB source JSON、48KiB body门是这条结构化消息路径的边界。
S1 可选观察是在正常准入完成后调用；容量拒绝只记录诊断，不改变原Objective任务成功语义。
S5 私有构造的观察行绑定owner/spawn/lifecycle generation、objective/body/source身份，并维持DENY_ALL。
其容量只计算两份目标字节vector；源码明确排除其他开销及调用者持有的Arc克隆。因此不能把“16MiB”写成进程RSS或全对象严格内存上界。
S2 有实际Memory create-only存档、固定revision/document/consumer purpose、read_shared_experience与逐次sharing重验。
这些是历史输入的读取权限和provenance；它们没有自动授予训练、模型更新或当前Objective重放权。
本轮14件没有一条把该观察行直接转成四路媒体bytes、实际encoder forward、带参数身份的Neuron feature request。
这不推导“全库没有learner”：研究分支真实Terminal owner→fit→publish/load/use及后续attempt settlement已另立实际源码账，本审计不覆盖或撤销那些进展。

## 2. 明确的特征合同差异：768不能直接塞入512维V1

S10 的 `MAX_INPUT_FEATURES=512`，config检查input_feature_dimension，tick输入是Vec<i64>的Q24特征，元素范围受±8限制。
S9 将这些已编码特征交给真实NeuronInferenceControlPort，并校验返回的feature receipt；它不接文字、PCM、图像或视频原字节。
研究first12 V2的768维输出是另一条已收件的实际结果（DELIVERY `23b194b4f3eed6ab3f0718842701c082dbb51d7b`），不能据此称生产V1输入已就绪。
单路768或4×768直接拼接都不满足当前V1形状；这是接口不相容，不是当前V1校验的缺陷。
研究typed初值V2的16维h0在维数上可容纳，但其权重、模态槽/缺失mask、归一化、F32→Q24规则和标定仍须绑定到真实生产profile。
不能通过截断维度、静默提高上限、把缺失模态视为任意零向量，或仅补一个digest字段来宣称同一encoder目标。

最小可审阅实现应分两块：
1. 定义版本化的typed feature profile，冻结实际encoder/processor/typed投影/模态顺序及Q24舍入；从真实模型输出生成有界features，拒绝NaN、overflow和不匹配维度。
2. 在现有InferenceControl owner边界连接真正producer和完整receipt，随后通过现有final-use/tick入口；不增加可由caller伪造已执行receipt的旁路。

必要验收包括四种单模态与缺失组合、次序交换、投影/processor身份不符、量化边界、同样输入精确重现、owner失效时拒绝。
量化误差与初值信息损失另计入NDU误差预算；feature hash相等或16个有限输入无碰撞不能代替总体充分性与控制收益。
这一步尚未实现，本轮没有替用户选定一个未经验证的投影来掩盖剩余问题。

## 3. 生产Neuron并非任意模型callback；已有V2身份与恢复

S3 的 AgentdNeuronOwner 是真正拥有runtime和port的长寿命wrapper；S7是把tick送进同一受控runtime的薄入口。
但S3文档明确其构造不等于daemon启动激活。本轮复用的完整Agentd runtime574行中未发现该owner的直接构造；不把这项局部调用观察推广成全仓不存在消费者。
S8 非test任意NeuronModelPort tick拒绝MissingFinalUseAuthorization，生产必须走现有受控调用；不能为了encoder演示删除cfg或返回占位批准。
S9 成功分支校验原feature receipt、真实runtime tuple、drive/prediction与测量，再构造输出；模型摘要不是权限。

S11/S14已实现 `bootstrap_bound_v2/recover_bound_v2` 和完整runtime tuple持久绑定。
tuple包括encoder/head/weights/tokenizer/preprocessor/quantization/runtime/device/normalization、维数、标定与资源配置。
它将整个tuple承诺纳入native model identity和checkpoint；V1 head-only历史没有被重新标成V2。
新建先建立空journal锁，再写独立binding记录；完整record采用独立锁与受限长度。
recover要求实际已有record和witness，不以外部metadata替代已提交的binding，也不补写缺失历史。
这关闭的是“这套固定生产源码完全没有模型tuple绑定/恢复”的旧描述；不证明该实例已经在daemon中部署，也不证明任意encoder共享参数可接受。

## 4. prepare/commit失败边界与全局成本尚不能合并

S12 的prepared token私有、不可clone/解码，从当前owner incarnation和真实模型调用生成。
commit重查owner/config/input/frontier/witness，再写journal；失败后的pending保留原output供同输入witness reconciliation。
witness提交不确定后重试不再调用模型、不再appendjournal；这是应复用的既有恢复路径，不应误判为“失败后可以重算并覆盖”。
S13的execution_micros覆盖原定义的模型/稀疏kernel/journal窗口；S12明确排除Ready等待、witness CAS和reconciliation。
这些字段不能直接充当全局NDU的全部elapsed/成本，也不能因为返回abstain而把此前计算费用清零。

另有准确的局部信息丢失边界：S9先取得并验证NeuronFeatureReceiptV1，然后对Failed/Cancelled返回Rejected，对Indeterminate返回Indeterminate。
上层 `NeuronModelError` 只有三个枚举，S12的 `model.execute(...)?` 不会返回原失败receipt/已观察资源。
这不是证明inference owner没有独立journal；本轮没有全文追完那个owner全部消费者，不能冒称成本原件已在系统中消失。
但若NDU训练/控制只消费Neuron tick的这个Result，就不能凭它完成失败成本结算。
最小后续是绑定真实inference attempt的版本化结果/观测引用，保留验证过的原失败receipt与unknown；在拥有者的durable admission→terminal边界结算，不能填0或复制调用者自报资源。
此项与已实现的Terminal-table训练attempt journal是不同路径，不能互相冒领覆盖。

## 5. Prompt输出的实际意义与一个正常cleanup问题

S4 的实际链是optimizer exercise→registry dereference→exact tokenizer/context compilation→staged DeveloperInstruction。
provider发送前记确切dispatch，终态继续按精确请求绑定落盘；未知或Indeterminate保持阻断，不盲目重发。
这条路径使用的是文本注入与provider请求状态，不是音频/图像/视频decoder，也不提供联合payoff/一般g的Bellman backup。
真实bounded历史上限256 staged/1024 dispatch/1024 terminal及8MiB状态仍在；本审计没有批准删除历史以绕开容量。

正常cleanup分类存在一个小缺陷：
- NotDispatched和Delivered/end_turn=false是合法、已观测的non-final终态，原代码为重试保留stage。
- has_unresolved_dispatch对它们返回false；clear_turn尝试删stage，随后validate_state因缺required stage返回CorruptState。
- commit_state在克隆上验证成功后才持久化，因此原state没有被破坏，不能写成数据丢失或安全漏洞复现。

已准备独立固定前像候选：
`prompt_runtime.rs` c94b050→369042468d8c3dfb96b74e8376504775a7dd2f47；
`prompt_runtime_tests.rs` e47c02a→82611aacf804db6a82cb8cf215550054a75f689f。
PATCH `c0ff2c708e79820bd0617b4e1fda0fefcdcac2a6`，合同 `97b36c13f20ecceb95ac152cddce647cebe87469`。
两前像又在研究source aeea160d0d9070dc733fea2496d15cb8d928bbb7完整取回，逐字相同；其他14件没有被假定与研究HEAD相同。
候选提前返回已有StageConflict，保留unknown拒绝、全部历史、正常重试与final释放；+94/−2，新一条持久owner/drop/reopen全state验证测试。
这不是实际测试结果；独立静审peer `69a56b3f30f45dac007d06262308fecd4159d983` 已完成，实际crate test/fix/fmt仍待ROOT固定新source后验收。
如产品需要non-final后真正终止并清理，应另设计显式结束语义并保历史；不能伪造Rejected或删记录来“修复”。

## 6. 本轮阻塞矩阵增量

| 项目 | 本轮可确认 | 仍需验收 |
|---|---|---|
| Objective原始输入 provenance | 已有结构化AuthBus/Memory当前性链，静态范围明确 | 四路原媒体与actual encoder producer绑定 |
| encoder→Neuron形状 | V1上限512/Q24；研究单路768不兼容 | 版本化typed投影/量化/真实receipt及标定 |
| model/runtime绑定 | V2完整tuple、journal/witness和private prepare已实现 | 真实实例daemon挂载与当前授权、实际运行 |
| 失败成本 | 当前Neuron适配Result压缩原失败receipt；不能据此填0 | 真实inference attempt结算引用与失败原件 |
| 多模态输出 | Prompt是DeveloperInstruction生产消费者 | 四decoder、联合law、STOP/reset/费用与同目标控制 |
| cleanup拒绝 | 正常non-final被误报CorruptState，前像和小补丁已给 | 新候选独审、编译/test/fix/fmt与实际后像 |

本轮未重测既有成功门，没有把任何工程绿灯扩大为自然任务收益或全局NDU最优。
