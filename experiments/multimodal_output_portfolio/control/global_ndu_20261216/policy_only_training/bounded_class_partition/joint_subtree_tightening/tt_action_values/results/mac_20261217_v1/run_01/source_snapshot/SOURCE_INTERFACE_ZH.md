# TT terminal action-value：首次执行前接口

状态：候选，未 Python AST/import、exp/LP/CDF、actor、RNG、native 或科学运行。证明为 `d8ee4b9331827d616a54bb7b65e64f4430b4283e`，独立数学审为 `a88d5b44c2585275a83a23ddae9a69dc9cf97b7b`。本页不替代后续 root 冻结的执行资源协议。

## 1. 两个新模块与真实输入

- `tt_value_rows.py`：`68f9057a1fc04d9b8ec840e471480f11c480259f`，111行/5,542字节；完整九概率行、角色权重、精确域量化与host reference。
- `tt_action_values.py`：`a993b9108233eb58cbfc4624df69d21478e052ac`，163行/9,494字节；16×9×8同状态family、q catalog、完整selector请求及tau。
- 输入index：`3ef4bcd259ab43180c7bfb4d5247076fbd4f9112`，SHA256 `ae3618917692a808ffb96ac2523b354d752837a42fae38c20b0d05eb0b8b7dea`。17项bytes/SHA/Git与原49bdf相同；已用Node逐字核验原17payload，共5,202,602字节，未重算概率。

## 2. 唯一数学入口

```python
produce(result_raw, prompt_raws, index_raw, index_sha256, emit_prompt, deadline)
```

result_raw为原8338字节result，prompt_raws为原次序16份immutable bytes tuple。index_sha256须由外部冻结manifest给定，不能用文件自报hash作认证。emit_prompt(index,raw)须create-only，保存完整记录；入口返回完整result dict，由调用者用同模块encoded保存。

deadline是本进程monotonic时钟上的有限float。父whole-phase authority另行保持，跨Mac进程传remaining duration。只有完整1152状态完成才返回arithmetic_complete=true；任何异常不补零、不丢状态、不改mask或输入。

## 3. 同次源码身份与闭包

调用者对实际同一raw bytes核bytes/SHA/Git再compile/load，不能核文件后另一次路径import替换。加载顺序为strict_intervals、bounded_policy_partition_plan、partition_rows、tighten_ttt_pairs、rational_odds_oracle、tt_value_rows、tt_action_values。

| 复用模块 | 固定Git blob |
|---|---|
| strict_intervals.py | `44ce191bc6aa9abd3ad7816218f32cae67a0b1bc` |
| bounded_policy_partition_plan.py | `97cc35cb31aebf7f5c068f4cbd712c2a7218cd9d` |
| partition_rows.py | `c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8` |
| tighten_ttt_pairs.py | `778abd4867393c4bffbf3934952fd71d4acfe523` |
| rational_odds_oracle.py | `e335a8eed002888d9738c77beadea55c263623a6` |

只借prior的安全解析/身份/区间交集，不构造Composition或执行旧tightening。symbolic plan因prior import纳入闭包，但不调用grouped_terms。evaluator、actor、Torch、NumPy不载入。

运行门应把新CDF入口、KernelRow构造及oracle.frozen_cases设为失败guard，记录尝试次数0。允许的exp/ln与positive_row不变；这不是重新执行原native或旧科学cohort。

## 4. 工作量和完整记录

160物理行，320个缓存CDF数值使用（其余缓存键仅扫描重复），160次tail image exp；payoff/预算因子及tau的exp/ln明确重算。九概率LP168次/336 extrema；1152状态、4608合法q；2304赔率host请求/36,864corners，无新随机样本。

每prompt一份compact JSON，最多64KiB。全部原count boxes、future tail、tail权重、M的joint/旧边际加tail/最终交集保留。q catalog最多33项，72条state记录只引用catalog。全部prompt+final payload最多1MiB；越界失败，不截断。实际是否fit尚未运行证明。

state记录为`[gap_bin,n,q_ids,optimistic,feasible,tau_upper]`。q_ids按T/A/I/STOP；五槽按T/A/I/V/STOP重建，inactive V=65535、mask=23。catalog给q区间和两量化words；精确[1/3,1]域在Fraction floor/ceil之前相交。

selector tuple为`[N,D,high_mask,packed_u64]`，四项都为十进制字符串。optimistic使用Rhi=20086/1000和lower words；feasible使用Rlo=20085/1000和upper words。L=Delta*N_hi/D_hi，U=Delta*N_lo/D_lo，tau_upper为向外log(U/L)/eta上端。

## 5. 接已有HIA的边界

当前只产生host references及真实q请求，native_calls=0、host_reference_only=true。不能把旧830病例已通过当成这些2304新输入的实际运行记录。

root后续可冻结consumer：逐状态重建两组五words，调用对应已冻结有理selector，将原生完整u64与参考packed逐字匹配；保存实际ABI、variant/source pin及返回值。不能经JSON Number中转，不能把high mask当单动作ID，不调用frozen_cases重跑旧门。

feasible分布满足严格小于exp(3)的赔率，故局部可行；这些分布的shared85共同可表达性未证。若部署新controller，还须合法随机选择、计算费用及全状态误差合同；本次静态q不证明新训练收益。

## 6. 范围与待冻结资源

accepted=false、training_modified=false；不是统计接受。gamma=1、rho=1/100按理想实数，原Python费用word和F64 sampler误差独立。当前n>=8或gap域外不被future-count-tail条款覆盖。

root执行前单独冻结CPU/wall/RSS/完整原件额度；相近纯标准库60秒profile仅作设计参照，未实测本入口。5.2MiB输入单列，所有新输出、copy、source和receipt另计。当前无自动workflow、H动作或重复门。
