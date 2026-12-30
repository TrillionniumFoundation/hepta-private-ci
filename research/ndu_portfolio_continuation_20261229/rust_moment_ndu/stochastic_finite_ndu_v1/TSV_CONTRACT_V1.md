# Stochastic finite NDU TSV v1

源候选，未执行。二进制拟名 `stochastic_finite_ndu_probe`，无参数，stdin≤2,097,152B，stdout≤8,388,608B且只含完整成功结果，stderr诊断；失败非零退出且无部分stdout。格式 ASCII/tab/LF，拒绝空格、CR、缺末尾LF、额外记录。每行≤512B，整数规范十进制、无前导零；profile词为16小写hex，binding为64小写hex。

输入按以下记录次序。下面空格仅为字段说明，实际分隔必须tab。

```text
HEPTA_STOCHASTIC_FINITE_NDU_V1
BIND objective_sha256 model_generation_sha256 cost_schema_sha256 state_map_sha256
PROFILE delta_bits rho_bits lambda_bits beta_bits M_bits R_bits
GRAPH layer_count state_count action_count outcome_count initial_state 10000000000
NODE state_id layer_id local_action_count
```

state_id从0连续、按layer非降序；每层非空，initial位于0层。最后一层 local_action_count=0，随后恰一条 `TERMINAL state_id signed_value_ticks`；终端0写`0`，负值写`-digits`，拒绝`-0`。其他层每状态1至16动作，按local ordinal逐条：

```text
ACTION state_id local_action_order nonnegative_fee_rate_ticks atom_count
OUTCOME state_id local_action_order atom_order nonnegative_count next_state_id
```

每ACTION后恰 atom_count 条OUTCOME，atom_order从0连续；atom_count∈[1,128]。每 count 可为0但须u32，sum count∈[1,10⁹]。全部 next_state（包括count0）必须存在且位于严格下一层；同一后继可重复。概率为count/sum，不要求sum为固定常数。不同计数表示可有同真值，但原字节摘要及声明law身份仍不同。

总L≤40、N≤4096、每层≤128、A≤4096、O≤16384；实际数必须等于GRAPH。ticks绝对值≤4×10¹⁰且须精确落入实际M/R域，费用是rate；原核乘Δ一次。profile须通过原monotone-range V2及M≤4。

输出依次为：

```text
HEPTA_STOCHASTIC_FINITE_NDU_RESULT_V1
BIND objective_sha256 model_generation_sha256 cost_schema_sha256 state_map_sha256
INPUT exact_input_sha256
PROFILE six_original_words
COUNTS layer_count state_count action_count outcome_count
ROOT initial_id optimal_lower optimal_upper policy_lower policy_upper gap_upper completed_operations
AUTHORITY DENY_ALL
STATE id layer selected_order_or_dash optimal_lower optimal_upper policy_lower policy_upper
ACTION state_id local_order lower upper
```

每STATE后列该状态全部ACTION区间，顺序同输入；终端selected为`-`且无ACTION。数值统一Rust`{:.17e}`，finite、有序、域内。STATE optimal两端为全部动作区间的逐端max，选择最大lower、并列最早ordinal；policy区间是另一次完整反馈递归。ROOT必须逐字对应initial STATE；gap是向上舍入的差并截M。完成counter≤1e7，原生30s门不接受CLI抬高。

四个BIND字段是caller的语义身份声明。本核绑定并回显，不证明其语义真实性、实际请求/owner配额、状态可观测性或price ledger正确。输入字节hash不包含host I/O计价；完整scalar kernel与同counter涵盖已声明备份。无随机采样，核精确遍历有限law。旧确定性magic被此新版本拒绝，旧接口不变。
