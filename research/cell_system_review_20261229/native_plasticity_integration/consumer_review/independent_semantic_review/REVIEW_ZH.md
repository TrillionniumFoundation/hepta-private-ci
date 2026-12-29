# HIA projected edit 独立语义审阅

## 对象与结论

审查 `tools/hcsn/native_plasticity_20261229/prepare.py`，源码 SHA256 为 `b47bcbd41dae1eec68499712d6c29e7029824689d7bbc330fc40880c54664550`，以及 `research/cell_system_review_20261229/native_plasticity_integration/inputs` 下四份冻结输入。未发现阻塞性语义缺陷。审阅没有修改原源码、冻结输入或历史证据。

本目录的 `verify_projected_edit.py` 将先前实际执行的独立解释器检查整理成可重跑脚本，并增加明确的源码及输入身份固定、执行前后内容不变检查。`RESULT.json` 是该文件实际执行的输出，不是手工填写的通过记录。脚本执行实际 Core 中的 11 个标量操作，再与独立条件式 oracle 比较；它不调用 HIA，也不加载生成的机器码。

复现命令（输出采用 create-only；再次执行请使用新的输出文件名）：

```sh
python -B /tmp/hepta_rsi_1596/projected_edit_review_staging/verify_projected_edit.py \
  --repo /tmp/hepta_rsi_1596/repo \
  --output /tmp/hepta_rsi_1596/projected_edit_review_staging/RESULT.json
```

## 实际检查

| 检查 | 结果 |
|---|---|
| 四份冻结输入与 `prepared_inputs()` 生成结果 | 全部逐字节一致，完整 SHA256 保存在 JSON |
| 冻结 workload | 512 条：500 条返回，12 条 trap，全部符合独立 oracle |
| workload 唯一参数 | 506 组；512 是记录数，不能当作唯一输入数 |
| u64 边界参数组合 | 4,096 组：375 个合法返回、3,721 个 trap，全部符合独立 oracle |
| Python reference 类型校验 | 24 次非 exact-int 输入均拒绝 |
| 偏置编码对照 | 135 次全部一致；不声称全部为不同输入 |
| 上界处大幅步长抵消 | `(10,10,2^32-1,2^32-1)` 返回 10 |

边界集合为 `{0,1,2,L-1,L,L+1,2^63,2^64-1}`，对四个参数取笛卡尔积，其中 `L=2^32-1`。类型检查分别把 `True`、`False`、`0.0`、`1.0`、`"0"`、`None` 放入四个 Python 参数位置；这是 Python reference 的接口检查，与 Core 的 u64 输入域区分记录。

## 完整 u64 域的静态论证

参数顺序是 `weight, upper, positive, negative`，均为 u64。合法域是

\[
0\le weight\le upper\le L,\qquad 0\le positive,negative\le L.
\]

`prepare.py` 的四个 checked subtraction（`limit-upper`、`upper-weight`、`limit-positive`、`limit-negative`）分别检查 `upper<=L`、`weight<=upper`、`positive<=L`、`negative<=L`。u64 类型提供非负性，因此这四个检查恰好覆盖合法域。任何处于 u64 输入域、但违反合法域的参数，必然在其中至少一个操作触发 trap。函数显式声明 `effects: ["trap"]`；即使检查结果值没有后续数据使用，保留其 trap 效果仍是合法变换的必要条件。

对合法输入，`increased=weight+positive<=2L=2^33-2<2^64`，所以 checked addition 不会溢出。第一个 select 实现

\[
subtract\_amount=\min(increased,negative).
\]

于是 `increased-subtract_amount` 不会下溢，且等于 `max(weight+positive-negative,0)`。最后一个 select 执行上界投影，完整结果为

\[
\min\bigl(upper,\max(weight+positive-negative,0)\bigr)
=\operatorname{clip}(weight+positive-negative,0,upper).
\]

这是先计算正负步长抵消、再投影的语义。若提前对正向增加投影到 `upper`，随后再减负向步长，就会破坏上述抵消示例；当前实现没有这个问题。

以上是针对全部 u64 参数的数学论证。有限网格及 workload 复核是交叉检查，不是对整个输入空间的穷举，也不代替机器证明。

## 一般有符号区间的偏置编码

设同一整数刻度上的区间为 `[a,b]`，其中 `a<=b` 且 `b-a<=2^32-1`。对于 `theta` 位于该区间，编码

\[
weight=\theta-a,\qquad upper=b-a.
\]

正负步长仍分别是同一整数刻度上的 u32 非负整数。应用原语后再加回 `a`，得到

\[
a+\operatorname{clip}(\theta-a+positive-negative,0,b-a)
=\operatorname{clip}(\theta+positive-negative,a,b).
\]

因此该偏置编码在上述域内精确成立。完整 i32 区间 `[-2^31,2^31-1]` 的宽度为 `2^32-1`，可表示。对称闭区间 `[-2^31,2^31]` 的宽度为 `2^32`，不满足约束。这里的等价是整数编码与解码的等价，不要求 native 原语直接对 signed 值运算，也不包括外部量化、舍入或浮点误差。

## 证据范围

此次独立审查限定为源码及冻结输入身份、Core 标量语义、有限交叉检查和偏置编码。没有重跑 `core_admission`、`behavior_equivalence`、`encoding_check`、`lowering_refinement`，没有执行生成的 ELF，也没有重算原生耗时。root 正在另外收集的 HIA 证明、512 输入实际 evaluation 和机器码记录应作为各自独立的证据保留，不归入此脚本的执行声明。

这个原语只完成一次候选更新的末端有界投影，不产生 eligibility、reward、credit assignment、学习信号或生产采用。

此前对 `paired_encoder_risk_bridge_v1/METHOD_ZH.md` 第 2–5 节的数学审查是另一项限定范围的阅读复核：未发现新增四矩界、线段导数界、`2 delta` 截断及跨轮失败预算的阻塞错误；未重跑该文稿的有限实例，也未重新验证引用的旧控制定理全证明。本目录的运行结果不扩展那项审查的范围。
