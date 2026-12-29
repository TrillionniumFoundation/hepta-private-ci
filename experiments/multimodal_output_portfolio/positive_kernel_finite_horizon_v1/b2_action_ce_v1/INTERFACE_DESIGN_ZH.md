# Source-only 接口：同一 B2 策略、费用与比较域

本片不修改 B2/N7/九案源或实际运行。新 source/action_ce_error_bounds.py 是纯 Fraction 算术设计；只做静态语法检查，不导入、不调用、不运行新例。精细 CE 区间层未实现，没有真实数值资格。

## 1. 原推断、真实值与数学前提分开

1. 原推断层：保留 critic_return、policy_return 的完整原 typed captures。绑定 critic/frame identity、allowed tuple、inverse_temperature、五个 values 与 policy/log_policy 原 F64 词及 source manifest。不得用目标评分表重调 soft_policy。
2. 已保存真实值层：后续只能依授权读取已经准入的完整 objective action_values、native records、费用和评分原返回。普通 F64 点值不证明全域误差。本片没有读取新的实际值或 targets。
3. 数学证据层：独立给出同域 action local error、C0 sensitivity、box invariance、terminal error、policy gap 上界、scalar residual，以及 raw-log/数值误差。每项要有范围和来源；缺失则不标已有保证。

uniform_error_proved=False 必须保留。mm4_training 的 fixed_payoff_critic_pullback 是 baseline 固定硬收益的 routing partial derivative，不是 Bellman uniform-error 资格。

## 2. 固定 law 与 policy 的输入设计

建议单独记录：

    schema: ndu.b2.action-ce-error-input.source-design.v1
    science_source_manifest_sha256
    critic_capture_identity
    policy_capture_identity
    qhat_values_word_identity
    policy_word_identity
    log_policy_word_identity
    allowed_actions: tuple[bool,5]
    mathematical_policy_support: tuple[bool,5]
    risk_eta: 4
    law_semantics:
        normalized_saved_log_words
        OR ideal_real_softmax_expression
    normalized_law_proof_identity
    raw_log_mass_interval_and_source
    frozen_policy_in_true_value_comparison: true
    target_or_true_Q_used_to_recompute_policy: false

两种 law_semantics 必须分开：

- normalized_saved_log_words：exp(保存 log F64 实数词) 的精确规范化，需严格指数区间或等价数学证据。
- ideal_real_softmax_expression：由保存 Qhat 作为实数输入定义的新理想函数，不声称与实际保存 policy/log_policy 输出逐字相同。应用到原运行时需要两者误差桥。

common_fee_error 仅指两个规范化参考策略都支付的同一个真实公共 fee 与近似锚点 fee 的差。只出现在 raw policy 一侧的 logmass 偏移不能放入此项后又在 direct regret 中取消。

## 3. 五动作误差与费用表

| 字段 | 必须表达的语义 |
|---|---|
| action_index/kind | 0=Stop，1…4=四 continuation |
| allowed / policy_support | comparator 菜单与已冻结策略支持分别保存 |
| terminal_cost_identity | C0 子值内费用与误差 |
| current_and_root_post_cost_identity | C0 后动作相关费，局部误差系数 1 |
| common_critic_cost_identity | action CE 后公共 fee |
| local_operator_error | 已包含内外层正确系数，不再二次收缩 |
| comparison_domain_identity | 全部比较后继函数及固定 law/coefficients |
| monotonicity / invariance evidence | 两种条件分开；成功点值不能替代整盒 |
| continuation_lipschitz | Stop 必须精确 0 |
| successor_error_refs | Stop 精确空 tuple，其余固定后继 |

代码用 L_a×max(child_errors)。未来若改为更细 D_a，必须证明 positive kernel 或整盒灵敏度；不能直接使用原 π 或单点 posterior。

## 4. 三个可静审的纯 Fraction API

### action_errors

输入五项 local_errors、L、successor errors 与 allowed。返回
e_a=epsilon_a+L_a max(successor errors)。Stop 强制 L_0=0、空后继。禁用动作不进入后续 max/support，但结构仍检查。

### node_envelope

输入 r、gamma 的上界、两组五项 action_error、allowed/support 及公共 fee error zeta。

    E_star = r + max_allowed(e_star) + zeta
    E_policy = r + gamma + max_support(e_policy) + zeta
    direct = gamma + max_allowed(e_star) + max_support(e_policy)

direct 使用同一真实公共费抵消，并无当前 r。allowed 只有 Stop 时两个真实问题完全相同，direct=0；仅 policy_support 是 Stop 时仍保留 optimal 侧其他动作误差。

该模块只查 Fraction/维数/非负性/support 关系，不能证明输入半径和 gamma 对实际问题有效；输出 analytical_premises_verified_here=False。不能从训练 loss 填 gamma=0。

### uniform_envelope

输入统一 r/gamma/local_error/common_fee_error/L 序列和共同 terminal_error；逆序传播两 value envelopes。direct root 不含 2r0；同一真实公共费才允许省去 2zeta0。未来 residual/fee/terminal 均保留。N=0 真 regret=0，但 value error 可以非零。

## 5. 精细 CE 层后续最小接口

若要用 M_pi(e;Qhat)，需另有独立 read-only interval 层：

    input:
      fixed log-word intervals, Qhat words, nonnegative error intervals
      eta=4, exact support, source/capture identities
    retain before admission:
      all original words and every interval endpoint
    output:
      normalized-law enclosure, logmass enclosure
      gamma enclosure, M_pi enclosure, domain scope

本片未实现/执行这层，也未对 B2 原值计算新 exp/log。只有外部已经证明的 gamma/M 上界或本片保守 max-error 算术可以进入合同。普通 F64 模块不承担 outward interval 职责。

## 6. 基准和旧证据保持

- routed Stop 付 critic，free static 不付；不能删这项比较差。
- full-simplex max 只覆盖本五动作，不代替16静态 masks、固定 Direct、共享 NN 权重优化。
- all4 offline native/scoring 实际工作与 selected-path tariff 分开；零 policy mass 不抹掉已执行工作。
- 原 B2 无部署 sampler，本片不增 sampler。
- 九案及前 max-based 传播源均原字保留；不能把其实际 PASS 反称为本新增 CE 桥已获数值资格。
