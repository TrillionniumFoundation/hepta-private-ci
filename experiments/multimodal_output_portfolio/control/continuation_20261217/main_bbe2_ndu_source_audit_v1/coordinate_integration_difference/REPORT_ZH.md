# 固定 main 与研究分支：Z 坐标契约的整合差异

## 结论和取代关系

固定 main `bbe2f802c42748a3fbc53ad04937058f0dc459d9` 与研究分支 `757a69d99948483c7961ba90e2e941b4c2b06cfc` 的两文件并不同字。研究分支已经在真正消费 `ZEstimateV1` 的投影函数内加入较窄的坐标检查，并加入真实条件回归的两项测试定义。不能用 main 的两份旧前像覆盖研究分支，也不应在当前研究分支重复加入更早的 admission 拒绝。

先前冻结的 `23c1a4bd3b3fb9ba3d66baa914f8e2e82c776091` 仅作为未应用、未执行的 main 候选历史保留。其将检查放在 `admit_ndu_coefficient_profile` 的做法比现有研究接口更强，会拒绝研究测试明确保留的 generic coefficient profile。ROOT 已明确不应用该候选。本项分类现为 **main/研究整合差异**，不再称当前研究分支未修缺陷。

## 精确源码身份

| 路径 | main bbe2 原件 | 研究 757a69d 原件 |
|---|---|---|
| codex-rs/hepta-ndu/src/coefficient_profile.rs | 6643f52aee0c689142323d967f976b76395c7c8b；223 行 / 7,871 B | 8bd0abef9adf60d42a0b03606479f965b0462aec；227 行 / 8,118 B |
| codex-rs/hepta-ndu/src/coefficient_profile_tests.rs | 274029ed1b0d86e4f3ff172e57db56b6d6d9e8a3；146 行 / 5,149 B | 6faa47601f833b8a93227847410c22cafb70b776；233 行 / 8,598 B |

两研究原件已正常 Git 固定 ref 读取，并独算全部 UTF-8 size、SHA-256 和 Git blob 身份。其 227/233 行全文静读完成。

## 坐标与调用行为

`covariance.rs::ZEstimateV1.z` 的契约是 original-increment 坐标；`solve_backward_regression` 在 Increment 与 RatePerSecond 两种约定下都恢复这一坐标。独立的 `z_conversion.rs::convert_z_to_original_q24` 是通用转换器，其 `source_coordinates` 表示传入系数的坐标，并有独立 WhitenedIncrement 路径。这两个契约不能仅凭维数、units 或 digest 相同混用。

研究分支保留 `admit_ndu_coefficient_profile` 的一般身份/单位/维度/到期检查；真正的 `project_z_estimate_to_coefficient_q24` 在接收已声明 original 的估计时，要求转换器也声明 OriginalIncrement，然后才调用通用转换器。新检查位于既有 ProfileMismatch 条件内。错误顺序仍为 Expiry → Authority → MissingDigest → ProfileMismatch → Dimension → conversion/output checks；没有把新条件提前到 expiry/authority 之前。

真实下游 `hepta-intelligence/src/ndu_stochastic_admission.rs` 消费系数/投影与独立 artifact/current-owner 证据，未因此获得新的授权。所读路径不证明某个默认生产请求已经触发过旧坐标误配；这里没有运行旧错误路径或制造复现。

以上四个依赖在两个固定提交完全同字：

- covariance.rs：985df3333fc8b7664ac867c53a9f7111e6dd999f。
- covariance_profile.rs：4c288a14e6f1763515a325d9d7bf21deb7a0c12a。
- z_conversion.rs：23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6。
- ndu_stochastic_admission.rs：64ce0c612f4212fa0465177a74036b1cf3667e22。

## 已存在的有意义测试定义

研究文件保留原三叶，并新增：

1. `solved_regression_projects_original_coordinates_for_increment_and_rate_profiles`：构造带非零均值且相关的增量样本，实际调用 conditional moments 与 regression；分别在 Increment/RatePerSecond 下将恢复的 original 系数投影为同一 Q24 [3, −1]。
2. `solved_regression_rejects_whitened_profile_without_disabling_whitened_conversion`：generic admission 允许带 WhitenedIncrement 的转换配置，但 original 估计的专用投影拒绝；独立通用 converter 仍可把真实 whitened [5, −3]、非单位下三角变换转换成 original [3, −1]。

这些是读取到的测试源码，不是本轮测试通过证据。本轮没有编译、AST、Rust 测试、模型、solver、H 作业或 ref 更新。若后续同步 main，应以当前精确前像整合研究中已有较窄方案，并由 ROOT 走正常工程门；本交付不自行更改任何产品文件。
