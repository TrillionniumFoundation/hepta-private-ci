# 附页：新 vector_v2 padding/broadcast 源码审阅

本页独立审阅新增 `vector_state.py`，没有因 v1 通过而自动批准新源码。只有 `_increments` 被替换；对真实新映射证明正确之后，才可以复用未改变的 v1 前置校验、owned support、局部 delta 后提交、新增/删除归纳以及公开 witness 契约。

| 对象 | SHA-256 |
|---|---|
| vector_state.py | `95611c924dec84e511cc15f732ee7e31d0d066d72e2235222b920791667292c6` |
| v2 协议 | `71bae161c7cba6e33b72d0e53cceeab530aa074eaa579d6e90b28c9e75eb7006` |
| v2 源冻结 manifest | `15522cad8edb70c3029b3c99a782c1a1d3d81aed125f2dd944cda8aec6bc2aaf` |
| 并发和内存范围文档 | `75c5784e9300bdee097e9abf4a914361911c3e72d54ac7915b1fc369bc2ce7f3` |
| 原 v1 独立审阅 manifest，保持不变 | `e7f448b79680896b250b71cfd20fc0546d0abd6eaf28f5a9145b8c8cebbd4c84` |

**结论：**在由原 add/remove 交付的唯一、合法、独立保存 support 和 label 的域内，新 offset 重建、双 mask、Gram/RHS 直方图与原逐行贡献完全等价；整数 index 和单个 padded pair array 的界成立。未发现该范围内的具体实现错误。这里不重跑原 35,945 个版本或任何矩阵实验。

## 1. concatenation、repeat、offset 的一一映射

对一个 chunk 的第 r 行，记其 support 序列为 Sᵣ，长度 ℓᵣ。令

\[
o_r=\sum_{t<r}\ell_t,\quad H=\sum_r\ell_r,\quad m=\max_r\ell_r.
\]

`columns` 是按 records 顺序串接的 support。对它的索引 t=oᵣ+j、0≤j<ℓᵣ，`np.repeat(arange(n),lengths)` 给出 `row_index[t]=r`；`np.repeat(cumsum(lengths)-lengths,lengths)` 给出 `offsets[t]=o_r`。因此代码将该元素写到

\[
\mathrm{padded}[r,t-\mathrm{offsets}[t]]
=\mathrm{padded}[r,j]=S_r[j].
\]

这些目的位置 (r,j) 全部互异，所以这里的普通高级索引赋值是安全的；它不是带重复目的 index 的累计操作。ℓᵣ=0 的行没有写入位置。每行所有 j≥ℓᵣ 的位置仍为 padding 0。

## 2. mask 同时做到不漏项、不计 padding

`valid[r,j]` 的条件是 j<ℓᵣ。`pair_mask[r,j,l]` 恰在 j<ℓᵣ 且 l<ℓᵣ 时为真，所以被选择的三元组与每行 support 的有序对一一对应：

\[
(r,j,l)\longleftrightarrow (r,S_r[j],S_r[l]).
\]

每个合法 support 对出现一次，没有漏计。每个涉及 padding 的 pair 至少有一边 mask 为假，没有伪造 feature 0 贡献。真正的 feature index 0 则不能被删掉：它的位置仍满足 j<ℓᵣ，当前 mask 按长度判定，没有用“padding 数值是否非零”来误删合法的 0。

被选出的 Gram index 为 `S_r[j]*d+S_r[l]`。不同样本产生的同一 index 由无 weights 的整数 bincount 聚合，得到与 v1 相同的 Σ1{ i,j∈Sᵣ }。RHS 完全不使用 padding：`columns` 只含真实 support，重复 labels 的次数恰为 ℓᵣ，所以 `columns*k+repeat(labels,lengths)` 计出同一 Σ1{ i∈Sᵣ,yᵣ=y }。

每块直方图只累加到新分配的局部 Gram/RHS delta，返回之后才由继承的 add/remove 改变 live state。因此新增和删除均保持 v1 的精确 G/T 归纳，而非只对插入成立。

## 3. 零 support 与分块边界

令整个操作最大 support 长度为 M，L=262,144。

- M=0 时直接返回两个零 delta，没有除以零、拼接空 pair 或给 feature 0 加计数。ID/版本仍由继承的方法正常更新。
- M>0 时，rows_per_chunk=floor(L/M²)。由于 M≤128，该值至少 16，range 的步长严格为正。
- 某个 chunk 若 m=0，会被跳过；当 m>0 时，n≤rows_per_chunk 且 m≤M，所以 padded grid 长度 E=n·m²≤L。

这种分块用的是**操作级 M** 来确定行数上限，局部 m 只能进一步缩小数组，因此没有由局部 support 变化造成越界的缺口。

## 4. intp 和计数范围

原 support 元素位于 0…d−1，标签位于 0…k−1。即使 padding 的数值 0 参与尚未 mask 的 grid，平坦值也仍非负且小于 d²≤16,384。RHS index 小于 dk≤8,192。

对 n≤65,536 的有效操作，整批 H≤n·128≤2²³；row index、累积 offset 和 arange 的差在该界内。它们即使用有符号 32-bit intp 也不会溢出。单块 m>0 时更强地有

\[
H\le nm\le nm^2=E\le L.
\]

mask 选中对数 \(P=\sum_r\ell_r^2\le E\)。每行唯一 support 使任一 Gram/RHS bin 每行最多贡献一次，整次操作的累计 bin 仍≤65,536。保留的活跃行/λ 上界继续保证 live int64 统计量≤2,000,000。没有将 padded E 错当成真正统计计数，padding 不计入状态。

## 5. 内存界核对及其明确限制

作者文档列出的**单数组**上界成立，设 intp 宽度为 w：

| 数组 | 数值载荷上界 |
|---|---:|
| pair_grid | wE≤wL |
| pair_mask | E≤L 字节 |
| 选择后的真实 pair index | wP≤wE |
| padded supports | wnm≤wE |
| valid | nm≤E 字节 |
| columns、row_index、offsets，每个 | wH≤wE |
| labels、lengths，每个 | wn |

w=8 时，grid、mask、selected 三项各自上界为 2,097,152、262,144、2,097,152 B，并且可同时存在，合计上界已达 **4,456,448 B**。此外还有广播乘加中间量、bincount 输出、局部 G/T、RHS repeat/乘加、input 与原保存 supports。跨 loop iteration 的局部变量还可能暂时保留前一 chunk 的数组。显式 `del pair_grid,pair_mask` 会缩短它们的存活时间，但不会消除其它同时存活对象。

所以作者将它称为独立数组上限、明确否认“整个算法只用 2 MiB”，口径正确。本页没有推导或测量 total RSS。继承的无锁串行契约、输入不能调用中并发变化、无 OOM/崩溃原子性，以及超大无效输入在拒绝前已经物化的范围继续适用。没有新增 source owner、撤回权限或外层内存 admission。

## 6. 性能解释中的新风险

v2 实际物化的是各块 E=n·m²，不仅是实际 P=Σℓ²。support 差异越大，padding 扫描与 mask 的额外量越可能大。并且一个稀有的大 support 会通过操作级 M 缩短所有 chunk，增加 dense histogram 的启动次数。

一个无需执行即可检查的合法计数例子：d=128、n=65,536，一行 support 为全部 128 个特征，其余每行只有一个真实特征。实际 Gram 对数为 128²+65,535=81,919<L，v1 的逐行对数装块可只 flush 一次；v2 因 M=128 固定每块 16 行，全部 chunk 非空，共 **4,096** 块。这里没有断言 v2 实际更慢，因为向量化与 v1 的逐行分配成本也不同；它只反驳“很低的平均密度便自动保证少分块/低完整成本”。

原先 state-only 的 v1 负结果不能删除；v2 是在这些观察之后形成的自适应实现，不能当成独立确认。v1/v2 不同执行的运行时间不能任意配成同一 host/同一重复的时间比。本页没有读取或使用新 timing 来挑选结论，也没有声称 Direct、BP 或训练总时长优势。

## 7. 已有资格结果的归属

作者 v2 `qualification_v1/results.json` SHA 为 `8c8765ca8cec79b77ad4f326027899f6e40d4e326920a8f49c4167ed950a887f`，记录 mode=verify、complete=true，并绑定上述 v2 实施 manifest。本次只读核对确认其记载 64 小系统、21 拒绝控制、五种分批共 35,945 个事件版本、440 个来源边界。没有重新运行这些检查，也没有把它们当新增真实数据或跨 Cell 认证。

以上新增源码审阅与完整 gate 审阅共同由本目录 manifest 绑定。原 v1 独立审阅所有字节保持不变。
