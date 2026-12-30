# Typed update：独立源级复核

本报告记录在ROG执行之前完成的第二份独立只读审查，范围为下面三个冻结源文件。源级审查未发现确认的P0/P1/P2缺陷；编译、测试和后续fix/fmt以同目录实际执行记录为准。

|源文件|被审SHA-256|
|---|---|
|`codex-rs/hepta-neuron/src/cell_update.rs`|`47e79513b1e5cec9770ed9904c5c72da420efc2ce0b92aef94cf732822c5daf4`|
|`codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs`|`b2fdf9bdbc4aa0d7d491f3fe9ce9a07f204bb5b212fb404319e8308abe63ae5f`|
|`codex-rs/hepta-neuron/src/cell_temporal_v2_mixed_tests.rs`|`18fc11e0827aaeaa16ce6eda81229f0beb1d28fe651c3ab1e384b61c8ef70d3a`|

## 类型与旧行为

`CellDefinitionV1<K>`与`CellStateOwnerV1<K>`共享同一个sealed `K: CellKernelV1`。checkpoint保持关联类型，没有Sparse转换或回退。生产diff只新增trait import、函数泛型和两个参数的`<K>`；函数体、检查顺序、错误顺序和learner调用位置逐字节保持。旧Sparse调用由已有默认类型与参数继续推断。

## 回归的实际辨识力

请求和definition负例在调用learner前拒绝；合法Candidate、NoUpdate和候选返回后拒绝路径均核对调用记录。三个新测试分别使用真实文件journal中的plain V2、role-bound V2和含V1/V2/Sparse的Mixed分区。V2先建立Q24投影仍为零、Q61低位非零的状态，随后比较完整typed snapshot，能够发现仅比较投影无法发现的精度丢失。

每条路径后比较所有partition specs、snapshots、header/head、witness anchor、长度、健康状态及journal/witness全字节，并要求无pending inference；每组最后drop/reopen同一真实文件。Mixed交叉scope负例使用实际存在的同伴分区，并在每次提案后检查全部分区。挂载路径、辅助接口可见性及显式`pretty_assertions::assert_eq`导入未见静态问题。

## 准确的证明边界

- Authority负例经过真实wire入口拒绝八个授权位，再由learner返回错误；安全Rust不能构造granting `AuthorityPosture`，故没有声称触发后置`grants_any()`的真分支。
- 现有调用后检查仍只比较scope、definition、frontier、writer epoch；learner报错仍由`?`返回。本改动没有增加任意owner/learner下的并发CAS、错误回滚或外部副作用保证。
- RecordingLearner是返回预设结果的测试替身。实际文件、witness、checkpoint和重开是真实路径，但没有进行模型训练、artifact采用或下一代参数迁移。

详细实施边界见[实施说明](../validation/TYPED_UPDATE_IMPLEMENTATION.md)。本文件仅记录独立审查结论，不借用旧361/363项通过数证明新代码。
