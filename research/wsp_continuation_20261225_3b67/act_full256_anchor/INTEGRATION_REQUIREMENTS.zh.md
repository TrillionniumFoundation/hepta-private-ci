# phase-A 之后的实际接口要求

这是对已冻结 `reference/resident_model.py` 的静态接口说明，不修改 phase-A 协议，不执行模型，不授权部署。

原 `MaskedActionLinear` 的 base 已是 Linear(256,2)，但 `col_index=arange(64)`、A 为1×64、B为2×1，profile 中 `action_targets.act_head.2.cols` 也明确为0..63。原 profile 的有效坐标上限3968包含 ACT 的2×64=128个有效坐标。

若 phase-A 的实数资格有用，后续扩大支持需要独立、具名的新 adapter/profile。A变为1×256，新增192个存储参数；ACT有效坐标从128变512，若 scorer完全不变，总有效坐标应增加384，而不是192。不能把新shape悄悄通过旧loader/profile。

实际恢复应显式复制原A的64个字，并把尾192项指定为零；不能依赖新形状下随机初始化序列和旧64项一致。固定B两字也须逐字绑定。原 `restore_parent` 会重置 `parent_effective`，因此新协议必须先声明相对哪个完整父参考计预算，不能把每代增量当原基座累计预算。

新的全256内积即使尾192权重为零，归约结构仍可能变化。第一项机器资格应是同72输入上的新wrapper NOOP，逐8字节对原输出，并验证原参数/基座字未改。不允许用容差或改CPU profile来掩盖不一致。

新 `full_effective_weight` 对256列做 index_add；尾零乘积和加法还可能影响 signed-zero 字。范数相同不代表全部参数字相同。实际预算检查、effective权重字身份、unmerged前向语义必须分别记录。

phase-A 的有理 Δv 和最小等式范数解不能直接充当F32参数文件。后续需独立冻结量化方式、原F64层/全局gate、必要的额外exact gate、以及同时包含dot/B乘法/末次加法的256维机器误差界。已有d≤64界不能沿用。

随后才可在相同72行、相同标签和保护集合上比较直接构造与BP。原40ACT已曝光，32PRICE只是ACT支路保持输入；相同缓存上的成功不构成新holdout收益，实际v2概率、5/6推荐与原raw argmax也必须分开回评。
