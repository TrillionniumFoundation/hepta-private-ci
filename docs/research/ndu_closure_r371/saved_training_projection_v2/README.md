# 已保存训练结果的精确分解 V2

这里保存 4 个训练组、各自 4 个初末轮/数据划分分布（共16个）和各自2个质量比较（共8个）的全部有理数结果。
所有计算仅使用已保存 RESULT.json 的 binary64 数值；没有载入模型或权重，没有新根求解、反向传播或训练。

PROJECT_SAVED_TRAINING_V2.js 是实际执行过的原始源码，包含 exactSavedNumbers 与 projectSavedTraining 两个函数。
其依赖只有标准 JavaScript 的 BigInt 与 DataView。调用方式为 projectSavedTraining(JSON.parse(inputText), exactSavedNumbers())。
原输入、源码及完整原输出 blob/字节数/SHA-256 见 OUTPUT_HEADER.json 和 SOURCE_PINS.json。

四个按 arm 分出的 JSON 文件保留原输出数组的全部行、顺序和所有字段。
原完整输出包含相同的 variance_rows、quality_comparisons 和 header 字段；原始完整 JSON 已以不可变 blob 封存并全文读回。
分组文件是原结果的存储投影，不是重新运行数学或训练。

mean/variance 的 exact_lift 指从已保存浮点数到有理数的精确提升，不声称重建舍入前未知的模型输出。
between_fraction 的 display 只是显示近似；n_hex/d_hex 保留精确分数。
relative_F_weight_deviation_upper 对应 F 的导数权重；U 的 cotangent 还需除以 h'(U)。
speech_mse_gain 正数表示 MSE 上升、质量变差；它不是收益符号。

第一次只存在内存中的投影因工具运行时替换丢失。
当前 V2 是同一保存数据的第二次只读算术计算，不能记成第二次科学训练。
计算后原源码与完整输出均已在 GitHub 以不可变 blob 全文读回。
