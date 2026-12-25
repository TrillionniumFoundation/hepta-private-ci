# R18：32 例从原始状态到完整 PyTorch 前向的独立重算

本补充在 2026-12-14 完成。它闭合“缓存激活是否忠实于实际输入和 Checkpoint”的一个明确验证缺口：从私有归档的原始报价重新构造状态，重新执行 tokenizer、完整 encoder、两层决策 head、LayerNorm 和 scorer，再把**新计算的** post-LN 激活交给独立 Rust scorer。原始输入和逐条激活保留在设备上，公开文件仅含代码、预定协议、覆盖统计、来源哈希和聚合误差。

**结果：32 例的 token 摘要、Z/S/H、7 个 price logits 和 2 个 ACT/ESCALATE logits 均逐位复现原 R16 缓存。** 预先固定的非零直接编辑也完成整条 PyTorch 前向；其上游各层逐位不变，所有 32 行 price 输出均变化。Rust scorer 对新鲜激活的最大误差为原版 $1.430511474609375\times10^{-6}$、编辑版 $3.0517578125\times10^{-5}$，两者各 32 行均无 argmax 分歧。每行原始 adapter 恢复，以及首末两行恢复后的完整前向，都精确通过。

这项结果验证实现与来源绑定，**没有改变先前经济质量判断**。本样本来自已经研究过的 B/C/F 归档，不构成新盲测。经济策略仍保留零编辑；预定非零候选只承担前向与回滚验证角色。

## 1. 冻结顺序与覆盖

先固定 `protocol.json`，再由 `freeze.py` 在不读取任何新模型输出的前提下固定 32 例，最后运行 `recompute.py`。采用日期轮转、标签覆盖和固定 SHA 排序；标签只用于覆盖分层，不进入模型输入。缺失结算标签作为独立覆盖类别保留。

| 分区 | 行数 | 有效输入日期数 | 原生产器 | 补充生产器 |
|---|---:|---:|---:|---:|
| B | 8 | 3 | 8 | 0 |
| C | 8 | 8 | 8 | 0 |
| F | 16 | 16 | 15 | 1 |
| 合计 | 32 | 27 个分区日期，26 个不同日期 | 31 | 1 |

七个有效标签类别和缺失标签均有覆盖。C 与 F 覆盖每个可用输入日期。完全没有输入的日期不能用于前向验证；它在原经济评估中仍按缺失输入处理，未因此删除。

冻结私有 selection 的 SHA-256 为：

```text
f39494807bd4216cb5986de926b3f8d6821c65c0872d77d6dbadb88edce115f2
```

对应私有 reference 的 SHA-256 为：

```text
3f97c03536e497416738928faa7b1a7690a20edc72079fd460ada10db5200c95
```

这里只发布摘要值，不发布 selection 中的状态文本、样本标识、token、逐条 logits 或 reference 张量。

## 2. 来源与权重绑定

原始 935 行归档、两个 R16 缓存生产器、缓存块、原始模型文件和 adapter 都按完整 SHA-256 绑定。原始报价中的第一列是相对 anchor 的时间偏移；重构时先恢复绝对时间，再调用原归档的状态构建契约。重构状态与归档状态的规范 JSON 必须完全相同。

| 对象 | SHA-256 |
|---|---|
| 原始 private.npz | `0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25` |
| Base Checkpoint | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 原始 adapter | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 非零 candidate05 | `90baa30f9e57f1e484f96fd39cf3ec3727a9f739d76de80686ed0e1d2d08d5af` |
| 协议原字节 | `0455d01c49c0b5008bea2fc7c89f033adaf05f8c02fefa866c23613fb87c8d51` |
| 本次固定 Rust forward 二进制 | `fe3d71645e9b57f53abdc4fa421d3c1bb3d3ae2c4f2fcfb148e8c58e3b3dc672` |
| 私有新计算 Z 的连续 F32 字节 | `bfbdbcbf64734e30e2af66bf4443e139b8c8576db5fb98b88631a513d80774e9` |

实际加载的 dataset/model/resident_model、Laya common、tokenizer 配置和 encoder 配置的完整哈希均保存在 `result.json`。使用与原 R16 缓存相同的冻结 release；没有用后来主干的同名文件替换。模型 loader 校验完整 base manifest、代码来源和权重，再以 F32 CPU 模式执行。

原版与 candidate05 都是 9,988 字节 safetensors。候选仅修改最后 scorer 的 A 因子：676 个 F32 word 改变，隐藏层 LoRA、B 因子和 ACT adapter 均保持原字节。候选按原生实验预定的第一 smoothing=0.5、最大 radius=2、最低 index 规则选定，未使用 F 结果选择。它是非零验证候选，不是经济获胜候选。

## 3. 实际前向路径

`dataset.encode_rows` 只接收因果 state 与固定 question。它恢复契约规定的字段顺序；采用最大 1,024 token、256 head token 的原编码协议；要求七个有效且不同的 marker；任何截断都会失败。本次实际序列长度为 832–844。

PyTorch 路径执行 ModernBERT encoder，叠加类型嵌入，再执行两个额外 Transformer 层并提取 marker 表示。其后为 LayerNorm、带原始 LoRA 的第一 Linear、GELU 和带读出 LoRA 的最后 Linear。原始 ACT/ESCALATE 分支也重新计算。ACT/ESCALATE 表示回答处理动作，并非买卖许可。

为保持与 R16 生产器相同的数值路径，两个额外 head 层都安装了 forward hook；原生产器的空 hook 也会关闭该层的 PyTorch fused fastpath。新增 hook 只采集结果，不改变参数。

| 验证边界 | 行数 | 最大绝对误差 | 精确相同行数 |
|---|---:|---:|---:|
| token/marker/mask 规范 JSON 摘要 | 32 | 摘要完全相同 | 32 |
| 原缓存 Z：post-LayerNorm，7×768 | 32 | 0 | 32 |
| 原缓存 S：第一 Linear 的预定前 4 维 | 32 | 0 | 32 |
| 原缓存 H：完整 GELU 后隐藏层 | 32 | 0 | 32 |
| 原缓存 price：7 个 logits | 32 | 0 | 32 |
| 原缓存 ACT/ESCALATE：2 个 logits | 32 | 0 | 32 |

原缓存未保存完整 encoder 与两层 head 张量，因此没有声称这些层与历史缓存逐位比对。它们在这次原版/编辑版的两次完整前向之间逐位比对，见下一节。

## 4. 非零直接编辑与恢复

候选只修改最终读出，因此同一输入的 encoder、head0、head1、pre-LN、Z、第一 Linear 和 GELU 隐藏层应当保持不变。七个层级各自的最大绝对差均为 0，32 行全部通过。32 行 price logits 均发生改变，最大变化为 142.04042100906372；这个数只表明编辑确实生效，不是质量提升指标。ACT 分支依赖新的 price 概率特征，即便 ACT 权重未变，其输出也不要求保持原值。

每行完成候选前向后，使用保留的原始 A/B 张量**复制恢复**，逐张量检查精确相等，并从该行的 pre-LN 表示重新执行完整 scorer。没有用减去浮点增量模拟恢复。最后再对首行和末行执行两次完整原始前向，九个输出均精确恢复。

本次完成 64 次原版/候选完整前向，加 2 次完整恢复回放。32 次逐行恢复检查全部通过；base 与两份源 adapter 的文件哈希不变；冻结参数的完整张量哈希不变。整个过程在隔离进程中完成，没有写入生产模型。这验证了本次正常执行路径的精确恢复；进程崩溃后的持久化事务恢复不在本补充范围内。

## 5. 新计算 Z 到 Rust scorer

独立 Rust 实现接收本次重新算出的连续 little-endian F32 Z，而非从旧缓存读取 Z。它重新读取并校验 base 和指定 adapter，执行完整 scorer 中的隐藏 Linear/LoRA、GELU 与读出。两套结果如下。

| 权重 | 比较 logits 数 | 最大绝对误差 | 平均绝对误差 | argmax 分歧 |
|---|---:|---:|---:|---:|
| 原始 adapter | 224 | 0.000001430511474609375 | 0.0000002948301179068429 | 0 / 32 |
| candidate05 | 224 | 0.000030517578125 | 0.000005585806710379464 | 0 / 32 |

两者均满足预定绝对误差上限 0.0001。**此处 Rust 的入口仍是 post-LN Z。tokenizer、encoder、两个 head 和 LayerNorm 由实际 PyTorch 执行；本补充没有实现这些模块的原生版本。** 原生全 935 行回放依然使用它原先绑定的缓存 Z，不能把这 32 行的新鲜重算扩写为 935 行完整前端验收。

观察到相同 argmax，也不能自动推出任意下游分桶、阈值、Continuation 或 NDU 决策都相同。若 logit 的逐坐标误差至多为 $\epsilon$，最佳与次佳 logit 的间隔大于 $2\epsilon$ 足以保证 argmax 不变；接近分桶边界的连续评分还需要独立检查。这里报告真实测得的 0 分歧，不把小误差当作所有决策的全域保证。

## 6. 计算开销

| 项目 | 实测 |
|---|---:|
| 设备与线程 | CPU，2 intra-op、1 inter-op |
| 完整模型加载 | 12.212 秒 |
| 64 次主完整前向合计 | 165.692 秒 |
| 全任务，包括哈希、Rust 与恢复回放 | 190.142 秒 |
| 峰值 RSS | 2,633,895,936 bytes，约 2.453 GiB |
| 逐行检查时最低宿主可用内存 | 5,197,975,552 bytes，约 4.841 GiB |
| 启动限制 | 4 GiB cap、2 核配额、nice 10 |
| PyTorch / transformers | 2.11.0+rocm7.13.0 / 5.3.0 |

进程使用 CPU 且禁用梯度；版本字符串含 ROCm 不表示实际使用 GPU。启动时要求至少 4 GiB 可用内存，每行前要求至少 2 GiB。主机可用内存是离散检查值，不是连续监控的全程下界。

## 7. 可复核范围与复现入口

公开 `freeze.py`、`recompute.py` 与协议完整记录流程。它们需要授权访问原始归档、绑定 Checkpoint、冻结 release、已构建的 Rust forward 和隔离输出目录；公开摘要不含这些私有资产，不能仅靠本文件独立重建模型输出。

两个脚本从 stdin 读取 JSON 配置：

- freeze：`workspace, cache, protocol, base, adapter, candidate, output`。
- recompute：`selection, selection_sha, protocol, release, base, adapter, candidate, native_binary, output`。

`output` 必须不存在，避免覆盖已有证据。freeze 的 `workspace` 指向含 `private.npz` 的归档；`cache` 指向绑定的两个 R16 生产器目录。recompute 的 `selection_sha` 必须等于已经冻结的 selection 摘要。保存的逐行文件都是私有证据，不能加入公开白名单。

`verify.py` 只检查本公开包的哈希、覆盖一致性和聚合验收条件，不重新执行模型，也不能替代源机重算。它的作用范围在 `verification.json` 中明确标记。

源码入口参考：`TrillionniumFoundation/heptatrader` 的 `research/neuron_learning/laya_cell`；本次实际运行版本由 `result.json/source_bindings` 给出精确哈希。运行时接口对照为 `TrillionniumFoundation/HeptaRuntime` 提交 `199cd498309fceed40f11e4ea2844e5e32463a8a` 的 `workers/weight/weight_runtime/providers.py` 与 `workers/weight/tests/check_laya_encoding.py`。已有 encoding 测试只有 tokenizer 前端比较，没有执行模型权重前向；本次 32 例补上实际全模型重算证据。来源文件副本不进入公开包。

## 8. 对剩余问题的含义

这项工作支持继续把权重编辑的实际执行链作为可复核对象：明确改动哪个张量、哪些上游量应不变、怎样把原始输入重算到 native 边界、如何精确恢复。它不支持把“直接编辑已能提升 HeptaTrader 收益”标记为完成。先前 C 冻结的直接方法、梯度基线和 First-Passage/Reset/Belief 消融的收益结论保持原样；未来独立日期的质量证据与完整原生前端仍是各自独立的问题。

