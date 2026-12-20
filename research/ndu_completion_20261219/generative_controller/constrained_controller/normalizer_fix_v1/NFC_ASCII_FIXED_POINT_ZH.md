# 固定 Qwen tokenizer 的 NFC 准入修复

## 实际故障与最小改动

constrained96 第一次实际执行在 tokenizer admission 阶段停止。原始 `tokenizer.json` 为 11,422,654 字节，SHA256 `aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4`，与预先固定的原件身份一致；实际定义为 BPE、精确 `{"type":"NFC"}` normalizer，ByteLevel decoder 的 `add_prefix_space/trim_offsets/use_regex` 均为 False。原件观察与失败运行保留在 `continuation_runtime/generative_constrained_cohort_v1`。该运行没有 dispatch、完成调用、生成输出或评分目标读取，不能作为方法质量结果。

旧代码额外要求 normalizer 为 None，这个实现前提与该固定原件不相容。本次只改变该准入前提：独立字节表重建器允许 identity（None）或精确 NFC 字典；production 原件 wrapper 进一步要求这个固定 tokenizer 的 normalizer 恰为 NFC。None 仅保留既有 identity 合同和合成比较用途。其它 normalization 形式、组合 normalizer、NFC 附加未知字段均不准入。

三个旧源码原件与 SHA 保存在 `previous_sources` 和 `PREVIOUS_SOURCE_IDENTITIES.json`。新 `raw_validation.py` 的 SHA 是 `7f4a51f5c656fa7bc107a99fcc2f9811294e5143e22b7479bbf515d8f9e520d4`，相应更新 `contracts.py` 中该源码身份。科学 PLAN `b9c2ecde…`、数据选择、模型/权重/原始 tokenizer 身份、提示、seed、三组 eta/lambda、7/10 维特征、优化器与决策算术均保持原定义。

## ASCII 固定点论证

Unicode UAX #15 §1.3 明确说明，仅含 U+0000..U+007F 的字符串在所有 Unicode normalization forms 下保持不变。§1.4 同时提醒：一般已归一化的 Unicode 字符串拼接后未必仍归一化。因此这里使用的是 **ASCII 字符串集合本身的闭包**，没有把单字符检查推广为任意 Unicode 拼接结论。规范来源：[UAX #15，revision 58](https://www.unicode.org/reports/tr15/tr15-58.html)，§1.3、§1.4、§3。

令 \(A=\{U+0000,\ldots,U+007F\}\)。规范给出对任意有限 \(s\in A^*\)，\(\operatorname{NFC}(s)=s\)。FSA 已将普通输出 token 限制为非空、长度不超过 63 的可打印 ASCII 字节串，并排除 underscore。其每一步只允许与当前已知字符相容的 token；hole 只允许字节 33..126 且排除 95，EOS 只能在总长度恰为 mask 长度时出现。

任一完成路径的普通 token 字节串拼接仍属于 \(A^*\)，故整个 raw 输出是 NFC 固定点；该结论覆盖任意 admissible token 分割。ASCII 内一个 Unicode scalar 对应一个字节，因此字符位置、字节位置和 mask 长度一致。NFC 准入不会改变已知字符、空格、终止长度或一字节可完成后缀的证明。本实验定义的 prompt、损坏文本与 prior 都是 ASCII；实际 tokenizer、chat template 和编码/解码实现仍由 live gate 绑定。固定 tokenizer 的 NFC 从未被移除或替换，本修复只是让准入代码正确识别原有定义。

这里的 ASCII 性质作用于模型文本和 **解码后的 token payload**。ByteLevel 词表中的可视拼写可能含有诸如空格映射字符，不能对词表拼写先做 NFC、清理或替换。本重建器继续直接反演固定 byte alphabet；它完全不改写词表或生成文本。

## 保留的证据门槛

完整 tokenizer 原件字节身份、sole ByteLevel decoder、所有 added/special ID 排除、两个 terminal EOS、94 个可打印非 underscore 一字节覆盖、live singleton/拼接/整段 decode 检查、每次实际输出的完整 token 路径和有限 score 支持集重放全部保留。normalizer 仍被完整纳入原件/live contract SHA，不能以“ASCII 固定点”为由省略实际 tokenizer 绑定。新增 live normalizer receipt 必须记录实际 backend 的空串、128 个 ASCII 单字符、16,384 个有序对、四个最长 128 字符序列的固定点观察，且明确不声称一般 Unicode 拼接闭合。独立 wrapper 严格核对这些字段。

`NORMALIZER_PROBE.py` 内嵌旧/新重建器的精确源码及 SHA，只执行其中三个常量与原重建函数，读取固定失败运行的 tokenizer archive，不接收模型、网络或目标接口。它核验两份原件、重现旧 guard 拒绝、构造完整新 ASCII 表、与旧 identity-normalizer reference 逐项比较、拒绝九类未批准 normalizer，并检查 128 个 ASCII 单字符及 16,384 个双字符。有限检查验证实现；无限字符串固定点结论来自上述规范和 ASCII 闭包论证。

本地受影响检查另验证：字节表构造器以外的 raw 重放函数在 AST 上完全一致，contracts 仅替换该 source pin，保留单双 token 路径、引号、score entropy 与两组特征。没有重跑不受本修复影响的 train/cal 优化或 sealed 评分。真实原件 probe 和新的完整 live tokenizer/processor gate 通过之后，才允许重新冻结并发起后续生成；此说明本身不宣称新的 192 条输出已经产生。

## 已回收的真实原件验证结果

独立 runtime 代理已经在持久化原始 archive001 上执行一次上述 exact-source probe，exit code 为 0，耗时 17.70 秒。真实完整词表得到 85,170 个合格 ASCII token，94 个一字节覆盖；完整有序表的 canonical SHA256 为 `b100c65cab8cf8c33ec80ae33e9841a617f77083813384602933cde22ff239be`，与旧代码在 identity-normalizer 参考定义上构造的表逐项一致。旧 NFC guard 拒绝被复现，九类未批准 normalizer 被拒绝，128/16,384 个 ASCII 固定点检查通过。`REAL_PROBE_BINDING.json` 精确绑定 runtime 保存的观察、结果、命令与 stdout/stderr 身份。该结果不替代下一次实际生成前仍必须执行的 live tokenizer 与 CPU processor gate。
