# acceptance.py 独立审阅与实际测试

日期：2027-01-02。本轮仅新增 `test_acceptance_independent.py` 和本审阅文件，没有修改 core。

## 结论

**主要验收数学与有向包围通过独立检查；首次发现的 1 项直接 API 参数校验缺口已由 core owner 修复，独立回归实际执行 12 个 unittest 方法全部通过。** 初次运行的 3 个失败子例及受审源码 SHA 保留在下方历史记录，不以修复后的结果覆盖它们。

原问题位于 `inner_gap_upper`：precision 只在后续 `directed` 调用时验证；零权重 summary 不产生任何 row problem，因此函数直接返回 0，跳过该 profile 检查。此问题没有绕过 `assess` 的非零权重和 upfront precision 检查，故未发现因此误采纳模型更新。

当前 `inner_gap_upper` 入口已添加与 `assess` 一致的 `type(precision) is int and 1 <= precision <= 128` 检查。原测试未弱化、skip 或加 expectedFailure 标记；`precision=0`、`129`、`True` 三个子例在当前独立回归中均被拒绝。审阅者没有修改 core。

## 独立 oracle 与覆盖

`dense_proxy_gap` 从整棵树展开 parent 的每个叶概率，再从完整叶代理 `A=C+κnP` 向每个节点汇总系数。它枚举下界单纯形的线性顶点求最小值，不调用 production `row_problems`、waterfill 或 directed 计算。这个 exact Fraction oracle 同时与原 `solver.inner_gap` 和新 `inner_gap_upper` 比较。

| 检查 | 实际结果 |
|---|---|
| 有向舍入的正数、负数、零及网格值 | lower≤真实有理值≤upper，包络宽度≤2^-p，p=1、3、17、64、128；非法 precision 拒绝 |
| `log_inverse_upper` | 与独立整数二进制次数公式精确相等，含 2^-512；非法值拒绝；全有理式 12013/6000>2 验证常数 |
| 节点 inner gap | 2 个 c × 3 个 κ × 3 类候选（parent、精确 proposed、binary64 dyadic encode/decode）× 6 个 precision，共 108 个 upper 比较全部包围独立 exact gap；随精度提高未增加 |
| retention、未见子树及 stale parent | 均明确拒绝；结构不同的候选也拒绝 |
| ε 停止顺序 | 在当前 upper≤Wε 时直接停止，不访问无关候选，candidate_adopted=False；同时仍拒绝非法 c、κ、precision |
| τ 只收费一次 | 使用 η=0、τ恰等于 allowance 的有理边界实例，W=1 与 W=7/2 两组均接受；E 增加 1/1024 后均 inconclusive。若错误收取 2τ，前述边界测试会失败 |
| ε/2 接受门 | lower=Wε/2 时可接受，略低时 inconclusive；η过大时 inconclusive |
| 非法 bounds/weight/identity | 负 lower、upper<lower、负 E、非正 ε、bool/float 违规、零 W、旧 parent、错误 count mass 均拒绝 |
| 全流程共用 Budget | 同一对象贯穿模型、dataset、count interval、gap、step、53-bit quantize、encode/decode 和 assess；operations 严格累计 |
| 重复 assess 共用 Budget | 不重置 Budget，达到 limit=1000 后恰在 operations=1001 拒绝，之前至少一次有效接受 |
| 零权重直接 inner-gap 的非法 precision | 首次失败 3 个子例；core owner 修复入口后，独立回归全部拒绝 |

## 数学核对

实际候选满足冻结 lower 时，

\[
\eta=\sum_u z_u(q_u-\ell_u)
        -(1-\sum_u\ell_u)\min_u z_u,\qquad z_u=-a_u/q_u.
\]

由于 q−ell≥0 和 1−Σell>0，第一项使用 z 的上界、第二项使用 min z 的下界可得到 η 的上界；逐次向上舍入保持该方向。代码最后与 0 取 max 也是合法的，因为真实 gap 非负。独立 exact 小例确认了符号与包围方向。

`assess` 中 tau=`log_inverse_upper(s_min)*(1+κ)*E`，allowance=`W*d(ε/2)/2`，接受后的 mean decrease=`d(ε/2)/2`，均与独立有理公式一致。W 只在 raw/mean 转换处出现；本次没有发现重复归一化或 2τ 问题。

`assess` 文档明确以可信的 current-parent count/gap 包络为条件。它检查 summary 的 parent 和 mass，但参数是普通 lower/upper/E 数值，不会自己验证远端数据来源或这些包络的来源；生产调用链仍需完整执行相应 count/interval reader。测试通过不使普通 rational gates 自动成为理想 Gaussian 指数目标，也不验证真实任务质量。

## 首次实际执行记录（修复前，保留）

执行目录：`/workspace/scratch/80a60dcb04f5/implementation`。

```text
python -B -m unittest tools.parameter_field.hierarchical_probability_v1.test_acceptance_independent -v
Ran 12 tests in 0.221s
FAILED (failures=3)
```

工具进程墙钟为 0.314615012 秒。三个失败均属于同一个零权重非法 precision 方法，错误是 `AssertionError: Refusal not raised`。此记录保留；之后由 core owner 修复，审阅者重新独立执行同一测试文件，记录如下。

## 修复后独立回归

```text
python -B -m unittest tools.parameter_field.hierarchical_probability_v1.test_acceptance_independent -v
Ran 12 tests in 0.348s
OK
```

本次工具进程墙钟为 1.310969059 秒（与 unittest 的内部计时范围不同）。受审当前 `acceptance.py` SHA256 为 `64f2ef3a0929f549bb23eae9aced7602f66ae8a48a44e50d2e427a9164e93a08`。检查了实际文件的入口校验并独立运行测试，而非仅引用 core owner 的通过声明。

已有 digits 实验的原执行源码位于 `evidence/digits_first_run/execution_source`，其中 `acceptance.py` 仍是下表的修复前 SHA；本回归没有重训该实验，也没有将当前修复冒充为当时执行源码。旧入口缺口针对零权重直接 API 非法 precision，而该实验使用有效 precision=96 与 W=1347；实验结果另外通过独立读回和 120 位数值核验审查。

## 首次读取的源码身份（修复前）

以下摘要在本次实际运行后读取，用于定位当前受审文件；不对并行任务未来修改作保证。

| 文件 | SHA256 |
|---|---|
| `acceptance.py` | `9eda2c2984399b4629e7a31df09afe3f5013e93e56f487cb638d69a63153fb75` |
| `interval_statistics.py` | `6e7417016703ca012cd838045c24458d16f058b6491ac10dfad70f11a3813f86` |
| `solver.py` | `4d4480d2e3ae4e81677ad62e1b7e9618cb4cdecbeeef60f1c581eced6a85d6af` |
| `statistics.py` | `ebb170aad9e00ba89e673ac70488632a0c1cdc630ddb43e1afb1a204a5543e6c` |
| `arithmetic.py` | `3a143b72926886ac6db459761afa25c947657006dc9dfaaa9a9032c2a75f4156` |
| `model.py` | `dc1570c2a31b8139c34c031664824eb76f2b16af63c018dac43e212980ccfa6b` |
| `saving.py` | `73874fc6af5343f64d608725c0b54ea7c5a8b43276d2efabcfa0b138595ce69b` |
| `test_acceptance_independent.py` | `f0379fa914814eab882fd15b01ef9268b2d190a43c6a66d0413c9cd8de69cfb5` |
