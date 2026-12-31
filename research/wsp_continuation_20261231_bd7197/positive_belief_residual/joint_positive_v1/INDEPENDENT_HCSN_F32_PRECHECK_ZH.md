# HCSN 保存解的独立 F32 预检

## 结论与资格边界

保存的 HCSN LP 解按冻结写回公式转换为 96 个 F32 字后，**本次独立精确预检通过原 354 行 μ/γ99 余量、预算 4，以及两输出居中和 q 非负/反对称条件**。预期总成本上界为 **0.5665910205558266**，最小认证余量下界为 **0.00001000027563324433**。

这不是正式 candidate 准入：本程序没有调用原 NumPy score 或原 guard，没有执行新模型状态或验证面板。正式 continuation 必须生成相同字段字节，并完成未修改原 guard 的实际 readout 与 enclosed 检查。新 seed 质量、NDU 任务收益和生产采纳继续分开判定。

## 身份与来源

本预检是 root 在原失败单元封存后另行授权的新只读算术单元。原失败及原 partial 审阅均未覆盖；原 partial 的 0 materialize 记录描述当时已完成的独立核查。本新单元明确记录 **1 次 expected-field materialization、0 LP、0 原 guard、0 状态、0 新 seed、0 模型 forward、0 生产采纳**。

| 对象 | SHA-256 |
|---|---|
| 原失败 RESULT | `8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d` |
| 原 source freeze | `51213c4efc30f1b6c186977646ebbba17405434fd32396014d46f8c7ffe96f3f` |
| 独立预检源码 | `d74e5cff51f28fe3b92267e85034c9ad91e2aa6f52ad5986f86a3e6f785510ba` |
| 期望 F32 字节（384 B） | `3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff` |
| 预检 JSON（3522 B） | `ad9588b47f3e87ec45e37de2d643bcaa120799540387d263d672c0c110627d97` |

预检源文件为 `independent_hcsn_f32_precheck.py`；期望字段为 `INDEPENDENT_HCSN_EXPECTED_FROM_SAVED_X.f32le`；精确值为 `INDEPENDENT_HCSN_F32_PRECHECK.json`。它们位于本目录，ROG 同目录保留相同字节。

## 如何重建和核验

程序使用 Python 3.14.4 标准库，从原三个 ZIP 的 IEEE 字恢复 TRAIN、原两行 F32 parent、原 μ/RMS 与原 posterior 两列，逐源校验完整原包和 focused member SHA。它读取原保存的 60 维有限非负 x，不重新求解。

旧 24 维按 δ=u−v，分别计算 F32(parent0+δ/2)、F32(parent1−δ/2)；q 两列按 F32(a/2) 的正负反对称写入。这保留原 score=row1−row0 的符号，旧 score 更新方向是 −δ。96 个字按行优先、little-endian F32 编码；包含 signed-zero 原始位模式供正式 consumer 精确比对。

预算完全从预期已存 F32 字重新转 Fraction，累加两行绝对改动；没有用提案 δ 或 raw solver objective 替代。两行成本与原 guard 的有效 score 差成本精确相等：

```text
total = 10959464222587868836554103 / 19342813113834066795298816
old24 = 4380253953476265624776335 / 9671406556917033397649408
q24   = 2198956315635337587001433 / 19342813113834066795298816
```

原 354 行全部用保存 F64 feature 和 F32 weight 的精确有理数点积重算；误差模型为原 γ99 与 196·2^-1074。最差约束为 index 21、row_id 24020021、role selected_static_truth。最大误差界上界为 4.726848162427858e−15。旧 24 维共有 10 个 F32 字变化；因此这属于允许旧读出变化的新 family，不能套用 fixed-old24 family 的预算不可行定理。

原 raw x 对 1.1μ 缓冲 LP 的微小负 slack 与这里对原 μ 的正余量不矛盾：缓冲是数值提案余量，本次准入预检始终用原 μ。该事实不能推广成“任意 1.1μ 提案都能抵御 F32 舍入”；每个实际字段仍需完整检查。

## 下一步约束

正式 continuation 的 HCSN solver 次数仍为 0，只消费这份原保存解。只有实际 NumPy 字段 SHA 相同、原 guard 完整终态且原 354 行/预算/子空间独立复核一致后，才能把它交给另行冻结的新 seed 验证。HiGHS optimal、这个 expected-field 预检或后续 native 字节 stage，都不单独证明新数据能力提升或原 NDU 全局最优。
