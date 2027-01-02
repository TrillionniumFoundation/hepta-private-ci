# Saved-loss difference 独立数学、代码与实际字节审查

日期：2027-01-02，美东时间。审查者为独立 runtime_hia agent；没有修改被审包或原 core，没有追加远端任务、重训、搜索参数或重新求解旧 candidate。

## 1. 审查结论

**严格 log 区间的数学构造成立；本轮实际保存 candidate 的训练 NLL 严格下降证书通过独立复核。**

我审阅了 `saved_loss_verifier_design.md`、`meter.py`、`bounded_log.py`、`loss.py`、`runner.py` 及其调用的原 codec/Budget。新增独立测试位于被审包之外，16 项全部通过，其中有 80 组 exact-rational log 参考区间比较。

对实际 50,000-token、K=2、N=256 产物，又进行了一次只读证书审查：不导入生产者或原验证器，独立解析两组 binary64 bytes、验证精确节点 simplex/floor/Q53、检查 retention 和未见行、重算全部观测路径概率，以独立 56 项有理级数加严格余项核对 256 个 mantissa log 区间和共享 log2，然后重建最终带符号加权区间。全部通过。

本轮结论可作为**固定数据上的实际 saved-model 严格损失下降门**集成。它不自动替代原 η 接受条件，也不提供全局 ε 最优、有限步达到 ε、任意 LLM 可辨识性或去中心化提速的结论。

**预算口径需要保留：** root 最新任务明确授权生产与独立验证两个请求各自一份 2,000,000 操作预算。两者都遵守各自账本，但两请求合计为 **2,620,553** 次计费操作。因此设计 §9.3 所述“量化—保存—读回—验证整个任务一份 2m”的目标尚未闭合。该区别已经与实现者确认，不是以成功状态隐去成本。

## 2. 数学核对

### 2.1 正项级数与余项

令 \(z=(m-1)/(m+1)\)，其中 \(1\le m\le2\)，则 \(0\le z\le1/3\)。几何级数积分给出

\[
\log m=2\sum_{n=0}^{M-1}\frac{z^{2n+1}}{2n+1}+R_M(z),
\qquad
0\le R_M(z)\le\frac{2z^{2M+1}}{(2M+1)(1-z^2)}.
\]

上界在允许区间内对 z 单调，代入 \(z=1/3\) 得

\[
T_M=\frac{9}{4(2M+1)3^{2M+1}}
=\frac{3}{4(2M+1)9^M}.
\]

设计给出的尾项常数正确。它是有理数上界，不依赖浮点 log 或 exp。

### 2.2 Horner 的区间单调性与统一宽度

先把 z 外包到共同网格 \(h=2^{-p}\)，再对已外包的非负端点平方，保持 \(Q^-\le z^2\le Q^+\)。非负系数与状态使区间 Horner 每层都保持单调包含，最终加上向上舍入的余项后得到严格 log 包围。

对 \(p\ge4\)，设计的 \(Q^+<1/4\)、\(w(Q)<3h\) 成立。需要把宽度递推中的状态项理解为 \(H^-\le H\le9/8\)，不是把未知上端点错误当成精确状态。具体分解为

\[
Q^+H^+-Q^-H^-
=Q^+w(H)+H^-w(Q),
\]

故

\[
w(H_n)\le\tfrac14w(H_{n+1})+\tfrac{51}{8}h
\quad\Longrightarrow\quad
w(H_n)\le\tfrac{17}{2}h.
\]

最后乘法与余项舍入给出 \(u-\ell<16h+T_M\)。这个证明没有把舍入宽度线性乘上 M；\(Q^+<1/4\) 提供了必要收缩。取 \(M=\lceil p/3\rceil\) 时，\(T_M\le2^{-p}\)，因此 \(17\,2^{-p}\) 是合法的保守单 log 宽度界。

`bounded_log.py` 中 `_pair`、`_round`、`unit_log_interval` 的运算顺序与该证明一致：先外包 z，再计算 dyadic 平方，Horner 逐层回到共同网格，最后只加一次 tail 上界。`m=1` 返回精确零。m=2 仅用于同样合法的共享 log2 计算。

### 2.3 二进制缩放与共享 log2 的符号

`binary_reduce` 用 bit length、移位和精确比较确定 \(r=2^km\)，没有浮点指数猜测。负指数同样精确。

`loss.py` 先累加 \(\alpha=\sum_iw_ik_i\)，再统一加入 \(\alpha\log2\)。当 \(\alpha<0\) 时交换 log2 的上下端点；代码确实执行了这个交换。宽度恒等式

\[
U-L=\sum_iw_i(u_i-\ell_i)+|\alpha|(u_2-\ell_2)
\]

由实际有理端点检查，避免把 log2 只按一次常数误差收费，也避免重复收费。等权 ratio 为 2 和 1/2 的测试精确得到 `[0,0]`，没有制造虚假的严格改善。

权重分母为至多 \(2^{32}\) 的二次幂时，所有跨样本端点仍位于共同 dyadic 网格。样本数增加的是累积分子的位宽，不会引入每样本概率分母的连乘。非整数权重和提升后超过 64-bit 的 weight units 已单独测试。

### 2.4 严格下降与停止结论

对于同一已验证完整数据，raw lower 为正即证明实际保存模型的加权训练 NLL 严格下降。它没有要求均值显示的小数被当作比较依据，原始门使用 Fraction 的符号。

固定精度和固定预算不保证认证任意微小的正下降；区间包含零时应保留 inconclusive。严格下降也不推出有限步到达全局 ε 最优。设计中说明的这些范围正确，实现结果没有输出原 η 门或 ε 门已通过。

## 3. 实际字节与历史绑定核验

本轮独立审查将当前 `tree_input.json`、`model_input.json`、`samples_input.json` 的实际 bytes 与旧 `frozen_manifest.json` 对比，并将旧 candidate bytes 与 `run_0001/result.json` 的 artifact digest 对比，全部一致。结果保存于 `saved_loss_independent_review/historical_input_checks.json`。

| 原始输入 | SHA-256 |
|---|---|
| tree_input.json | `12818f86f7d9534bbfe60dccf62fd4f664af19ebeaad44c7c93616ff7ac1c68b` |
| model_input.json | `6376239f06a5626d0365accafac2ba517921b1eac88168ea6830a7a6fc1b29cf` |
| samples_input.json | `676f3be0c46c9b81d86a4082a9e4e859b1a92071d9e66cc10f7f5ff5cab90d98` |
| run_0001/candidate.json | `511d249f99a135ca4c545f66669eb42b7f0ad663cbaca46c8adfde6bdd18fac5` |

生产请求 `production_core_0001` 对原 exact proposal 调用原 core quantize 一次，编码 parent 和 candidate。没有 rerun 原 step。独立请求 `verification_0001` 从实际 manifest/payload 重新 decode，随后检查完整数据 identity、retention、未见行与损失区间。其证书绑定为：

| 身份 | 值 |
|---|---|
| parent | `5a57006614f9cb4a52cfbc69f31641c4ac503d22da4574b1e6d89cf7b515635c` |
| original exact proposal | `dcd2535dee292e02dd1be0e4965428cf4bdb629e7797ae94071f867c3408c44c` |
| actual saved candidate | `691add446010ada2a7f46f07373306213e637bbe202d4a9928ba92147295dda4` |
| full dataset | `539408ac6af8b62ab929b9f56a6877fd05714c2a739dc3a700c24d3b33615635` |
| candidate.f64 SHA-256 | `2b1b1e48617b2147bd13808499e2d32d0f46ea1c3d4eb48946acfba6b0e1ee2f` |

独立实际产物审查确认：256 条观测全部匹配，原始总权重 W=1291，带符号指数质量 α=9092，578 行发生变化，2,648 个未见 component-node 行保持原样。所有保存的节点都为实际 Q53 dyadic、精确 row sum=1，并通过原 floor 与 retention=1/2。

均值 NLL 下降证书为

\[
\frac{267156476929350795780652719459325}
     {51141778902957629916632619941888}
\le\frac{F(\mathrm{parent})-F(\mathrm{saved})}{1291}\le
\frac{534312953858701591561305438989411}
     {102283557805915259833265239883776}.
\]

严格下界约 **5.2238401295403631322221785423811**。此小数仅用于展示，正性由上面的精确分子、分母确认。实际产物只读复核耗时约 9.720 秒，结果在 `saved_loss_independent_review/actual_saved_certificate_audit.json`。它没有执行生产量化、原验证器或训练。

## 4. 测试证据

`saved_loss_independent_review/test_external_review.py` 共 16 项测试通过，unittest 报告 0.815 秒，观察回执为 `test_observations.json`。测试源码 SHA-256：

`be61f193a49e03826d1b7e887e4cc6a0d1c3b916dd9e25975c902bbe3a1357b2`

覆盖包括：

- 16 个 mantissa × p=4/16/64/96/128，共 80 次独立 80 项 exact-rational 级数与严格 tail 比较；包含接近 1、接近 2 和 220-bit 输入。
- ratio=1、二次幂与其左右邻域、正负 α、2 与 1/2 精确抵消、负 α 与正 mantissa 项抵消。
- dyadic 非整数权重与提升后超过 64-bit 的整数单位。
- 实际 encode/decode 与验证共用预算实例；连续验证调用最终耗尽同一账本，没有逐样本或逐次自动复位。
- 非法精度、项数、指数、整数操作、错误 parent、retention 失败、未见子树变化和 zero-weight 行为。

实际证书审查额外完成 256 次独立逐行 log 参考检查和 1 次共享 log2 参考检查。参考使用正项有理级数及严格几何 tail，没有以 mpmath 或普通浮点 log 充当证明。

## 5. 预算与代码接口的审查发现

### 5.1 已实现并通过的部分

`MeteredBudget` 继承原 Budget，所有旧 Budget.op 与新增整数 divmod/shift/bit_length 进入同一个 `operations` 计数器；限制仍为最多 2,000,000，没有提高位宽上限。拒绝前消耗的计数保留。`loss.py` 不在样本循环中创建新 Budget。

| 工作请求 | 计费操作 | 墙钟，初始冻结检查之后 |
|---|---:|---:|
| production_core_0001 | 1,680,804 | 19.355 秒 |
| verification_0001 | 939,749 | 11.332 秒 |
| 两个新请求合计 | **2,620,553** | **30.687 秒** |

验证请求的 939,749 次包括：两次完整 saved-byte decode 各 312,898、数据入场 512、保护与严格损失差阶段 313,441。后者中完整 retention 检查需要 206,448 次已有计费算术，其余 log/概率/合并部分为 106,993 次。不能把全量 protection 或 codec 成本隐藏在“每样本 log kernel”之外，再把 kernel 数字称为总成本。

旧 scale 计数为 967,388 次原 Budget.op。三个请求计数的算术合计为 3,587,941，但旧 scope 与新 expanded meter scope不同；该和用于显示累计已做工作，不是硬件周期、严格 bit-work 或单一端到端预算证明。

### 5.2 保留的接口与协议差异

1. **端到端单一 2m 预算没有闭合。** 最新两请求授权使本轮实验合同成立；设计 §9.3 的更强单账本全流程目标仍需新的实现与协议证明。不能把旧 run 倒改为当时已经包含 saved-byte 认证。

2. **当前计量是明确标注的 expanded Budget scope。** 它包含新增整数 divmod/shift/bit_length，但没有声称每个 Python 控制表达式、比较、GCD、解析或哈希都是独立 primitive。设计提出的预计算 reserve 公式尚未作为 driver 的入场预留门实现；当前保证来自动态限额拒绝、固定有限 profile 和值/临时位数检查。若将来要声称“完整 fixed-width primitive 上界”，需再固定对应 adapter 与计费定义。

3. **历史 manifest/result 的交叉核验由本轮独立审查补齐。** runner 冻结并复查输入 bytes 与原路径，但准备入口本身没有将树、模型、样本和旧 candidate 各自与历史 manifest/result 的条目逐一核对。这轮旁证已经通过；作为可复用自动化入口时，建议下一版本纳入这一检查。不要修改已经完成的冻结请求。

4. **低层 `verify_difference` 的前置条件仍是已合法构造的 Model/Dataset。** 函数接受内存对象，不自己读取 bytes。实际 saved-byte 结论由 runner 的 decode→shape→identity→完整 Dataset→保护→loss 链路获得；低层函数的 docstring 不能单独承担文件认证职责。

5. **拒绝的外层状态与进程退出码应在集成时明确。** runner 捕获 Refusal 后写 `budget_or_validity_refusal`，意外错误另写 `unexpected_failure`，但 execute 最后不依据失败状态抛出非零 CLI 退出码。因此调用方必须读取结构化 `result.status`，不能仅用 shell exit 0 判断认证通过。设计建议的 `inconclusive_budget` 与 `invalid_artifact_or_binding` 更细分类尚未完全体现在外层状态。

6. **本地 request 的独占执行标记尚未实现。** execute 只检查 `result.json` 是否存在；在结果尚未落盘的并发窗口，没有独占创建的运行标记。这次按单次请求执行的证据有效；生产自动化应在开始任何算术前锁定请求身份，或严格保证调度层只有一个执行者，避免把两份账本误看成同一次请求。

后两项是可复用执行接口的审查发现，不影响这次已经保留、只有一个生产执行和一个验证执行的成功证据。此审查没有为触发这些条件而重跑或篡改请求。

## 6. 审查过的实现版本

以下源码哈希在测试后快照、完成请求的 execution_source 和当前源文件之间一致：

| 文件 | SHA-256 |
|---|---|
| bounded_log.py | `2f301b9b306b75c2f82a0b972f408cf58347d3112eec1e60eec1c1b04f976de1` |
| loss.py | `c7fc1763bcb985d55bf022e974fb0e1029efcf44a89e36eac7eca4bfcdf25816` |
| meter.py | `2817d8f4105905f81b051437a7a4a6bc9da0d43a487c0055cfc03af08c2a4829` |
| runner.py | `b53af3c09110d89a147b5a4d83e34699005d9657715bbee189c8b66cbc04ac18` |

原 codec SHA-256 为 `73874fc6af5343f64d608725c0b54ea7c5a8b43276d2efabcfa0b138595ce69b`，原 arithmetic 为 `3a143b72926886ac6db459761afa25c947657006dc9dfaaa9a9032c2a75f4156`。完整 core/package 清单保留于实际产物审查 JSON。

## 7. 集成建议

建议集成严格 log kernel、完整 saved-byte 调用链和独立测试，继续把输出状态限定为固定数据的 `certified_saved_loss_decrease` 等损失差判定。将 original η gate、global gap gate、单一全流程预算、真实去中心化效率分别保留为独立条件。下一版本优先补上历史关联核验、请求独占执行和明确的失败状态/退出码，再考虑减少重复完整模型入场成本。

HIA 的窄位宽建议仍是数学 ABI 设计；这次 Python Fraction 参考实现没有验证 native u256/u512、带符号区间舍入或硬件吞吐。实际位宽与算术开销证据可用于后续实现验收，但不能被写成原生 HIA 已通过。

## 8. 文件位置

主审查报告：`/tmp/pft_80a60dcb04f5/SAVED_LOSS_INDEPENDENT_REVIEW_ZH.md`。

独立审查脚本与证据位于 `/tmp/pft_80a60dcb04f5/saved_loss_independent_review/`：`test_external_review.py`、`test_observations.json`、`historical_input_checks.json`、`audit_saved_certificate.py`、`actual_saved_certificate_audit.json`。被审实现与两次冻结执行位于 `/tmp/pft_80a60dcb04f5/saved_loss_difference_v1/`。
