# Congruence 入口的实际原生回执：独立读回

## 结论

已独立读取 ROG 的固定 commit `a06881fde377c0fd875db6b84f28ab9e2830dd12` 原生执行包。原 ZIP 46,329 bytes，SHA-256 `193f248dad97815cfc0a1948363a8770635921de46a97ba7ef80d147e42a6415`；23 个 ZIP 成员的实际字节、逐件长度/SHA、落盘原件均符合 manifest。四份执行前 Rust 源码又分别与该 Git commit 的实际 blob 对比一致。

实际 stderr 含 338 条 PASS 记录，汇总为 **338 run / 338 passed / 0 skipped**；其中四个新增 congruence 测试各有实际 PASS 行。`just test`、`just fix`、`just fmt` 的原回执退出码均为 0。此次独立读回没有执行 Rust、测试、科学 qualifier、云请求或网络下载。

`ACTUAL_NATIVE_READBACK.json` 的 105 项比较用于核对原件、来源和日志一致性；不能把它们另计为 105 个测试或科学实验。

## 核心与共享 ridge 的连接

执行前的 `head_congruence_moments.rs` 为 8,582 bytes、SHA `2babe327005b0a5130fff848fe73de3f917f480971c573e707450a62a60fc8ea`，逐字节等于本目录先前已审候选。其数学结论、弱 SDD 边界、位宽证明、受限变换的不完备性仍按 `REVIEW.zh-CN.md`，本次没有改变那些条件。

新 wrapper `compile_head_congruence_ridge_v1` 把 `moments.gram_q48()` 与 `moments.rhs_q48()` 传给私有 `RidgeMoments`，即继续求解原坐标的 G、RHS、prior 和目标函数。它没有把用于入门 PSD 核验的 `C G Cᵀ` 当作新目标，也没有把变换后的 margin 直接当作原 G 的曲率。公共结果的 statistics digest 则使用新声明类型的独立域，与 from_rows 的身份区分。

这关闭了先前静态审阅中“未来 adapter 必须仍传原 moments”的具体连接问题。它没有把一份受检凸二次声明升级为真实样本来源、联合有限 Q24 行可实现性或去中心化诚实证明。

## 四个新增测试所实际覆盖的范围

第一项同时包含两个固定小矩阵：一个奇异 PSD Gram、一个正定但原坐标非 SDD 的 Gram。它们被旧 SDD 入口拒绝，经指定整数变换后被新入口接受，并在相同 prior/regularization 下与 from_rows 结果全等；只把新类型的 statistics digest 作对应替换。两个手算解分别为 feature=1、bias=1/2，以及 feature=1、bias=0；变换后最小 margin 分别为 0 与 5Q²。原生回执中的正常残差和外向参数界均为 0。其他 value/uncertainty 行保持原 prior。

第二项检查零对角或非下三角变换、变换词越界、原 G 未经有效变换、一个不定 G、非对称 G、bias moment 改动等拒绝路径。它验证固定输入的行为，不应被写成完整 PSD 可判定性。

第三项使用最大允许 64 个 feature、65 个增广坐标和 65,536 个样本标识。大整数抵消的变换给出弱 SDD 接受，另一个 dense lower 变换正常拒绝。源码注释正确保留关键区别：该族的完整末行 offsum 超过 i128 范围，但当前实例会在前面的行拒绝，不能把它写成“实际执行触发了末行溢出”。逐减 remaining 的实现从算法上避免需要先构造完整 offsum。

第四项沿用相同凸目标：实际 delta 预算减 1 被拒绝，等于实际预算时接受，regularization 与绑定摘要不符时拒绝。它说明新入口没有绕过既有目标/先验及精确改动预算。

## fix/fmt 后的源码身份

测试发生在 fix/fmt 之前。原包明确 `tests_repeated_after_fix_fmt=false`；本审阅也没有重复执行。

- 核心 `head_congruence_moments.rs` 与 `head_ridge.rs` 在前后字节完全相同，分别保持 `2babe327…` 与 `d24244c6…`。
- `lib.rs` 只把相同两个公开 re-export 调整到相邻字母顺序。
- 测试文件变化包括换行/缩进、调用参数展开，以及 `.map` 闭包中对单一结构体表达式的冗余 block 删除；数值、固定输入、断言、错误类型和测试函数均未改变。

因此 9,790-byte patch 没有发现数值语义改动，但仍应把执行身份证据绑定在执行前源码上，不能将未重测的排版后文件称为原实测字节。归档同时保留两套源和 patch，符合这个区分。

## 成本和未解决边界

日志给出的 nextest 汇总耗时为 6.795 秒；外层 `just test` stage 的实际跨度为 13.829074323060922 秒，二者包含范围不同。这些是原生 crate 验证成本，不是训练吞吐、模型质量或通信加速。

本轮完成了受限整数 congruence 的原生数值入口与既有 ridge 的实际连接，并观察到上述固定资格通过。变换家族仍不完备；拒绝不等于判定 G 非 PSD。它也不验证消息是否来自声明的真实样本，不解决对齐关系真实性、全部 LLM 权重场恢复或真实模型训练质效。
