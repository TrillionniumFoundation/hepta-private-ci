# R17：27 类快照进入真实 CellHead 的数值结果

**结论：用固定 R16 算法和 R13 保存数据重建的 27 类 Q24 快照，已经通过两个未修改的原生 CellHeadV1（16+11动作）和同一个 SharedEncoderOwnerV1 feature batch，得到逐整数相同的全局分数及 first-index argmax。** 构造每个块时实际调用了 HeadLearningContractV1.require_head。生产采用与当前性接线的具体剩余项见 [ADOPTION_BOUNDARY.zh-CN.md](ADOPTION_BOUNDARY.zh-CN.md)。

## 执行结果

| 冻结 profile | 查询数 | 全部分数精确一致 | 按协议拒绝 |
|---|---:|---:|---:|
| R16 ridge16 方法重建的项目快照 | 256 | 256 | 0 |
| 最优子块随输入非线性变化 | 3 | 3 | 0 |
| 跨块平局与固定全局顺序 | 3 | 3 | 0 |
| 偏置参与截断前累加 | 2 | 2 | 0 |
| 输出边界及一个块越界 | 4 | 3 | 1 |
| 负数最大值的跨块平局 | 1 | 1 | 0 |
| **总计** | **269** | **268** | **1** |

总计实际调用 **538 次 CellHeadV1.evaluate**。每个查询都对两个块求值；拒绝案例仍记录另一个成功块，但不返回全局赢家。没有为通过检查而放大16动作上限、裁剪分数或缩放权重。

R16数值输入由另一路研究交接：15,607个保存特征样本、61个二值特征、27个全局标签、ridge=16、bias为最后一维。256个查询包含seed17015固定抽取的254个原数据行和全0、全1两个角点。这里核对的是冻结读出的实现等价性，不是留出集准确率或实时用户任务结果。其来源、训练样本ID集合、数据与Gram/RHS摘要见 [固定profile](profiles/r16-ridge16.json) 的provenance。

所有6个profile、每个块的实际head/action digest、输入和特征digest、27维原生分数、全局赢家与原生拒绝都保存在 [results](results/RESULTS.json) 及对应JSONL。真实项目快照的逐查询回执为 [r16-ridge16.jsonl](results/r16-ridge16.jsonl)。

## 范围证书和推导

真实项目快照的参数最大绝对值为15,534,796，256个查询的输出最大绝对值为19,377,383。对每个动作，用

\[
L_a=b_a+\sum_j\min(W_{aj},0),\quad U_a=b_a+\sum_j\max(W_{aj},0)
\]

得到整个二值特征域的精确逐行上下界。全部动作合在一起的最小下界为 **−40,841,266**，最大上界为 **41,565,612**，均在原生 **±134,217,728（±8Q）** 内。因此这个快照在全部2^61个二值输入上的动作输出范围可以直接证明；执行回放实际检查了上述256个查询。

分块等价性来自原生逐行算术：同一动作行在同一immutable feature batch上的累加与除法不依赖其他动作行。按全局动作顺序复制并拼接，得到同一Q24分数向量。该结论不自动等于与理想实数ridge最优解排序一致；后者还需要独立的残差与间隔证书。

[推导文件](DERIVATION.zh-CN.md) 给出了分块训练的充分条件、输出范围反例、先选择一个子块的路由局限和局部softmax失效例。17个交替获胜区域的加强反例经过另一路独立数学复核；本表中的原生路由控制使用登记的3点构造。更丰富的encoder和更深电路不受该单层、一维路由界约束。

## 实际源码与构建

原生源码固定为提交 **4740b5d39213ee9e807586de92b5119c446a5e18**。恢复后的codex-rs、scripts、docs/modules及其必要父目录文件共 **10,668个Git blob**，逐项与固定树一致；原始just fmt没有改变任何基线文件。实际构建了该版本的codex-hepta-neuron，包含此次使用的HeadLearningContract，而非只复用早期库假设接口相同。[源码核验回执](evidence/FINAL_SOURCE_RECEIPT.json) 和 [原生源码清单](evidence/NATIVE_SOURCE_IDENTITY.json) 保留了依据。

执行主机是HeptaRuntime配置的Mac，目标aarch64-apple-darwin，rustc1.96.0。Cargo构建只选择codex-hepta-neuron的library，使用固定lock和离线依赖；随后独立驱动链接Cargo实际产出的neuron、types、serde_json库。单次Cargo阶段10.082秒，驱动链接0.444秒。这些是本次构建计时，不是训练加速实验。

| 产物 | SHA-256 |
|---|---|
| 实际编译的native_blocks.rs | `685fe161155f453a5bdb00b91d9702aac4fc23de16fc5963c0c480e6d0cbdffb` |
| 原生neuron库 | `40fd91c632b533044f5d1acccf48ceccb1a7b624359eb2ce7670c044eb25a191` |
| 原生types库 | `a5c02170ad40ea8016dce4cb3199c7a7948d5249eec828508d3022b8ed4269f7` |
| 执行二进制 | `7b6e410452f2b54355a439cc1b3aca99a221afec22ddbc8568c40bb41a111ba7` |
| 真实项目profile | `2704c3ce0f40cb3ca79315f64b2c53a5ec667d732d09f4098b796e98409e76d2` |
| 真实项目逐查询JSONL | `6eb2054bb060e0c7b5018a49083ffb9d44f929dd5c953151bbefcc4f53b0c5ea` |

完整compiler、参数、库hash和命令在 [BUILD_RECEIPT.json](evidence/build/BUILD_RECEIPT.json)。测试之后再次读取库hash，三个链接库都未改变，见 [LIBRARY_IDENTITY_AFTER_TESTS.json](evidence/LIBRARY_IDENTITY_AFTER_TESTS.json)。完整原生回执归档为 [NATIVE_R17_EVIDENCE_V1.tar.xz](NATIVE_R17_EVIDENCE_V1.tar.xz)，SHA-256 `b793b46afc42e32cecfb9201cbc8f19149c738be83424b1b256dc2f9f06421a5`；其内容覆盖实际执行的源码、profiles、results和证据，不包含后来撰写的本结果说明。

## 定向原始测试

实际执行原装入口：

```bash
just test -p codex-hepta-neuron -E 'test(cell_head) | test(shared_encoder) | test(head_learning_contract) | test(generation) | test(reset) | test(deletion)'
```

**28 tests passed，266 skipped，exit=0。** 包括共享特征、head代际/形状绑定、合同语义及统计合并、下一代有界更新候选、source frontier reset、持久化旧prepared writer围栏、删除后不复用旧状态、历史回执不能替换当前状态等。整体命令14.412秒，nextest报告执行阶段0.323秒。完整输出和非失败警告均保留于 [test-native-owners.stderr](evidence/test-native-owners.stderr)，命令回执见 [TEST_RECEIPT.json](evidence/TEST_RECEIPT.json)。未执行整仓测试。

## 复现入口

需要固定R16源码、对应Rust工具链与已准备的Cargo依赖。为构建和结果选择尚未存在的新目录。

```bash
python3 build_native.py --workspace "$HEPTA_R16_SOURCE" --target "$HEPTA_R17_TARGET" --output "$HEPTA_R17_BUILD" --source native_blocks.rs
mkdir -p "$HEPTA_R17_RESULTS"
for profile in nonlinear-winning-block cross-block-tie bias-before-truncation whole-result-refusal negative-max-tie r16-ridge16; do
  "$HEPTA_R17_BUILD/native_blocks" "profiles/$profile.json" "$HEPTA_R17_RESULTS/$profile.jsonl"
done
```

每次执行逐整数比较全部预登记分数；不匹配立即返回非零退出码。若要重建profiles，运行 `prepare_profiles.py` 并以 `--handoff` 提供SHA-256为 `5914f4f4d11c019ca14b2c063eed4b3274371bfd0e13b57e97f346ffe9a3dbac` 的R17交接文件；生成器会独立重算整数分数并与交接值比较。

本轮是qualification consumer上的原生数值接入。RecordedFeatures读取保存的特征，每个查询没有新的encoder forward；两个额外value/uncertainty行置零是一项明确的数值约定。生产artifact采用、真实轨迹接入、特征在线学习和有效风险校准各有单独的剩余接口与证据要求。
