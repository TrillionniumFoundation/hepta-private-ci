# 后继交叉审查发现：新 identity64 profile 必须检查 input/feature 对应

状态：**确定的源码合同缺口；数值首片、B1、B2 原冻结版本对这一点保持 OPEN，等待独立后继修正与原生回归。** 本文件是对先前“当时未识别确定静态阻断”审查的后续发现，不覆盖或重写原记录。Hepta LocalRead exporter 的 legacy Dual 域不受这个新 one-hot 接入增量影响。

Root 首先在 B2 的 `onehot_material::validate` 中提出问题，随后 Cell reviewer 与 Sole author 分别读取实际 owner/driver 后确认。Root 再独立读取 SharedEncoderOwner 的构造、request/output validation、canonical digest helper，以及 Worker 实际私有 LocalReadDriver，得到相同结论。

## 真实证据与反例

实际 `shared_encoder.rs` 为 13,203 B，SHA256 `2d0cc4833ea13c2c804796dc158312fd3e38e9e7347ac6eef592b0ee7cda2000`。`SharedEncoderOwnerV1::new` 明确是调用者拥有语义的 opaque identity，不认证模型 driver。它检查 `input_digest == hash(request.input_features)` 和 `feature_digest == hash(output.feature_vector)`，检查各自请求、版本、shape/range，但不要求 request input vector 等于 output feature vector；通用 encoder 当然可以合法改变表示。

因此可以使用真正的 SharedEncoderOwner 和一个非 identity driver，让两个不同合法输入 u、v 都输出同一 Observed 单热向量 e2。两个 batch 的 input digest 不同，feature vector/digest 相同，仍满足通用 owner 的合法输出规则。该构造不需要修改 private batch 字段或伪造 owner。

B1 原 `validate_retention` 用 input digest 检查 train↔retention 和 retention 内去重；新增 one-hot 检查只验证 feature 是允许的单热坐标。把上述两份 batch 分别用作训练和 retention，在这组检查上不会被识别为同一 identity64 状态。B2 冷材料也只要求 input 非零，重算 feature digest 而未重算 input digest。同样的历史数据可以在数值解析层表示“不同输入、相同 one-hot 特征”。这不符合新 profile 承诺的 identity64 语义。

## 影响边界

当前 Worker 私有 `LocalReadDriver` 已正确检查原 LocalRead feature-space、18 个单热坐标、输入摘要，并原样返回 input values。其文件 11,117 B，SHA256 `1b2a7cbdd05868b060aab6ab0c27c00cd9b22b1c76e6c758b54f0aea346c0abb`。所以本发现不是该私有真实来源路径已经可以被任意用户伪造，也不是已经执行过权限绕过实验。

本问题针对新数值 profile 的公开数值入口、B1 library learner 和 B2 cold parser 未共同执行它自己声明的更窄输入合同。旧 generic Legacy/Dual 允许实际 encoder 做表示变换，不能据此把旧通用行为改成 identity 或宣布旧路径同样有 bug。

## 窄修要求

仅在新 one-hot profile，对实际训练 batch、两个 retention batch 的既有一致性前提及冷 row，都要求：

\[
\text{input\_digest}=\operatorname{canonical\_input\_digest}(\text{feature\_values}).
\]

原单热形状、feature digest、scope/generation、row identity、当前权限、retention 和完整整数证书仍保留。新增 hash 工作须明确属于哈希/编码成本，不能声称旧 `64n` 单热逐值检查计数已涵盖所有执行成本。

回归定义应使用真实非 identity owner 构造上述 batch，而不是直接伪造私有类型；冷 row 应覆盖替换 input hash 后的拒绝。修正应另成冻结 source layer，保留首片/B1/B2 以复核问题与前后行为。只有源修正和独立审查完成后，才能把该源码缺口改为 SOURCE_FIXED；未执行的原回归仍保持 NOT_RUN。
