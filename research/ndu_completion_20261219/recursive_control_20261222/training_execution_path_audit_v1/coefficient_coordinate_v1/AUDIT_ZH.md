# NDU 协方差、Z 坐标和系数采用边界

固定 main：a09f6a410113eea200c5d4651d1c61d8dc7e0fea。完整审查五个生产源文件与两个测试文件；来源见 SOURCE_PINS.json。

## 现有数值约定

[conditional_moments.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/conditional_moments.rs) 对同一预先给定 conditioning stratum 的 2..512 个样本计算中心化总体矩，分母为 n；同组时长一致且限定在 1,000..3,600,000,000 微秒。条件是否只使用过去信息仍由数据来源保证。

[covariance.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/covariance.rs) 求解 Z Sigma=B。存储每秒协方差 Q 时求解 Z Q=B/dt。实现使用缩放 Cholesky、条件数/最小特征值估计及残差门，不使用伪逆或隐式正则化。返回值为 original-increment 坐标。[covariance_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/covariance_profile.rs) 明确 V1 全部使用原始增量坐标，上限为 32 个 driver、8 个 utility。

[z_conversion.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/z_conversion.rs) 独立支持两种声明坐标。若 m=L xi，则 Z_xi=Z_m L；真正的 whitened Z 应解 Z_m L=Z_xi，再量化为有符号 Q24。原坐标直接量化。关键 admitted 字段为 crate-private，外部不能用 struct literal 伪造。

Z 是对驱动增量的效用敏感度，仍需生成动力学、Encoder 和参数 Jacobian 才能连接训练；Z 本身不是权重梯度。

## 已定位的接合缺陷

[coefficient_profile.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a09f6a410113eea200c5d4651d1c61d8dc7e0fea/codex-rs/hepta-ndu/src/coefficient_profile.rs) 检查 digest、单位和维数，但未检查转换的 source_coordinates。WhitenedIncrement profile 因而可绑定只产生 OriginalIncrement 的 covariance V1，project 随后对原坐标 Z 再解一次下三角系统。

精确反例：L=diag(2,4)，原始 Z=[3,-1]。两 profile 使用相同单位与维数、各自真实 digest，现有检查可全部满足；错误的再次逆变换得到 [1.5,-0.25]。这些数在 binary64 和 Q24 都能精确表示，差异与舍入无关。正确投影应保持 [3,-1]。

## 已冻结的最小修复

在 coefficient profile 准入要求 source_coordinates=OriginalIncrement。原 covariance 数学、单位、Q24 舍入、digest 格式和独立 whitened 转换器不变。

新回归同时验证真正的 whitened 输入 [6,-4] 经同一 L 得到 [3,-1]，并拒绝将同一转换 profile 绑到 original-coordinate covariance 输出。限制的是错误接口组合，合法坐标转换仍保留。

完整候选：Git blob 82a9748df3013052c9fcc1b6267b81fd845215fc，29,564 字节，SHA256 54302984035515fb450dd4e796397d6477777f8ac5c4f5089c67da61d79c6cb3，包含两个文件 before/after。当前 actual=null；正常 Rust 资格结果另行保留。

## 严格误差界的范围

独立 whitening 接口的 quantization error 相对其计算出的 f64 原坐标值，不是下三角求解相对于精确实数问题的外向误差区间。后续全局控制若依赖严格包络，应另行传播求解误差，不能把半个 Q24 单位的量化界当成完整坐标变换误差界。

当前修复阻止系数桥中不应发生的 whitening 运算。Standalone f64 影子接口与已验证的 Q38/Taylor40/Q48 Riccati 整数内核具有独立的数值合同。

## 后续落实：已发布源码与 343 项普通 Rust 门禁

本节更新前文历史候选的落实状态，不修改当时保留的 `actual=null` 记录。
Root 已全文核对生产研究分支的固定提交 [4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6)：
`coefficient_profile.rs` 为 8,182 B / SHA256 `07ddfc65bd5eb6ea59e7495af83ed7b9b9b66a43272d445738bc4a7baf594cbe`，
`coefficient_profile_tests.rs` 为 6,263 B / `f3d4216054adb63f3897873aab0ee58fc407f2142a53e0eabc1459beeec0878d`。
两文件与已保留的完整源码捕获逐字一致。生产入口已经拒绝把原始增量协方差输出绑定到 whitened-input 转换，独立合法 whitening 转换仍保留。

后续 [普通 Rust 实际门禁](../../account_hia_normal_343_v2/README_ZH.md) 的原始 H 为 `desktop/1a2bbcea9fa-49c7-5ddc`，
原命令 `just test --locked -p codex-hepta-ndu` 返回 0；343 项 PASS、1 项需外部原生宿主的测试默认跳过。
原始 stderr 的第 1–4 项正是本模块四项测试，包含
`original_covariance_z_cannot_be_reinterpreted_as_whitened_coefficients`。
完整原件包 `617a61e46f8e1d6b1364189344e5ff23423ed6e4` 为 1,442,246 B /
SHA256 `f308ef435ee09f5cb06e61bcdb13f5641321d467e6d6bcc91edc58c28fb6d071`。

此更新只接合真实已执行结果，没有重跑测试。研究分支上的实现和本地普通门禁通过，不等同于合入 main 或 required CI 全部通过。
